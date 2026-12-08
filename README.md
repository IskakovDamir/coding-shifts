# coding-shifts

A scan of the 53 countries of the WHO European Region for sudden shifts in how causes of death are recorded, built on [who-europe-mcp](https://github.com/IskakovDamir/who-europe-mcp) and the WHO Mortality Database.

- [METHOD.md](METHOD.md): the method, committed before any data were pulled.
- [REPORT.md](REPORT.md): the results, generated from the tables by `scripts/report.py`.
- `data/manifest.csv`: every stored server answer with its retrieval time and SHA-256. The answers themselves stay out of the repository under the WHO Mortality Database terms and are rebuilt by `scripts/pull_chapters.py`.
- `data/derived/chapter_shares.csv` and `data/derived/flags.csv`: the chapter shares for every country and ICD-10 year, and every flag with the numbers behind it.

## Reproduce

```bash
uv venv && uv pip install -e ".[test,figures]"
uv run pytest
uv run python scripts/pull_chapters.py   # about 20 minutes; downloads WHO's files through who-europe-mcp
uv run python scripts/scan.py            # stops if the validation case of METHOD.md fails
uv run python scripts/report.py
uv run python scripts/figures.py
```

## Licence

Code: MIT. The derived tables are computed from the WHO Mortality Database, whose terms ask users to cite WHO as the source.
