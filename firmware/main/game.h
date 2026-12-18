// The game's state: which animal each part of the figure comes from, and which part the knob
// turns. Plain C without ESP-IDF, so host/test_game.c can run it on the computer.
#pragma once
#include <stdbool.h>
#include <stdint.h>

enum { PART_HEAD, PART_BODY, PART_LEGS, PART_COUNT };

typedef struct {
    int animal[PART_COUNT];  // 0..animals-1 per part
    int sel;                 // the part the knob turns
} game_t;

void game_init(game_t *g, int animals, int head, int body, int legs, int sel);
// The knob: d steps through the animals of the selected part, wrapping around.
void game_turn(game_t *g, int d);
// A tap on a part selects it. Returns true if it was selected already.
bool game_tap(game_t *g, int part);
// A new random figure: every part changes, and the parts come from three different animals.
// rnd() returns any non-negative random number.
void game_shuffle(game_t *g, unsigned (*rnd)(void));
// All three parts from the same animal: the figure is "real".
bool game_whole(const game_t *g);
// The part a touch at screen row y belongs to (bands as in assets/layout.json): above the head
// counts as head, below the feet as legs.
int game_part_at(int y, const int16_t (*band)[2]);
