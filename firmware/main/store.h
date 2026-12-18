// Settings in NVS: the last figure, so the knob starts where it was left.
#pragma once

void store_init(void);
int store_get(const char *key, int def);
void store_set(const char *key, int v);  // writes only if the value changed
