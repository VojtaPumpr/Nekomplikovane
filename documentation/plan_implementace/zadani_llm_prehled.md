# Jak naše AI určuje závažnost pooperačních komplikací

*Přehled pro tým, mentory a porotu. Technické detaily jsou v `zadani_llm_technicke.md`.*

---

## O co jde

Po operaci slinivky se průběh hospitalizace zapisuje do desítek dokumentů: denní epikrízy, operační protokol, RTG nálezy, závěrečná zpráva. Komplikace v nich málokdy stojí černé na bílém. Musí se poskládat z toho, co se dělo den po dni a jak na to lékaři reagovali.

Závažnost se hodnotí na škále **Clavien–Dindo** (stupně I až V). Rozhoduje přitom ne to, *co* se stalo, ale *jak razantně se to muselo řešit*. Infekce rány vyřešená převazem je stupeň I, stejná infekce vyřešená reoperací v celkové anestezii je IIIb.

Náš modul tuto práci dělá za lékaře: přečte celou dokumentaci, navrhne stupeň a ukáže, z čeho vychází.

---

## Co lékař dostane

U každého pacienta po operaci:

1. **Navržený stupeň komplikace**, nebo poctivé „nepřiděleno“, když si systém není jistý. V takovém případě ukáže, mezi kterými stupni váhá (např. „IIIa nebo IIIb“).
2. **Seznam komplikací:** co se stalo, který den a jak se to řešilo. Každá komplikace je zároveň bod na časové ose hospitalizace.
3. **Citace:** ke každému tvrzení přesná věta z dokumentace. Kliknutím se otevře původní dokument přesně na tom místě.
4. **Míra jistoty:** vysoká, střední, nebo nízká.
5. **Varování:** např. že v dokumentaci chybí operační protokol nebo že se z textu nedá poznat, jestli byl zákrok v celkové anestezii.
6. **Stav:** jestli jde o návrh AI, nebo o výsledek potvrzený lékařem, a kterou verzí systému byl návrh vytvořen.

Lékař pak návrh jedním klikem **potvrdí**, nebo **opraví**. Při opravě vybere správný stupeň a krátce uvede důvod. Původní návrh AI se nemaže, takže je vždy vidět, co navrhla AI a co rozhodl lékař.

Pacient vidí jen výsledky potvrzené lékařem. Ostatní personál může výsledky jen číst.

---

## Jak to funguje

Úlohu jsme rozdělili mezi AI a pevná pravidla, každé dělá to, v čem je silné:

**1. AI čte.** Jazykový model dostane celou dokumentaci hospitalizace seřazenou podle času. Hledá v ní komplikace a k nim, jak se řešily: léky, zákrok, anestezie, JIP. Ke každé věci musí doložit přesnou citaci. Model zároveň ví, co komplikace *není*: plánovaný pobyt na JIP po operaci, preventivní antibiotika, drény zavedené při operaci a podobně.

**2. Systém kontroluje citace.** Každou citaci dohledá v originálním textu. Co v textu není, se nepočítá. Model si tak nemůže nic vymyslet.

**3. Pravidla určí stupeň.** Ze zjištěné léčby se stupeň spočítá podle oficiálních definic Clavien–Dindo. Pravidla jsou čitelná a dají se zkontrolovat a doladit.

**4. Víc pohledů = jistota.** Tentýž model čte dokumentaci několikrát nezávisle na sobě. Když se všechna čtení shodnou, je jistota vysoká. Když se rozcházejí, systém stupeň nepřidělí a případ předá lékaři.

**5. Učení z příkladů.** Před čtením systém v databázi InterSystems IRIS najde podobné, už ohodnocené případy z minulosti a ukáže je modelu jako vzor. Schválně vybírá i vzácné závažné případy (selhání orgánů na JIP), protože právě na nich dosavadní AI nejvíc chybuje.

---

## Data zůstávají v nemocnici

Systém s jazykovým modelem komunikuje přes rozšířené standardní rozhraní (OpenAI-kompatibilní API). Díky tomu může v nemocnici běžet **lokální model na vlastním serveru** a žádná data o pacientech neodcházejí na internet. Výměna modelu je jen změna nastavení, ne programu. Momentálně používáme **jeden model**. Zapojení více různých modelů je možné rozšíření do budoucna, pokud měření ukáže, že zvyšuje přesnost.

---

## K čemu jsou ručně ohodnocené případy

Data z FN Brno obsahují u každého případu stupeň, který určil expert. Žádný vlastní model z nich netrénujeme. Používáme je ke čtyřem věcem:

1. **Měření:** porovnáváme návrhy systému s hodnocením expertů.
2. **Příklady pro AI:** ohodnocené případy slouží jako vzor při čtení nového pacienta.
3. **Hledání chyb:** procházíme případy, kde se systém spletl, a podle toho upravujeme instrukce pro AI a pravidla.
4. **Nastavení míry jistoty:** zjistíme, jak často má systém pravdu, když tvrdí, že si je jistý.

Data jsou rozdělená na tři části. Na první systém ladíme, na druhé průběžně kontrolujeme, jestli se zlepšuje, a třetí slouží jen k finálnímu měření.

---

## Kde je InterSystems

- **FHIR:** dokumentace i výsledky se ukládají ve zdravotnickém standardu FHIR na serveru InterSystems IRIS for Health. Výsledek tak může převzít jakýkoli jiný nemocniční systém a každá změna má auditní stopu.
- **Vector Search:** vyhledání podobných případů pro učení z příkladů běží přímo v IRIS.

---

## Jak poznáme, že to funguje

Na datech z FN Brno, která mají stupně ručně přiřazené experty, měříme:

- **přesnost** a **macro-F1** (zahrnuje i vzácné stupně) proti výchozímu řešení, které AI dostane bez naší pipeline,
- **matici záměn:** které stupně si systém plete,
- **kolik případů systém nechá na lékaři** a jak přesný je u ostatních,
- **jestli míra jistoty odpovídá skutečnosti:** „vysoká jistota“ musí opravdu znamenat, že se systém téměř nemýlí,
- **kolik citací se podařilo dohledat** v originálu.

Finální výsledek měříme na datech, která systém při vývoji nikdy neviděl.

---

## Co ještě potřebujeme vyjasnit

- V jaké podobě jsou ruční hodnocení (jen stupeň, nebo i jednotlivé komplikace)?
- Který lokální model použijeme a kde poběží během hackathonu?
- Jak dlouhé jsou nejdelší hospitalizace?
