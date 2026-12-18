// Heads, Bodies and Legs: the exquisite-corpse game for the Waveshare ESP32-S3-Knob-Touch-LCD-1.8.
// Tap the head, body or legs of the figure, turn the knob to swap that part for another animal's.
#include "esp_log.h"
#include "game.h"
#include "knob_board.h"
#include "link.h"
#include "parts_gen.h"
#include "store.h"
#include "ui.h"

static const char *TAG = "hbl";

void app_main(void)
{
    link_init();
    store_init();
    kb_init(0);
    game_t g;
    game_init(&g, PARTS_ANIMALS, store_get("head", 6), store_get("body", 7), store_get("legs", 9),
              store_get("sel", PART_BODY));
    ui_init(&g);
    link_ready();
    ESP_LOGI(TAG, "ready: %d animals", PARTS_ANIMALS);
}
