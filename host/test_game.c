// The game rules on the computer (make test): knob, taps, shuffle, touch bands, images.
#include <stdio.h>
#include <stdlib.h>

#include "game.h"
#include "parts_gen.h"

static int s_fail;
#define CHECK(cond, ...)                                    \
    do {                                                    \
        if (!(cond)) {                                      \
            printf("FAIL %s:%d: ", __FILE__, __LINE__);     \
            printf(__VA_ARGS__);                            \
            printf("\n");                                   \
            s_fail++;                                       \
        }                                                   \
    } while (0)

static unsigned s_seed = 1;
static unsigned rnd(void) { return s_seed = s_seed * 1103515245u + 12345u, (s_seed >> 8) & 0xffffff; }

int main(void)
{
    game_t g;

    game_init(&g, PARTS_ANIMALS, 0, 0, 0, PART_BODY);
    CHECK(game_whole(&g), "a figure of one animal is whole");
    // knob: wraps both ways, changes only the selected part
    game_turn(&g, -1);
    CHECK(g.animal[PART_BODY] == PARTS_ANIMALS - 1 && g.animal[PART_HEAD] == 0 && g.animal[PART_LEGS] == 0,
          "knob left from the first animal wraps to the last, other parts unchanged");
    game_turn(&g, PARTS_ANIMALS + 2);
    CHECK(g.animal[PART_BODY] == 1, "a full turn and two more clicks, got %d", g.animal[PART_BODY]);
    CHECK(!game_whole(&g), "mixed figure is not whole");

    // taps: the first selects, the second on the same part reports it (the UI steps it on)
    CHECK(!game_tap(&g, PART_HEAD) && g.sel == PART_HEAD, "tap selects the head");
    CHECK(game_tap(&g, PART_HEAD), "second tap on the head is a repeat");
    CHECK(!game_tap(&g, 7) && g.sel == PART_HEAD, "a tap outside the parts changes nothing");

    // shuffle: every part changes and the three come from different animals
    game_init(&g, PARTS_ANIMALS, 2, 2, 2, PART_LEGS);
    for (int k = 0; k < 500; k++) {
        game_t before = g;
        game_shuffle(&g, rnd);
        for (int p = 0; p < PART_COUNT; p++) {
            CHECK(g.animal[p] != before.animal[p], "shuffle %d changes part %d", k, p);
            CHECK(g.animal[p] >= 0 && g.animal[p] < PARTS_ANIMALS, "shuffle in range");
        }
        CHECK(g.animal[0] != g.animal[1] && g.animal[1] != g.animal[2] && g.animal[0] != g.animal[2],
              "shuffle %d gives three different animals", k);
        CHECK(g.sel == PART_LEGS, "shuffle keeps the selection");
    }

    // touch bands: contiguous, and the rim above and below belongs to head and legs
    CHECK(game_part_at(0, k_band) == PART_HEAD, "top rim is the head");
    CHECK(game_part_at(PARTS_NECK_Y - 1, k_band) == PART_HEAD, "just above the neck is the head");
    CHECK(game_part_at(PARTS_NECK_Y, k_band) == PART_BODY, "the neck seam row is the body");
    CHECK(game_part_at(PARTS_HIP_Y, k_band) == PART_LEGS, "the hip seam row is the legs");
    CHECK(game_part_at(359, k_band) == PART_LEGS, "bottom rim is the legs");
    for (int y = 0; y < 360; y++) CHECK(game_part_at(y, k_band) >= 0, "row %d belongs to a part", y);

    // images: every part lies inside its band and on the screen
    for (int i = 0; i < PARTS_ANIMALS * 3; i++) {
        const part_img_t *p = &k_part_img[i];
        int band = i % 3;
        int bottom = k_band[band][1] + (band == 2 ? 0 : PARTS_OVERHANG);  // hands may hang over the part below
        CHECK(p->y >= k_band[band][0] && p->y + p->h <= bottom, "image %d inside its band", i);
        CHECK(p->x >= 0 && p->x + p->w <= 360 && p->x % 2 == 0, "image %d on screen, even x", i);
    }

    printf(s_fail ? "%d check(s) failed\n" : "all passed\n", s_fail);
    return s_fail ? 1 : 0;
}
