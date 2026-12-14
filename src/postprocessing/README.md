# Overtime premium post-processing

Post-processing of the overtime premium mentions extracted by LLM. Every step is regex, threshold or group logic, except the final RCC step, which asks the LLM to decide whether a mention that speaks of a compensatory rest (RCC / COR / recuperation) compensates overtime in rest time only or references a monetary premium. The rules applied are documented in `MAJORATION_TREATMENT_DECISIONS.md` in this directory.

## Input

```text
s3://mateomorin/legifrance/extraction/majoration/year=<year>/shards/*.parquet
```

One input row describes one extracted document, with a `mentions` list. Rows flagged with an extraction error are dropped.

## Output

```text
s3://mateomorin/legifrance/extraction/majoration-treated/year=<year>/majorations.parquet
```

One row per mention tier. Documents where the extraction found no mention at all — or whose mentions were all RCC in natura (dropped by the final step) — are kept with `nature = "aucune_mention"`, so they are not confused with failed extractions. Derived columns:

- `periode_seuil` — period of the triggering threshold, rebuilt from `seuil_declenchement` (edge cases: `contingent_annuel`, `semestriel`, `a_reclasser_manuellement`).
- `periode_decompte` — period of the rank/volume, replaced by the high-confidence value when one exists. Ambiguous rows stay `NaN`.
- `periode_decompte_statut` — `conserve`, `corrige`, `impute`, `ambigu` (re-reading queue), `sans_valeur` (no rank or volume value, not re-readable) or `aucune_mention`.
- `periode_decompte_source` — evidence used (`base`, `base_fin`, `rang`, `rang_fin`, `volume_hebdo`, `periode_seuil`, `citation_annuelle`, `volume_annuel`, `contingent_annuel`, `llm`) or the ambiguity reason (`sans_valeur`, `rang_copie`, `volume_non_traite`, `volume_hors_bande`, `trimestriel_non_confirme`, `rang_sous_15`, `basse_valeur`, `rang_hors_bande`, `bande_trimestrielle`, `conflit_base`, `copie_indeterminee`).
- `rcc_compensation_mode` — for the mentions that speak of a compensatory rest, the LLM decision: `pecuniaire` or `dual_substitution` (both kept). Mentions decided `in_natura` are dropped, unless they are the only mentions of their reference: the document is then kept with `nature = "aucune_mention"`.

The LLM-provided columns are kept as is, except `periode_decompte` and the copied rank or volume values. When both bounds are equal, chain and wording rules decide which series is the copy and clear it; an unresolved copy keeps both series.

Ambiguous rows are the manual-review queue: filter on `periode_decompte_statut == "ambigu"` and use `periode_decompte_source` to see why no period was assigned. Rows with `periode_decompte_statut == "sans_valeur"` carry no rank or volume value: they cannot be assigned a period and are out of the queue.

The RCC step requires `LLM_API_URL`, `LLM_API_KEY` and `MLFLOW_TRACKING_URI` (see `.env.example`; the model defaults to `qwen4-35b-moe` and can be overridden with `LLM_MODEL`). The model is not deterministic at temperature 0, so each batch is decided in three independent passes and the majority vote is kept (a full tie or a single valid vote keeps the mention, untagged). Its decisions are cached on S3 under `s3://mateomorin/legifrance/extraction/majoration/post_processing/llm_cache/year=<year>/rcc_decisions.parquet`: the cache is read on every run and written only with `--write`.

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

- `config.py` — S3 filesystem, input/output locations and LLM settings
- `process_majorations.py` — cleaning pipeline and descriptive statistics
- `rcc_decision.py` — LLM decision of the RCC mentions (candidates, batches of ten, S3 cache, drop)
- `prompts/rcc_decision/` — system and user prompts of the RCC decision
- `main.py` — command line entry point
