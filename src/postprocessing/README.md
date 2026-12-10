# Overtime premium post-processing

Deterministic post-processing of the overtime premium mentions extracted by LLM. No LLM call happens here: every step is regex, threshold or group logic, and the rules applied are documented in `MAJORATION_TREATMENT_DECISIONS.md` in this directory.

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
- `periode_decompte` — period of the rank/volume, replaced by the high-confidence value when one exists. Ambiguous rows stay `NaN`.
- `periode_decompte_statut` — `conserve`, `corrige`, `impute`, `ambigu` (or `aucune_mention`).
- `periode_decompte_source` — evidence used (`base`, `base_fin`, `rang`, `rang_fin`, `volume_hebdo`, `periode_seuil`, `citation_annuelle`, `volume_annuel`, `contingent_annuel`, `llm`) or the ambiguity reason (`sans_valeur`, `rang_copie`, `volume_non_traite`, `volume_hors_bande`, `trimestriel_non_confirme`, `rang_sous_15`, `basse_valeur`, `rang_hors_bande`, `bande_trimestrielle`, `conflit_base`, `copie_indeterminee`).

The LLM-provided columns are kept as is, except `periode_decompte` and the copied rank or volume values. When both bounds are equal, chain and wording rules decide which series is the copy and clear it; an unresolved copy keeps both series.

Ambiguous rows are the manual-review queue: filter on `periode_decompte_statut == "ambigu"` and use `periode_decompte_source` to see why no period was assigned.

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
