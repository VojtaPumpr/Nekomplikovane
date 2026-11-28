# Mobile issues – režim vizity (Android)

Stav k 2026-11-28. Problémy, omezení a otevřené otázky mobilní aplikace
`packaging/android`.

## Známá omezení

- **Waydroid klávesnice:** v multi-window režimu otevírá Waydroid Android IME
  jako samostatné okno mimo aplikaci. Proto `run.sh` drží
  `persist.waydroid.multi_windows=false` (single-window), kde klávesnice patří
  do telefonního okna.
- **KDE title bar:** KDE neumí skrýt jen tlačítka minimalizace/maximalizace/
  zavření u jednoho okna – buď nativní title bar je (výchozí, jde s ním okno
  posouvat), nebo není (`WAYDROID_TITLEBAR=0`, posun Alt+tažením).
- **Density ve Waydroidu 1.6:** `waydroid shell wm density` vyžaduje root;
  skript to zkouší přes `sudo -n`, jinak jen vypíše poznámku (density se dá
  nastavit ručně). Výchozí rozměr okna `420x910`, density `180`.
- **Ukládání „Dnešek“:** poznámka se ukládá na backend (`PUT
  /encounters/{id}/visit-note?date=YYYY-MM-DD`, AppRepository
  `extra.visit_notes`, verze se přidávají, UI zobrazuje poslední). Není
  zrcadleno do FHIR (rozhodnutí zjednodušit; klinická data se nemažou – staré
  verze zůstávají v úložišti).
- **Auto-save** je s debounce 800 ms + uložení při odchodu z obrazovky.
  Offline: text zůstává v poli, zobrazí se „Nepodařilo se uložit“.
- **Komplikace v mobilu jsou read-only** (žádné potvrzení/zamítnutí/změna
  stupně). Spec. mobilu review nezmiňovalo.
- **Hvězdička u pacienta** je jen indikátor „Moji pacienti“; přepínání
  oblíbených na telefonu není implementované.
- **Předchozí hospitalizace** se v mobilu nezobrazují – jen aktuální.
- **Časová osa zobrazuje všechny dny** (bez sbalování jako na webu); u dlouhých
  pobytů může být dlouhá.
- **ARO** v datech datasetu není (jen `JIP`, `ORIM`, `standardní oddělení`);
  parsování ARO je pokryté unit testy, ale proti reálným datům neověřené.
- **Čísla pokojů** se v datech většinou nevyskytují; pokud chybí, pacienti
  oddělení jsou pohromadě pod „Bez pokoje“ (dle zadání).
- **Testovací deep linky** `kmr://open?...&patientId=pat-01&screen=visit`
  slouží k otevření obrazovek ve Waydroidu bez ťukání na obrazovku.

## Otevřené otázky (pro tým)

1. Má lékař v mobilním režimu vizity i **potvrzovat/zamítat komplikace**, nebo
   jen číst? (Web to umí.)
2. Klíč „Dnešek“ je **reálné datum** (podle zařízení), ne hospitalizační den
   D+N. V demo datech je hospitalizace v roce 2020 – poznámky se tedy ukládají
   pod dnešním datem 2026. Je to v pořádku, nebo má být klíč den D+N / datum
   hospitalizace?
3. „Plán z předchozího dne“ bereme z **nejnovější Epikrízy** aktuální
   hospitalizace. Pokud by nejnovější epikríza byla už z dneška, zobrazí se
   dnešní plán. Má se brát striktně epikríza z D−1?
4. Má být hvězdička interaktivní (přidat/odebrat „Moji pacienti“)?
5. Zobrazovat i předchozí hospitalizace a souhlasy?
6. Má být na úvodní obrazovce samostatný pohled „Moji pacienti“, nebo jen
   hvězdičky ve společném seznamu?
7. Sbalovat dlouhou časovou osu jako na webu (dny bez komplikací)?

## Testy

- Backend: `backend/tests/unit/test_visit_info.py` (parse `Pobyt`/`Plán`,
  ward/room), `backend/tests/api/test_api.py::test_visit_note_roundtrip`
  (GET/PUT poznámky, role, validace data).
- Mobilní UI: `packaging/android/tests/smoke.js` – jsdom + falešný backend:
  login, oddělení/pokoje, hvězdičky, detail pacienta, rozbalení dne v časové
  ose, režim vizity s plánem a auto-save. Spuštění: `make test-android`.
- Vizuálně ověřeno ve Waydroidu (screenshoty obrazovek, OCR kontrola obsahu).
