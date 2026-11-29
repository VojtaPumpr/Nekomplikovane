# Rudolf Kopecký (SYN-0047)

_Smyšlená demo osoba (dataset_demo); klinický text je syntetický._

## Pacient

- **Jméno:** Rudolf Kopecký
- **Pohlaví:** muž
- **Datum narození:** 1957-06-08
- **Věk při operaci:** 65
- **Rodné číslo:** 570608/9675
- **Adresa:** Vídeňská 18, 678 01 Blansko
- **Telefon:** +420 689 214 286
- **Pojišťovna:** 111 VZP
- **Číslo chorobopisu:** 2351262
- **Praktický lékař:** MUDr. Blanka Lukášová

## Hospitalizace

- **Oddělení:** Oddělení onkochirurgie
- **Datum operace:** 2023-01-11
- **Přijetí:** D-2 08:00:00 (D = den operace)
- **Poslední záznam v dokumentaci:** D+23 12:00:00
- **Operace:** D+0 07:30:00 – D+0 11:10:00
- **Operatér:** MUDr. Emil Doležal
- **Asistent 1:** MUDr. Ludmila Vlčková, Ph.D.
- **Asistent 2:** MUDr. Jiří Vávra, Ph.D.
- **Anesteziolog:** MUDr. Václav Král
- **Ošetřující lékař:** MUDr. Petr Horák
- **Vedoucí lékař:** prof. MUDr. Drahomíra Horáková, Ph.D.
- **Zástupce přednosty:** MUDr. Jiří Vávra, Ph.D.

## Diagnózy

- C250 – C250
- C250 – ZN - hlava slinivky břišní [caput pancreatis]

## Alergie

- neuvedeny

## Měření

| Den | Co | Hodnota |
|---|---|---|
| D-2 09:58:00 | Vyska | 180.0 |
| D-2 09:58:00 | Vaha | 81.0 |
| D-2 09:58:00 | Teplota | 36.6 |
| D-2 09:58:00 | Tep | 58.0 |
| D-2 09:58:00 | Systolicky | 157.0 |
| D-2 09:58:00 | Diastolicky | 67.0 |
| D+5 14:20:00 | Tep | 124.0 |
| D+5 14:20:00 | Systolicky | 90.0 |
| D+5 14:20:00 | Diastolicky | 64.0 |

## Léky (eRecept)

- NOVALGIN (N02BB02), dle potřeby max. 4x denně – D+23 07:38:00

## Analýza komplikací (AI)

- **Stupeň Clavien–Dindo:** IVa (kandidáti: IVa)
- **Jistota:** high (shoda běhů 1.0, platné běhy 5/5)
- **Stav:** preliminary; revize lékařem: žádná v exportu
- **Model:** gpt-oss-120b-local, prompt extract_v2, pravidla cdc_v2, few-shot: SYN-0062, SYN-0475, SYN-0104, SYN-0312, SYN-0394, SYN-0403
- **Vytvořeno:** 2026-11-29T01:32:44Z

### C1: pneumonie a respirační selhání vyžadující intubaci a ventilaci

- Stupeň: IVa · certain · podpora 1.0 · den nástupu D+5
- Léčba: icu_management – intubace a UPV (anestezie: not_applicable, ověřeno: True)
- Léčba: other_drug – Meronem + Vancomycin (anestezie: not_applicable, ověřeno: True)
  - > „Příjem na ORIM 16. 1. 2023: Progrese dušnosti, SpO2 90 % i přes HFNO, RTG oboustranné infiltráty. Překlad na ORIM, intubace a UPV, ATB eskalace (Meronem + Vancomycin).“ — INP.PrijmaciZprava, D+5 14:20
  - > „intubace a UPV“ — INP.PrijmaciZprava, D+5 14:20
  - > „ATB eskalace (Meronem + Vancomycin)“ — INP.PrijmaciZprava, D+5 14:20
  - > „SpO2 90 % i přes HFNO“ — INP.PrijmaciZprava, D+5 14:20

### C2: Infekce rány s hnisavým výtokem

- Stupeň: II · suspected · podpora 0.6 · den nástupu D+8
- Léčba: bedside_wound_opening – rozpuštěna kožní sutura (anestezie: not_applicable, ověřeno: True)
- Léčba: other_drug – Unasyn 3 g i.v. á 8 h (anestezie: not_applicable, ověřeno: True)
  - > „Rána v okolí zarudlá, z horního pólu hnisavá sekrece, rozpuštěna kožní sutura, stěr na kultivaci, zahájena ATB (Unasyn 3 g i.v. á 8 h).“ — INP.Epikriza, D+8 06:09
  - > „Rána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.“ — INP.Epikriza, D+9 05:58

### Slabě podložené (méně běhů)

- infekce rány s hnisavou sekrecí (II, podpora 0.2)

### Perioperačně

- {'description': 'krevní ztráta 500 ml', 'citation_id': 'cit-15', 'text': 'Krev. ztráta: 500 ml'}
- „Přivezen z COS po pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu, peroperačně bez komplikací, krevní ztráta 500 ml. Vzbuzen, spontánně ventiluje, oběhově stabilní, z drénů minimální odpady, NGS in situ, diuréza přiměřená.“

### Varování

- [info] V okně případu je 4 dokumentů bez textu (např. INP.HospZprava, RCP.Hlavicka).
- [info] Navržené komplikace bez ověřitelné citace byly vyřazeny (1× v bězích 5): „infekce řezu/rány“
- [info] Některé citace byly v textu nalezeny jen přibližně.

### Farmakoterapie (z analýzy)

| Lék | Dávka | Fáze | Kategorie | Zdroj | Den |
|---|---|---|---|---|---|
| NOVALGIN | dle potřeby max. 4x denně | discharge | analgesic | eRecept | 23 |
| Amlodipin | 5 mg 1-0-0 | preoperative | other | text | -2 |
| Metformin | 850 mg 1-0-1 | preoperative | other | text | -2 |
| Atorvastatin | 20 mg 0-0-1 | preoperative | other | text | -2 |
| Tamsulosin | 0,4 mg 0-0-1 | preoperative | other | text | -2 |
| LMWH |  | preoperative | anticoagulant | text | -2 |
| cefazolin | 2 g i.v. | perioperative | antibiotic | text | 0 |
| Meronem |  | postoperative | antibiotic | text | 5 |
| Vancomycin |  | postoperative | antibiotic | text | 5 |
| Unasyn | 3 g i.v. á 8 h | postoperative | antibiotic | text | 8 |
| somatostatin |  | postoperative | other | text | 0 |
| Kreon |  | discharge | other | text | 23 |

## Dokumentace

### D-222 06:16:00 · AMB.Karta

_bez textu (jen metadata)_

### D-191 06:39:00 · AMB.Karta

_bez textu (jen metadata)_

### D-134 06:39:00 · AMB.Karta

_bez textu (jen metadata)_

### D-87 14:53:00 · AMB.Karta

_bez textu (jen metadata)_

### D-73 14:22:00 · AMB.Karta

_bez textu (jen metadata)_

### D-48 08:52:00 · AMB.Karta

_bez textu (jen metadata)_

### D-29 12:10:00 · AMB.Karta

_bez textu (jen metadata)_

### D-15 14:30:00 · AMB.Zaznam

Zápis z multioborové komise 27. 12. 2022
Pacient 65 let, adenoCa hlavy pankreatu. Po 6 cyklech neoadjuvantní CHT, restaging CT bez progrese. 
CT: ložisko 24 mm, kontakt s VMS do 90°, resekabilní, drobné uzliny v okolí, nespecifické.
CA 19-9: 360 kU/l
Závěr komise: indikována pylorus šetřící pankreatoduodenektomie, operabilita dle anesteziologa.
Přítomni: chirurgie MUDr. Emil Doležal, onkologie MUDr. Michal Blažek, radiologie MUDr. Vojtěch Štěpánek, gastroenterologie MUDr. Libor Sýkora

### D-2 08:10:00 · INP.HospZprava

_bez textu (jen metadata)_

### D-2 09:50:00 · AMB.Zaznam

Počátek vyšetření: 9. 1. 2023 09:49
Pacient s adenoCa hlavy pankreatu přichází plánovaně k pylorus šetřící pankreatoduodenektomie.
Dle CT resekabilní nález.
OA: Arteriální hypertenze, Diabetes mellitus 2. typu na PAD, Hyperlipoproteinémie
Bez známek akutní infekce. Poukaz na bandáže vydán. Přijat na lůžkové oddělení.

### D-2 09:56:00 · PAC.Anamneza

Základní anamnéza:
RA: matka zemřela na ca prsu v 82 letech, otec zemřel v 76 letech, příčinu neví
OA: adenoCa hlavy pankreatu po neoadjuvantní CHT (FOLFIRINOX)
    Arteriální hypertenze
    Diabetes mellitus 2. typu na PAD
    Hyperlipoproteinémie
    Benigní hyperplazie prostaty
    Obezita
    St.p. COVID-19 bez nutnosti hospitalizace
Operace: 0
Úrazy: 0
FA: Amlodipin 5 mg 1-0-0, Metformin 850 mg 1-0-1, Atorvastatin 20 mg 0-0-1, Tamsulosin 0,4 mg 0-0-1
Abusus: kouří 10 cig./den, alkohol příležitostně
PSA: SD, dříve úřednice, žije s manželkou
FF: hmotnost stabilní, chuť k jídlu dobrá
PL: MUDr. Blanka Lukášová

### D-2 09:56:00 · PAC.Anamneza

RA: matka zemřela na ca prsu v 82 letech, otec zemřel v 76 letech, příčinu neví
OA: adenoCa hlavy pankreatu po neoadjuvantní CHT (FOLFIRINOX)
    Arteriální hypertenze
    Diabetes mellitus 2. typu na PAD
    Hyperlipoproteinémie
    Benigní hyperplazie prostaty
    Obezita
    St.p. COVID-19 bez nutnosti hospitalizace
Operace: 0
Úrazy: 0
FA: Amlodipin 5 mg 1-0-0, Metformin 850 mg 1-0-1, Atorvastatin 20 mg 0-0-1, Tamsulosin 0,4 mg 0-0-1
Abusus: kouří 10 cig./den, alkohol příležitostně
PSA: SD, dříve úřednice, žije s manželkou
FF: hmotnost stabilní, chuť k jídlu dobrá
PL: MUDr. Blanka Lukášová

### D-2 09:58:00 · INP.PrijmaciZprava

Váha: 81 kg   TK: 157/67 mmHg   Tep: 58/min   Teplota: 36,6 °C
Výška: 180 cm   BMI: 25,0   Poč. dechů:  za min.

Při vědomí, orientován, spolupracuje, kůže bez ikteru, bez cyanózy, eupnoický.
Hlava a krk: zornice izokorické, jazyk vlhký, štítná žláza nezvětšena, uzliny nehmatné.
Hrudník: dýchání sklípkové bilat. čisté, AS pravidelná, ozvy ohraničené.
Břicho: měkké, mírně citlivé v epigastriu, játra nezvětšena, peristaltika přítomna.
DKK: bez otoků, bez známek TEN, pulzace hmatné.

MUDr. Petr Horák

### D-2 12:50:00 · AMB.Zaznam

Počátek vyšetření: 9. 1. 2023 11:15
Předoperační anesteziologické vyšetření před plánovanou pylorus šetřící pankreatoduodenektomie.
OA: Arteriální hypertenze, Diabetes mellitus 2. typu na PAD, Hyperlipoproteinémie, Benigní hyperplazie prostaty, Obezita, St.p. COVID-19 bez nutnosti hospitalizace
FA: Amlodipin 5 mg 1-0-0, Metformin 850 mg 1-0-1, Atorvastatin 20 mg 0-0-1, Tamsulosin 0,4 mg 0-0-1
Alergie: Algifen
Váha: 81 kg  Výška: 180 cm  BMI: 25,0
Lab.: KO lehká anemie, koagulace v normě, bilirubin 14 µmol/l, kreatinin 92 µmol/l
EKG: SR, bez ischemie
ASA: 3   Mallampati: 2
Plán: CA + epidurální katetr Th9-9, CVK, invazivní monitorace TK.
Pacient poučen, informovaný souhlas podepsán.
Premedikace: chron. medikace, večer před výkonem LMWH, ráno bandáže DKK.

### D+0 05:10:00 · INP.Epikriza

EPIKRÍZA: 11. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Přivezen z COS po pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu, peroperačně bez komplikací, krevní ztráta 500 ml. Vzbuzen, spontánně ventiluje, oběhově stabilní, z drénů minimální odpady, NGS in situ, diuréza přiměřená.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: JIP. Plán: Analgezie epidurálním katetrem, LMWH, preventivní dávka somatostatinu.

### D+0 09:10:00 · OPE.Protokol

                       O P E R A Č N Í   P R O T O K O L

Příjmení a jméno pacienta      : KOPECKÝ Rudolf
              Rodné číslo      : 570608/9675
              Číslo chorobopisu: 2351262

   Operatér    : MUDr. Emil Doležal
1. asistent    : MUDr. Ludmila Vlčková, Ph.D.
2. asistent    : MUDr. Jiří Vávra, Ph.D.

Sestra 1       : Božena Skálová
Sestra 2       : Bc. Markéta Kuncová

Anesteziolog   : MUDr. Václav Král
Anest. sestra  : Dagmar Lukášová

Operační diagnóza : C250  adenoCa hlavy pankreatu

Název operace :
Pancreatoduodenectomia - pylorus preserving

Druh operace: aseptická
Typ operace : plánovaná
Poloha pac. : na zádech
Krev. ztráta: 500 ml
_________________________________________________________________________
Operační nález:
V celkové anestezii horní střední laparotomie. Dutina břišní se srůsty v epigastriu, bez známek generalizace. Ve shodě s předoperačním CT nalezena rezistence v hlavě pankreatu.

Velikost tumoru (mm): 24x16x18
Infiltrace duodena (A/N): N
Infiltrace VMS/VP (A/N): N
Infiltrace AMS (A/N): N
Vzdálené meta (A/N): N
Charakter pankreatu: tuhý
Průměr Wirsungu (mm): 4

Resekční fáze:
Kocherův manévr, preparace hepatoduodenálního ligamenta, cholecystektomie. Transekce duodena za pylorem staplerem, transekce pankreatu v oblasti krčku elektrokauterem. Resekční linie pankreatu a choledochu ad kryo - bez malignity. Resekce proc. uncinatus od AMS, lymfadenektomie.

Rekonstrukční fáze:
Rekonstrukce: pankreatojejunoanastomóza (PJA) duct-to-mucosa, hepatikojejunoanastomóza jednotlivými stehy PDS 5/0, duodenojejunoanastomóza antekolicky. Zavedena NJS k časné enterální výživě. Drény: 2x k anastomózám.
ATB profylaxe: cefazolin 2 g i.v. při úvodu.
Operační materiál souhlasí. Sutura laparotomie po vrstvách, kůže stehy.

Histologie: 1 - resekát, 2 - resekční linie pankreatu, 3 - uzliny

Celková délka operace   :  221 min.
_________________________________________________________________________
Výkony a léčiva:
0  51906     HEMIPANKREATODUODENEKTOMIE (WHIPPLE)                1.00


### D+1 07:04:00 · INP.Epikriza

EPIKRÍZA: 12. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. bez obtíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho měkké, citlivé v okolí rány, rána klidná.
BT 1892/1589, diuréza 1617 ml, z drénů 41 a 87 ml serózní sekrece, z NGS 231 ml.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: JIP. Plán: zahájení EV cestou NJS 10 ml/h, vertikalizace, dechová RHB.

### D+2 06:07:00 · INP.Epikriza

EPIKRÍZA: 13. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. bez obtíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána klidná.
BT 2676/2309, diuréza 1272 ml, z drénů 85 a 79 ml serózní sekrece, z NGS 68 ml.
Lab.: CRP 112, leu 11,8, Hb 118, vnitřní prostředí kompenzované.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: JIP. Plán: pokračovat v nastavené terapii.

### D+3 05:11:00 · INP.Epikriza

EPIKRÍZA: 14. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. bez obtíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho mírně meteoristické, peristaltika přítomna, rána hojí se.
BT 2100/1304, diuréza 2363 ml, z drénů 81 a 107 ml serózní sekrece, amyláza z drénu negativní, z NGS 25 ml.
Lab.: CRP 52, leu 10,0, Hb 118, vnitřní prostředí kompenzované.
NGS ponechána dle zvyklostí pracoviště, odpady minimální.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: překlad na standardní oddělení.

### D+4 05:56:00 · INP.Epikriza

EPIKRÍZA: 15. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. cítí se dobře, bolesti mírné. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho mírně meteoristické, peristaltika přítomna, rána klidná.
BT 2428/1030, diuréza 1562 ml, z drénů 87 a 82 ml serózní sekrece.
Lab.: CRP 13, leu 10,3, Hb 101, vnitřní prostředí kompenzované.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: extrakce NGS, čaj po lžičkách; pasáž GIT obnovena, tekutá dieta, extrakce epidurálního katetru.

### D+5 14:00:00 · INP.HospZprava

_bez textu (jen metadata)_

### D+5 14:20:00 · INP.PrijmaciZprava

Příjem na ORIM 16. 1. 2023: Progrese dušnosti, SpO2 90 % i přes HFNO, RTG oboustranné infiltráty. Překlad na ORIM, intubace a UPV, ATB eskalace (Meronem + Vancomycin).

### D+5 17:44:00 · RIS.Nalez · MUDr. Vojtěch Štěpánek

RTG plic vleže AP

Vpravo bazálně nově nehomogenní zastínění, splývající infiltrace, drobný výpotek v kostofrenickém úhlu.

Závěr: obraz bronchopneumonie vpravo bazálně.

MUDr. Václav Kunc

### D+6 06:27:00 · INP.Epikriza

EPIKRÍZA: 17. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. udává bolesti břicha. Obj.: febrilní, na monitoraci, dýchání sklípkové čisté, břicho mírně meteoristické, peristaltika přítomna, rána klidná.
BT 3421/1850, diuréza 2144 ml, z drénů 124 a 71 ml serózní sekrece.
ORIM: na UPV, FiO2 0,4, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: nadále sledování, RHB.

### D+8 06:09:00 · INP.Epikriza

EPIKRÍZA: 19. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. bez větších změn. Obj.: afebrilní, na monitoraci, dýchání čisté bilat., břicho mírně meteoristické, peristaltika přítomna, rána bez sekrece.
BT 2292/2567, diuréza 1620 ml, z drénů 23 a 86 ml serózní sekrece.
ORIM: na UPV, FiO2 0,5, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.
Rána v okolí zarudlá, z horního pólu hnisavá sekrece, rozpuštěna kožní sutura, stěr na kultivaci, zahájena ATB (Unasyn 3 g i.v. á 8 h).

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: terapie beze změn.

### D+8 10:55:00 · LAB.Metoda

Odebráno: 16. 1. 2023 09:32
Materiál: žluč (peroperačně)
Aerobní kultivace:
  # Escherichia coli
  # Enterobacter cloacae
--------------------------------------------------------------------------

### D+9 05:58:00 · INP.Epikriza

EPIKRÍZA: 20. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. bez větších změn. Obj.: afebrilní, na monitoraci, dýchání čisté bilat., břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána bez sekrece.
BT 2983/2296, diuréza 2347 ml, z drénů 124 a 90 ml serózní sekrece.
ORIM: na UPV, FiO2 0,4, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.
Rána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: terapie beze změn.

### D+10 07:29:00 · INP.Epikriza

EPIKRÍZA: 21. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. cítí se slabší. Obj.: subfebrilní, na monitoraci, dýchání čisté bilat., břicho mírně meteoristické, peristaltika přítomna, rána bez sekrece.
BT 2003/1301, diuréza 1653 ml, z drénů 146 a 27 ml serózní sekrece.
ORIM: na UPV, FiO2 0,5, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.
Rána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.
ATB profylaxe ukončena, bez známek infekce.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: nadále sledování, RHB.

### D+11 07:36:00 · INP.Epikriza

EPIKRÍZA: 22. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. udává bolesti břicha. Obj.: afebrilní, na monitoraci, dýchání čisté bilat., břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána bez sekrece.
BT 2019/1097, diuréza 978 ml, z drénů 122 a 80 ml serózní sekrece.
ORIM: na UPV, FiO2 0,5, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.
Rána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.
Kontrola rány: klidná, bez prosaku, bez známek infekce.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: terapie beze změn.

### D+13 07:54:00 · INP.Epikriza

EPIKRÍZA: 24. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. cítí se slabší. Obj.: subfebrilní, na monitoraci, dýchání bazálně oslabené, břicho měkké, klidné, peristaltika přítomna, rána klidná.
BT 3503/2006, diuréza 2233 ml, z drénů 27 a 26 ml serózní sekrece.
ORIM: na UPV, FiO2 0,4, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.
Rána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.
Pacient udává nauzeu, bez zvracení, bez nutnosti terapie.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: pokračovat v nastavené terapii.

### D+15 07:23:00 · INP.Epikriza

EPIKRÍZA: 26. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. cítí se slabší. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho mírně meteoristické, peristaltika přítomna, rána klidná.
BT 2910/964, diuréza 2319 ml, z drénů 82 a 29 ml serózní sekrece.
ORIM: na UPV, FiO2 0,4, oběhově stabilní bez vazopresorů, diuréza zachovaná. ATB dle kultivace.
Rána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: JIP. Plán: pokračovat v nastavené terapii.

### D+15 11:30:00 · INP.HospZprava

_bez textu (jen metadata)_

### D+16 07:52:00 · INP.Epikriza

EPIKRÍZA: 27. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. cítí se slabší. Obj.: subfebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho měkké, klidné, peristaltika přítomna, rána bez sekrece.
BT 2951/1981, diuréza 1036 ml, z drénů 108 a 113 ml serózní sekrece.
Extubován, spontánní ventilace, zpětný překlad na JIP chirurgie.
Rána otevřená, převazy, spodina se čistí, kultivačně S. aureus, ATB dle citlivosti.
Přechodně subfebrilie 37,7 °C, bez terapie, odeznívá.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: nadále sledování, RHB.

### D+16 09:59:00 · RIS.Nalez · MUDr. Renata Bednářová

RTG plic vleže AP

Plíce rozvinuté, bez ložiskových změn, bránice hladká, kostofrenické úhly volné.

Závěr: přiměřený nález.

MUDr. Vojtěch Štěpánek

### D+17 05:02:00 · INP.Epikriza

EPIKRÍZA: 28. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. cítí se dobře, bolesti mírné. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána hojí se.
BT 2042/2314, diuréza 2374 ml.
Spodina rány granuluje, ATB ukončena.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: nadále sledování, RHB.

### D+18 07:50:00 · INP.Epikriza

EPIKRÍZA: 29. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho mírně meteoristické, peristaltika přítomna, rána bez sekrece.
BT 2620/1827, diuréza 2010 ml.
Lab.: CRP 79, leu 12,8, Hb 99, vnitřní prostředí kompenzované.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: nadále sledování, RHB.

### D+19 07:33:00 · INP.Epikriza

EPIKRÍZA: 30. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. bez obtíží. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho měkké, klidné, peristaltika přítomna, rána bez sekrece.
BT 2335/1717, diuréza 1595 ml.
Lab.: CRP 68, leu 12,9, Hb 124, vnitřní prostředí kompenzované.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: pokračovat v nastavené terapii.

### D+20 05:11:00 · INP.Epikriza

EPIKRÍZA: 31. 1. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho měkké, klidné, peristaltika přítomna, rána klidná.
BT 2344/2323, diuréza 1282 ml.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: nadále sledování, RHB.

### D+21 06:49:00 · INP.Epikriza

EPIKRÍZA: 1. 2. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. cítí se dobře, bolesti mírné. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho mírně meteoristické, peristaltika přítomna, rána klidná.
BT 2422/2481, diuréza 1893 ml.
Kontrola rány: klidná, bez prosaku, bez známek infekce.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: terapie beze změn.

### D+22 06:26:00 · INP.Epikriza

EPIKRÍZA: 2. 2. 2023
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
Diabetes mellitus 2. typu na PAD
Hyperlipoproteinémie
Benigní hyperplazie prostaty
Obezita

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho měkké, klidné, peristaltika přítomna, rána hojí se.
BT 2323/1237, diuréza 2005 ml.

EPIKRÍZA: 11. 1. 2023 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: pokračovat v nastavené terapii.

### D+23 07:38:00 · RCP.Hlavicka

_bez textu (jen metadata)_

### D+23 12:00:00 · INP.ZaverecnaZprava

                     ZÁVĚREČNÁ ZPRÁVA
**************** [ Základní údaje o pobytu na útvaru ] ****************

Pacient:  KOPECKÝ Rudolf, RČ 570608/9675, 65 let  Zdr.poj.: 111 (VZP)
bytem:   [ADRESA]
hospitalizován od: 9. 1. 2023  do: 3. 2. 2023

Operační výkon: ANO

DG: C250 adenoCa hlavy pankreatu
                  Arteriální hypertenze
                  Diabetes mellitus 2. typu na PAD
                  Hyperlipoproteinémie
                  Benigní hyperplazie prostaty

PRŮBĚH HOSPITALIZACE:
 Pacient přijat plánovaně k operačnímu řešení. Dne 11. 1. 2023 provedena pylorus šetřící pankreatoduodenektomie, peroperačně bez komplikací. Pooperačně: 16. 1. 2023 respirační selhání při pneumonii, překlad na ORIM, UPV 8 dní, extubace, zpět na chirurgii. 19. 1. 2023 povrchová infekce rány, rozpuštění rány, ATB dle kultivace. Následně stav stabilizován, rána se hojí, dieta tolerována, mobilní.

OPERACE:
  Datum: 11. 1. 2023
  Název: Pancreatoduodenectomia - pylorus preserving

DOPORUČENÍ DALŠÍ PÉČE:
Kontrola u praktického lékaře do 3 dnů. Chirurgická kontrola v ambulanci 19. 2. 2023, kdy výsledek histologie a onkologické konzilium.
Medikace: LMWH profylaxe do 28 dnů od operace, Kreon k jídlu, PPI.
Dieta: šetřící, častěji menší porce
Rehabilitace: plně

Nemocný PROPUŠTĚN domů

***************** [ Ostatní údaje o pobytu na útvaru ] ****************
ANAMNÉZA:
RA: matka zemřela na ca prsu v 82 letech, otec zemřel v 76 letech, příčinu neví
OA: adenoCa hlavy pankreatu po neoadjuvantní CHT (FOLFIRINOX)
    Arteriální hypertenze
    Diabetes mellitus 2. typu na PAD
    Hyperlipoproteinémie
    Benigní hyperplazie prostaty
    Obezita
    St.p. COVID-19 bez nutnosti hospitalizace
Operace: 0
Úrazy: 0
FA: Amlodipin 5 mg 1-0-0, Metformin 850 mg 1-0-1, Atorvastatin 20 mg 0-0-1, Tamsulosin 0,4 mg 0-0-1
Abusus: kouří 10 cig./den, alkohol příležitostně
PSA: SD, dříve úřednice, žije sám
FF: nechutenství, úbytek hmotnosti 6 kg
PL: MUDr. Blanka Lukášová
Alergie: Algifen

VYŠETŘENÍ:
VÝSLEDKY BIOCHEMIE/HEMATOLOGIE:
CRP : Vst.(5) Výst.(18) Min.(5) Max.(324); Leu : Vst.(8,1) Výst.(8,5) Min.(6,3) Max.(18,2); HGB : Vst.(118) Výst.(108) Min.(99) Max.(142); Kreat : Vst.(73) Výst.(94) Min.(73) Max.(95); Bi-cel : Vst.(8) Výst.(16) Min.(6) Max.(31); AMS : Vst.(0,8) Výst.(0,9) Min.(0,3) Max.(3,9); Na : Vst.(140) Výst.(142) Min.(133) Max.(146); K : Vst.(4,6) Výst.(4,1) Min.(3,9) Max.(4,9); Urea : Vst.(3,1) Výst.(8,9) Min.(3,4) Max.(21,3); ALT : Vst.(1,3) Výst.(0,2) Min.(0,3) Max.(0,9); GGT : Vst.(5,2) Výst.(1,1) Min.(0,9) Max.(7,0); Albumin : Vst.(37,1) Výst.(26,1) Min.(25,3) Max.(38,4); PLT : Vst.(309) Výst.(370) Min.(165) Max.(468); INR : Vst.(1,1) Výst.(1,2) Min.(1,0) Max.(2,0); Glukóza : Vst.(5,3) Výst.(6,1) Min.(4,8) Max.(10,1)

Dne: 3. 2. 2023 10:08
MUDr. Jiří Vávra, Ph.D.     prof. MUDr. Drahomíra Horáková, Ph.D.      MUDr. Petr Horák
zástupce přednosty    ved. lékař    ošetřující lékař
