# Android aplikace (režim vizity)

Samostatná mobilní aplikace pro lékaře. Záměrně je co nejjednodušší:

- **Android shell** = jedna Java aktivita s `WebView` (`app/src/main/java/.../MainActivity.java`).
- **Frontend** = samostatné HTML/CSS/JS v `app/src/main/assets/www/` (žádný Node, React ani build krok).
- **Backend** = stávající FastAPI API (`/api/v1`, Bearer token). Aplikace nic nepočítá ani neukládá na serveru.
  Backend musí povolit CORS pro WebView (výchozí `CORS_ORIGINS=*` v `.env.example`).
- **Adresa serveru** se zapéká při buildu (jako `DESKTOP_API_URL` v Electronu) a jde změnit na přihlašovací obrazovce (odkaz „změnit“ u adresy serveru).

Díky tomu je APK malé, nepotřebuje React Native/Expo ani žádné nativní závislosti a běží ve Waydroidu.

## Obrazovky

1. **Přihlášení** – login/heslo, adresa serveru (odkaz „změnit“).
   V horní liště je logo FN Brno a vpravo **ikona přihlášeného doktora**
   (iniciály); kliknutím na ni se otevře menu se jménem a **Odhlášením**.
2. **Pokoje a pacienti** – vyhledávání podle jména, ID pacienta a rodného
   čísla. Pacienti jsou seskupení podle oddělení (JIP / ARO / ORIM / standardní
   oddělení) a uvnitř podle pokoje; bez údaje o pokoji jsou pohromadě.
   Pacienti v „Moji pacienti“ mají hvězdičku.
3. **Pacient** – šipka zpět na seznam + tlačítko **Režim vizity**. Pod nimi
   informace pacienta (jméno, narození/úmrtí, věk, oddělení a pokoj, alergie,
   stupeň Clavien–Dindo), důvod hospitalizace, varování o komplikacích a
   svislá časová osa, kde se dny rozklikávají na jednotlivé záznamy
   (epikrízy, laboratoře, radiologie, …). Dny operace a dny s komplikací jsou
   zvýrazněné jako na webu.
4. **Režim vizity** – nahoře informace pacienta a umístění, důvod
   hospitalizace a všechny komplikace. Pole **„Dnešek:“** ukazuje plán
   z předchozí epikrízy (text za `Plán:`); lékař do něj píše dnešní epikrízu
   a poznámky, které se průběžně **automaticky ukládají**. Dole časová osa
   se dny a výsledky vyšetření.

## Backend – co aplikace potřebuje

Aplikace používá existující endpointy a navíc čte tato pole (přidána do
`PatientSummary` / `PatientDetail`):

| Pole | Význam |
|---|---|
| `room` | poslední `Pobyt: …` z nejnovější Epikrízy (JIP / ORIM / standardní oddělení / pokoj) |
| `ward` | normalizované oddělení: `JIP` / `ARO` / `ORIM` / `standardní oddělení` |
| `room_number` | číslo pokoje, pokud je v `Pobyt:` uvedeno |
| `latest_plan` | poslední `Plán: …` z nejnovější Epikrízy |
| `latest_epikriza_day` | den (D+N), ze kterého plán pochází |
| `death_date` | `Patient.deceasedDateTime`, pokud je uvedeno |

K tomu přibyl endpoint pro poznámky režimu vizity:

- `GET /encounters/{id}/visit-note?date=YYYY-MM-DD` – poslední poznámka,
- `PUT /encounters/{id}/visit-note` (`{date, text}`) – uloží novou verzi
  (pouze role `doctor`). Starší verze se nemažou.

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

Smoke test mobilního frontendu (jsdom + falešný backend, bez sítě):

```bash
make test-android
```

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
