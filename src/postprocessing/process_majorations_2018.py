#!/usr/bin/env python3
"""
Post-process the 2018 overtime premium extraction.

Reproduces the initial cleaning from notebooks/process_majorations.ipynb up to the
period normalisation of the triggering threshold. The dataset is written locally only.
"""

from pathlib import Path

import numpy as np
import pandas as pd
import s3fs

YEAR = 2018
SHARD_PATH = f"s3://mateomorin/legifrance/extraction/majoration/year={YEAR}/shards/"
OUTPUT_DIR = Path("temp/majoration_2018")

INFORMATIVE_COLS = [
    "rang_debut",
    "rang_fin",
    "volume_heures_debut",
    "volume_heures_fin",
    "taux_valeur",
]

PATTERN_DAY_OFF = (
    r"(?i)\b(?:week-?ends?|fins?\s+de\s+semaine|jours?\s+fériés?|samedis?|dimanches?)\b"
)
PATTERN_OVERTIME = (
    r"(?i)\b(?:heures?\s+supp?(?:l[ée]mentaires?)?|h\.?\s*supp?\.?|hs|"
    r"temps\s+supp?(?:l[ée]mentaire)?)\b"
)
PATTERN_COMPLEMENTARY = (
    r"(?i)\b(?:heures?\s+comp?(?:l[ée]mentaires?)?|h\.?\s*comp?\.?|hs|"
    r"temps\s+comp?(?:l[ée]mentaire)?)\b"
)
PATTERN_REPOS = r"(?i)repos"
PATTERN_REBUY = (
    r"(?i)\b(?:rachats?\s+(?:de\s+|d['’])?(?:jours?(?:\s+de\s+(?:repos|cong[ée]s?))?|rtt|"
    r"cong[ée]s?|cet|r[ée]cup(?:[ée]ration)?s?)|rachet(?:er|[ée]e?s?)\s+(?:des\s+|les\s+|mes\s+|"
    r"ses\s+|leurs\s+|un\s+|une\s+)?(?:jours?(?:\s+de\s+(?:repos|cong[ée]s?))?|rtt|"
    r"cong[ée]s?|cet|r[ée]cup(?:[ée]ration)?s?)|(?:jours?(?:\s+de\s+(?:repos|"
    r"cong[ée]s?))?|rtt|cong[ée]s?|cet|r[ée]cup(?:[ée]ration)?s?)\s+(?:rachet[ée]e?s?|"
    r"(?:sont|ont\s+[ée]t[ée]|seront|peuvent\s+[ée]triche)?\s*rachet[ée]e?s?|"
    r"(?:ainsi\s+|bien\s+|finalement\s+)?rachet[ée]e?s?))\b"
)
PATTERN_SPECIAL_HOURS = (
    r"(?i)\b(nuit|après\s+\d{1,2}h|soir|weekend|dimanche|férié|samedi|"
    r"travail\s+de\s+nuit|horaires?\s+décalés?|travail\s+nocturne|prime\s+de\s+nuit)\b"
)


def period_from_threshold(value):
    """Classify a threshold expressed in worked hours per period."""
    if pd.isna(value):
        return np.nan
    if value < 35:
        return "ATTENTION: moins de 35h"
    if value <= 48:
        return "hebdomadaire"
    if value <= 200:
        return "mensuel"
    if value <= 800:
        return "trimestriel"
    if value <= 2200:
        return "annuel"
    return "ATTENTION: plus de 2200h"


def contains(series, pattern):
    return series.fillna("").str.contains(pattern, regex=True)


def report(label, removed, total):
    print(f"{label}: {removed}/{total} rows")


def main():
    print(f"=== YEAR {YEAR} ===")

    fs = s3fs.S3FileSystem(
        endpoint_url="https://minio.lab.sspcloud.fr",
        client_kwargs={"region_name": "us-east-1"},
    )

    shards = [pd.read_parquet(path, filesystem=fs) for path in fs.ls(SHARD_PATH)]
    raw = pd.concat(shards)
    print(f"loaded rows: {len(raw)}")

    raw = raw[raw["erreur"].isna()]
    print(f"rows without extraction error: {len(raw)}")

    mentions = raw[["reference", "mentions"]].explode("mentions")
    no_mention_mask = mentions["mentions"].isna()
    no_mention = mentions.loc[no_mention_mask, ["reference"]].copy()
    no_mention["nature"] = "aucune_mention"
    print(f"documents without any mention: {len(no_mention)}/{len(mentions)} rows")

    mentions = mentions[~no_mention_mask].reset_index(drop=True)
    df = pd.concat(
        [mentions.drop(columns=["mentions"]), pd.json_normalize(mentions["mentions"])],
        axis=1,
    )
    print(f"rows after mention split: {len(df)}")

    total = len(df)
    same_kind = ["reference", "nature", "population_concernee"]
    duplicated = df[df[same_kind].duplicated(keep=False)]
    refs_with_paliers = duplicated[duplicated["paliers"].apply(len) >= 1]["reference"]
    empty_duplicates = duplicated[
        duplicated["reference"].isin(refs_with_paliers) & (duplicated["paliers"].apply(len) == 0)
    ].index
    report("undetailed duplicates dropped", len(empty_duplicates), total)
    df = df.drop(index=empty_duplicates)

    total = len(df)
    day_off = df[contains(df["citation_exacte"], PATTERN_DAY_OFF)]
    day_off_without_overtime = day_off[
        ~contains(day_off["citation_exacte"], PATTERN_OVERTIME)
    ].index
    report("day-off rules without overtime dropped", len(day_off_without_overtime), total)
    df = df.drop(index=day_off_without_overtime)

    mentions = df.explode("paliers")
    df = pd.concat(
        [mentions.drop(columns=["paliers"]), pd.json_normalize(mentions["paliers"])],
        axis=1,
    ).reset_index(drop=True)
    print(f"rows after tier split: {len(df)}")

    total = len(df)
    new_rules = df[df["nature"] == "regle_conventionnelle"]
    uninformative = new_rules[new_rules[INFORMATIVE_COLS].isna().all(axis=1)].index
    report("uninformative new rules dropped", len(uninformative), total)
    df = df.drop(index=uninformative).reset_index(drop=True)

    total = len(df)
    default_rule_1 = (
        (df["volume_heures_debut"] == 1)
        & (df["volume_heures_fin"] == 8)
        & (df["taux_valeur"] == 25)
    )
    default_rule_2 = (
        (df["volume_heures_debut"] == 9)
        & df["volume_heures_fin"].isna()
        & (df["taux_valeur"] == 50)
    )
    old_and_new = df.groupby(["reference", "population_concernee"]).filter(
        lambda group: {"rappel", "regle_conventionnelle"}.issubset(group["nature"].unique())
    )
    old_and_new = old_and_new.assign(
        is_default_1=default_rule_1.reindex(old_and_new.index),
        is_default_2=default_rule_2.reindex(old_and_new.index),
    )
    mixed = old_and_new.groupby(["reference", "population_concernee"]).filter(
        lambda group: group["is_default_1"].any() and group["is_default_2"].any()
    )
    redundant_rappels = mixed[mixed["nature"] == "rappel"].index
    relabelled = mixed[
        (mixed["nature"] == "regle_conventionnelle")
        & (mixed["is_default_1"] | mixed["is_default_2"])
    ].index
    report("redundant reminders dropped", len(redundant_rappels), total)
    print(f"reminders relabelled as standard reminder: {len(relabelled)}/{total} rows")
    df.loc[relabelled, "nature"] = "rappel"
    df = df.drop(index=redundant_rappels).reset_index(drop=True)

    print(f"\nrows after initial cleaning: {len(df)}")

    undetermined = df[df["nature"] == "indeterminee"]
    undetermined_informative = undetermined[undetermined[INFORMATIVE_COLS].notna().any(axis=1)]
    undetermined_empty = undetermined[undetermined[INFORMATIVE_COLS].isna().all(axis=1)]
    undetermined_special_hours = undetermined_informative[
        ~contains(undetermined_informative["citation_exacte"], PATTERN_OVERTIME)
        & contains(undetermined_informative["citation_exacte"], PATTERN_SPECIAL_HOURS)
    ]
    report(
        "undetermined rows without any value dropped",
        len(undetermined_empty),
        len(undetermined),
    )
    report(
        "undetermined rows about special hours only dropped",
        len(undetermined_special_hours),
        len(undetermined),
    )
    df = df.drop(index=undetermined_empty.index)
    df = df.drop(index=undetermined_special_hours.index)
    kept_undetermined = undetermined_informative.index.difference(undetermined_special_hours.index)
    df.loc[kept_undetermined, "nature"] = "regle_conventionnelle"
    print(f"undetermined rows relabelled as new rule: {len(kept_undetermined)}/{len(undetermined)}")

    fixations = df[df["nature"] == "regle_conventionnelle"]
    no_threshold = fixations[
        fixations[["rang_debut", "rang_fin", "volume_heures_debut", "volume_heures_fin"]]
        .isna()
        .all(axis=1)
        & (fixations["application_globale"] == False)  # noqa: E712
    ]
    repos_rules = no_threshold[
        (
            contains(no_threshold["citation_exacte"], PATTERN_REPOS)
            | contains(no_threshold["citation_exacte"], PATTERN_DAY_OFF)
        )
        & ~contains(no_threshold["citation_exacte"], PATTERN_OVERTIME)
    ].index
    rebuy_rules = no_threshold[contains(no_threshold["citation_exacte"], PATTERN_REBUY)].index
    report("value-less rules about days off dropped", len(repos_rules), len(no_threshold))
    report(
        "value-less rules about bought-back days dropped",
        len(rebuy_rules),
        len(no_threshold),
    )
    df = df.drop(index=repos_rules.union(rebuy_rules))

    total = len(df)
    special_hours = df[
        contains(df["citation_exacte"], PATTERN_SPECIAL_HOURS)
        & ~contains(df["citation_exacte"], PATTERN_OVERTIME)
    ].index
    report("special-hours mentions without overtime dropped", len(special_hours), total)
    df = df.drop(index=special_hours).reset_index(drop=True)

    fixations = df[df["nature"] == "regle_conventionnelle"].copy()
    fixations["periode_seuil"] = [
        period_from_threshold(value) for value in fixations["seuil_declenchement"]
    ]

    total = len(fixations)
    attention = fixations[fixations["periode_seuil"] == "ATTENTION: moins de 35h"]
    complementary = attention[contains(attention["citation_exacte"], PATTERN_COMPLEMENTARY)].index
    daily = attention[
        attention["periode_decompte"].isna() & (attention["seuil_declenchement"] <= 23)
    ].index
    report("thresholds under 35h about complementary hours dropped", len(complementary), total)
    report("thresholds under 35h about daily hours dropped", len(daily), total)
    dropped = complementary.union(daily)
    fixations = fixations.drop(index=dropped)
    df = df.drop(index=dropped)

    attention = fixations[fixations["periode_seuil"] == "ATTENTION: moins de 35h"]
    no_account_period = attention[attention["periode_decompte"].isna()].index
    fixations.loc[no_account_period, "periode_seuil"] = "hebdomadaire"
    with_account_period = attention[attention["periode_decompte"].notna()].index
    fixations.loc[with_account_period, "periode_seuil"] = fixations.loc[
        with_account_period, "periode_decompte"
    ].astype(object)
    print(
        "thresholds under 35h resolved: "
        f"{len(no_account_period)}/{len(attention)} weekly by default, "
        f"{len(with_account_period)}/{len(attention)} copied from the accounting period"
    )

    total = len(fixations)
    quarterly = fixations["periode_seuil"] == "trimestriel"
    daily_rate = (
        contains(fixations["citation_exacte"], r"(?i)jour")
        & fixations["seuil_declenchement"].between(200, 235)
        & ~contains(fixations["condition_particuliere"], r"(?i)contingent")
    )
    day_rate_rows = fixations[quarterly & daily_rate].index
    report("annual day-rate thresholds dropped", len(day_rate_rows), total)
    fixations = fixations.drop(index=day_rate_rows)
    df = df.drop(index=day_rate_rows)

    quarterly = fixations["periode_seuil"] == "trimestriel"
    quota = contains(fixations["condition_particuliere"], r"(?i)contingent") | (
        fixations["periode_decompte"] == "annuel"
    )
    quota_rows = fixations[
        quarterly & ~daily_rate.reindex(fixations.index, fill_value=False) & quota
    ].index
    fixations.loc[quota_rows, "periode_seuil"] = "contingent_annuel"
    print(f"quarterly-looking annual quotas relabelled: {len(quota_rows)}/{total} rows")

    quarterly = fixations["periode_seuil"] == "trimestriel"
    above_quarter = fixations["seuil_declenchement"] > 400
    manual_rows = fixations[quarterly & ~above_quarter].index
    fixations.loc[manual_rows, "periode_seuil"] = "a_reclasser_manuellement"
    print(f"quarterly-looking unknown periods flagged for review: {len(manual_rows)}/{total} rows")
    print(
        f"quarterly thresholds kept as is: "
        f"{len(fixations[fixations['periode_seuil'] == 'trimestriel'])}/{total} rows"
    )

    semester = fixations["seuil_declenchement"].between(900, 1000) & contains(
        fixations["citation_exacte"], r"(?i)26\s*semaines"
    )
    fixations.loc[semester, "periode_seuil"] = "semestriel"
    print(f"26-week thresholds relabelled as semester: {semester.sum()}/{total} rows")

    semester_unknown = fixations["seuil_declenchement"].between(900, 1000) & ~semester
    fixations.loc[semester_unknown, "periode_seuil"] = "a_reclasser_manuellement"
    print(
        f"900-1000h thresholds without stated period flagged for review: "
        f"{semester_unknown.sum()}/{total} rows"
    )

    df["periode_seuil"] = pd.Series(np.nan, index=df.index, dtype=object)
    df.loc[fixations.index, "periode_seuil"] = fixations["periode_seuil"]

    if len(no_mention):
        df = pd.concat([df, no_mention], ignore_index=True)

    print(f"\nfinal rows: {len(df)}")
    print(f"nature:\n{df['nature'].value_counts(dropna=False).to_string()}")
    print(f"\nperiode_seuil:\n{df['periode_seuil'].value_counts(dropna=False).to_string()}")

    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    df.to_parquet(OUTPUT_DIR / "majorations_2018_final.parquet")
    print(f"\nwritten: {OUTPUT_DIR / 'majorations_2018_final.parquet'}")


if __name__ == "__main__":
    main()
