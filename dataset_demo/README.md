# dataset_demo – SMYŠLENÉ identity (jen pro ukázky)

Kopie 500 anonymizovaných případů z `dataset/synthetic/` doplněná o **vymyšlené** osobní údaje
(jména, rodná čísla, adresy, data operací 2022–2025, oddělení, lékaře). Nejsou to skuteční
pacienti ani lékaři; shoda se skutečnou osobou je náhodná. Klinický text a relativní časy D±N
jsou beze změny.

- `synthetic/` – XML ve stejném formátu jako `dataset/synthetic/`
- `identities.csv` – identita a tým každého případu (`;`, UTF-8)
- `staff.csv` – smyšlený personál
- `dataset_demo.json` – metadata generování (`_synthetic: true`, seed, období)

Generuje `make demo-dataset` (`scripts/make_demo_dataset.py`), do FHIR/IRIS `make build-demo`
a `make load-demo`. Podrobnosti: `documentation/demo_dataset.md`.
