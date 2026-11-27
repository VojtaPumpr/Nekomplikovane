# Zadání – Hack jak Brno 2026: „Komplikace mezi řádky“ (+ InterSystems)

> Souhrn ze tří podkladů: oficiální zadání výzvy (PDF, 3 str.), prezentace výzvy (PDF, 8 slidů) a intro InterSystems Challenge (PPTX, 8 slidů), doplněno o stránku InterSystems challenge.
> **Jádro = výzva „Komplikace mezi řádky“.** InterSystems je vedlejší výzva, kterou lze kombinovat s jakoukoli jinou – chceme ji zapojit jako technologickou vrstvu (FHIR, IRIS, vector search, agenti).

---

## 1. Hlavní výzva: Komplikace mezi řádky

**Krátce:** Naučte AI pochopit a klasifikovat pooperační komplikace.
**Dlouhý název:** Klasifikace komplikace po chirurgickém zákroku (podle Clavien–Dindo). Tagy: #Operace #Věda #LLM

### 1.1 Problém

- **Pooperační komplikace** = jakákoliv odchylka od očekávaného průběhu po operaci, která si vyžádala zásah (od úpravy léčby přes reoperaci po JIP).
- Clavien–Dindo (CDC) je jednotná škála, která umožňuje objektivně měřit kvalitu chirurgické péče: srovnávat chirurgy, metody, nemocnice a sledovat kvalitu v čase.
- Ruční přiřazení stupně z dokumentace je pracné → cílem je ho **automatizovat**.
- Komplikace se sleduje typicky od operace do propuštění, případně 30–90 dní od operace.

### 1.2 Škála Clavien–Dindo

| Stupeň | Význam | Příklad řešení |
|---|---|---|
| **I** | Mírná komplikace, bez léčby navíc | analgetika, převaz, drobná úprava péče |
| **II** | Potřeba léků navíc | antibiotika, transfuze |
| **IIIa** | Zákrok **bez** celkové anestezie | např. punkce, drenáž |
| **IIIb** | Zákrok **v** celkové anestezii | typicky reoperace |
| **IVa** | Selhání **jednoho** životně důležitého orgánu, JIP | |
| **IVb** | Selhání **více** orgánů, JIP | |
| **V** | Úmrtí pacienta | |

**Klíčový princip:** *Nerozhoduje, co se stalo, ale jak razantně se to muselo řešit.* Stejná diagnóza (např. infekce v ráně) může být grade I (stačily převazy) i IIIb (reoperace v celkové anestezii).

Historie (ze slidů): 1992 Clavien – třídění podle vyžádané léčby; 2004 Dindo, Demartines, Clavien – revize, ověřeno na 6 336 pacientech; 2009 – po pěti letech praxe potvrzena jako platná a celosvětově použitelná.

### 1.3 Proč je to těžké („mezi řádky“)

- Model **nesmí jen hledat klíčová slova** („infekce“, „krvácení“) a z nich odvodit stupeň. Musí pochopit **sled událostí** – co se stalo a jak na to lékař reagoval – a z toho odvodit závažnost.
- Úkolem není jen „detekovat komplikaci“, ale hlavně **„ohodnotit ji na CDC škále“**.
- Hospitalizace má mnoho dokumentů: příjem (přijímací zpráva, anamnéza) → příprava (vyšetření, riziko) → operace (operační protokol, anestezie) → JIP (denní průběhy, monitoring) → oddělení (dekurzy, ošetřovatelské záznamy) → propuštění (propouštěcí zpráva). *„Ve kterém dokumentu je komplikace napsaná? Ve všech. A v žádném přímo.“*
- Příklad ze slidů:
  - Den 3, ošetřovatelský záznam: TT 38,6 °C, bolest v ráně, okolí zarudlé.
  - Den 4, dekurz: dle UZ kolekce v ráně, indikována revize, pacient převezen na sál.
  - Den 11, propouštěcí zpráva: průběh komplikován infektem rány, t. č. zhojeno.
  - → *II, nebo IIIa? Záleží na anestezii, kterou v textu nevidíme.* (Model musí umět pracovat s chybějící informací / přiznat nejistotu.)

### 1.4 Data

- Anonymizovaná data z **pankreatického datasetu FN Brno, 1000+ případů**.
- Nestrukturovaný text hospitalizačních záznamů (dostupná hospitalizační dokumentace) s **expertním ručním labelováním CDC**.
- Data jsou anonymizovaná a **synteticky rozšířená**.
- Rozdělení: **train / test / unseen** (unseen slouží k evaluaci).
- Organizátoři napočítají **lokální zero-shot baseline**, kterou je třeba překonat.
- Třídy jsou nevyvážené – většina komplikací je I–II, vážné IV–V jsou vzácné.
- Data se získávají přes Slack dle instrukcí, případně od autora výzvy nebo kontaktu z InterSystems.

### 1.5 State of the art

- Studie JMIR 2026 (650 jaterních/hepatobiliárních případů): LLM v zero-shot režimu ≈ **accuracy 0,78, macro-F1 0,75**, výrazně slabé na vzácných/hraničních třídách, zejména **IVa/IVb**. Odkaz: https://www.jmir.org/2026/1/e92407/
- Jde tedy o reálně nevyřešený problém s jasně definovanou slabinou.

### 1.6 Technický úkol

Postavit **pipeline**, která z nestrukturovaného textu záznamu predikuje CDC grade **přesněji než zero-shot baseline**.

```yaml
task:     nestrukturovaný text → CDC grade
classes:  I · II · IIIa · IIIb · IVa · IVb · V
data:     1000+ případů · pankreas · FN Brno
split:    train / test / unseen
method:   prompting · few-shot · CoT · ensembling (apod.)
metrics:  accuracy · macro-F1 · confusion matrix
```

Povinný princip: **human-in-the-loop** – lékař / výzkumný tým musí mít rozhodovací proces nástroje pod kontrolou.

### 1.7 Evaluace (oficiální zadání – hodnotí se všechny tři aspekty)

1. **Accuracy** – překonat lokální baseline v celkové přesnosti + confusion matrix po třídách.
2. **Macro-F1** – zlepšení oproti baseline (odměňuje zvládnutí vzácných tříd) + **evidence citace**: model musí uvést úsek textu, ze kterého stupeň usuzuje.
3. **Interpretovatelnost a robustnost:**
   - strukturovaný reasoning trace,
   - uncertainty / triage – model umí přiznat nejistotu a **nepřidělit grade**,
   - robustnost na jiné chirurgické specializaci / stylu záznamu (test generalizace).

### 1.8 Hodnocení poroty (prezentace)

Kritéria: **Klinický přínos · Originalita · Důvěryhodnost · Použitelnost · Funkční demo**

Otázky, na které by mělo řešení odpovědět („Chci to zítra na oddělení?“):
1. Kde si je AI nejistá – a **jak to ukáže**?
2. Jak lékař **jedním klikem opraví stupeň** – a proč (zpětná vazba / zdůvodnění)?
3. Jak vypadá hospitalizace, **když nemáte čas číst 30 stran**? (přehled / timeline)

Prezentace také zdůrazňuje: *„Kde je v té matici pacient? Zapomeňte na F1. Tohle je hospitalizace.“* → metriky nestačí, důležité je reálné použití lékařem.

### 1.9 Volitelné rozšíření („Vymyslete něco navíc… bavte se“)

Nápady organizátorů – **včasné varování (alerty)**:
- **Real time** – dokumentace přibývá den po dni a dashboard se aktualizuje s ní.
- **Varování** dřív, než to lékař zapíše – s důkazem v textu.
- **Zhoršující se stav** – horečka, CRP, drén, „zhoršení“, nová ATB.
- **Rizika při příjmu** – věk, ASA, diabetes, katetry, předchozí výkony.

Příklad timeline: příjem (ASA III, diabetes) → den 1 močový katetr → den 3 TT 38,4 °C, CRP ↑ → den 4 pozitivní kultivace moči → **den 4 alert: podezření na katetrovou infekci** → den 6 zápis komplikace lékařem.
Otázky: *O kolik hodin dřív přijde varování? Kde jsou další zdroje dat?*

---

## 2. Vedlejší výzva: InterSystems Challenge

**Název:** Best Use of InterSystems Technology for AI and Interoperability
**Ceny:** 1. místo 1 000 EUR, 2. místo 500 EUR. **Lze kombinovat s jakoukoli jinou výzvou.**

**Požadavek:** Použít **InterSystems IRIS for Health** – pro demonstraci interoperability, nebo pro generativní AI s vector search či agentním přístupem.

**Kritéria hodnocení:**
- Inovace a reálný dopad – jasný zdravotnický problém a cesta k MVP.
- Smysluplné využití technologie InterSystems s AI a/nebo FHIR.
- Technická koherence – rozumný datový model a architektura.

### 2.1 Technologie (prezentace + web)

| Technologie | K čemu |
|---|---|
| **IRIS for Health** | ingest a transformace HL7 v2, CDA, DICOM, X12 aj. do FHIR; interoperabilní vrstva (HL7 FHIR, HL7 v2, DICOM, **DASTA**, IHE, SOAP, napojení na další DB) |
| **FHIR Server** | ukládání, vyhledávání a výměna FHIR zdrojů; FHIRPath, SQL, REST API; může sloužit i jako **úložiště řešení** a výměnný bod s dalšími klinickými systémy |
| **Vector Search** | sémantické vyhledávání a **RAG** (Python, SQL, LangChain, LlamaIndex) |
| **Agentní AI** | LLM volí nástroje (SQL / API / FHIR / Vector Search), opakuje dle výsledku; tutoriály k agentům a MCP serveru |

**RAG schéma (slide 3):** dotaz → vyhledání relevantních dat v IRIS (vector search) → přidání kontextu → LLM.
**Agent schéma (slide 4):** uživatel → agent (LLM) vybere nástroj → nástroj získá data → agent opakuje nebo odpoví.

### 2.2 Odkazy

- Stránka výzvy: https://developer.intersystems.com/intersystems-challenge-at-hack-jak-brno-2026/
- **FHIR AI Hackathon Kit** (nejbližší „template“): https://github.com/intersystems-community/FHIR-AI-Hackathon-Kit
  - Agenti a nástroje: `Tutorials/5-ai/5.1-agents-and-tools.ipynb` (větev V2)
  - MCP server: `Tutorials/5-ai/5.2-mcp-server.ipynb` (větev V2)
  - Syntetická FHIR data (Synthea): `Additional-demos/Making-synthetic-fhir-data.md`
- Docker images: https://hub.docker.com/u/intersystems · GitHub: https://github.com/intersystems
- Začátky s IRIS: https://developer.intersystems.com/intersystems-iris-getting-started/

Data nemocnic lze nahrát do poskytnutého IRIS kitu. Formát a termín odevzdání InterSystems části nejsou na stránce uvedeny – **ověřit na Slacku**.

### 2.3 Kontakty a mentoři

- Slack: **#best-use-of-intersystems-technology-for-ai-and-fhir**, stánek InterSystems.
- Na místě: Ondřej Hoferek, Daniil Drozdov, Daniel Kutáč.
- Online (čas Brno):

| Kdy | Mentor |
|---|---|
| Pá 27. 11. 18:00–22:00 | Semeon Markov |
| Pá 27. 11. 22:00 – So 28. 11. 02:00 | Evgeny Shvarov |
| So 28. 11. 18:00–22:00 | Henry Pereira |
| So 28. 11. 22:00 – Ne 29. 11. 06:00 | Jose Roberto Pereira |

---

## 3. Jak InterSystems zapojit do naší výzvy (náš návrh, není součástí podkladů)

Cíl: aby InterSystems nebyl „přilepený“, ale dával smysl pro klinické nasazení (interoperabilita = „chci to zítra na oddělení“).

1. **FHIR jako datový model hospitalizace**
   - `Patient`, `Encounter` (hospitalizace), `Procedure` (operace, reoperace, zákroky – včetně typu anestezie, pokud je známa), `DocumentReference` / `Composition` (jednotlivé zprávy, dekurzy, ošetřovatelské záznamy s datem), `Observation` (TT, CRP, … pokud je vytáhneme z textu), `MedicationRequest` (nová ATB, transfuze).
   - Výstup klasifikace jako FHIR zdroj, např. `Condition` (komplikace) + `Observation` s CDC stupněm, `Provenance` / odkazy na citovaný úsek textu jako evidence.
   - Alerty jako `Flag` nebo `DetectedIssue`; lékařská kontrola/oprava stupně jako `Task` a nová verze zdroje (audit, human-in-the-loop).
2. **Vector Search v IRIS** – embedding úseků dokumentace:
   - RAG nad hospitalizací (najít pasáže o zákroku, anestezii, JIP, ATB),
   - **few-shot retrieval**: vybírat nejpodobnější označené případy z train setu jako příklady do promptu (míří přímo na zlepšení vzácných tříd IVa/IVb).
3. **Agent / MCP nad FHIR** – LLM agent s nástroji (FHIR search, vector search, SQL), který prochází hospitalizaci den po dni, sestaví timeline událostí a reakcí, a teprve z ní odvodí stupeň s citacemi.
4. **Interoperabilita** – ukázat, že data mohou přitékat z NIS (např. HL7 v2 / DASTA → FHIR přes IRIS) a výsledek se vrací zpět jako FHIR → realistická cesta k MVP.

### Poznámky k návrhu

- Jádrem hodnocení hlavní výzvy zůstávají accuracy / macro-F1 / citace / nejistota / robustnost – InterSystems vrstva nesmí zpomalit iterace na samotné klasifikaci.
- Pozor na nejasnosti v datech typu „anestezie nezmíněna“ (IIIa vs. IIIb, II vs. IIIa) → explicitní stav „nejisté / k revizi“.

---

## 4. Checklist výstupů

- [ ] Pipeline text → CDC grade, překonání baseline (accuracy + confusion matrix)
- [ ] Zlepšení macro-F1, zvlášť vzácné třídy (IVa/IVb)
- [ ] Citace úseku textu jako důkaz pro každý stupeň
- [ ] Strukturovaný reasoning trace
- [ ] Nejistota / abstence (nepřidělení stupně) + triage k lékaři
- [ ] Test robustnosti na jiném stylu / specializaci
- [ ] Human-in-the-loop UI: zobrazení nejistoty, oprava stupně jedním klikem + důvod
- [ ] Přehled hospitalizace (timeline) místo čtení 30 stran
- [ ] (Bonus) včasné alerty s důkazem v textu, rizika při příjmu
- [ ] (InterSystems) IRIS for Health: FHIR datový model + vector search a/nebo agent
- [ ] Funkční demo + prezentace (klinický přínos, originalita, důvěryhodnost, použitelnost)
