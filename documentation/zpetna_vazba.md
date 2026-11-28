# Zpětná vazba lékaře (human in the loop)

Konečné slovo má lékař. Aplikace mu dává tyto akce a každou ukládá jako nový záznam (nic se nemaže
ani nepřepisuje):

| akce lékaře | kde v UI | co se uloží |
|---|---|---|
| potvrdit komplikaci (případně se stupněm) | tlačítko *Potvrdit* | review akce + nová verze FHIR `Observation` (status `final`) + `Provenance` |
| změnit stupeň (s důvodem) | menu ⋯ → *Změnit stupeň* | review akce + nová verze `Observation` (`amended`) + `Provenance` s důvodem |
| zamítnout komplikaci (s důvodem) | *Zamítnout* | review akce + `Observation` `cancelled` + `Provenance` |
| **odebrat citaci jako nerelevantní** | `×` u citace v tabulce | review akce `remove_citation` s pozicí citace v originálním textu (dokument, start, konec, text) + `Provenance` s kódem `irrelevant_citation` |
| obnovit odebranou citaci | *Odebrané citace* → *Obnovit* | review akce `restore_citation` + `Provenance` |
| vrátit poslední akci (10 min) | toast *Vrátit* / menu | review akce `undo` |

Historie všech akcí je u každé komplikace (menu ⋯ → *Historie*). Původní výstup AI zůstává uložený
beze změny (první verze `Observation`, výsledek analýzy).

## Co se z toho systém „naučí“ automaticky

- **Odebraná citace platí pro celou hospitalizaci, i pro novou analýzu.** Odebrání se ukládá podle
  pozice v originálním textu (dokument + rozsah znaků), ne podle ID analýzy. Když se hospitalizace
  analyzuje znovu a model ocituje stejný úsek, lékař ho neuvidí znovu – je rovnou v *Odebraných citacích*.
- Odebraná citace zmizí i ze zvýraznění v dokumentu a z časové osy.

## Co se automaticky nedělá – a proč

Model se ze zpětné vazby **sám nepřeučuje** (žádné automatické úpravy promptu, pravidel ani
few-shot příkladů):

- **bezpečnost:** změna chování klinického nástroje musí být záměrná, zdokumentovaná a ověřená
  na evaluaci (`documentation/testovani.md`), ne vedlejší efekt kliknutí jednoho lékaře,
- **měřitelnost:** kdyby se model průběžně měnil, výsledky evaluace by přestaly být srovnatelné,
- **čistota testu:** zpětná vazba k testovým případům nesmí protéct do ladění.

## Jak se ze zpětné vazby učit (ručně, opakovatelně)

1. Export:

   ```bash
   make feedback-export          # runs/feedback/feedback_<datum>.jsonl (obsahuje citace → necommitovat)
   ```

   Jeden řádek = jedna komplikace, ke které lékař něco udělal: návrh AI (stupně, jistota, verze
   modelu/promptu/pravidel), konečné rozhodnutí lékaře s důvody a odebrané citace.

2. Rozbor jako u analýzy chyb (`documentation/testovani.md`, krok 5):
   - **změny stupně** (`physician.status = regraded`) → chyby pravidel nebo extrakce (příčiny C / A),
   - **zamítnutí** s důvodem `not_a_complication` / `planned_care` → kandidáti do části promptu
     „Co komplikace NENÍ“,
   - **odebrané citace** → typické nerelevantní citace (např. plánovaná péče, stav před operací)
     → upřesnit pravidla citování v promptu.

3. Oprava jako nová verze (`extract_v2.md`, `cdc_v3.yaml`), ověření replayem / během na dev sadě
   (`make eval-dev-replay`, `make eval-dev`) a zápis do `documentation/DECISIONS.md`.

4. Potvrzené a opravené stupně lékařů jsou nové **labely**: případy z ostrého provozu
   (např. data FN Brno) lze po kontrole přidat do evaluační sady nebo jako few-shot příklady –
   vždy jako vědomé rozhodnutí týmu, ne automaticky.
