# Android aplikace (režim vizity)

Samostatná mobilní aplikace pro lékaře. Záměrně je co nejjednodušší:

- **Android shell** = jedna Java aktivita s `WebView` (`app/src/main/java/.../MainActivity.java`).
- **Frontend** = samostatné HTML/CSS/JS v `app/src/main/assets/www/` (žádný Node, React ani build krok).
- **Backend** = stávající FastAPI API (`/api/v1`, Bearer token). Aplikace nic nepočítá ani neukládá na serveru.
  Backend musí povolit CORS pro WebView (výchozí `CORS_ORIGINS=*` v `.env.example`).
- **Adresa serveru** se zapéká při buildu (jako `DESKTOP_API_URL` v Electronu) a jde změnit v aplikaci přes ⚙.

Díky tomu je APK malé, nepotřebuje React Native/Expo ani žádné nativní závislosti a běží ve Waydroidu.

## Obrazovky

1. **Přihlášení** – login/heslo, adresa serveru.
   Po přihlášení je v liště logo a vedle něj jméno lékaře; kliknutím na jméno
   se otevře menu s **Nastavením serveru** a **Odhlášením**.
2. **Pokoje a pacienti** – hledání jako na webu (jméno, RČ, ID; od 2 znaků),
   pacienti seskupení podle posledního `Pobyt:` z nejnovější Epikrízy.
3. **Pacient** – jméno, narození/případné úmrtí (věk), pokoj; otevřený **Plán**
   vyextrahovaný z nejnovější Epikrízy (D+max); ostatní sekce (dokumenty dne,
   komplikace, hospitalizace) jsou ve výchozím stavu zavřené. Výchozí den je
   poslední den na časové ose.

## Backend – co aplikace potřebuje

Aplikace používá existující endpointy a navíc čte tato pole (přidána do
`PatientSummary` / `PatientDetail`):

| Pole | Význam |
|---|---|
| `room` | poslední `Pobyt: …` z nejnovější Epikrízy (JIP / ORIM / standardní oddělení / pokoj) |
| `latest_plan` | poslední `Plán: …` z nejnovější Epikrízy |
| `latest_epikriza_day` | den (D+N), ze kterého plán pochází |
| `death_date` | `Patient.deceasedDateTime`, pokud je uvedeno |

Parsování je v `backend/app/services/clinical.py` (`latest_epikriza`, `parse_room`,
`parse_plan`) a je pokryté testy. Data v FHIR mají text dokumentů v base64
(`DocumentReference.content.attachment.data`), backend je už dekóduje.

Seznam pacientů posílá `?with_room=true`; web si tak neplatí parsování Epikríz
pro každý výsledek hledání. Frontend má navíc záložní parsování v JS, takže se
detail zobrazí i proti staršímu serveru, který tato pole ještě neposílá
(u seznamu pacientů pak chybí pokoj).

## Build

Potřebujete Android SDK 35 a JDK 17–23 (AGP 8.7 neumí běžet na JDK 25):

```bash
export ANDROID_HOME="$HOME/Android/Sdk"   # pokud SDK už máte
make android-apk
# APK: packaging/android/dist/komplikace-mezi-radky-debug.apk
#      (a taky app/build/outputs/apk/debug/app-debug.apk)
```

Když `ANDROID_HOME` není nastavené, první build sám stáhne Android SDK 35
(command-line tools + platform 35 + build-tools 35.0.0) do
`packaging/android/.android-sdk/` – jednorázově cca 300 MB. Totéž lze spustit
explicitně přes `make android-sdk`.

Na NixOS Makefile automaticky použije `nix shell nixpkgs#jdk21`, pokud je výchozí
Java novější. Jinde stačí `export JAVA_HOME=.../jdk-21`.

Vlastní výchozí server:

```bash
make android-apk ANDROID_API_BASE_URL="http://10.0.2.2:8000"
# nebo
cd packaging/android && ./gradlew assembleDebug -PapiBaseUrl="http://10.0.2.2:8000"
```

Na zařízení lze adresu kdykoli změnit přes ⚙ (ukládá se do `localStorage`).

## GitHub Actions

`.github/workflows/android-apk.yml`:

- ruční spuštění (`workflow_dispatch`) → artifact `android-debug`,
- push tagu `v*` → APK se přiloží k GitHub Release.

Výchozí adresa je v `env.ANDROID_API_BASE_URL` (TODO: produkce).

## Waydroid

```bash
make android-waydroid
```

Skript `waydroid/run.sh` při prvním spuštění inicializuje **VANILLA** obraz
(nejmenší oficiální varianta, bez Google aplikací), nainstaluje APK a aplikaci
rovnou spustí s backendem na hostiteli. Podrobnosti a NixOS nastavení:
[`waydroid/README.md`](waydroid/README.md).

## Omezení / další krok

- Token je v `localStorage` WebView (stejné jako web). Pro produkci lze přejít na
  nativní `EncryptedSharedPreferences` nebo ponechat krátkou expiraci JWT.
- HTTP je povolené kvůli lokálnímu demu a Waydroidu; v produkci používejte HTTPS.
- Aplikace záměrně neobsahuje schvalování komplikací (Potvrdit/Zamítnout) – to
  zůstává na webu; mobil řeší jen režim vizity podle zadání.

## Logo a barvy

Barvy jsou převzaté z `frontend/src/theme/tokens.ts` (`styles.css` → `:root`).
Používá se oficiální **FN Brno-logo_CZ_modre_RGB** (PNG) z
<https://www.fnbrno.cz/ke-stazeni/t2904>, uložené jako `frontend/public/logo.png`.
Build ho automaticky přibalí do APK (nebo lze vložit přímo do
`app/src/main/assets/www/logo.png`). Použití loga se řídí podmínkami FN Brno –
zejména souhlasem Centra komunikace a marketingu.
