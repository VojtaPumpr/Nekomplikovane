# LLM modul `cdc_harness` – jak funguje a jak ho ladit

Kód: `backend/cdc_harness/`, konfigurace `backend/config.yaml`, prompty `backend/prompts/`, pravidla `backend/rules/cdc_v1.yaml`.
Specifikace: `documentation/plan_implementace/zadani_llm_technicke.md` + změny v `zadani_cely_projekt.md` kap. 6.

## Princip

**LLM čte text a vytahuje události s doslovnými citacemi. Pozice citací počítá harness, stupeň Clavien–Dindo počítají deterministická pravidla.** LLM nikdy nevrací offsety ani výsledný stupeň pacienta.

```
FHIR Bundle (parser kolegy)            backend/cdc_harness
  DocumentReference, DiagnosticReport,   case.py          case_from_bundle – texty BEZ ZMĚN (ověřeno na 500 případech)
  AllergyIntolerance, MedicationRequest  prep/segment.py  0 okno případu, řazení, segmentace D01:L1…, mapa offsetů, zkrácení
  Encounter, Procedure, Condition        fewshot/         1 few-shot (index jen z train, výběr po třídách, bez úniku)
                                         extract/         2 LLM extrakce × N běhů, validace Pydantic, retry s chybou
                                         citations/       3 ověření citací: exact → normalized → fuzzy (±1 řádek)
                                         rules/           4 pravidla CDC → množina kandidátů
                                         aggregate/       5 párování komplikací mezi běhy, support, jistota, hlasování, varování
                                         medication/      farmakoterapie: eRecept (deterministicky) + LLM z textu, ATB/… podle ATC
                                         pipeline.py      celý běh → AnalysisResult (JSON, kap. 10.1 + 6.7)
                                         fhir_out.py      6 FHIR: Observation, Condition, Device, Provenance, MedicationStatement…
```

Jediné místo, které volá LLM, je `llm_client.py` (OpenAI-kompatibilní `/chat/completions`). Přechod na lokální model (vLLM, Ollama, llama.cpp) = změna `server_type`, `LLM_BASE_URL`, `LLM_MODEL` – ne kódu. Embeddingy pro few-shot se počítají vždy lokálně (`sentence-transformers`, model `intfloat/multilingual-e5-large`).

## Klíčové vlastnosti

| Vlastnost | Jak je zajištěna | Test |
|---|---|---|
| Citace ukazuje přesně do originálu | `content[start:end] == quote` – harness hledá citaci jen v uvedeném řádku (±1), nikdy neupravuje text | `tests/integration/test_pipeline_syn1.py::test_every_citation_points_to_original_text`, API test zvýraznění |
| Halucinace se nezapočítají | léčba bez ověřené citace nevstupuje do stupně, komplikace bez ověřené citace se vyřadí (`CITATION_NOT_FOUND`) | fixture běh 6 (SYN-0001) |
| Nevalidní výstup modelu | Pydantic validace, retry s popisem chyby, pak `INVALID_LLM_OUTPUT` | fixture běh 7, `test_llm_client.py` |
| Žádný běh validní | analýza selže (nikdy „Bez komplikací“) | `test_rerun_analysis` |
| Jistota komplikace | `support` = podíl běhů, `certain` při support ≥ 0,8, ověřených citacích a jednoznačném stupni | `test_complication_d5` |
| Perioperační události | samostatné pole `intraoperative`, do stupně nevstupují | `test_intraoperative` |
| Few-shot bez úniku | index jen z train splitu, aktuální případ vyloučen | `cdc index-train`, `FewShotRetriever` |

## Příkazy (`cd backend`, nebo z kořene přes `make`)

```
python -m cdc_harness labels-stats                  # rozložení tříd po splitech
python -m cdc_harness make-splits [--force]          # dataset/splits.csv (už vytvořeno)
python -m cdc_harness index-train                    # few-shot index (stáhne e5 model; --fake-embedder pro test)
python -m cdc_harness classify --case SYN-0001 [--mode fast]
python -m cdc_harness baseline --split test --out runs/baseline_test
python -m cdc_harness eval --split test --baseline runs/baseline_test --out runs/eval_test
python -m cdc_harness ablation --split test --baseline runs/baseline_test   # full / bez few-shot / N=1
python -m cdc_harness predict --dataset-dir /cesta/k/unseen                 # predikce bez labelů
python -m cdc_harness record-fixtures --case SYN-0001                      # uloží skutečné odpovědi do tests/fixtures/llm_recorded
```

Všechny příkazy, které volají LLM, potřebují `LLM_API_KEY` (v `.env` nebo prostředí). Bez klíče lze vše vyzkoušet s `--fake-llm tests/fixtures/llm` (případy bez fixtures → prázdná extrakce).

Výstupy `eval`: `metrics.json`, `predictions.csv`, `confusion_matrix.csv/.png`, `report.md` (srovnání s baseline a předchozím během, kalibrace jistoty, přesnost podle jistoty komplikací, validita citací, tokeny), `results/<case>.json`, kopie konfigurace, promptů a pravidel.

## Doporučený postup ladění (kap. 14.4)

1. `make splits` (hotovo), `make index-train`.
2. `make baseline` a `make eval` na **test** – první srovnání.
3. `cdc eval --split train` → `predictions.csv` filtrovat na chyby, číst `results/<case>.json` (citace, varování, běhy).
4. Upravit **novou verzi** promptu (`prompts/extract_v2.md`) nebo pravidel (`rules/cdc_v2.yaml`) a nastavit je v `config.yaml` (verze se propisuje do výsledku i FHIR `Device`).
5. Znovu train, pak kontrola na test (`--previous runs/…` pro srovnání v `report.md`). Na test **neladit jednotlivé případy**.
6. Kalibrovat prahy `confidence.high/medium` a `complications.certain_support` na test splitu.

Otevřené body k ověření se skutečným modelem: chování `bedside_procedure`, anestezie u endoskopie/drenáží (`anesthesia_unknown_overrides`), počet orgánů u JIP, zda model dodržuje „co není komplikace“.

## Konfigurace (výběr)

```yaml
llm:  { server_type: litellm, base_url: https://litellm.hpc.cuni.cz/v1, model: gpt-oss-120b-local, temperature: 0.7, max_retries: 2 }
runs: { n: 5, fast_mode_n: 1, workers: 4 }
few_shot: { enabled: true, per_class: [IIIa, IIIb, IVa, IVb], top_k_overall: 2, max_examples: 6 }
citations: { fuzzy_threshold: 90, neighbor_lines: 1 }
complications: { match_day_tolerance: 1, match_text_threshold: 80, certain_support: 0.8, min_support: 0.4 }
confidence: { high: 0.85, medium: 0.6, critical_penalty: 0.8, warning_penalty: 0.9 }
```

Vlastní YAML lze přidat přes `--config muj.yaml` (sloučí se s výchozím).

## Testovací data

- `backend/tests/fixtures/SYN-0001.bundle.json` – výstup parseru kolegy pro SYN-0001.
- `backend/tests/fixtures/llm/SYN-0001/` – **ručně vytvořené (syntetické)** odpovědi LLM (`"_synthetic": true`): 7 běhů extrakce (4× komplikace D+5, 1× chybí, 1× s vymyšlenou citací, 1× nevalidní JSON, + normalizovaná/fuzzy citace a posunutý den), farmakoterapie, baseline, souhrn dne.
- `backend/tests/fixtures/llm_demo/` – syntetické odpovědi pro demo (generátor `scripts/make_demo_fixtures.py`; obsah psaný ručně, skript jen dohledá ID řádků).

Žádná z těchto odpovědí není skutečný výstup modelu. Skutečné odpovědi ukládá `cdc record-fixtures` do `tests/fixtures/llm_recorded/`.
