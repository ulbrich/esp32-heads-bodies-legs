#include "game.h"

static int s_animals = 1;

static int wrap(int v) { return ((v % s_animals) + s_animals) % s_animals; }

void game_init(game_t *g, int animals, int head, int body, int legs, int sel)
{
    s_animals = animals > 0 ? animals : 1;
    g->animal[PART_HEAD] = wrap(head);
    g->animal[PART_BODY] = wrap(body);
    g->animal[PART_LEGS] = wrap(legs);
    g->sel = sel >= 0 && sel < PART_COUNT ? sel : PART_BODY;
}

void game_turn(game_t *g, int d) { g->animal[g->sel] = wrap(g->animal[g->sel] + d); }

bool game_tap(game_t *g, int part)
{
    if (part < 0 || part >= PART_COUNT) return false;
    bool again = g->sel == part;
    g->sel = part;
    return again;
}

void game_shuffle(game_t *g, unsigned (*rnd)(void))
{
    if (s_animals < 4) {  // too few to keep all parts new and different: just step on
        for (int p = 0; p < PART_COUNT; p++) g->animal[p] = wrap(g->animal[p] + 1 + p);
        return;
    }
    for (int p = 0; p < PART_COUNT; p++) {
        int a;
        bool ok;
        do {
            a = (int)(rnd() % (unsigned)s_animals);
            ok = a != g->animal[p];
            for (int q = 0; q < p; q++) ok = ok && a != g->animal[q];
        } while (!ok);
        g->animal[p] = a;
    }
}

bool game_whole(const game_t *g)
{
    return g->animal[PART_HEAD] == g->animal[PART_BODY] && g->animal[PART_BODY] == g->animal[PART_LEGS];
}

int game_part_at(int y, const int16_t (*band)[2])
{
    for (int p = 0; p < PART_COUNT; p++) {
        if (y >= band[p][0] && y < band[p][1]) return p;
    }
    if (y < band[0][0]) return PART_HEAD;  // the rim above the head and below the feet still count
    if (y >= band[PART_COUNT - 1][1]) return PART_LEGS;
    return -1;
}
