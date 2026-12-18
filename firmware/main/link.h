// Debug link over the native USB port (USB-Serial/JTAG): newline-delimited JSON commands from the
// computer (make cmd, tools/knob_shot.py), log output and screenshots back.
//   {"c":"shot"}                  screenshot: {"e":"px",x,y,w,h} + RGB565 pixels per area, {"e":"px_end"}
//   {"c":"status"}                {"e":"status","head":6,"body":7,"legs":9,"sel":1}
//   {"c":"tap","i":0}             tap part i (0 head, 1 body, 2 legs)
//   {"c":"knob","d":1}            turn the knob d clicks (negative: to the left)
//   {"c":"shuffle"}               a random figure, as a long press does
//   {"c":"set","h":0,"b":1,"l":2} a figure by animal numbers (the order of assets/animals.json)
#pragma once

void link_init(void);   // first thing: logs go through the link from here on
void link_ready(void);  // last thing: from here on commands are executed
