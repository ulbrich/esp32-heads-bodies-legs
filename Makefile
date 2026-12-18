# esp32-heads-bodies-legs: every task for the Waveshare ESP32-S3 knob in one place.
#   make                     list targets
#   make dev                 pack the pictures, build, flash and watch the console
#   make preview             see the figures on the computer (preview/*.png), no hardware needed
# Builds run in Docker (espressif/idf:v5.5.4). Flashing, the console and tools run on the Mac
# through uv (esptool, pyserial, pillow are fetched and cached by uv, nothing is installed).

SHELL := /bin/bash
.DEFAULT_GOAL := help

ROOT  := $(abspath $(dir $(lastword $(MAKEFILE_LIST))))
SECS  ?= 60
PORT  ?=
ARGS  ?=
C     ?= {"c":"status"}
OUT   ?= knob-shot.png
IDF   := $(ROOT)/scripts/idf.sh
IMAGE := $(shell sed -n 's/^IMAGE="\(.*\)"/\1/p' $(ROOT)/scripts/idf.sh)
S3    = p=$${PORT:-$$($(ROOT)/scripts/port.sh)} || exit 1
PY    = uv run --quiet
HOSTCC = $$(command -v cc || echo "uvx --quiet --from ziglang==0.14.1 python -m ziglang cc")

export PORT

.PHONY: help doctor image parts draw generate generate-all import preview test build flash dev monitor status cmd shot port off on size idf \
        menuconfig clean

help: ## list targets
	@awk 'BEGIN {FS = ":.*## "} /^[a-z0-9-]+:.*## / {printf "  \033[36m%-11s\033[0m %s\n", $$1, $$2}' $(MAKEFILE_LIST)
	@echo "  vars: PORT=<serial port, default: found by USB ID>  SECS=$(SECS)  C='<json>'"

doctor: ## check Docker, the IDF image, uv and the knob
	@ok=1; \
	chk() { if eval "$$2" >/dev/null 2>&1; then printf '  \033[32mok\033[0m   %s\n' "$$1"; \
	        else printf '  \033[31mmiss\033[0m %s  (%s)\n' "$$1" "$$3"; ok=0; fi; }; \
	chk docker    'docker info'                    'install Docker Desktop, OrbStack or colima and start it'; \
	chk idf-image 'docker image inspect $(IMAGE)'  'make image'; \
	chk uv        'uv --version'                   'brew install uv'; \
	chk knob-s3   '$(ROOT)/scripts/port.sh'        'plug in / flip the USB-C plug to reach the S3'; \
	[ $$ok = 1 ] || { echo "see the misses above"; exit 1; }

image: ## pull the pinned ESP-IDF Docker image
	docker pull $(IMAGE)

# ---- pictures ----

draw: ## redraw the placeholder animals into assets/parts/ (overwrites them)
	@$(PY) $(ROOT)/tools/draw_parts.py

parts: ## check assets/parts/*.png against the layout and pack them for the firmware
	@$(PY) $(ROOT)/tools/pack_parts.py

generate: ## generate an animal through OpenRouter (key: OPENROUTER_API_KEY or .secrets/openrouter), e.g. make generate ID=lion ARGS="--n 2"
	@[ -n "$(ID)" ] || { echo "usage: make generate ID=<animal id> [ARGS='--n 2 --style generated/lion-1.png']"; exit 2; }
	@[ -f $(ROOT)/preview/template.png ] || $(PY) $(ROOT)/tools/preview.py >/dev/null
	@$(PY) $(ROOT)/tools/generate.py $(ID) $(ARGS)

ANIMALS = $(shell python3 -c 'import json;print(" ".join(a["id"] for a in json.load(open("$(ROOT)/assets/animals.json"))["animals"]))')

generate-all: ## generate every animal (N=3 pictures each, ONLY="bear owl" for some) into generated/
	@[ -f $(ROOT)/preview/template.png ] || $(PY) $(ROOT)/tools/preview.py >/dev/null
	@for a in $(or $(ONLY),$(ANIMALS)); do echo "== $$a"; $(PY) $(ROOT)/tools/generate.py $$a --n $(or $(N),3) $(ARGS) || exit 1; done

import: ## cut a generated whole-animal picture into its parts: make import IMG=~/Downloads/lion.png ID=lion
	@[ -n "$(IMG)" ] && [ -n "$(ID)" ] || { echo "usage: make import IMG=<picture> ID=<animal id>"; exit 2; }
	@$(PY) $(ROOT)/tools/import_animal.py "$(IMG)" $(ID) && $(PY) $(ROOT)/tools/pack_parts.py --check

preview: ## compose the 10 animals and 10 random mixes on the computer: preview/*.png (ARGS="--seed 3")
	@$(PY) $(ROOT)/tools/pack_parts.py --check && $(PY) $(ROOT)/tools/preview.py $(ARGS)

test: parts ## the game rules and the packed pictures, on the computer
	@mkdir -p $(ROOT)/build
	@$(HOSTCC) -std=gnu11 -Wall -Wextra -Werror -I$(ROOT)/firmware/main $(ROOT)/host/test_game.c \
	  $(ROOT)/firmware/main/game.c -o $(ROOT)/build/test_game && $(ROOT)/build/test_game

# ---- firmware ----

build: parts ## pack the pictures, then build in Docker (the first build takes a few minutes)
	@if [ $(ROOT)/firmware/sdkconfig.defaults -nt $(ROOT)/firmware/sdkconfig ]; then \
	   echo "sdkconfig.defaults changed: regenerating firmware/sdkconfig"; rm -rf $(ROOT)/firmware/sdkconfig $(ROOT)/firmware/build; fi
	@if [ -f $(ROOT)/firmware/sdkconfig ]; then $(IDF) idf.py build; \
	 else $(IDF) idf.py set-target esp32s3 build; fi

size: ## firmware size breakdown
	$(IDF) idf.py size

idf: ## any idf.py command, e.g. make idf ARGS="size-components"
	$(IDF) idf.py $(ARGS)

menuconfig: ## sdkconfig editor (needs a real terminal)
	$(IDF) idf.py menuconfig

clean: ## delete build output and generated files
	rm -rf $(ROOT)/firmware/build $(ROOT)/build $(ROOT)/preview $(ROOT)/firmware/main/parts.bin $(ROOT)/firmware/main/parts_gen.h

flash: build ## build and flash to the S3
	@$(S3); $(ROOT)/scripts/flash.sh $$p

dev: flash ## build, flash, then watch the console (SECS)
	@sleep 1; $(MAKE) --no-print-directory monitor

monitor: ## show the S3 console for SECS seconds, without resetting it
	@$(S3); $(PY) $(ROOT)/tools/monitor.py $$p $(SECS)

status: ## which animals the figure is made of
	@$(MAKE) --no-print-directory cmd C='{"c":"status"}'

cmd: ## send a debug command, e.g. make cmd C='{"c":"knob","d":1}' (see firmware/main/link.h)
	@$(S3); $(PY) $(ROOT)/tools/cmd.py $$p '$(C)'

shot: ## save a screenshot of the display (OUT=knob-shot.png)
	@$(S3); $(PY) $(ROOT)/tools/knob_shot.py $$p $(OUT)

port: ## print the S3 serial port
	@$(ROOT)/scripts/port.sh

off: ## park the S3 in its ROM bootloader: screen dark (make on to wake)
	@$(S3); $(ROOT)/scripts/esptool.sh --chip esp32s3 -p $$p --before default_reset --after no_reset chip_id | tail -1

on: ## restart the app on the S3
	@$(S3); $(ROOT)/scripts/esptool.sh --chip esp32s3 -p $$p run | tail -1
