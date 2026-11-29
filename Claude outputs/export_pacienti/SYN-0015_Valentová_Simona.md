# Simona Valentová (SYN-0015)

_Smyšlená demo osoba (dataset_demo); klinický text je syntetický._

## Pacient

- **Jméno:** Simona Valentová
- **Pohlaví:** žena
- **Datum narození:** 1955-08-16
- **Věk při operaci:** 68
- **Rodné číslo:** 555816/8044
- **Adresa:** Nádražní 55, 679 61 Letovice
- **Telefon:** +420 665 248 274
- **Pojišťovna:** 111 VZP
- **Číslo chorobopisu:** 2437081
- **Praktický lékař:** MUDr. Daniel Svoboda

## Hospitalizace

- **Oddělení:** Oddělení onkochirurgie
- **Datum operace:** 2024-04-02
- **Přijetí:** D-2 08:00:00 (D = den operace)
- **Poslední záznam v dokumentaci:** D+15 12:00:00
- **Operace:** D+0 09:30:00 – D+0 13:55:00
- **Operatér:** MUDr. Emil Doležal
- **Asistent 1:** prof. MUDr. Drahomíra Horáková, Ph.D.
- **Asistent 2:** MUDr. Petr Horák
- **Anesteziolog:** MUDr. Václav Král
- **Ošetřující lékař:** MUDr. Petr Horák
- **Vedoucí lékař:** prof. MUDr. Drahomíra Horáková, Ph.D.
- **Zástupce přednosty:** MUDr. Jiří Vávra, Ph.D.

## Diagnózy

- K861 – Jiná chronická pankreatitida
- K861 – K861

## Alergie

- jód - kopřivka

## Měření

| Den | Co | Hodnota |
|---|---|---|
| D-2 09:58:00 | Vyska | 159.0 |
| D-2 09:58:00 | Vaha | 55.0 |
| D-2 09:58:00 | Teplota | 36.4 |
| D-2 09:58:00 | Tep | 61.0 |
| D-2 09:58:00 | Systolicky | 117.0 |
| D-2 09:58:00 | Diastolicky | 82.0 |
| D-2 09:58:00 | Dechu | 18.0 |

## Léky (eRecept)

- KREON 25000 (A09AA02), 1-1-1 k jídlu – D+15 07:16:00
- PANCREOLAN (A09AA02), 1-1-1 – D+15 07:16:00

## Analýza komplikací (AI)

- **Stupeň Clavien–Dindo:** bez komplikací (kandidáti: bez komplikací)
- **Jistota:** high (shoda běhů 1.0, platné běhy 5/5)
- **Stav:** preliminary; revize lékařem: žádná v exportu
- **Model:** gpt-oss-120b-local, prompt extract_v2, pravidla cdc_v2, few-shot: SYN-0062, SYN-0475, SYN-0405, SYN-0312, SYN-0101, SYN-0403
- **Vytvořeno:** 2026-11-29T00:43:58Z

### Varování

- [info] V okně případu je 2 dokumentů bez textu (např. INP.HospZprava, RCP.Hlavicka).

### Farmakoterapie (z analýzy)

| Lék | Dávka | Fáze | Kategorie | Zdroj | Den |
|---|---|---|---|---|---|
| KREON 25000 | 1-1-1 k jídlu | discharge | other | eRecept | 15 |
| PANCREOLAN | 1-1-1 | discharge | other | eRecept | 15 |
| Lozap | 50 mg 1-0-0 | preoperative | other | text | -2 |
| Rosuvastatin | 10 mg 0-0-1 | preoperative | other | text | -2 |
| LMWH |  | preoperative | anticoagulant | text | -2 |
| cefazolin | 2 g i.v. | perioperative | antibiotic | text | 0 |
| LMWH |  | postoperative | anticoagulant | text | 0 |
| somatostatin |  | postoperative | other | text | 0 |
| Kreon |  | discharge | other | text | 15 |
| PPI |  | discharge | other | text | 15 |
| insulin |  | postoperative | other | text | 11 |

## Dokumentace

### D-227 06:37:00 · AMB.Karta

_bez textu (jen metadata)_

### D-194 08:08:00 · AMB.Karta

_bez textu (jen metadata)_

### D-175 11:24:00 · AMB.Karta

_bez textu (jen metadata)_

### D-155 12:10:00 · AMB.Karta

_bez textu (jen metadata)_

### D-154 06:06:00 · AMB.Karta

_bez textu (jen metadata)_

### D-117 06:12:00 · AMB.Karta

_bez textu (jen metadata)_

### D-87 11:02:00 · AMB.Karta

_bez textu (jen metadata)_

### D-35 14:30:00 · AMB.Zaznam

Zápis z multioborové komise 27. 2. 2024
Pacientka 68 let, chronická pankreatitida s pseudotumorem hlavy. Pro obstrukční ikterus zaveden biliární stent (ERCP), ikterus regreduje. 
CT: ložisko 40 mm, bez kontaktu s VMS/VP, bez ascitu.
CA 19-9: 24 kU/l
Závěr komise: indikována pylorus šetřící pankreatoduodenektomie, operabilita dle anesteziologa.
Přítomni: chirurgie MUDr. Emil Doležal, onkologie MUDr. Marek Odehnal, radiologie MUDr. Hana Benešová, gastroenterologie MUDr. Libor Mareš

### D-2 08:10:00 · INP.HospZprava

_bez textu (jen metadata)_

### D-2 09:50:00 · AMB.Zaznam

Počátek vyšetření: 31. 3. 2024 09:24
Pacientka s chronická pankreatitida s pseudotumorem hlavy přichází plánovaně k pylorus šetřící pankreatoduodenektomie.
Biliární stent in situ, ikterus regredoval. Dle CT resekabilní nález.
OA: Arteriální hypertenze, Hyperlipoproteinémie, St.p. COVID-19 bez nutnosti hospitalizace
Bez známek akutní infekce. Poukaz na bandáže vydán. Přijata na lůžkové oddělení.

### D-2 09:56:00 · PAC.Anamneza

Základní anamnéza:
RA: matka DM 2. typu, otec zemřel v 84 letech, příčinu neví
OA: chronická pankreatitida s pseudotumorem hlavy
    Arteriální hypertenze
    Hyperlipoproteinémie
    St.p. COVID-19 bez nutnosti hospitalizace
Operace: st.p. strumektomii
Úrazy: fr. předloktí v dětství
FA: Lozap 50 mg 1-0-0, Rosuvastatin 10 mg 0-0-1
Abusus: kouří 10 cig./den, alkohol příležitostně
PSA: SD, dříve prodavačka, žije sama
FF: nechutenství, úbytek hmotnosti 6 kg
PL: MUDr. Daniel Svoboda

### D-2 09:56:00 · PAC.Anamneza

RA: matka DM 2. typu, otec zemřel v 84 letech, příčinu neví
OA: chronická pankreatitida s pseudotumorem hlavy
    Arteriální hypertenze
    Hyperlipoproteinémie
    St.p. COVID-19 bez nutnosti hospitalizace
Operace: st.p. strumektomii
Úrazy: fr. předloktí v dětství
FA: Lozap 50 mg 1-0-0, Rosuvastatin 10 mg 0-0-1
Abusus: kouří 10 cig./den, alkohol příležitostně
PSA: SD, dříve prodavačka, žije sama
FF: nechutenství, úbytek hmotnosti 6 kg
PL: MUDr. Daniel Svoboda

### D-2 09:58:00 · INP.PrijmaciZprava

Váha: 55 kg   TK: 117/82 mmHg   Tep: 61/min   Teplota: 36,4 °C
Výška: 159 cm   BMI: 21,8   Poč. dechů: 18 za min.

Při vědomí, orientována, spolupracuje, kůže subikterus sklér, bez cyanózy, eupnoický.
Hlava a krk: zornice izokorické, jazyk vlhký, štítná žláza nezvětšena, uzliny nehmatné.
Hrudník: dýchání sklípkové bilat. čisté, AS pravidelná, ozvy ohraničené.
Břicho: měkké, mírně citlivé v epigastriu, játra v oblouku, peristaltika přítomna.
DKK: bez otoků, bez známek TEN, pulzace hmatné.

MUDr. Petr Horák

### D-2 12:50:00 · AMB.Zaznam

Počátek vyšetření: 31. 3. 2024 14:36
Předoperační anesteziologické vyšetření před plánovanou pylorus šetřící pankreatoduodenektomie.
OA: Arteriální hypertenze, Hyperlipoproteinémie, St.p. COVID-19 bez nutnosti hospitalizace
FA: Lozap 50 mg 1-0-0, Rosuvastatin 10 mg 0-0-1
Alergie: jód - kopřivka
Váha: 55 kg  Výška: 159 cm  BMI: 21,8
Lab.: KO v normě, koagulace v normě, bilirubin 52 µmol/l, kreatinin 81 µmol/l
EKG: SR, bez akutních změn
ASA: 3   Mallampati: 3
Plán: CA + epidurální katetr Th9-9, CVK, invazivní monitorace TK.
Pacientka poučena, informovaný souhlas podepsán.
Premedikace: chron. medikace, večer před výkonem LMWH, ráno bandáže DKK.

### D-1 11:44:00 · RIS.Nalez · MUDr. Vojtěch Štěpánek

RTG plic vleže AP

RTG hrudníku vleže. CVK zprava cestou VJI, konec v oblasti VCS. Bez PNO. Plicní parenchym bez infiltrace. Srdeční stín nerozšířen.

Závěr: CVK v adekvátní poloze, bez PNO.

MUDr. Hana Benešová

### D+0 07:14:00 · INP.Epikriza

EPIKRÍZA: 2. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Přivezena z COS po pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy, peroperačně bez komplikací, krevní ztráta 500 ml. Vzbuzena, spontánně ventiluje, oběhově stabilní, z drénů minimální odpady, NGS in situ, diuréza přiměřená.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: JIP. Plán: Analgezie epidurálním katetrem, LMWH, preventivní dávka somatostatinu.

### D+0 12:55:00 · OPE.Protokol

                       O P E R A Č N Í   P R O T O K O L

Příjmení a jméno pacienta      : VALENTOVÁ Simona
              Rodné číslo      : 555816/8044
              Číslo chorobopisu: 2437081

   Operatér    : MUDr. Emil Doležal
1. asistent    : prof. MUDr. Drahomíra Horáková, Ph.D.
2. asistent    : MUDr. Petr Horák

Sestra 1       : Bc. Alena Pokorná
Sestra 2       : Veronika Machová

Anesteziolog   : MUDr. Václav Král
Anest. sestra  : Gabriela Blažková

Operační diagnóza : K861  chronická pankreatitida s pseudotumorem hlavy

Název operace :
Pancreatoduodenectomia - pylorus preserving

Druh operace: aseptická
Typ operace : plánovaná
Poloha pac. : na zádech
Krev. ztráta: 500 ml
_________________________________________________________________________
Operační nález:
V celkové anestezii horní střední laparotomie. Dutina břišní se srůsty v epigastriu, bez známek generalizace. Ve shodě s předoperačním CT nalezena rezistence v hlavě pankreatu.

Velikost tumoru (mm): 40x32x31
Infiltrace duodena (A/N): N
Infiltrace VMS/VP (A/N): N
Infiltrace AMS (A/N): N
Vzdálené meta (A/N): N
Charakter pankreatu: středně tuhý
Průměr Wirsungu (mm): 3

Resekční fáze:
Kocherův manévr, preparace hepatoduodenálního ligamenta, cholecystektomie. Transekce duodena za pylorem staplerem, transekce pankreatu v oblasti krčku harmonickým skalpelem. Resekční linie pankreatu a choledochu ad kryo - bez nádorové infiltrace. Resekce proc. uncinatus od AMS, lymfadenektomie.

Rekonstrukční fáze:
Rekonstrukce: pankreatojejunoanastomóza (PJA) duct-to-mucosa, hepatikojejunoanastomóza jednotlivými stehy PDS 5/0, duodenojejunoanastomóza antekolicky. Zavedena NJS k časné enterální výživě. Drény: 2x k anastomózám.
ATB profylaxe: cefazolin 2 g i.v. při úvodu, opakováno po 4 h.
Operační materiál souhlasí. Sutura laparotomie po vrstvách, kůže stehy.

Histologie: 1 - resekát, 2 - resekční linie pankreatu, 3 - uzliny

Celková délka operace   :  269 min.
_________________________________________________________________________
Výkony a léčiva:
0  51289     HEMIPANKREATODUODENEKTOMIE (WHIPPLE)                1.00


### D+1 05:11:00 · INP.Epikriza

EPIKRÍZA: 3. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. cítí se dobře, bolesti mírné. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho mírně meteoristické, rána klidná.
BT 2715/1705, diuréza 1723 ml, z drénů 53 a 42 ml serózní sekrece, z NGS 95 ml.
Lab.: CRP 97, leu 10,3, Hb 127, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: zahájení EV cestou NJS 10 ml/h, vertikalizace, dechová RHB; překlad na standardní oddělení.

### D+2 06:38:00 · INP.Epikriza

EPIKRÍZA: 4. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. bez obtíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho mírně meteoristické, peristaltika přítomna, rána hojí se.
BT 2647/2756, diuréza 1638 ml, z drénů 66 a 17 ml serózní sekrece.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: extrakce NGS, čaj po lžičkách.

### D+3 05:30:00 · INP.Epikriza

EPIKRÍZA: 5. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho mírně meteoristické, peristaltika přítomna, rána hojí se.
BT 3398/1942, diuréza 1848 ml, z drénů 28 a 115 ml serózní sekrece, amyláza z drénu negativní.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: terapie beze změn.

### D+4 07:57:00 · INP.Epikriza

EPIKRÍZA: 6. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. bez obtíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho měkké, klidné, peristaltika přítomna, rána klidná.
BT 3523/1078, diuréza 914 ml.
Lab.: CRP 53, leu 11,7, Hb 125, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: extrakce drénů; pasáž GIT obnovena, tekutá dieta, extrakce epidurálního katetru.

### D+5 06:14:00 · INP.Epikriza

EPIKRÍZA: 7. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho mírně meteoristické, peristaltika přítomna, rána klidná.
BT 2673/2402, diuréza 2029 ml.
Lab.: CRP 53, leu 7,3, Hb 121, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: mobilizace, RHB, postupná perorální zátěž.

### D+6 07:07:00 · INP.Epikriza

EPIKRÍZA: 8. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. bolesti v ráně tlumené analgetiky. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho měkké, klidné, peristaltika přítomna, rána bez sekrece.
BT 1954/1592, diuréza 2243 ml.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: kašovitá dieta, kontrola glykemií.

### D+7 05:42:00 · INP.Epikriza

EPIKRÍZA: 9. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho mírně meteoristické, peristaltika přítomna, rána klidná.
BT 2479/1700, diuréza 1389 ml.
Lab.: CRP 66, leu 10,6, Hb 115, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: pokračovat v nastavené terapii.

### D+8 06:36:00 · INP.Epikriza

EPIKRÍZA: 10. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. cítí se dobře, bolesti mírné. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho mírně meteoristické, peristaltika přítomna, rána bez sekrece.
BT 3323/1853, diuréza 2079 ml.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: mobilizace, RHB, postupná perorální zátěž.

### D+9 05:05:00 · INP.Epikriza

EPIKRÍZA: 11. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. bolesti v ráně tlumené analgetiky. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho měkké, klidné, peristaltika přítomna, rána bez sekrece.
BT 2276/2797, diuréza 906 ml.
Lab.: CRP 77, leu 7,0, Hb 100, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: pokračovat v nastavené terapii.

### D+10 06:20:00 · INP.Epikriza

EPIKRÍZA: 12. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. bolesti v ráně tlumené analgetiky. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho měkké, klidné, peristaltika přítomna, rána bez sekrece.
BT 2816/1312, diuréza 1060 ml.
Lab.: CRP 42, leu 8,2, Hb 125, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: mobilizace, RHB, postupná perorální zátěž.

### D+11 06:11:00 · INP.Epikriza

EPIKRÍZA: 13. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána klidná.
BT 2330/974, diuréza 1661 ml.
Glykemie vyšší, korekce inzulinem dle schématu.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: pokračovat v nastavené terapii.

### D+12 06:55:00 · INP.Epikriza

EPIKRÍZA: 14. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho mírně meteoristické, peristaltika přítomna, rána bez sekrece.
BT 2078/1696, diuréza 1958 ml.
Lab.: CRP 13, leu 8,6, Hb 120, vnitřní prostředí kompenzované.
Bez známek krvácení, drény serózní.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: terapie beze změn.

### D+13 06:06:00 · INP.Epikriza

EPIKRÍZA: 15. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. bez obtíží. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho měkké, klidné, peristaltika přítomna, rána bez sekrece.
BT 2743/2396, diuréza 1901 ml.
Lab.: CRP 64, leu 10,0, Hb 124, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: terapie beze změn.

### D+14 05:41:00 · INP.Epikriza

EPIKRÍZA: 16. 4. 2024
Zákl. dg:K861  Jiná chronická pankreatitida

Dg. souhrn:
Arteriální hypertenze
Hyperlipoproteinémie
St.p. COVID-19 bez nutnosti hospitalizace
St.p. strumektomii

Epikríza:
Subj. bolesti v ráně tlumené analgetiky. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho měkké, klidné, peristaltika přítomna, rána bez sekrece.
BT 3483/2745, diuréza 1990 ml.
Lab.: CRP 55, leu 12,8, Hb 115, vnitřní prostředí kompenzované.
Peroperačně podána 1 TU erymasy, nyní Hb stabilní.

EPIKRÍZA: 2. 4. 2024 pylorus šetřící pankreatoduodenektomie pro chronická pankreatitida s pseudotumorem hlavy. Pobyt: standardní oddělení. Plán: mobilizace, RHB, postupná perorální zátěž.

### D+15 07:16:00 · RCP.Hlavicka

_bez textu (jen metadata)_

### D+15 12:00:00 · INP.ZaverecnaZprava

                     ZÁVĚREČNÁ ZPRÁVA
**************** [ Základní údaje o pobytu na útvaru ] ****************

Pacient:  VALENTOVÁ Simona, RČ 555816/8044, 68 let  Zdr.poj.: 111 (VZP)
bytem:   [ADRESA]
hospitalizován od: 31. 3. 2024  do: 17. 4. 2024

Operační výkon: ANO

DG: K861 chronická pankreatitida s pseudotumorem hlavy
                  Arteriální hypertenze
                  Hyperlipoproteinémie
                  St.p. COVID-19 bez nutnosti hospitalizace

PRŮBĚH HOSPITALIZACE:
 Pacientka přijata plánovaně k operačnímu řešení. Dne 2. 4. 2024 provedena pylorus šetřící pankreatoduodenektomie, peroperačně bez komplikací. Pooperační průběh klidný, bez komplikací. Pasáž GIT obnovena 5. pooperační den, drény extrahovány, rána klidná, zatížena dietou s uspokojivou tolerancí, plně mobilní.

OPERACE:
  Datum: 2. 4. 2024
  Název: Pancreatoduodenectomia - pylorus preserving

DOPORUČENÍ DALŠÍ PÉČE:
Kontrola u praktického lékaře do 3 dnů. Chirurgická kontrola v ambulanci 2. 5. 2024.
Medikace: LMWH profylaxe do 28 dnů od operace, Kreon k jídlu, PPI.
Dieta: šetřící, častěji menší porce
Rehabilitace: plně

Nemocný PROPUŠTĚN domů

***************** [ Ostatní údaje o pobytu na útvaru ] ****************
ANAMNÉZA:
RA: matka DM 2. typu, otec zemřel v 84 letech, příčinu neví
OA: chronická pankreatitida s pseudotumorem hlavy
    Arteriální hypertenze
    Hyperlipoproteinémie
    St.p. COVID-19 bez nutnosti hospitalizace
Operace: st.p. strumektomii
Úrazy: 0
FA: Lozap 50 mg 1-0-0, Rosuvastatin 10 mg 0-0-1
Abusus: kouří 10 cig./den, alkohol příležitostně
PSA: SD, dříve prodavačka, žije s rodinou
FF: váhový úbytek 7 kg za 3 měsíce
PL: MUDr. Daniel Svoboda
Alergie: jód - kopřivka

VYŠETŘENÍ:
VÝSLEDKY BIOCHEMIE/HEMATOLOGIE:
CRP : Vst.(3) Výst.(15) Min.(2) Max.(107); Leu : Vst.(5,6) Výst.(7,0) Min.(5,4) Max.(12,9); HGB : Vst.(122) Výst.(102) Min.(97) Max.(140); Kreat : Vst.(79) Výst.(62) Min.(76) Max.(80); Bi-cel : Vst.(55) Výst.(10) Min.(10) Max.(70); AMS : Vst.(0,5) Výst.(0,9) Min.(0,4) Max.(1,1); Na : Vst.(135) Výst.(135) Min.(132) Max.(142); K : Vst.(4,1) Výst.(4,3) Min.(3,4) Max.(5,5); Urea : Vst.(7,6) Výst.(4,7) Min.(2,9) Max.(7,1); ALT : Vst.(2,3) Výst.(0,6) Min.(0,2) Max.(1,4); GGT : Vst.(10,7) Výst.(4,0) Min.(0,4) Max.(9,9); Albumin : Vst.(35,8) Výst.(31,4) Min.(27,3) Max.(41,8); PLT : Vst.(192) Výst.(241) Min.(148) Max.(509); INR : Vst.(1,1) Výst.(1,1) Min.(0,9) Max.(1,4); Glukóza : Vst.(8,4) Výst.(6,1) Min.(5,2) Max.(12,9)

Dne: 17. 4. 2024 8:05
MUDr. Jiří Vávra, Ph.D.     prof. MUDr. Drahomíra Horáková, Ph.D.      MUDr. Petr Horák
zástupce přednosty    ved. lékař    ošetřující lékař
