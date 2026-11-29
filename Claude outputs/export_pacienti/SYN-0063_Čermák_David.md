# David Čermák (SYN-0063)

_Smyšlená demo osoba (dataset_demo); klinický text je syntetický._

## Pacient

- **Jméno:** David Čermák
- **Pohlaví:** muž
- **Datum narození:** 1940-01-16
- **Věk při operaci:** 84
- **Rodné číslo:** 400116/605
- **Adresa:** Pražská 42, 678 01 Blansko
- **Telefon:** +420 701 197 028
- **Pojišťovna:** 207 OZP
- **Číslo chorobopisu:** 2462170
- **Praktický lékař:** MUDr. Zdeněk Lukáš

## Hospitalizace

- **Oddělení:** Oddělení hepatopankreatobiliární chirurgie
- **Datum operace:** 2024-10-02
- **Přijetí:** D-1 08:00:00 (D = den operace)
- **Poslední záznam v dokumentaci:** D+21 08:59:00
- **Operace:** D+0 08:15:00 – D+0 14:00:00
- **Operatér:** MUDr. Ladislav Šťastný
- **Asistent 1:** MUDr. Jitka Králová, Ph.D.
- **Asistent 2:** MUDr. Libuše Fialová
- **Anesteziolog:** MUDr. Tomáš Kříž
- **Ošetřující lékař:** MUDr. Simona Skálová
- **Vedoucí lékař:** prof. MUDr. Michal Procházka, Ph.D.
- **Zástupce přednosty:** MUDr. Jitka Králová, Ph.D.

## Diagnózy

- C250 – C250
- C250 – ZN - hlava slinivky břišní [caput pancreatis]

## Alergie

- neguje

## Měření

| Den | Co | Hodnota |
|---|---|---|
| D-1 09:58:00 | Vyska | 174.0 |
| D-1 09:58:00 | Vaha | 87.0 |
| D-1 09:58:00 | Teplota | 36.5 |
| D-1 09:58:00 | Tep | 64.0 |
| D-1 09:58:00 | Systolicky | 138.0 |
| D-1 09:58:00 | Diastolicky | 70.0 |
| D-1 09:58:00 | Dechu | 12.0 |
| D+0 14:20:00 | Tep | 92.0 |
| D+0 14:20:00 | Systolicky | 83.0 |
| D+0 14:20:00 | Diastolicky | 62.0 |

## Léky (eRecept)

- CLEXANE (B01AB05), 0-0-1 s.c. – D+11 07:58:00
- CONTROLOC 40MG (A02BC02), 1-0-0 – D+11 07:58:00

## Analýza komplikací (AI)

- **Stupeň Clavien–Dindo:** II (kandidáti: II)
- **Jistota:** medium (shoda běhů 0.8, platné běhy 5/5)
- **Stav:** preliminary; revize lékařem: žádná v exportu
- **Model:** gpt-oss-120b-local, prompt extract_v2, pravidla cdc_v2, few-shot: SYN-0062, SYN-0475, SYN-0405, SYN-0312, SYN-0101, SYN-0403
- **Vytvořeno:** 2026-11-29T01:17:43Z

### C1: postoperační anémie vyžadující transfuzi

- Stupeň: II · certain · podpora 0.8 · den nástupu D+2
- Léčba: transfusion – transfuze erymasy (anestezie: not_applicable, ověřeno: True)
  - > „Po transfuzi Hb 71 g/l, stabilní, bez známek krvácení.“ — INP.Epikriza, D+2 05:29

### C2: hypokalémie a hypomagnezémie, substituce elektrolytů

- Stupeň: I · certain · podpora 1.0 · den nástupu D+3
- Léčba: grade1_drug – substituce KCl i.v. a Mg (anestezie: not_applicable, ověřeno: True)
  - > „Laboratorně hypokalémie 2,9 mmol/l a hypomagnezémie, zahájena substituce KCl i.v. a Mg.“ — INP.Epikriza, D+3 05:05
  - > „Ionty se upravují, K 2,9 mmol/l, pokračuje substituce p.o.“ — INP.Epikriza, D+4 05:23

### Perioperačně

- „peroperačně bez komplikací“

### Varování

- [info] V okně případu je 4 dokumentů bez textu (např. INP.HospZprava, RCP.Hlavicka).
- [warning] Běhy modelu se neshodují ve stupni: II: 4, I: 1
- [info] Závěrečná zpráva uvádí průběh bez komplikací, v průběhu hospitalizace nalezena komplikace C1, C2.

### Farmakoterapie (z analýzy)

| Lék | Dávka | Fáze | Kategorie | Zdroj | Den |
|---|---|---|---|---|---|
| CLEXANE | 0-0-1 s.c. | discharge | anticoagulant | eRecept | 11 |
| CONTROLOC 40MG | 1-0-0 | discharge | other | eRecept | 11 |
| Concor | 5 mg 1-0-0 | preoperative | other | text | -1 |
| ASA | 100 mg 1-0-0 | preoperative | antiplatelet | text | -1 |
| Sertralin | 50 mg 1-0-0 | preoperative | other | text | -1 |
| LMWH |  | preoperative | anticoagulant | text | -1 |
| cefazolin | 2 g i.v. | perioperative | antibiotic | text | 0 |
| LMWH |  | postoperative | anticoagulant | text | 0 |
| somatostatin |  | postoperative | other | text | 0 |
| KCl |  | postoperative | other | text | 3 |
| Mg |  | postoperative | other | text | 3 |
| LMWH |  | discharge | anticoagulant | text | 11 |
| Kreon |  | discharge | other | text | 11 |
| PPI |  | discharge | other | text | 11 |

## Dokumentace

### D-194 11:42:00 · AMB.Karta

_bez textu (jen metadata)_

### D-186 08:18:00 · AMB.Karta

_bez textu (jen metadata)_

### D-122 10:22:00 · AMB.Karta

_bez textu (jen metadata)_

### D-100 13:56:00 · AMB.Karta

_bez textu (jen metadata)_

### D-94 11:47:00 · AMB.Karta

_bez textu (jen metadata)_

### D-81 12:01:00 · AMB.Karta

_bez textu (jen metadata)_

### D-38 14:14:00 · AMB.Karta

_bez textu (jen metadata)_

### D-35 09:50:00 · AMB.Karta

_bez textu (jen metadata)_

### D-26 14:30:00 · AMB.Zaznam

Zápis z multioborové komise 6. 9. 2024
Pacient 84 let, adenoCa hlavy pankreatu. 
CT: ložisko 39 mm, kontakt s VMS do 90°, resekabilní, drobné uzliny v okolí, nespecifické.
CA 19-9: 791 kU/l
Závěr komise: indikována pylorus šetřící pankreatoduodenektomie, operabilita dle anesteziologa.
Přítomni: chirurgie MUDr. Ladislav Šťastný, onkologie MUDr. Marek Odehnal, radiologie MUDr. Dagmar Ševčíková, gastroenterologie MUDr. Jakub Machala

### D-1 08:10:00 · INP.HospZprava

_bez textu (jen metadata)_

### D-1 09:50:00 · AMB.Zaznam

Počátek vyšetření: 1. 10. 2024 09:18
Pacient s adenoCa hlavy pankreatu přichází plánovaně k pylorus šetřící pankreatoduodenektomie.
Dle CT resekabilní nález.
OA: Arteriální hypertenze, ICHS, st.p. PCI, Depresivní porucha
Bez známek akutní infekce. Poukaz na bandáže vydán. Přijat na lůžkové oddělení.

### D-1 09:56:00 · PAC.Anamneza

Základní anamnéza:
RA: otec zemřel v 84 letech, příčinu neví
OA: adenoCa hlavy pankreatu
    Arteriální hypertenze
    ICHS, st.p. PCI
    Depresivní porucha
Operace: st.p. LCHCE
Úrazy: fr. předloktí v dětství
FA: Concor 5 mg 1-0-0, ASA 100 mg 1-0-0, Sertralin 50 mg 1-0-0
Abusus: bývalý kuřák, alkohol příležitostně
PSA: SD, dříve zemědělec, žije s rodinou
FF: nechutenství, úbytek hmotnosti 11 kg
PL: MUDr. Zdeněk Lukáš

### D-1 09:56:00 · PAC.Anamneza

RA: otec zemřel v 84 letech, příčinu neví
OA: adenoCa hlavy pankreatu
    Arteriální hypertenze
    ICHS, st.p. PCI
    Depresivní porucha
Operace: st.p. LCHCE
Úrazy: fr. předloktí v dětství
FA: Concor 5 mg 1-0-0, ASA 100 mg 1-0-0, Sertralin 50 mg 1-0-0
Abusus: bývalý kuřák, alkohol příležitostně
PSA: SD, dříve zemědělec, žije s rodinou
FF: nechutenství, úbytek hmotnosti 11 kg
PL: MUDr. Zdeněk Lukáš

### D-1 09:58:00 · INP.PrijmaciZprava

Váha: 87 kg   TK: 138/70 mmHg   Tep: 64/min   Teplota: 36,5 °C
Výška: 174 cm   BMI: 28,7   Poč. dechů: 12 za min.

Při vědomí, orientován, spolupracuje, kůže bez ikteru, bez cyanózy, eupnoický.
Hlava a krk: zornice izokorické, jazyk vlhký, štítná žláza nezvětšena, uzliny nehmatné.
Hrudník: dýchání sklípkové bilat. čisté, AS pravidelná, ozvy ohraničené.
Břicho: měkké, prohmatné, nebolestivé, játra v oblouku, peristaltika přítomna, jizva po LCHCE klidná.
DKK: bez otoků, bez známek TEN, pulzace hmatné.

MUDr. Simona Skálová

### D-1 12:50:00 · AMB.Zaznam

Počátek vyšetření: 1. 10. 2024 11:34
Předoperační anesteziologické vyšetření před plánovanou pylorus šetřící pankreatoduodenektomie.
OA: Arteriální hypertenze, ICHS, st.p. PCI, Depresivní porucha
FA: Concor 5 mg 1-0-0, ASA 100 mg 1-0-0, Sertralin 50 mg 1-0-0
Alergie: neguje
Váha: 87 kg  Výška: 174 cm  BMI: 28,7
Lab.: KO lehká anemie, koagulace v normě, bilirubin 8 µmol/l, kreatinin 112 µmol/l
EKG: SR, bez akutních změn
ASA: 3   Mallampati: 3
Plán: CA + epidurální katetr Th8-10, CVK, invazivní monitorace TK.
Pacient poučen, informovaný souhlas podepsán.
Premedikace: chron. medikace, večer před výkonem LMWH, ráno bandáže DKK.

### D+0 07:06:00 · INP.Epikriza

EPIKRÍZA: 2. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Přivezen z COS po pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu, peroperačně bez komplikací, krevní ztráta 300 ml. Plánovaně předán na ORIM k monitoraci v časném pooperačním období vzhledem k věku a komorbiditám. Vzbuzen, spontánně ventiluje, oběhově stabilní, z drénů minimální odpady, NGS in situ, diuréza přiměřená.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: ORIM. Plán: Analgezie epidurálním katetrem, LMWH, preventivní dávka somatostatinu.

### D+0 12:00:00 · OPE.Protokol

                       O P E R A Č N Í   P R O T O K O L

Příjmení a jméno pacienta      : ČERMÁK David
              Rodné číslo      : 400116/605
              Číslo chorobopisu: 2462170

   Operatér    : MUDr. Ladislav Šťastný
1. asistent    : MUDr. Jitka Králová, Ph.D.
2. asistent    : MUDr. Libuše Fialová

Sestra 1       : Bc. Věra Veselá
Sestra 2       : Bc. Alena Pokorná

Anesteziolog   : MUDr. Tomáš Kříž
Anest. sestra  : Vlasta Malá

Operační diagnóza : C250  adenoCa hlavy pankreatu

Název operace :
Pancreatoduodenectomia - pylorus preserving

Druh operace: aseptická
Typ operace : plánovaná
Poloha pac. : na zádech
Krev. ztráta: 300 ml
_________________________________________________________________________
Operační nález:
V celkové anestezii bisubkostální laparotomie. Dutina břišní bez ascitu, bez známek generalizace. Ve shodě s předoperačním CT nalezena rezistence v hlavě pankreatu.

Velikost tumoru (mm): 39x36x29
Infiltrace duodena (A/N): N
Infiltrace VMS/VP (A/N): A
Infiltrace AMS (A/N): N
Vzdálené meta (A/N): N
Charakter pankreatu: tuhý
Průměr Wirsungu (mm): 7

Resekční fáze:
Kocherův manévr, preparace hepatoduodenálního ligamenta, cholecystektomie. Transekce duodena za pylorem staplerem, transekce pankreatu v oblasti krčku harmonickým skalpelem. Resekční linie pankreatu a choledochu ad kryo - bez malignity. Resekce proc. uncinatus od AMS, lymfadenektomie.

Rekonstrukční fáze:
Rekonstrukce: pankreatojejunoanastomóza (PJA) duct-to-mucosa, hepatikojejunoanastomóza jednotlivými stehy PDS 5/0, duodenojejunoanastomóza antekolicky. Zavedena NJS k časné enterální výživě. Drény: 2x k anastomózám.
ATB profylaxe: cefazolin 2 g i.v. při úvodu, opakováno po 4 h.
Operační materiál souhlasí. Sutura laparotomie po vrstvách, kůže stehy.

Histologie: 1 - resekát, 2 - resekční linie pankreatu, 3 - uzliny

Celková délka operace   :  345 min.
_________________________________________________________________________
Výkony a léčiva:
0  51334     HEMIPANKREATODUODENEKTOMIE (WHIPPLE)                1.00


### D+0 14:00:00 · INP.HospZprava

_bez textu (jen metadata)_

### D+0 14:20:00 · INP.PrijmaciZprava

Příjem na ORIM 2. 10. 2024: plánovaná monitorace po pylorus šetřící pankreatoduodenektomie, spontánní ventilace, oběhově stabilní, bez podpory.

### D+2 05:29:00 · INP.Epikriza

EPIKRÍZA: 4. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. bez větších změn. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho měkké, klidné, peristaltika přítomna, rána klidná.
BT 2387/1193, diuréza 1299 ml, z drénů 92 a 102 ml serózní sekrece.
Po transfuzi Hb 71 g/l, stabilní, bez známek krvácení.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: JIP. Plán: mobilizace, RHB, postupná perorální zátěž.

### D+2 11:30:00 · INP.HospZprava

_bez textu (jen metadata)_

### D+3 05:05:00 · INP.Epikriza

EPIKRÍZA: 5. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. udává bolesti břicha. Obj.: febrilní, oběhově stabilní, dýchání čisté bilat., břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána bez sekrece.
BT 2988/2430, diuréza 1096 ml, z drénů 20 a 11 ml serózní sekrece.
Po transfuzi Hb 88 g/l, stabilní, bez známek krvácení.
Laboratorně hypokalémie 2,9 mmol/l a hypomagnezémie, zahájena substituce KCl i.v. a Mg.
Pacient udává nauzeu, bez zvracení, bez nutnosti terapie.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: překlad na standardní oddělení.

### D+4 05:23:00 · INP.Epikriza

EPIKRÍZA: 6. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. cítí se slabší. Obj.: febrilní, oběhově stabilní, dýchání bazálně oslabené, břicho mírně meteoristické, peristaltika přítomna, rána hojí se.
BT 2789/2509, diuréza 1484 ml, z drénů 141 a 115 ml serózní sekrece.
Hb stabilní.
Ionty se upravují, K 2,9 mmol/l, pokračuje substituce p.o.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: nadále sledování, RHB.

### D+4 10:29:00 · LAB.Metoda

Odebráno: 3. 10. 2024 09:45
Materiál: hemokultura
Kultivace: po 5 dnech negativní
--------------------------------------------------------------------------

### D+4 13:25:00 · RIS.Nalez · MUDr. Václav Kunc

CT břicha s k.l.

Stav po resekci pankreatu, anastomózy bez známek úniku kontrastní látky, bez organizovaných kolekcí, drobné množství volné tekutiny pooperačně.

Závěr: bez známek komplikace.

MUDr. Renata Bednářová

### D+5 05:39:00 · INP.Epikriza

EPIKRÍZA: 7. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. cítí se dobře, bolesti mírné. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho měkké, citlivé v okolí rány, peristaltika přítomna, rána klidná.
BT 3263/2940, diuréza 1130 ml.
Iontogram v normě, substituce ukončena.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: nadále sledování, RHB.

### D+6 07:07:00 · INP.Epikriza

EPIKRÍZA: 8. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho měkké, klidné, peristaltika přítomna, rána klidná.
BT 2545/1299, diuréza 2370 ml.
Lab.: CRP 30, leu 11,9, Hb 125, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: kašovitá dieta, kontrola glykemií.

### D+6 13:59:00 · AMB.Zaznam

Klinicko-farmaceutická péče
Provedena kontrola farmakoterapie.
Doporučuji při renální funkci upravit dávku LMWH.
S pozdravem
PharmDr.

### D+7 06:30:00 · INP.Epikriza

EPIKRÍZA: 9. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. bolesti v ráně tlumené analgetiky. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho mírně meteoristické, peristaltika přítomna, rána hojí se.
BT 1971/2071, diuréza 2106 ml.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: terapie beze změn.

### D+8 07:20:00 · INP.Epikriza

EPIKRÍZA: 10. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. zcela bez potíží. Obj.: afebrilní, oběhově stabilní, dýchání bazálně oslabené, břicho měkké, klidné, peristaltika přítomna, rána klidná.
BT 2788/2219, diuréza 1837 ml.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: terapie beze změn.

### D+9 07:49:00 · INP.Epikriza

EPIKRÍZA: 11. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. cítí se dobře, bolesti mírné. Obj.: afebrilní, oběhově stabilní, dýchání sklípkové čisté, břicho mírně meteoristické, peristaltika přítomna, rána bez sekrece.
BT 3092/1290, diuréza 992 ml.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: nadále sledování, RHB.

### D+10 05:15:00 · INP.Epikriza

EPIKRÍZA: 12. 10. 2024
Zákl. dg:C250  ZN - hlava slinivky břišní [caput pancreatis]

Dg. souhrn:
Arteriální hypertenze
ICHS, st.p. PCI
Depresivní porucha
St.p. LCHCE

Epikríza:
Subj. bolesti v ráně tlumené analgetiky. Obj.: afebrilní, oběhově stabilní, dýchání čisté bilat., břicho mírně meteoristické, peristaltika přítomna, rána bez sekrece.
BT 1895/2929, diuréza 1583 ml.
Lab.: CRP 78, leu 9,2, Hb 100, vnitřní prostředí kompenzované.

EPIKRÍZA: 2. 10. 2024 pylorus šetřící pankreatoduodenektomie pro adenoCa hlavy pankreatu. Pobyt: standardní oddělení. Plán: mobilizace, RHB, postupná perorální zátěž.

### D+11 07:58:00 · RCP.Hlavicka

_bez textu (jen metadata)_

### D+11 12:00:00 · INP.ZaverecnaZprava

                     ZÁVĚREČNÁ ZPRÁVA
**************** [ Základní údaje o pobytu na útvaru ] ****************

Pacient:  ČERMÁK David, RČ 400116/605, 84 let  Zdr.poj.: 207 (OZP)
bytem:   [ADRESA]
hospitalizován od: 1. 10. 2024  do: 13. 10. 2024

Operační výkon: ANO

DG: C250 adenoCa hlavy pankreatu
                  Arteriální hypertenze
                  ICHS, st.p. PCI
                  Depresivní porucha

PRŮBĚH HOSPITALIZACE:
 Pacient přijat plánovaně k operačnímu řešení. Dne 2. 10. 2024 provedena pylorus šetřící pankreatoduodenektomie, peroperačně bez komplikací. Časné pooperační období na ORIM k monitoraci, bez komplikací, 4. 10. 2024 zpět na JIP. Pooperačně: 3. 10. 2024 anemizace bez zdroje krvácení, podány 2 TU erymasy. 5. 10. 2024 hypokalémie, substituce iontů. Následně stav stabilizován, rána klidná, dieta tolerována, mobilní.

OPERACE:
  Datum: 2. 10. 2024
  Název: Pancreatoduodenectomia - pylorus preserving

DOPORUČENÍ DALŠÍ PÉČE:
Kontrola u praktického lékaře do 3 dnů. Chirurgická kontrola v ambulanci 28. 10. 2024, kdy výsledek histologie a onkologické konzilium.
Medikace: LMWH profylaxe do 28 dnů od operace, Kreon k jídlu, PPI.
Dieta: šetřící
Rehabilitace: plně

Nemocný PROPUŠTĚN domů

***************** [ Ostatní údaje o pobytu na útvaru ] ****************
ANAMNÉZA:
RA: otec zemřel v 84 letech, příčinu neví
OA: adenoCa hlavy pankreatu
    Arteriální hypertenze
    ICHS, st.p. PCI
    Depresivní porucha
Operace: st.p. LCHCE
Úrazy: bez závažnějších
FA: Concor 5 mg 1-0-0, ASA 100 mg 1-0-0, Sertralin 50 mg 1-0-0
Abusus: bývalý kuřák, alkohol příležitostně
PSA: SD, dříve zemědělec, žije s rodinou
FF: váhový úbytek 2 kg za 5 měsíce
PL: MUDr. Zdeněk Lukáš
Alergie: neguje

VYŠETŘENÍ:
VÝSLEDKY BIOCHEMIE/HEMATOLOGIE:
CRP : Vst.(6) Výst.(53) Min.(1) Max.(188); Leu : Vst.(7,3) Výst.(6,9) Min.(6,7) Max.(26,0); HGB : Vst.(135) Výst.(96) Min.(82) Max.(127); Kreat : Vst.(86) Výst.(108) Min.(65) Max.(89); Bi-cel : Vst.(8) Výst.(7) Min.(5) Max.(66); AMS : Vst.(0,9) Výst.(0,9) Min.(0,4) Max.(2,6); Na : Vst.(135) Výst.(145) Min.(136) Max.(142); K : Vst.(4,2) Výst.(4,3) Min.(3,5) Max.(5,0); Urea : Vst.(3,4) Výst.(6,8) Min.(3,0) Max.(7,7); ALT : Vst.(2,4) Výst.(0,7) Min.(0,3) Max.(2,6); GGT : Vst.(1,4) Výst.(3,1) Min.(1,0) Max.(12,7); Albumin : Vst.(42,2) Výst.(31,8) Min.(27,7) Max.(38,3); PLT : Vst.(293) Výst.(259) Min.(115) Max.(433); INR : Vst.(1,0) Výst.(1,0) Min.(1,0) Max.(1,4); Glukóza : Vst.(5,6) Výst.(8,4) Min.(4,4) Max.(13,0)

Dne: 13. 10. 2024 9:42
MUDr. Jitka Králová, Ph.D.     prof. MUDr. Michal Procházka, Ph.D.      MUDr. Simona Skálová
zástupce přednosty    ved. lékař    ošetřující lékař

### D+21 08:59:00 · AMB.Zaznam

Počátek vyšetření: 23. 10. 2024 08:10
Kontrola po pylorus šetřící pankreatoduodenektomie 2. 10. 2024.
subj.: bez obtíží
obj.: břicho klidné, rána hojí se, spodina čistá.
Histologie: duktální adenokarcinom pT2 pN1, R0.
Dop.: onkologické konzilium, další kontrola za měsíc.
