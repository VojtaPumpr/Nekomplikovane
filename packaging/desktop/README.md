# Desktopová aplikace (Electron) – jen frontend

Electron obal nad **stejným frontendem** jako web/Docker. Žádná byznys logika ani
Python backend se nebalí – desktopové okno očekává běžící backend.

Make cíle jsou v [`Makefile`](Makefile) v této složce; kořenový `Makefile` ho načítá
přes `include`, takže se vše spouští z kořene repa (`make desktop-dev`). Samostatně
lze použít i `make -f packaging/desktop/Makefile desktop-dev`.

```
┌──────────────────────────── Electron ────────────────────────────┐
│ main.cjs                                                         │
│  ├─ servíruje zbuilděný frontend na http://127.0.0.1:<port>/     │
│  └─ /api/* proxuje na DESKTOP_API_URL (default localhost:8000)   │
│                                                                  │
│  prohlížečové okno → React app (stejný build jako web)           │
└──────────────────────────────────────────────────────────────────┘
                              │ /api
                              ▼
                 backend (Docker / make dev-backend)
```

Díky lokálnímu serveru a proxy zůstává zachované same-origin chování: relativní
`/api`, `BrowserRouter` i nahrávání souborů fungují bez úprav frontendu.

## Požadavky

- Node 20+
- běžící backend: `make up` (Docker) nebo `make dev-backend` + `make seed`
- Linux: pro AppImage se hodí `libfuse2`; pro build `deb` stačí `dpkg`

## Rychlý start

```bash
make desktop-install   # npm deps frontendu + Electronu
make up                # backend na http://localhost:8000 (nebo make dev-backend)
make desktop-dev       # zbuildí frontend a spustí Electron
```

Když backend běží jinde, předej URL:

```bash
make desktop-dev DESKTOP_API_URL=http://192.168.1.10:8000
```

## Instalátor / AppImage

```bash
make desktop-build          # aktuální platforma
make desktop-build-linux    # AppImage + deb
make desktop-build-win      # NSIS installer (stavět na Windows / s wine)
make desktop-build-mac      # DMG (stavět na macOS)
```

Výstup je v `packaging/desktop/dist/`. Build dělá jen dvě věci:

1. `desktop-web` – `vite build` frontendu do `packaging/desktop/build/web`,
2. `electron-builder` – zabalí `web` jako `extraResources` do instalátoru.

## Release přes GitHub Actions

Push tagu `v*` spustí [`.github/workflows/release-desktop.yml`](../../.github/workflows/release-desktop.yml),
který postaví Linux (AppImage + deb), Windows (NSIS `.exe`) a macOS (`.dmg`) a přiloží
je k GitHub Release:

```bash
git tag v0.1.0
git push origin v0.1.0
```

Výchozí backend URL se do buildu zapéká z `DESKTOP_API_URL` ve workflow do
`packaging/desktop/package.json` (`desktopApiUrl`). Zatím je tam
`http://localhost:8000` **s TODO na změnu na produkční adresu**; uživatel ji pak
může přebít `DESKTOP_API_URL` nebo `--api-url`.

## Kam se posílá API

- Default: `http://localhost:8000` (backend z `docker-compose.yml` i `make dev-backend`).
- `DESKTOP_API_URL` přepíše cíl za běhu (u nainstalované appky proměnná prostředí),
  případně lze spustit appku s `--api-url http://host:8000`.
- Proxy vrací při nedostupném backendu `502` s chybou v JSONu, takže se chyba zobrazí
  přímo v UI (žádné tiché selhání).

## NixOS a řešení problémů

- **NixOS**: Makefile automaticky spouští Electron z nixpkgs
  (`nix shell nixpkgs#electron -c electron`), protože npm binárka často nenajde
  systémové knihovny. Vyžaduje flakes; jinak lze předat vlastní příkaz:
  `make desktop-dev DESKTOP_ELECTRON=...`. Pro `electron-builder` je praktičtější
  buildovat v Dockeru/CI nebo v `nix-shell` s FHS prostředím.
- **Prázdná stránka / 404 na assetech**: zkontroluj, že `build/web/index.html` existuje
  (`make desktop-web`).
- **`502 Backend ... není dostupný`**: backend neběží nebo je na jiné adrese – spusť
  `make up`/`make dev-backend` nebo nastav `DESKTOP_API_URL`.
- **CORS**: neřeší se, prohlížeč mluví jen s lokálním proxy serverem Electronu.

## Soubory

| Soubor | Účel |
|---|---|
| `Makefile` | desktop cíle (načítané z kořenového Makefile) |
| `main.cjs` | okno Electronu, statický server frontendu a `/api` proxy |
| `preload.cjs` | minimální `contextBridge` (informace o platformě) |
| `electron-builder.yml` | cíle a obsah instalátorů |
| `package.json` | Electron + electron-builder |
| `resources/icon.png`, `.svg` | ikona aplikace |

## Ruční spuštění (bez Makefile)

```bash
# 1) frontend
cd frontend && npx vite build
rm -rf ../packaging/desktop/build/web && mkdir -p ../packaging/desktop/build/web
cp -a dist/. ../packaging/desktop/build/web/

# 2) Electron (backend musí běžet zvlášť, default http://localhost:8000)
cd ../packaging/desktop && npx electron .

# 3) instalátor
npx electron-builder
```
