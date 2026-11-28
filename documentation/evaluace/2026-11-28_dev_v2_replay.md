# Evaluace dev v2 (replay) – Komplikace mezi řádky

28. 11. 2026 · sdílená verze: <https://claude.ai/artifact/MLHRSqj6zfsKZNDyHBdj34> · běh `runs/20261128_1234_dev_replay_v2`

Nová pravidla zvýšila na dev sadě accuracy z 0,72 na 0,96 a macro-F1 z 0,70 na 0,98, bez jediné přehlédnuté komplikace.

## Výsledek

Replay použil stejné odpovědi modelu jako běh v1 (50 dev případů, `gpt-oss-120b-local`, 5 běhů). Rozdíl tedy vznikl jen změnou kódu a pravidel.

| metrika | baseline | v1 | v2 |
| --- | --- | --- | --- |
| accuracy | 0,76 | 0,72 | **0,96** |
| macro-F1 | 0,82 | 0,70 | **0,98** |
| případy se stupněm | 100 % | 74 % | **98 %** |
| přehlédnuté komplikace | 0 | 0 | 0 |
| chyby o 2 a víc stupňů | 2 | 0 | 0 |
| F1 IIIa / IIIb / IVa | 0,77 / 1,00 / 1,00 | 0,00 / 0,33 / 0,80 | **1,00 / 1,00 / 1,00** |

Co se změnilo (zdůvodnění v `documentation/DECISIONS.md`):

1. **Pravidla `cdc_v2`:** pobyt na JIP se do stupně IV počítá jen s doloženým selháním orgánu. Jinak se zobrazí varování pro lékaře. Platí pro všech 18 labelů IV/V v trainu.
2. **Anestezie z citace:** „v LA“ nebo „V CA“ v citované větě doplní anestezii, kterou model nechal „unknown“. Nic se neodhaduje.
3. **Vždy prázdné dokumenty** (INP.HospZprava, RCP.Hlavicka, AMB.Karta, prázdné ve všech 500 případech) už nesnižují jistotu.
4. **Stejná léčba** citovaná z každé denní epikrízy se zobrazí jednou.

## Zbývající chyby a další kroky

Zbývají dvě chyby z 50:

- **SYN-0329** (bez komplikací → neurčeno): běhy se skutečně neshodují (2× bez, 2× II, 1× I). Abstence je tu správná.
- **SYN-0361** (I → II): biochemický únik s parenterální výživou. Je potřeba ověřit v textu, jestli má pravdu label, nebo model.

**Jistota je použitelná:** „high“ byla správně ve 29 z 30 případů, „medium“ v 19 z 19. Jediný „low“ je SYN-0329.

**Omezení:** dev sada má jen 50 případů a opravy vznikly z jejích chyb. Pravidla jsou ale zdůvodněná labely celého trainu a doslovným textem. Nezávislé číslo dá až test.

Další kroky:

1. Kontrolní replay se starými pravidly (`make eval-dev-replay NAME=check_v1 EVAL_ARGS="--config eval/configs/v1.yaml"`) musí dát čísla v1.
2. Rozhodnout SYN-0361 a zmrazit konfiguraci v `DECISIONS.md`.
3. Finální měření: `make baseline FINAL=1` a `make eval FINAL=1`.
