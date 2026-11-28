# Dnešní záznam (denní epikríza) – web i mobil

Cíl: zjednodušit lékaři psaní dnešního záznamu, který se z velké části opakuje se včerejším.

## Workflow

1. **Telefon – režim vizity:** pod poznámkou „Dnešek“ jsou tlačítka
   - **Vložit včerejší záznam** – do pole poznámky vloží včerejší záznam (při neprázdném poli se
     zeptá, jestli text nahradit); lékař ho upraví,
   - **Uložit do dokumentace** – uloží text jako dnešní záznam do dokumentace pacienta.
   Psaný text se průběžně ukládá jako **koncept** (jako dosud).
2. **Počítač – detail pacienta:** za kartou **Farmakoterapie** je rozbalovací
   tlačítko **„Režim vizity“** (se šipkou); teprve po jeho rozkliknutí se zobrazí
   karta **„Dnešní záznam“**:
   - pole se automaticky vyplní **konceptem z telefonu**, nebo už **uloženým dnešním záznamem**,
     lékař si ho může přečíst a případně dopsat (není to povinné),
   - stejná tlačítka „Vložit včerejší záznam“ a „Uložit do dokumentace“ / „Uložit změny do
     dokumentace“, koncept se ukládá automaticky,
   - stav „Uloženo do dokumentace 28. 11. 2026 20:41 – MUDr. … (verze 2)“,
   - po uložení upozornění „Analýza komplikací tento záznam ještě nezahrnuje“ s tlačítkem pro
     nové spuštění (automaticky se nespouští – volá LLM).
3. Uložený záznam se hned objeví **na časové ose jako nový den** (web i mobil) a v dokumentech dne.

Upravovat a ukládat smí jen role **lékař**; sestra a admin záznam na webu vidí (jen pro čtení),
pacient ne.

## Co je „včerejší záznam“

Poslední **epikríza** (`INP.Epikriza`) hospitalizace před dnešním dnem – typicky včerejší;
z importované dokumentace i záznam uložený v aplikaci (ten má přednost, pokud je novější).

## Co je „dnes“

- Probíhající hospitalizace (dnešní datum mezi příjmem a propuštěním, nebo propuštění chybí):
  skutečné dnešní datum.
- **Ukončená hospitalizace (demo data z let 2022–2025):** *simulovaný dnešek* = den po poslední
  importované epikríze (stabilní – záznamy uložené v aplikaci se nepočítají). UI to ukazuje
  („Hospitalizace je ukončená (demo data) – „dnešek“ je den po poslední epikríze“).
- Telefon i web berou den ze serveru, takže koncept z telefonu a karta na webu patří ke stejnému dni.

## Data

| Co | Kde |
|---|---|
| Koncept | dosavadní poznámka vizity: `PUT /encounters/{id}/visit-note` → AppRepository (`extra.visit_notes`, každé uložení nová verze) |
| Uložený záznam | **FHIR `DocumentReference`** (`POST /encounters/{id}/daily-record`) |
| Načtení karty | `GET /encounters/{id}/daily-record[?date=YYYY-MM-DD]` → den, koncept, uložený záznam, včerejší záznam, `analysis_outdated` |

`DocumentReference` má stejný tvar jako dokumenty z parseru, takže s ním pracuje celá aplikace
(časová osa, dokumenty dne, LLM analýza, statistiky, „Pobyt/Plán“ v mobilu):

- `id` `doc-app-<encounter>-<YYYYMMDD>` – **jeden dokument na hospitalizaci a den**; další
  uložení téhož dne = **nová verze** stejného zdroje (FHIR historie zůstává, nic se nepřepisuje
  ani nemaže – pravidla 2 a 3 v AGENTS.md),
- `type` `INP.Epikriza` (systém `https://mezi-radky.duckdns.org/fhir/CodeSystem/typ-dokumentu`),
  `status` `current`, `docStatus` `final`, text v `content.attachment.data` (base64, `text/plain`),
- `date`, `context.period` = den záznamu + čas uložení; `context.encounter`, `subject`,
- extension `source-relative-datetime` (`DateStart`, `DateTimeofDocument` = `D+N HH:MM:SS`) –
  podle něj se dokument zařadí ke dni hospitalizace,
- `author.display` a extension `app-author` = přihlášený lékař, `app-saved-at` = skutečný čas
  uložení (UTC), `meta.tag` `app-entered` („zapsáno v aplikaci“), v `source-metadata` poznámka
  „zapsáno v aplikaci“ (podle ní se odliší od importované dokumentace).

Po uložení backend zneplatní cache případu (`ClinicalService.invalidate`) a statistik.

## Kód

- Backend: `backend/app/services/daily_record.py` (`DailyRecordService`), endpointy v
  `backend/app/api/routes.py`, schémata `DailyRecord`, `DailyRecordRequest`, `SavedRecord`,
  `PreviousRecord`; testy `backend/tests/api/test_api.py::test_daily_record_*`.
- Web: `frontend/src/components/DailyRecordCard.tsx` (prezentace), `frontend/src/pages/DailyRecordSection.tsx`
  (stav, autosave konceptu), hooky `useDailyRecord`, `useSaveDraft`, `useSaveDailyRecord`;
  testy `frontend/tests/daily.test.tsx`.
- Mobil: `packaging/android/app/src/main/assets/www/app.js` (`openVisit`, `dailyRecordHtml`,
  `pasteYesterday`, `saveDailyRecord`); smoke test `packaging/android/tests/smoke.js`.
  Se starším serverem bez `/daily-record` mobil funguje jako dřív (jen koncept).
