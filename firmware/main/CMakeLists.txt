# parts.bin and parts_gen.h are generated from assets/ by tools/pack_parts.py (make runs it first)
idf_component_register(
    SRCS "main.c" "game.c" "link.c" "store.c" "ui.c"
    INCLUDE_DIRS "."
    EMBED_FILES "parts.bin"
    REQUIRES knob_board
    PRIV_REQUIRES esp_driver_usb_serial_jtag nvs_flash json
)
