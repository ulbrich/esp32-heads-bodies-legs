// The game screen: the figure, the selected part, the knob and the touch handling.
#pragma once
#include "game.h"

void ui_init(const game_t *start);

// Commands from other tasks (the debug link), run by the UI in its own timer.
typedef struct {
    char op[12];  // "tap", "knob", "shuffle", "set"
    int a, b, c;
} ui_cmd_t;
void ui_post(const ui_cmd_t *cmd);

// A copy of the current figure, for the status. Safe from any task, also before ui_init.
void ui_get(game_t *out);
