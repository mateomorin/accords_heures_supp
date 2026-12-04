# Overtime premium post-processing

Deterministic post-processing of the overtime premium mentions extracted by LLM. No LLM call happens here: every step is regex, threshold or group logic, and the rules applied are documented in `MAJORATION_TREATMENT_DECISIONS.md` at the repository root.

## Input

```text
s3://mateomorin/legifrance/extraction/majoration/year=<year>/shards/*.parquet
```

One input row describes one extracted document, with a `mentions` list. Rows flagged with an extraction error are dropped.

## Output

```text
s3://mateomorin/legifrance/extraction/majoration-treated/year=<year>/majorations.parquet
```

One row per mention tier. Documents where the extraction found no mention at all are kept with `nature = "aucune_mention"`, so they are not confused with failed extractions. Derived columns:

- `periode_seuil` — period of the triggering threshold, rebuilt from `seuil_declenchement` (edge cases: `contingent_annuel`, `semestriel`, `a_reclasser_manuellement`).

The LLM-provided columns are kept as is, including `periode_decompte`.

## Usage

Statistics only, no S3 write (default):

```bash
uv run src/postprocessing/main.py --years 2018
```

Export a year to S3:

```bash
uv run src/postprocessing/main.py --years 2018 --write
```

Useful options:

```text
--years     years to process (default: 2018)
--write     export to S3 instead of only printing statistics
```

## Files

- `config.py` — S3 filesystem and input/output locations
- `process_majorations.py` — cleaning pipeline and descriptive statistics
- `main.py` — command line entry point
