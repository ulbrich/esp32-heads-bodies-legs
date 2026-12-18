// The game screen. The figure is three images (head, body, legs) cut from the same layout, so any
// combination meets at the neck and the hips. Arcs on the rim mark the part the knob turns.
#include "ui.h"

#include <math.h>
#include <stdio.h>
#include <string.h>

#include "esp_random.h"
#include "freertos/FreeRTOS.h"
#include "freertos/queue.h"
#include "knob_board.h"
#include "lvgl.h"
#include "parts_gen.h"
#include "store.h"

#define TICK_MS 33
#define SAVE_AFTER_MS 2000  // NVS writes stall both cores: save once the knob rests
#define RIM_R 176           // radius of the selection arcs' centre line
#define C_ACCENT 0xe2574c

extern const uint8_t s_parts_bin[] asm("_binary_parts_bin_start");

static game_t s_game;
static volatile bool s_up;
static QueueHandle_t s_q;
static lv_img_dsc_t s_dsc[PARTS_ANIMALS * PART_COUNT];
static lv_obj_t *s_img[PART_COUNT], *s_arc[2];
static uint32_t s_dirty_at;
static bool s_dirty;
static int s_shown[PART_COUNT] = {-1, -1, -1};

static unsigned rnd(void) { return esp_random(); }

void ui_post(const ui_cmd_t *cmd)
{
    if (s_q) xQueueSend(s_q, cmd, 0);
}

void ui_get(game_t *out)
{
    if (!s_up || !kb_lock(200)) {
        memset(out, 0, sizeof *out);
        return;
    }
    *out = s_game;
    kb_unlock();
}

// ---- drawing ----

// img_opa blends the picture directly; opa would render it through an extra layer first
static void fade_in(void *obj, int32_t v) { lv_obj_set_style_img_opa(obj, (lv_opa_t)v, 0); }

static void show_part(int p, bool animate)
{
    int a = s_game.animal[p];
    if (s_shown[p] == a) return;
    s_shown[p] = a;
    const part_img_t *pi = &k_part_img[a * PART_COUNT + p];
    lv_img_set_src(s_img[p], &s_dsc[a * PART_COUNT + p]);
    lv_obj_set_pos(s_img[p], pi->x, pi->y);
    if (!animate) return;
    lv_anim_t an;
    lv_anim_init(&an);
    lv_anim_set_var(&an, s_img[p]);
    lv_anim_set_exec_cb(&an, fade_in);
    lv_anim_set_values(&an, LV_OPA_20, LV_OPA_COVER);
    lv_anim_set_time(&an, 140);
    lv_anim_start(&an);
}

// Angle (LVGL: 0 degrees at 3 o'clock, clockwise) where screen row y meets the rim on the right.
static int rim_angle(int y)
{
    float s = (y - KB_H / 2) / (float)RIM_R;
    if (s < -1) s = -1;
    if (s > 1) s = 1;
    return (int)lroundf(asinf(s) * 180 / (float)M_PI);
}

// The rim arcs follow the selected band. Head and legs: one arc round the top or the bottom, from
// where the band's edge meets the rim on one side to the other. Body: one arc on each side.
static void show_sel(void)
{
    int a0 = rim_angle(k_band[s_game.sel][0] + 6), a1 = rim_angle(k_band[s_game.sel][1] - 6);
    if (s_game.sel == PART_HEAD) {
        lv_arc_set_angles(s_arc[0], 180 - a1, 360 + a1);  // over the top, through 270
        lv_obj_add_flag(s_arc[1], LV_OBJ_FLAG_HIDDEN);
    } else if (s_game.sel == PART_LEGS) {
        lv_arc_set_angles(s_arc[0], a0, 180 - a0);  // under the feet, through 90
        lv_obj_add_flag(s_arc[1], LV_OBJ_FLAG_HIDDEN);
    } else {
        lv_arc_set_angles(s_arc[0], (a0 + 360) % 360, (a1 + 360) % 360);
        lv_arc_set_angles(s_arc[1], 180 - a1, 180 - a0);
        lv_obj_clear_flag(s_arc[1], LV_OBJ_FLAG_HIDDEN);
    }
}

static void changed(bool haptic)
{
    for (int p = 0; p < PART_COUNT; p++) show_part(p, true);
    if (haptic) kb_haptic(game_whole(&s_game) ? KB_HAPTIC_DOUBLE : KB_HAPTIC_TICK);
    s_dirty = true;
    s_dirty_at = lv_tick_get();
}

// ---- input ----

static void select_part(int p)
{
    if (p < 0) return;
    game_tap(&s_game, p);  // only the knob changes a part; tapping the selected one again does nothing more
    show_sel();
    kb_haptic(KB_HAPTIC_CLICK);
    s_dirty = true;
    s_dirty_at = lv_tick_get();
}

static void shuffle(void)
{
    game_shuffle(&s_game, rnd);
    changed(false);
    kb_haptic(KB_HAPTIC_STRONG);
}

static void on_screen(lv_event_t *e)
{
    lv_event_code_t code = lv_event_get_code(e);
    if (code == LV_EVENT_SHORT_CLICKED) {  // on release, and not after a long press
        lv_point_t pt;
        lv_indev_get_point(lv_indev_get_act(), &pt);
        select_part(game_part_at(pt.y, k_band));
    } else if (code == LV_EVENT_LONG_PRESSED) {
        shuffle();
    }
}

static void run_cmd(const ui_cmd_t *c)
{
    if (!strcmp(c->op, "tap")) {
        select_part(c->a >= 0 && c->a < PART_COUNT ? c->a : -1);
    } else if (!strcmp(c->op, "knob")) {
        if (c->a) {
            game_turn(&s_game, c->a);
            changed(true);
        }
    } else if (!strcmp(c->op, "shuffle")) {
        shuffle();
    } else if (!strcmp(c->op, "set")) {
        game_init(&s_game, PARTS_ANIMALS, c->a, c->b, c->c, s_game.sel);
        changed(false);
    }
}

static void save(void)
{
    store_set("head", s_game.animal[PART_HEAD]);
    store_set("body", s_game.animal[PART_BODY]);
    store_set("legs", s_game.animal[PART_LEGS]);
    store_set("sel", s_game.sel);
}

static void tick(lv_timer_t *t)
{
    int d = kb_knob_take();
    if (d) {
        game_turn(&s_game, d);
        changed(true);
    }
    ui_cmd_t c;
    while (xQueueReceive(s_q, &c, 0) == pdTRUE) run_cmd(&c);
    uint32_t now = lv_tick_get();
    if (s_dirty && now - s_dirty_at > SAVE_AFTER_MS) {
        s_dirty = false;
        save();
    }
}

// ---- setup ----

static lv_obj_t *rim_arc(lv_obj_t *scr)
{
    lv_obj_t *a = lv_arc_create(scr);
    lv_obj_set_size(a, 2 * RIM_R + 8, 2 * RIM_R + 8);
    lv_obj_center(a);
    lv_obj_remove_style(a, NULL, LV_PART_KNOB);
    lv_obj_clear_flag(a, LV_OBJ_FLAG_CLICKABLE);
    lv_obj_set_style_arc_opa(a, LV_OPA_TRANSP, LV_PART_MAIN);
    lv_obj_set_style_arc_width(a, 8, LV_PART_INDICATOR);
    lv_obj_set_style_arc_color(a, lv_color_hex(C_ACCENT), LV_PART_INDICATOR);
    lv_obj_set_style_arc_rounded(a, true, LV_PART_INDICATOR);
    lv_arc_set_bg_angles(a, 0, 360);
    return a;
}

void ui_init(const game_t *start)
{
    s_q = xQueueCreate(8, sizeof(ui_cmd_t));
    s_game = *start;
    for (int i = 0; i < PARTS_ANIMALS * PART_COUNT; i++) {
        const part_img_t *pi = &k_part_img[i];
        s_dsc[i] = (lv_img_dsc_t){
            .header = {.cf = LV_IMG_CF_TRUE_COLOR_ALPHA, .w = (uint32_t)pi->w, .h = (uint32_t)pi->h},
            .data_size = (uint32_t)pi->w * pi->h * LV_IMG_PX_SIZE_ALPHA_BYTE,
            .data = s_parts_bin + pi->offset,
        };
    }

    kb_lock(-1);
    lv_obj_t *scr = lv_scr_act();
    lv_obj_set_style_bg_color(scr, lv_color_hex(PARTS_BG), 0);
    lv_obj_set_style_bg_opa(scr, LV_OPA_COVER, 0);
    lv_obj_clear_flag(scr, LV_OBJ_FLAG_SCROLLABLE);
    lv_obj_add_event_cb(scr, on_screen, LV_EVENT_ALL, NULL);
    for (int p = PART_COUNT - 1; p >= 0; p--) {  // legs first: an outline at a seam lies under the part above
        s_img[p] = lv_img_create(scr);
        lv_obj_clear_flag(s_img[p], LV_OBJ_FLAG_CLICKABLE);
        show_part(p, false);
    }
    s_arc[0] = rim_arc(scr);
    s_arc[1] = rim_arc(scr);
    show_sel();

    lv_timer_create(tick, TICK_MS, NULL);
    s_up = true;
    kb_unlock();
}
