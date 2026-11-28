# Waydroid – rychlý test Android aplikace

Waydroid používá oficiální systémový obraz. Nejmenší varianta je **VANILLA**
(bez Google aplikací a Play Services), proto ji skript inicializuje jako výchozí.
Obraz se stahuje jen při prvním spuštění (řádově stovky MB až ~1 GB podle verze).

## NixOS

V `/etc/nixos/configuration.nix`:

```nix
virtualisation.waydroid.enable = true;
```

Poté `nixos-rebuild switch`, přihlaste se do **Wayland** sezení a spusťte:

```bash
make android-waydroid
```

`make android-waydroid` nejdřív zbuildí APK a pak spustí
`packaging/android/waydroid/run.sh`, který:

1. při prvním spuštění zavolá `sudo waydroid init -s VANILLA` (bez GApps),
2. **nastaví telefonní portrait rozměr** `420x910` a density `180`
   (`persist.waydroid.width/height`, `multi_windows=false`); pokud už session
   běží, restartuje ji, aby se rozměr projevil,
3. nastartuje session a počká na `sys.boot_completed`,
4. nainstaluje APK,
5. **rovnou spustí** aplikaci s adresou backendu na hostiteli
   (`http://192.168.240.1:8000`, nebo IP z rozhraní `waydroid0`).

Telefonní rozměr lze přebít:

```bash
WAYDROID_WIDTH=390 WAYDROID_HEIGHT=844 WAYDROID_DENSITY=160 make android-waydroid
```

Waydroid neumí měnit velikost okna za běhu; skript proto session zastaví a
znovu spustí. Pokud by okno pořád vypadalo jako tablet, zkontrolujte
`waydroid prop get persist.waydroid.width` / `height` a session spusťte znovu.

## Klávesnice

Android klávesnice se má otevírat **uvnitř telefonního okna**. To funguje jen v
single-window režimu (`persist.waydroid.multi_windows=false`). V multi-window
režimu Waydroid otevírá IME jako samostatné okno mimo aplikaci – to je známé
chování Waydroidu, ne chyba appky. `run.sh` proto multi-window vypíná a session
vždy restartuje, aby se změna projevila.

Kdyby klávesnice zůstala mimo okno:

```bash
waydroid prop set persist.waydroid.multi_windows false
waydroid session stop
make android-waydroid
```

## KDE: nativní title bar a posouvání okna

Ve výchozím stavu má Waydroid okno **nativní KDE title bar**, aby se dalo
posouvat a zvětšovat jako každé jiné desktopové okno. Zároveň zůstává lišta
aplikace s logem FN Brno a jménem lékaře.

KDE neumí skrýt jen minimalizaci/maximalizaci/zavření u jednoho okna – buď
title bar je, nebo není. Proto jsou při zapnutém title baru vidět i tato
tlačítka.

- `WAYDROID_TITLEBAR=0 make android-waydroid` – borderless okno; posouvá se
  `Alt + tažení myší`.
- `KMR_NO_KWIN=1 make android-waydroid` – neupravovat KWin konfiguraci vůbec.
- Upravují se jen KWin rule, jejichž `wmclass`/popis obsahuje `waydroid`.
- Před první úpravou se soubor zálohuje do `~/.config/kwinrulesrc.kmr-backup`.
- Po ruční úpravě lze KWin přenačíst: `qdbus org.kde.KWin /KWin reconfigure`.

Backend musí běžet na hostiteli (`make up`, `make dev-backend`, …) a poslouchat
na `0.0.0.0:8000` (Docker compose to dělá).

## Velikost okna

Skript nastaví okno do telefonního portrait režimu (výchozí **420×910**) přes
`persist.waydroid.width` / `persist.waydroid.height` a session kvůli tomu sám
restartuje. Vlastní rozměr:

```bash
WAYDROID_WIDTH=1080 WAYDROID_HEIGHT=2400 make android-waydroid
```

Skript zároveň zapíná `persist.waydroid.multi_windows true`, takže aplikace
dostane běžné okno s rámečkem KWin (title bar, přesouvání, zavírání). V
single-window režimu je okno Waydroidu bez rámečku a nejde chytit.

V KDE skript navíc přidá do `~/.config/kwinrulesrc` pravidlo „Waydroid title
bar“, které Waydroid oknu vynutí server-side dekoraci. Waydroid totiž jinak
kreslí vlastní Androidí lištu *uvnitř* okna a KWin mu žádný title bar nedá.
Pravidlo se projeví při dalším vytvoření okna (restart aplikace/session).

Hustotu (`PHONE_DENSITY`, výchozí 180) mění `wm density`, což ve Waydroidu 1.6+
vyžaduje root. Skript to zkusí přes `sudo -n`; bez rootu jen vypíše poznámku a
pokračuje – rozměr okna to neovlivní. Pozor: jiná hustota než fyzických 180
mění šířku v CSS px (např. 200 zúží obsah na ~336 px a rozvržení se může
ořezávat).

## Ruční spuštění

```bash
# jednorázově, pokud ještě není obraz
sudo waydroid init -s VANILLA

# APK + instalace + start aplikace
make android-waydroid

# jiný server nebo už zbuilděný APK
packaging/android/waydroid/run.sh --api http://192.168.240.1:8000
packaging/android/waydroid/run.sh --no-init --apk /cesta/app-debug.apk
```

## Poznámky

- Waydroid vyžaduje Wayland; na X11 je potřeba nested Wayland (např. `cage`).
- Adresu serveru lze kdykoli změnit v aplikaci přes ⚙ (uloží se do `localStorage`).
- Pokud se aplikace nespustí, podívejte se do `/tmp/waydroid-session.log` a
  `/tmp/waydroid-ui.log`.
- Pro rychlý test bez Waydroidu lze otevřít frontend v prohlížeči:
  `python3 -m http.server 8090` v `app/src/main/assets/www` a otevřít
  `http://localhost:8090/?defaultApiBase=http://localhost:8000`.
