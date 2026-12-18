#include "link.h"

#include <stdio.h>
#include <string.h>

#include "cJSON.h"
#include "driver/usb_serial_jtag.h"
#include "driver/usb_serial_jtag_vfs.h"
#include "freertos/FreeRTOS.h"
#include "freertos/semphr.h"
#include "freertos/task.h"
#include "knob_board.h"
#include "ui.h"

static SemaphoreHandle_t s_tx_mux;
static volatile bool s_ready;  // commands are ignored until the rest of the firmware is up

static void send_line(const char *s)
{
    xSemaphoreTake(s_tx_mux, portMAX_DELAY);
    usb_serial_jtag_write_bytes(s, strlen(s), pdMS_TO_TICKS(50));
    usb_serial_jtag_write_bytes("\n", 1, pdMS_TO_TICKS(50));
    xSemaphoreGive(s_tx_mux);
}

static void capture_cb(int x, int y, int w, int h, const void *px, bool last)
{
    char hdr[80];
    snprintf(hdr, sizeof hdr, "{\"e\":\"px\",\"x\":%d,\"y\":%d,\"w\":%d,\"h\":%d}", x, y, w, h);
    xSemaphoreTake(s_tx_mux, portMAX_DELAY);
    usb_serial_jtag_write_bytes(hdr, strlen(hdr), pdMS_TO_TICKS(500));
    usb_serial_jtag_write_bytes("\n", 1, pdMS_TO_TICKS(500));
    const uint8_t *p = px;
    size_t len = (size_t)w * h * 2;
    while (len > 0) {
        int n = usb_serial_jtag_write_bytes(p, len > 1024 ? 1024 : len, pdMS_TO_TICKS(500));
        if (n <= 0) break;  // nobody listening
        p += n;
        len -= n;
    }
    if (last) usb_serial_jtag_write_bytes("{\"e\":\"px_end\"}\n", 15, pdMS_TO_TICKS(500));
    xSemaphoreGive(s_tx_mux);
}

static void send_status(void)
{
    game_t g;
    ui_get(&g);
    char line[96];
    snprintf(line, sizeof line, "{\"e\":\"status\",\"head\":%d,\"body\":%d,\"legs\":%d,\"sel\":%d}",
             g.animal[PART_HEAD], g.animal[PART_BODY], g.animal[PART_LEGS], g.sel);
    send_line(line);
}

static int num(const cJSON *m, const char *key, int def)
{
    const cJSON *j = cJSON_GetObjectItem(m, key);
    return cJSON_IsNumber(j) ? j->valueint : def;
}

static void on_cmd(cJSON *m)
{
    const cJSON *c = cJSON_GetObjectItem(m, "c");
    if (!cJSON_IsString(c)) return;
    const char *cmd = c->valuestring;
    if (!strcmp(cmd, "shot")) {
        kb_capture(capture_cb);
        return;
    }
    if (!strcmp(cmd, "status")) {
        send_status();
        return;
    }
    ui_cmd_t u = {0};
    snprintf(u.op, sizeof u.op, "%s", cmd);
    if (!strcmp(cmd, "set")) {
        u.a = num(m, "h", 0);
        u.b = num(m, "b", 0);
        u.c = num(m, "l", 0);
    } else {
        u.a = num(m, "i", num(m, "d", 0));
    }
    ui_post(&u);
}

static void rx_task(void *arg)
{
    static char line[256];
    size_t len = 0;
    uint8_t buf[64];
    for (;;) {
        int n = usb_serial_jtag_read_bytes(buf, sizeof buf, portMAX_DELAY);
        for (int i = 0; i < n; i++) {
            char ch = (char)buf[i];
            if (ch == '\n' || ch == '\r') {
                if (len > 0 && s_ready) {
                    line[len] = 0;
                    cJSON *m = cJSON_Parse(line);
                    if (m) {
                        on_cmd(m);
                        cJSON_Delete(m);
                    }
                }
                len = 0;
            } else if (len < sizeof line - 1) {
                line[len++] = ch;
            } else {
                len = 0;
            }
        }
    }
}

void link_init(void)
{
    s_tx_mux = xSemaphoreCreateMutex();
    usb_serial_jtag_driver_config_t cfg = {.rx_buffer_size = 1024, .tx_buffer_size = 4096};
    ESP_ERROR_CHECK(usb_serial_jtag_driver_install(&cfg));
    usb_serial_jtag_vfs_use_driver();  // logs through the same driver, so lines don't interleave
    xTaskCreatePinnedToCore(rx_task, "link", 4096, NULL, 3, NULL, 0);
}

void link_ready(void) { s_ready = true; }
