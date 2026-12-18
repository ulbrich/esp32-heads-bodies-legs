// Board bring-up. Panel init sequence and pins from Waveshare's demo (08_LVGL_Test); knob decoding
// and haptics as measured in desk-arcade; LVGL glue and touch reading as in esp32-agentkeys.
#include "knob_board.h"

#include "driver/gpio.h"
#include "driver/i2c_master.h"
#include "driver/spi_master.h"
#include "esp_heap_caps.h"
#include "esp_lcd_panel_io.h"
#include "esp_lcd_panel_ops.h"
#include "esp_lcd_sh8601.h"
#include "esp_log.h"
#include "esp_timer.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "lcd_init_cmds.h"
#include "lvgl.h"

static const char *TAG = "board";

#define LCD_HOST SPI2_HOST
#define LCD_HZ (80 * 1000 * 1000)  // desk-arcade bench: 80 MHz QSPI is stable on this panel
#define PIN_SCLK 13
#define PIN_CS 14
#define PIN_D0 15
#define PIN_D1 16
#define PIN_D2 17
#define PIN_D3 18
#define PIN_RST 21
#define PIN_BL 47
#define PIN_ENC_A 8   // a click to the right pulses A low
#define PIN_ENC_B 7   // a click to the left pulses B low
#define PIN_TP_RST 10
#define PIN_I2C_SDA 11
#define PIN_I2C_SCL 12
#define TOUCH_ADDR 0x15
#define DRV2605_ADDR 0x5A
#define BUF_LINES 40
#define TICK_MS 2

static SemaphoreHandle_t s_lvgl_mux;
static esp_lcd_panel_handle_t s_panel;
static i2c_master_bus_handle_t s_bus;
static i2c_master_dev_handle_t s_touch, s_drv;
static QueueHandle_t s_haptic_q;
static volatile int s_knob;
static volatile kb_capture_cb_t s_capture_cb;
static int s_capture_left;

bool kb_lock(int timeout_ms)
{
    TickType_t t = timeout_ms < 0 ? portMAX_DELAY : pdMS_TO_TICKS(timeout_ms);
    return xSemaphoreTakeRecursive(s_lvgl_mux, t) == pdTRUE;
}

void kb_unlock(void) { xSemaphoreGiveRecursive(s_lvgl_mux); }

// ---- knob: sampled every 1 ms; a step counts when a line has read low twice in a row ----

static void knob_tick(void *arg)
{
    static const int pins[2] = {PIN_ENC_A, PIN_ENC_B};
    static int level[2] = {1, 1}, debounce[2];
    for (int i = 0; i < 2; i++) {
        int l = gpio_get_level(pins[i]);
        if (l == level[i]) {
            debounce[i] = 0;
        } else if (++debounce[i] >= 2) {
            level[i] = l;
            debounce[i] = 0;
            if (l == 0) s_knob += i == 0 ? 1 : -1;
        }
    }
}

int kb_knob_take(void) { return __atomic_exchange_n(&s_knob, 0, __ATOMIC_ACQ_REL); }

static void knob_up(void)
{
    gpio_config_t io = {
        .pin_bit_mask = (1ULL << PIN_ENC_A) | (1ULL << PIN_ENC_B),
        .mode = GPIO_MODE_INPUT,
        .pull_up_en = GPIO_PULLUP_ENABLE,
    };
    ESP_ERROR_CHECK(gpio_config(&io));
    const esp_timer_create_args_t args = {.callback = knob_tick, .name = "knob"};
    esp_timer_handle_t t;
    ESP_ERROR_CHECK(esp_timer_create(&args, &t));
    ESP_ERROR_CHECK(esp_timer_start_periodic(t, 1000));
}

// ---- I2C: touch and haptics share one bus ----

static void i2c_up(void)
{
    i2c_master_bus_config_t bc = {
        .clk_source = I2C_CLK_SRC_DEFAULT,
        .i2c_port = I2C_NUM_0,
        .sda_io_num = PIN_I2C_SDA,
        .scl_io_num = PIN_I2C_SCL,
        .glitch_ignore_cnt = 7,
        .flags.enable_internal_pullup = true,
    };
    ESP_ERROR_CHECK(i2c_new_master_bus(&bc, &s_bus));
}

static void touch_up(void)
{
    gpio_config_t rst = {.pin_bit_mask = 1ULL << PIN_TP_RST, .mode = GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&rst));
    gpio_set_level(PIN_TP_RST, 0);
    vTaskDelay(pdMS_TO_TICKS(10));
    gpio_set_level(PIN_TP_RST, 1);
    vTaskDelay(pdMS_TO_TICKS(60));
    i2c_device_config_t dc = {.dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = TOUCH_ADDR, .scl_speed_hz = 300000};
    ESP_ERROR_CHECK(i2c_master_bus_add_device(s_bus, &dc, &s_touch));
    uint8_t normal_mode[2] = {0x00, 0x00};
    if (i2c_master_transmit(s_touch, normal_mode, sizeof normal_mode, 100) != ESP_OK) {
        ESP_LOGW(TAG, "touch controller did not answer");
    }
}

static bool touch_read(uint16_t *x, uint16_t *y)
{
    uint8_t reg = 0x00, d[7] = {0};
    if (i2c_master_transmit_receive(s_touch, &reg, 1, d, sizeof d, 50) != ESP_OK) return false;
    if (d[2] == 0) return false;  // no finger
    *x = ((d[3] & 0x0F) << 8) | d[4];
    *y = ((d[5] & 0x0F) << 8) | d[6];
    return true;
}

static esp_err_t drv_write(uint8_t reg, uint8_t val)
{
    uint8_t b[2] = {reg, val};
    return i2c_master_transmit(s_drv, b, 2, 50);
}

static esp_err_t drv_read(uint8_t reg, uint8_t *val) { return i2c_master_transmit_receive(s_drv, &reg, 1, val, 1, 50); }

static void haptic_task(void *arg)
{
    uint8_t effect;
    for (;;) {
        if (xQueueReceive(s_haptic_q, &effect, portMAX_DELAY) != pdTRUE) continue;
        drv_write(0x04, effect);  // waveform slot 1
        drv_write(0x05, 0);       // end of sequence
        drv_write(0x0C, 1);       // GO
    }
}

// DRV2605 as in Waveshare's demo: ERM library 5, internal trigger.
static void haptic_up(void)
{
    i2c_device_config_t dc = {.dev_addr_length = I2C_ADDR_BIT_LEN_7, .device_address = DRV2605_ADDR, .scl_speed_hz = 300000};
    ESP_ERROR_CHECK(i2c_master_bus_add_device(s_bus, &dc, &s_drv));
    uint8_t status = 0, fb = 0, c3 = 0;
    if (drv_read(0x00, &status) != ESP_OK) {
        ESP_LOGW(TAG, "DRV2605 not answering: haptics off");
        return;
    }
    drv_write(0x01, 0x00);
    drv_write(0x02, 0x00);
    drv_write(0x0D, 0x00);
    drv_write(0x0E, 0x00);
    drv_write(0x0F, 0x00);
    drv_write(0x10, 0x00);
    drv_write(0x13, 0x64);
    drv_write(0x03, 5);
    drv_read(0x1A, &fb);
    drv_write(0x1A, fb & 0x7F);
    drv_read(0x1D, &c3);
    drv_write(0x1D, c3 | 0x20);
    s_haptic_q = xQueueCreate(4, sizeof(uint8_t));
    xTaskCreate(haptic_task, "haptic", 3072, NULL, 3, NULL);
}

void kb_haptic(uint8_t effect)
{
    if (s_haptic_q) xQueueSend(s_haptic_q, &effect, 0);
}

// ---- LVGL ----

static void lv_touch_cb(lv_indev_drv_t *drv, lv_indev_data_t *data)
{
    uint16_t x, y;
    if (touch_read(&x, &y)) {
        data->point.x = x > KB_W - 1 ? KB_W - 1 : x;
        data->point.y = y > KB_H - 1 ? KB_H - 1 : y;
        data->state = LV_INDEV_STATE_PRESSED;
    } else {
        data->state = LV_INDEV_STATE_RELEASED;
    }
}

static bool flush_done(esp_lcd_panel_io_handle_t io, esp_lcd_panel_io_event_data_t *e, void *ctx)
{
    lv_disp_flush_ready((lv_disp_drv_t *)ctx);
    return false;
}

void kb_capture(kb_capture_cb_t cb)
{
    if (!kb_lock(500)) return;
    s_capture_left = KB_W * KB_H;
    s_capture_cb = cb;
    lv_obj_invalidate(lv_scr_act());
    kb_unlock();
}

static void lv_flush_cb(lv_disp_drv_t *drv, const lv_area_t *a, lv_color_t *map)
{
    kb_capture_cb_t cb = s_capture_cb;
    if (cb && s_capture_left > 0) {
        int w = a->x2 - a->x1 + 1, h = a->y2 - a->y1 + 1;
        s_capture_left -= w * h;
        bool last = s_capture_left <= 0;
        cb(a->x1, a->y1, w, h, map, last);
        if (last) s_capture_cb = NULL;
    }
    esp_lcd_panel_draw_bitmap(s_panel, a->x1, a->y1, a->x2 + 1, a->y2 + 1, map);
}

static void lv_rounder_cb(lv_disp_drv_t *drv, lv_area_t *a)  // the panel needs even windows
{
    a->x1 &= ~1;
    a->y1 &= ~1;
    a->x2 |= 1;
    a->y2 |= 1;
}

static void lv_tick_cb(void *arg) { lv_tick_inc(TICK_MS); }

static void lvgl_task(void *arg)
{
    for (;;) {
        uint32_t delay = 10;
        if (kb_lock(-1)) {
            delay = lv_timer_handler();
            kb_unlock();
        }
        if (delay < 4) delay = 4;
        if (delay > 50) delay = 50;
        vTaskDelay(pdMS_TO_TICKS(delay));
    }
}

void kb_init(int core)
{
    static lv_disp_draw_buf_t draw_buf;
    static lv_disp_drv_t disp_drv;
    static lv_indev_drv_t indev_drv;

    gpio_config_t bl = {.pin_bit_mask = 1ULL << PIN_BL, .mode = GPIO_MODE_OUTPUT};
    ESP_ERROR_CHECK(gpio_config(&bl));
    gpio_set_level(PIN_BL, 0);  // dark until the first frame is drawn

    const spi_bus_config_t bus = SH8601_PANEL_BUS_QSPI_CONFIG(PIN_SCLK, PIN_D0, PIN_D1, PIN_D2, PIN_D3,
                                                              KB_W * BUF_LINES * sizeof(uint16_t));
    ESP_ERROR_CHECK(spi_bus_initialize(LCD_HOST, &bus, SPI_DMA_CH_AUTO));
    esp_lcd_panel_io_handle_t io;
    esp_lcd_panel_io_spi_config_t ioc = SH8601_PANEL_IO_QSPI_CONFIG(PIN_CS, flush_done, &disp_drv);
    ioc.pclk_hz = LCD_HZ;
    ESP_ERROR_CHECK(esp_lcd_new_panel_io_spi((esp_lcd_spi_bus_handle_t)LCD_HOST, &ioc, &io));
    sh8601_vendor_config_t vc = {
        .init_cmds = lcd_init_cmds,
        .init_cmds_size = lcd_init_cmds_size,
        .flags = {.use_qspi_interface = 1},
    };
    const esp_lcd_panel_dev_config_t pc = {
        .reset_gpio_num = PIN_RST,
        .rgb_ele_order = LCD_RGB_ELEMENT_ORDER_RGB,
        .bits_per_pixel = 16,
        .vendor_config = &vc,
    };
    ESP_ERROR_CHECK(esp_lcd_new_panel_sh8601(io, &pc, &s_panel));
    ESP_ERROR_CHECK(esp_lcd_panel_reset(s_panel));
    ESP_ERROR_CHECK(esp_lcd_panel_init(s_panel));

    i2c_up();
    touch_up();
    haptic_up();
    knob_up();

    lv_init();
    size_t px = KB_W * BUF_LINES;
    lv_color_t *b1 = heap_caps_malloc(px * sizeof(lv_color_t), MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    lv_color_t *b2 = heap_caps_malloc(px * sizeof(lv_color_t), MALLOC_CAP_DMA | MALLOC_CAP_INTERNAL);
    assert(b1 && b2);
    lv_disp_draw_buf_init(&draw_buf, b1, b2, px);

    lv_disp_drv_init(&disp_drv);
    disp_drv.hor_res = KB_W;
    disp_drv.ver_res = KB_H;
    disp_drv.flush_cb = lv_flush_cb;
    disp_drv.rounder_cb = lv_rounder_cb;
    disp_drv.draw_buf = &draw_buf;
    lv_disp_t *disp = lv_disp_drv_register(&disp_drv);

    lv_indev_drv_init(&indev_drv);
    indev_drv.type = LV_INDEV_TYPE_POINTER;
    indev_drv.disp = disp;
    indev_drv.read_cb = lv_touch_cb;
    lv_indev_drv_register(&indev_drv);

    const esp_timer_create_args_t tick_args = {.callback = lv_tick_cb, .name = "lv_tick"};
    esp_timer_handle_t tick;
    ESP_ERROR_CHECK(esp_timer_create(&tick_args, &tick));
    ESP_ERROR_CHECK(esp_timer_start_periodic(tick, TICK_MS * 1000));

    s_lvgl_mux = xSemaphoreCreateRecursiveMutex();
    xTaskCreatePinnedToCore(lvgl_task, "lvgl", 8 * 1024, NULL, 4, NULL, core);
    vTaskDelay(pdMS_TO_TICKS(60));
    gpio_set_level(PIN_BL, 1);
}
