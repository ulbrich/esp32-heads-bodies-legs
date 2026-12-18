// Waveshare ESP32-S3-Knob-Touch-LCD-1.8: round 360x360 ST77916 panel (QSPI) driven by LVGL 8.4,
// CST816 touch with coordinates, the bidirectional-switch knob, DRV2605 haptics.
#pragma once
#include <stdbool.h>
#include <stddef.h>
#include <stdint.h>

#define KB_W 360
#define KB_H 360

// Brings up backlight, panel, touch, knob, haptics and LVGL; LVGL runs in its own task on `core`.
void kb_init(int core);

// LVGL is not thread-safe: wrap LVGL calls made outside LVGL callbacks and timers.
bool kb_lock(int timeout_ms);
void kb_unlock(void);

// Knob detents since the last call: +1 per click to the right, -1 to the left.
int kb_knob_take(void);

// DRV2605 library effects (ERM library 5). Non-blocking; a no-op if the chip is absent.
enum {
    KB_HAPTIC_CLICK = 1,
    KB_HAPTIC_DOUBLE = 10,
    KB_HAPTIC_STRONG = 14,
    KB_HAPTIC_TICK = 24,
    KB_HAPTIC_SOFT = 26,
};
void kb_haptic(uint8_t effect);

// Debug screenshots: the next full redraw is also handed to `cb`, area by area (RGB565, byte-
// swapped as the panel takes it). Call from any task; cb runs in the LVGL task.
typedef void (*kb_capture_cb_t)(int x, int y, int w, int h, const void *px, bool last);
void kb_capture(kb_capture_cb_t cb);
