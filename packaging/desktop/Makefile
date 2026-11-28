# Desktop (Electron) – obal pouze pro frontend
#
# Načítá se z kořenového Makefile:
#     include $(ROOT)/packaging/desktop/Makefile
# Lze spustit i samostatně z kořene repa:
#     make -f packaging/desktop/Makefile desktop-dev
#
# Electron servíruje zbuilděný Vite frontend na 127.0.0.1 a /api/* proxuje na
# běžící backend (Docker nebo `make dev-backend`). Python se do Electronu nebalí.
DESKTOP_DIR := $(patsubst %/,%,$(dir $(abspath $(lastword $(MAKEFILE_LIST)))))
DESKTOP_ROOT := $(abspath $(DESKTOP_DIR)/../..)
DESKTOP_BUILD := $(DESKTOP_DIR)/build
DESKTOP_WEB := $(DESKTOP_BUILD)/web
# Kam má desktopové okno posílat /api (běžící backend).
DESKTOP_API_URL ?= http://localhost:8000
# Na NixOS použij Electron z nixpkgs (npm binárka často nenajde systémové knihovny).
# POZOR: `DESKTOP_ELECTRON=electron` funguje jen tehdy, když je electron v PATH.
ifeq ($(shell test -e /etc/NIXOS && echo yes),yes)
DESKTOP_ELECTRON ?= nix shell nixpkgs\#electron -c electron
else
DESKTOP_ELECTRON ?= npx --no-install electron
endif

.PHONY: desktop desktop-install desktop-web desktop-dev desktop-start \
        desktop-build desktop-build-linux desktop-build-win desktop-build-mac desktop-clean

desktop: desktop-build

desktop-install:
	cd $(DESKTOP_ROOT)/frontend && npm ci
	cd $(DESKTOP_DIR) && npm ci

desktop-web:
	@test -d $(DESKTOP_ROOT)/frontend/node_modules || { \
		echo "Chybí frontend/node_modules – spusť nejdřív: make desktop-install" >&2; exit 1; }
	cd $(DESKTOP_ROOT)/frontend && npx --no-install vite build
	rm -rf $(DESKTOP_WEB)
	mkdir -p $(DESKTOP_WEB)
	cp -a $(DESKTOP_ROOT)/frontend/dist/. $(DESKTOP_WEB)/

desktop-dev: desktop-web  ## Electron ze zdrojáků (backend musí běžet zvlášť)
	@test -d $(DESKTOP_DIR)/node_modules || { \
		echo "Chybí packaging/desktop/node_modules – spusť nejdřív: make desktop-install" >&2; exit 1; }
	cd $(DESKTOP_DIR) && DESKTOP_WEB_DIR="$(DESKTOP_WEB)" DESKTOP_API_URL="$(DESKTOP_API_URL)" $(DESKTOP_ELECTRON) .

desktop-start:  ## spustí Electron s už zbuilděným frontendem
	@test -d $(DESKTOP_DIR)/node_modules || { \
		echo "Chybí packaging/desktop/node_modules – spusť nejdřív: make desktop-install" >&2; exit 1; }
	cd $(DESKTOP_DIR) && DESKTOP_WEB_DIR="$(DESKTOP_WEB)" DESKTOP_API_URL="$(DESKTOP_API_URL)" $(DESKTOP_ELECTRON) .

desktop-build: desktop-web  ## instalátor pro aktuální platformu
	cd $(DESKTOP_DIR) && npm run dist

desktop-build-linux: desktop-web
	cd $(DESKTOP_DIR) && npm run dist:linux

desktop-build-win: desktop-web
	cd $(DESKTOP_DIR) && npm run dist:win

desktop-build-mac: desktop-web
	cd $(DESKTOP_DIR) && npm run dist:mac

desktop-clean:
	rm -rf $(DESKTOP_BUILD) $(DESKTOP_DIR)/dist
