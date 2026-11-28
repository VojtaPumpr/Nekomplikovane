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
- **Komplikace v mobilu lze upravovat jako na webu** (potvrdit, zamítnout
  s důvodem, změnit stupeň, odvolat potvrzení / vrátit poslední akci do
  10 minut, historie, odebrat/obnovit citaci). Po odvolání potvrzení se znovu
  zobrazí Potvrdit / Zamítnout / Změnit stupeň. Akce vidí jen role `doctor`;
  ostatní role vidí výsledek read-only.
- **Hvězdička u pacienta je interaktivní** (role `doctor`): přidá/odebere
  pacienta do „Moji pacienti“.
- **Předchozí hospitalizace** jsou v mobilu zobrazené jako přehled (datum,
  důvod, stupeň, stav analýzy); kompletní detail se otevírá jen u aktuální
  hospitalizace. Souhlasy jsou dostupné přes tlačítko „Souhlasy“.
- **Časová osa se sbalováním jako na webu:** při více než 10 dnech se dny bez
  komplikací sloučí do rozbalitelných skupin. Zobrazuje se jediná časová osa
  (bez bloků „Před přijetím“ / „Po propuštění“).
- **Citace jsou prokliknuté do textu:** kliknutí na citaci otevře příslušný den
  v časové ose a zvýrazní citovaný úsek; v dokumentech jsou zvýrazněné všechny
  citace (komplikace podbarvením, intervence podtržením).
- **ARO** v datech datasetu není (jen `JIP`, `ORIM`, `standardní oddělení`);
  parsování ARO je pokryté unit testy, ale proti reálným datům neověřené.
- **Čísla pokojů** se v datech většinou nevyskytují; pokud chybí, pacienti
  oddělení jsou pohromadě pod „Bez pokoje“ (dle zadání).
- **Testovací deep linky** `kmr://open?...&patientId=pat-01&screen=visit`
  slouží k otevření obrazovek ve Waydroidu bez ťukání na obrazovku.

## Otevřené otázky (pro tým)

1. Klíč „Dnešek“ je **reálné datum** (podle zařízení), ne hospitalizační den
   D+N. V demo datech je hospitalizace v roce 2020 – poznámky se tedy ukládají
   pod dnešním datem 2026. Je to v pořádku, nebo má být klíč den D+N / datum
   hospitalizace?
2. „Plán z předchozího dne“ bereme z **nejnovější Epikrízy** aktuální
   hospitalizace. Pokud by nejnovější epikríza byla už z dneška, zobrazí se
   dnešní plán. Má se brát striktně epikríza z D−1?

## Vyřešené otázky (2026-11-28)

- Komplikace lze v mobilu potvrzovat/zamítat/měnit stupeň jako na webu.
- Hvězdička „Moji pacienti“ je interaktivní.
- Na úvodní obrazovce je samostatný přepínač „Všichni pacienti / Moji
  pacienti“.
- Zobrazují se předchozí hospitalizace (přehled) a souhlasy.
- Dlouhá časová osa se sbalováním jako na webu.

## Testy

- Backend: `backend/tests/unit/test_visit_info.py` (parse `Pobyt`/`Plán`,
  ward/room), `backend/tests/api/test_api.py::test_visit_note_roundtrip`
  (GET/PUT poznámky, role, validace data).
- Mobilní UI: `packaging/android/tests/smoke.js` – jsdom + falešný backend:
  login, oddělení/pokoje, přepínač „Moji pacienti“, přidání/odebrání hvězdičky,
  detail pacienta, Farmakoterapie, proklik citace do dne v časové ose,
  potvrzení/zamítnutí komplikace, souhlasy, režim vizity s plánem a auto-save.
  Spuštění: `make test-android`.
- Vizuálně ověřeno ve Waydroidu (screenshoty obrazovek, OCR kontrola obsahu).
