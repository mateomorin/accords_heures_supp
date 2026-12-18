"""
Post-processing of the extracted overtime premium mentions.

The cleaning reproduces the notebook work up to the period normalisation of the
triggering threshold, then keeps documents without any extracted mention as a
dedicated nature. The final step asks the LLM to drop the mentions whose
overtime compensation is rest time only (see rcc_decision.py).
"""

import re

import config
import numpy as np
import pandas as pd
from rcc_decision import NO_MENTION_NATURE, drop_rcc_only_mentions

MANUAL_PERIOD = "a_reclasser_manuellement"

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
    r"(?i)\b(?:nuit|après\s+\d{1,2}h|soir|weekend|dimanche|férié|samedi|"
    r"travail\s+de\s+nuit|horaires?\s+décalés?|travail\s+nocturne|prime\s+de\s+nuit)\b"
)
PATTERN_COPY_VOLUME = (
    r"(?i)(?:contingent|"
    r"\d+\s*(?:premi[eè]res?|[eè]re|[eè]me|i[eè]me)?\s*heures?\s+suppl[ée]mentaires?|"
    r"heures?\s+suppl[ée]mentaires?\s+(?:\w+\s+){0,4}au-del[àa]\s+de\s+\d+\s+heures?\b|"
    r"au-del[àa]\s+des?\s+\d+\s+heures?\s+ci-dessus)"
)
PATTERN_INTRADAY = (
    r"(?i)\b\d{1,2}h\s*(?:à|et)\s+\d{1,2}h(?!\d)"
    r"|\b(?:après|avant)\s+\d{1,2}h(?!\d)"
)
PATTERN_INTRADAY_JOURNEE = r"(?i)\b(?:à la|de la)\s+journ[ée]e\b"
PATTERN_PART_TIME_WEEKLY = (
    r"(?i)(\d{1,2}(?:[.,]\d+)?)\s*(?:\w{0,4})?\s*heures?\b"
    r"[^.;:\n]{0,25}?"
    r"\b(?:hebdomadaires?|par semaine|chaque semaine|hebdo)\b"
)
PATTERN_WEEKLY_CYCLE = r"(?i)\b(?:\d+|deux|quatre|cinq|huit|treize)\s+semaines?\b"
PATTERN_ANNUAL_HOURS = r"(?i)heures?\s+annuelles?"
PATTERN_ANNUAL_COUNT = (
    r"(?i)(?:dur[ée]e?\s+annuelle|contingent\s+annuel|plafond\s+annuel|cap\s+annuel|"
    r"heures?\s+par\s+an|heures?\s+annuelles?|"
    r"(?:sur|dans)\s+l?\s*['\u2019]ann[ée]e(?!\s*\d{4})|['\u2019]ann[ée]e\s+civile|['\u2019]exercice)"
)
PATTERN_ANNUAL_WORD = r"(?i)\b(?:annuel\w*|ann[ée]e\w*)\b"
PATTERN_MONTHLY_WORD = r"(?i)\b(?:mensuel\w*|mois)\b"
PATTERN_WEEKLY_WORD = r"(?i)\b(?:hebdo\w*|semaine\w*|semainal\w*)\b"
PATTERN_CONTINGENT_ANNUAL = r"(?i)\b(?:contingent|annuel|31\s+d[ée]cembre)\b"
PATTERN_ORDINAL_HEURE = re.compile(r"\d+\s*[èe](?:re|m?e)?\s+heures?\s*(suppl\w*)?")
PATTERN_NON_OVERTIME = (
    r"(?i)(?:entre\s+\d{1,2}\s+h(?:eures?)?\s+et\s+\d{1,2}"
    r"|de\s+minuit\s+[àa]\s+\d{1,2}|\bminuit\b"
    r"|\bnocturn|\bde\s+nuit\b"
    r"|\bweek\s?-?ends?\b|jour\s+f[ée]ri[ée]s?|\bsamedi\b|\bdimanche\b"
    r"|poste\s+major|demande\s+de\s+poste"
    r"|forfait\s+(?:en\s+)?jours?|1/22|1/26|journ[ée]e\s+travaill|salaire\s+journalier"
    r"|heures?\s+compl[ée]mentaires|temps\s+partiel)"
)


def _contains(series: pd.Series, pattern: str) -> pd.Series:
    return series.fillna("").str.contains(pattern, regex=True)


def _period_from_threshold(value: float) -> str | float:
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


def load_year(year: int) -> pd.DataFrame:
    """Load the extracted mentions of one year and drop failed extractions."""
    shard_dir = f"{config.RAW_DIR}/year={year}/shards"
    shards = [path for path in sorted(config.fs.ls(shard_dir)) if path.endswith(".parquet")]
    raw = pd.concat(pd.read_parquet(path, filesystem=config.fs) for path in shards)
    return raw[raw["erreur"].isna()].reset_index(drop=True)


def split_mentions(raw: pd.DataFrame) -> tuple[pd.DataFrame, pd.DataFrame]:
    """Split the mention lists and isolate the documents without any mention."""
    mentions = raw[["reference", "mentions"]].explode("mentions")
    empty = mentions["mentions"].isna()
    no_mention = mentions.loc[empty, ["reference"]].copy()
    no_mention["nature"] = NO_MENTION_NATURE

    mentions = mentions[~empty].reset_index(drop=True)
    df = pd.concat(
        [mentions.drop(columns=["mentions"]), pd.json_normalize(mentions["mentions"])],
        axis=1,
    )
    return df, no_mention


def drop_undetailed_duplicates(df: pd.DataFrame) -> pd.DataFrame:
    """Drop mentions without tiers when the same reference has a detailed one."""
    same_kind = ["reference", "nature", "population_concernee"]
    duplicated = df[df[same_kind].duplicated(keep=False)]
    refs_with_tiers = duplicated[duplicated["paliers"].apply(len) >= 1]["reference"]
    empty_twins = duplicated[
        duplicated["reference"].isin(refs_with_tiers) & (duplicated["paliers"].apply(len) == 0)
    ].index
    return df.drop(index=empty_twins)


def drop_day_off_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Drop day-off rules that never mention overtime."""
    day_off = df[_contains(df["citation_exacte"], PATTERN_DAY_OFF)]
    without_overtime = day_off[~_contains(day_off["citation_exacte"], PATTERN_OVERTIME)].index
    return df.drop(index=without_overtime)


def split_tiers(df: pd.DataFrame) -> pd.DataFrame:
    """Split the tier lists, one row per tier."""
    tiers = df.explode("paliers")
    return pd.concat(
        [tiers.drop(columns=["paliers"]), pd.json_normalize(tiers["paliers"])],
        axis=1,
    ).reset_index(drop=True)


def drop_uninformative_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Drop new rules that carry no value at all."""
    new_rules = df[df["nature"] == "regle_conventionnelle"]
    empty_rules = new_rules[new_rules[INFORMATIVE_COLS].isna().all(axis=1)].index
    return df.drop(index=empty_rules).reset_index(drop=True)


def drop_redundant_reminders(df: pd.DataFrame) -> pd.DataFrame:
    """Drop reminders that only repeat the legal default rules of the same text."""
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
    redundant = mixed[mixed["nature"] == "rappel"].index
    relabelled = mixed[
        (mixed["nature"] == "regle_conventionnelle")
        & (mixed["is_default_1"] | mixed["is_default_2"])
    ].index
    df.loc[relabelled, "nature"] = "rappel"
    return df.drop(index=redundant).reset_index(drop=True)


def resolve_undetermined(df: pd.DataFrame) -> pd.DataFrame:
    """Keep undetermined mentions only when they carry values and speak of overtime."""
    undetermined = df[df["nature"] == "indeterminee"]
    with_values = undetermined[undetermined[INFORMATIVE_COLS].notna().any(axis=1)]
    without_values = undetermined[undetermined[INFORMATIVE_COLS].isna().all(axis=1)]
    special_hours_only = with_values[
        ~_contains(with_values["citation_exacte"], PATTERN_OVERTIME)
        & _contains(with_values["citation_exacte"], PATTERN_SPECIAL_HOURS)
    ]
    df = df.drop(index=without_values.index)
    df = df.drop(index=special_hours_only.index)
    kept = with_values.index.difference(special_hours_only.index)
    df.loc[kept, "nature"] = "regle_conventionnelle"
    return df


def drop_value_less_day_rules(df: pd.DataFrame) -> pd.DataFrame:
    """Drop value-less rules about days off or bought-back days."""
    fixations = df[df["nature"] == "regle_conventionnelle"]
    no_threshold = fixations[
        fixations[["rang_debut", "rang_fin", "volume_heures_debut", "volume_heures_fin"]]
        .isna()
        .all(axis=1)
        & (fixations["application_globale"] == False)  # noqa: E712
    ]
    days_off = no_threshold[
        (
            _contains(no_threshold["citation_exacte"], PATTERN_REPOS)
            | _contains(no_threshold["citation_exacte"], PATTERN_DAY_OFF)
        )
        & ~_contains(no_threshold["citation_exacte"], PATTERN_OVERTIME)
    ].index
    bought_back = no_threshold[_contains(no_threshold["citation_exacte"], PATTERN_REBUY)].index
    return df.drop(index=days_off.union(bought_back))


def drop_special_hours_mentions(df: pd.DataFrame) -> pd.DataFrame:
    """Drop mentions about special hours that never speak of overtime."""
    special_hours = df[
        _contains(df["citation_exacte"], PATTERN_SPECIAL_HOURS)
        & ~_contains(df["citation_exacte"], PATTERN_OVERTIME)
    ].index
    return df.drop(index=special_hours).reset_index(drop=True)


def _citation_has_part_time_weekly(citation: str) -> bool:
    """Detect a stated weekly working time below 35 hours (a part-time base)."""
    for match in re.finditer(PATTERN_PART_TIME_WEEKLY, citation):
        try:
            value = float(match.group(1).replace(",", "."))
        except ValueError:
            continue
        if value < 35:
            return True
    return False


def drop_intraday_and_part_time_tiers(df: pd.DataFrame) -> pd.DataFrame:
    """
    Drop tiers whose value is a time of day or a part-time weekly base.

    A tier is intraday when it is stated per day ("à/de la journée") with a
    sub-24 h rank, or a low-rank tier carrying time-of-day or part-time
    weekly wording.
    """
    citations = df["citation_exacte"].fillna("").map(_normalise_citation)
    low_rank = (
        df["rang_debut"].between(14, 24, inclusive="neither")
        | df["rang_fin"].between(14, 24, inclusive="neither")
    )
    journee = citations.str.contains(PATTERN_INTRADAY_JOURNEE, regex=True) & (
        df["rang_debut"].lt(24) | df["rang_fin"].lt(24)
    )
    if not (low_rank.any() or journee.any()):
        return df
    intraday = low_rank & citations.str.contains(PATTERN_INTRADAY, regex=True)
    part_time = low_rank & citations.map(_citation_has_part_time_weekly)
    to_drop = intraday | part_time | journee
    return df.drop(index=to_drop[to_drop].index).reset_index(drop=True)


def drop_non_overtime_premiums(df: pd.DataFrame) -> pd.DataFrame:
    """Drop value-less premiums of special schedules that never speak of overtime."""
    no_value = (
        df[["rang_debut", "rang_fin", "volume_heures_debut", "volume_heures_fin"]]
        .isna()
        .all(axis=1)
    )
    overtime = _contains(df["citation_exacte"], PATTERN_OVERTIME) | _contains(
        df["citation_exacte"], r"suppl[ée]mentaire"
    )
    to_drop = no_value & _contains(df["citation_exacte"], PATTERN_NON_OVERTIME) & ~overtime
    return df.drop(index=to_drop[to_drop].index).reset_index(drop=True)


def normalize_majoration_units(df: pd.DataFrame) -> pd.DataFrame:
    """
    Normalize total rates written as percentages into coefficients.

    A rate above 100 is the total remuneration stated as a share of the hourly
    wage ("125 % du taux horaire", "1 h 15 de repos par heure") and is stored
    as a coefficient (125 -> 1.25). A decimal rate between 1 and 2 stored as a
    percentage is the same total written as a decimal ("1,25 %") and is only
    re-typed. A rate of 100 is ambiguous ("majorée de 100 %" doubles the wage,
    "payées à 100 %" keeps it) and is left untouched, as are euro amounts.
    """
    df = df.copy()
    taux = df["taux_valeur"]
    total = taux.notna() & (taux > 100) & df["type_majoration"].isin(["pourcentage", "coefficient"])
    df.loc[total, "taux_valeur"] = taux.loc[total] / 100
    df.loc[total, "type_majoration"] = "coefficient"
    decimal = taux.notna() & taux.gt(1) & taux.le(2) & df["type_majoration"].eq("pourcentage")
    df.loc[decimal, "type_majoration"] = "coefficient"
    return df


def _period_from_work_hours(value: float) -> str | None:
    """Return the high-confidence period of a worked-hours count."""
    if pd.isna(value):
        return None
    if 24 <= value <= 49:
        return "hebdomadaire"
    if 120 <= value <= 208:
        return "mensuel"
    if 800 <= value <= 1248:
        return "semestriel"
    if value >= 1400:
        return "annuel"
    return None


def _normalise_citation(text: str) -> str:
    """Remove the spaces used as thousands separators in hour counts."""
    text = text.replace("\u00a0", " ").replace("\u202f", " ")
    return re.sub(r"(?<=\d)\s+(?=\d)", "", text)


_TEXT_N_WORD = (
    r"(1|un|une|2|deux|3|trois|4|quatre|5|cinq|6|six|7|sept|8|huit|9|neuf|10|dix"
    r"|11|onze|12|douze|13|treize|26|vingt[- ]?six)"
)
_TEXT_N_SEMAINES = re.compile(rf"(?i)\b{_TEXT_N_WORD}\s+semaine[s]?\b")
# "10 ou 12 semaines", "de 4 à 5 semaines", "4-5 semaines": the first count
# alone does not fit the pattern above.
_TEXT_N_RANGE = re.compile(
    rf"(?i)\b{_TEXT_N_WORD}\s*(?:ou|à|et|[-–—])\s*{_TEXT_N_WORD}\s+semaine[s]?\b"
)
_TEXT_N_VALUES = {
    "1": 1,
    "un": 1,
    "une": 1,
    "2": 2,
    "deux": 2,
    "3": 3,
    "trois": 3,
    "4": 4,
    "quatre": 4,
    "5": 5,
    "cinq": 5,
    "6": 6,
    "six": 6,
    "7": 7,
    "sept": 7,
    "8": 8,
    "huit": 8,
    "9": 9,
    "neuf": 9,
    "10": 10,
    "dix": 10,
    "11": 11,
    "onze": 11,
    "12": 12,
    "douze": 12,
    "13": 13,
    "treize": 13,
    "26": 26,
    "vingt-six": 26,
    "vingt six": 26,
}


def _text_reference_period(citation: str) -> str | None:
    """
    Return the reference period named in a citation, or None.

    A unique "N semaines" count (1-13, 26) decides: 1 is hebdomadaire, 12 is
    the 420 h statutory quarter, 26 a half year, and any other count keeps
    its wording ("4 semaines"). Several distinct counts (including "N ou N'
    semaines" ranges) leave the period undetermined. Without any count,
    period words are searched: trimestre* is trimestriel, quadrimestre* is
    quadrimestre, quatorzaine is 2 semaines, "6 mois" is semestriel and
    "par/chaque mois" is mensuel.
    """
    counts = {_TEXT_N_VALUES[m.lower()] for m in _TEXT_N_SEMAINES.findall(citation)}
    counts |= {
        _TEXT_N_VALUES[m.group(1).lower()] for m in _TEXT_N_RANGE.finditer(citation)
    }
    if len(counts) == 1:
        n = counts.pop()
        if n == 1:
            return "hebdomadaire"
        if n == 12:
            return "trimestriel"
        if n == 26:
            return "semestriel"
        return f"{n} semaines"
    if not counts:
        values = set()
        if re.search(r"(?i)\btrimestr", citation):
            values.add("trimestriel")
        if re.search(r"(?i)\bquadrimestr", citation):
            values.add("quadrimestre")
        if re.search(r"(?i)\bquatorzaine", citation):
            values.add("2 semaines")
        if re.search(r"(?i)\b(?:6|six) mois\b", citation):
            values.add("semestriel")
        if re.search(r"(?i)\b(?:par|chaque) mois\b", citation):
            values.add("mensuel")
        if len(values) == 1:
            return values.pop()
    return None


_UNCONFIRMED_MONTHS = {
    "janvier": 1,
    "février": 2,
    "mars": 3,
    "avril": 4,
    "mai": 5,
    "juin": 6,
    "juillet": 7,
    "août": 8,
    "septembre": 9,
    "octobre": 10,
    "novembre": 11,
    "décembre": 12,
}
_UNCONFIRMED_WINDOW = re.compile(
    r"(?i)\b1er\s+(janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)"
    r"\s+au\s+31\s+(janvier|février|mars|avril|mai|juin|juillet|août|septembre|octobre|novembre|décembre)\b"
)
_UNCONFIRMED_TEXT = (
    (re.compile(r"(?i)\bse\s+(?:fera|fait)\s+au\s+mois\s+le\s+mois"), "mensuel"),
    (re.compile(r"(?i)\b(?:17|dix[- ]?sept|18|dix[- ]?huit)\s+semaines"), "quadrimestre"),
    (re.compile(r"(?i)\bsemestre"), "semestriel"),
    (re.compile(r"(?i)\b1607\s+heures"), "annuel"),
    (re.compile(r"(?i)\b910\s+heures"), "semestriel"),
)
_WEEK_COUNT = {
    "deux": 2,
    "quatre": 4,
    "cinq": 5,
    "six": 6,
    "huit": 8,
    "dix": 10,
    "treize": 13,
    "quatorze": 14,
}
_CYCLE_N = r"(\d{1,2}|deux|quatre|cinq|six|huit|dix|treize|quatorze)"
_CYCLE_PAIR_PAREN = re.compile(
    r"(?i)\b([\d][\d\.,]*)\s*(?:h|heures)[^(\d]{0,30}?\(\s*(?:base|cycles?\s+de)\s*"
    + _CYCLE_N
    + r"\s+semaines\s*\)"
)
_CYCLE_PAIR_INLINE = re.compile(
    r"(?i)\b([\d][\d\.,]*)\s*(?:h|heures)\s+(?:pour|sur)\s+un\s+cycle\s+de\s+"
    + _CYCLE_N
    + r"\s+semaines"
)
_CYCLE_SOIT = re.compile(r"(?i)\bcycle\s+soit\s+([\d][\d\.,]*)\s*(?:h|heures)\b")
_AU_DELA_HEURES = re.compile(r"(?i)\bau[-\s]delà\s+de\s+([\d][\d\.,]*)\s*(?:h|heures)\b")
_CYCLE_DE_N_SEMAINES = re.compile(r"(?i)\bcycles?\s+de\s+" + _CYCLE_N + r"\s+semaines\b")


def _week_count(token: str) -> int | None:
    token = token.lower()
    if token in _WEEK_COUNT:
        return _WEEK_COUNT[token]
    try:
        return int(token)
    except ValueError:
        return None


def _hours(token: str) -> float | None:
    try:
        return float(token.replace(",", "."))
    except ValueError:
        return None


def _unconfirmed_trimestriel_period(
    citation: str, rmin: float, rmax: float, vmin: float, vmax: float
) -> tuple[str, str] | None:
    """
    Resolve a trimestriel-unconfirmed row from its own tier and citation.

    The row is the one the LLM read as trimestriel and no rule confirmed;
    the function returns (period, source) or None. The tier base (the
    worked hours the tier starts after) decides first:
    419-560 h is trimestriel, 605-747 h quadrimestre; a volume-only tier of
    420-559 h is trimestriel and one of 1400-1974 h is annual. Period wording
    in the citation decides next (monthly settlement, a 17-18 week period,
    semestre, 1607 or 910 hours, a "1er X au 31 Y" window), then an explicit
    week cycle anchored on the tier: "X heures (base/cycles de N semaines)",
    "cycle soit X heures" and "au-delà de X heures" with X = N x 35 (the
    closest X when several reach the tier), and "cycle de N semaines" with
    the rank one hour above a N-week base.
    """
    if not pd.isna(rmin):
        base = rmin - (vmin if not pd.isna(vmin) else 1)
        if 419 <= base <= 560 and (pd.isna(rmax) or rmax <= 599):
            return "trimestriel", "bande_rang"
        if 605 <= base <= 747 and (pd.isna(rmax) or rmax <= 799):
            return "quadrimestre", "bande_rang"
    if pd.isna(rmin) and not pd.isna(vmin):
        if 420 <= vmin <= 559 and (pd.isna(vmax) or vmax <= 559):
            return "trimestriel", "bande_volume"
        if 1400 <= vmin <= 1974 and (pd.isna(vmax) or vmax <= 1974):
            return "annuel", "bande_volume"
    for pattern, period in _UNCONFIRMED_TEXT:
        if pattern.search(citation):
            return period, "texte"
    m = _UNCONFIRMED_WINDOW.search(citation)
    if m:
        months = (_UNCONFIRMED_MONTHS[m.group(2)] - _UNCONFIRMED_MONTHS[m.group(1)] + 1) % 12
        period = {3: "trimestriel", 4: "quadrimestre", 6: "semestriel", 12: "annuel"}.get(months)
        if period:
            return period, "texte"
    pairs = []
    for rx in (_CYCLE_PAIR_PAREN, _CYCLE_PAIR_INLINE):
        for m in rx.finditer(citation):
            x, n = _hours(m.group(1)), _week_count(m.group(2))
            if x is not None and n is not None:
                pairs.append((x, n))
    for x, n in pairs:
        if (
            (not pd.isna(rmax) and abs(rmax - x) <= 0.51)
            or (not pd.isna(rmin) and abs(rmin - x - 1) <= 0.51)
            or (not pd.isna(vmax) and abs(vmax - x) <= 0.51)
            or (not pd.isna(vmin) and abs(vmin - x) <= 0.51)
        ):
            return f"{n} semaines", "cycle_semaines"
    m = _CYCLE_SOIT.search(citation)
    if m:
        x = _hours(m.group(1))
        if (
            x is not None
            and x % 35 == 0
            and 2 <= int(x // 35) <= 6
            and not pd.isna(rmin)
            and abs(rmin - x - 1) <= 0.51
        ):
            return f"{int(x // 35)} semaines", "cycle_semaines"
    # Several "au-delà de X heures" anchors can reach the tier; the closest
    # base (the largest X) is the one the tier starts after.
    best = None
    for m in _AU_DELA_HEURES.finditer(citation):
        x = _hours(m.group(1))
        if (
            x is not None
            and x % 35 == 0
            and 2 <= int(x // 35) <= 6
            and not pd.isna(rmin)
            and x + 1 - 0.51 <= rmin <= x + 49 + 0.51
        ):
            best = x if best is None or x > best else best
    if best is not None:
        return f"{int(best // 35)} semaines", "cycle_semaines"
    if not pd.isna(rmin):
        k = int((rmin - 1) // 35)
        if 2 <= k <= 6 and any(
            _week_count(m.group(1)) == k for m in _CYCLE_DE_N_SEMAINES.finditer(citation)
        ):
            return f"{k} semaines", "cycle_semaines"
    return None


def _citation_shared_period(g: pd.DataFrame) -> str | None:
    """
    Return the reference period shared by the tiers of one mention.

    The tiers of a mention count on the same reference period. A mention
    holding the statutory 8/9 scale is weekly, its doubled 16/17 form is
    biweekly. Otherwise the mention's rule-anchored tiers (inferred with a
    source) must all agree on a period, carry at most two distinct rates and
    form one continuous scale for their period to be shared.
    """
    debut = g["volume_heures_debut"]
    fin = g["volume_heures_fin"]
    if ((debut == 1) & (fin == 8)).any() and ((debut == 9) & fin.isna()).any():
        return "hebdomadaire"
    if ((debut == 1) & (fin == 16)).any() and ((debut == 17) & fin.isna()).any():
        return "2 semaines"
    sibs = g[g["inferred"].notna() & g["source"].notna()]
    if sibs.empty or sibs["inferred"].nunique() != 1:
        return None
    if g["taux_valeur"].dropna().nunique() > 2:
        return None
    intervals = []
    for row in g.itertuples(index=False):
        for d, f in (
            ("volume_heures_debut", "volume_heures_fin"),
            ("rang_debut", "rang_fin"),
        ):
            a = getattr(row, d)
            if pd.isna(a):
                continue
            b = getattr(row, f)
            intervals.append((float(a), float("inf") if pd.isna(b) else max(float(a), float(b))))
    intervals.sort()
    for (a1, b1), (a2, b2) in zip(intervals, intervals[1:]):
        if a2 > b1 + 1.01:
            return None
    return str(sibs["inferred"].iloc[0])


def _contiguous_chain(df: pd.DataFrame, origins: pd.Series) -> pd.Series:
    """Detect tiers linked by contiguity to a tier starting at a given base."""
    group_keys = ["reference", "citation_exacte"]
    ends = df.loc[df["rang_fin"].notna(), group_keys + ["rang_fin"]]
    end_keys = set(ends.itertuples(index=False, name=None))
    linked = pd.Series(
        [
            pd.notna(start) and (reference, citation, start - 1) in end_keys
            for reference, citation, start in zip(
                df["reference"], df["citation_exacte"], df["rang_debut"], strict=True
            )
        ],
        index=df.index,
    )
    has_origin = origins.groupby([df["reference"], df["citation_exacte"]]).transform("any")
    return origins | (has_origin & linked)


def _copy_is_volume_chain(df: pd.DataFrame) -> pd.Series:
    """Detect mentions whose tiers start at 1 and continue contiguously."""
    return _contiguous_chain(df, df["rang_debut"] == 1)


def _copy_text_is_rank(citations: pd.Series) -> pd.Series:
    """Detect texts that count hours in the period, legal base included."""
    number = r"\d+(?:[.,]\d+)?"
    ordinal = r"(?:\s*(?:[eè]re|[eè]me|i[eè]me))?"
    unit = rf"{ordinal}(?:\s*h(?:eures?)?\d{{0,2}}|\s*heures?)?"
    between = rf"(?i)\bentre\s+({number}){unit}\s+et\s+{number}{unit}\b"
    from_to = (
        rf"(?i)\b(?:de\s+(?:la\s+)?)?({number}){unit}\s+"
        rf"(?:à|jusqu['’]à)\s+(?:la\s+)?{number}{unit}\b"
    )
    first_between = citations.str.extract(between, expand=False)
    first_from_to = citations.str.extract(from_to, expand=False)
    first_between = pd.to_numeric(
        first_between.astype("string").str.replace(",", "."), errors="coerce"
    )
    first_from_to = pd.to_numeric(
        first_from_to.astype("string").str.replace(",", "."), errors="coerce"
    )
    return ((first_between >= 15) | (first_from_to >= 15)).fillna(False).astype(bool)


def _rank_after_known_base(df: pd.DataFrame) -> pd.Series:
    """Detect the weekly and monthly bases, their chained tiers and the annual scale."""
    values = df["rang_debut"]
    weekly = values.isin([35, 36])
    monthly = (values - 151.67).abs().round(2).le(1.01)
    return _contiguous_chain(df, weekly | monthly) | values.ge(1400)


def _small_volume_is_weekly(df: pd.DataFrame) -> pd.Series:
    """Detect a bounded volume of at most 14 overtime hours."""
    start = df["volume_heures_debut"]
    end = df["volume_heures_fin"]
    return end.notna() & end.le(14) & (start.isna() | start.le(14))


def add_periode_decompte(df: pd.DataFrame) -> pd.DataFrame:
    """
    Replace the accounting period with the high-confidence value.

    The rank is the hour number in the period, legal hours included; the volume
    counts overtime hours only. A tier can legitimately carry both when the text
    gives both readings. When both bounds are identical, one field is a copy of
    the other: tier chains and wording decide which one, then the usual legal
    bases are used as a last positive check. A quarterly band stays unresolved.
    A bounded overtime volume of at most 14 hours is weekly.

    First tiers of the legal weekly scale (1-8 then 9+) are moved to the volume
    and read as weekly. A mensuel band on a multi-week cycle is not monthly.
    Tiers of a chain that exceeds 208 hours, and mensuel tiers that explicitly
    count annual hours, are annual. An unresolved copy starting one hour above
    the threshold of a contingent is annual.

    A volume-only tier (no rank left) is decided from its own signals: an
    annual seuil or an annual count wording in the citation makes it annual;
    a weekly seuil with a volume of at most 49 hours, and the open 9-> tier of
    the legal scale, are weekly. An LLM value contradicted by the volume is
    corrected to annual: a weekly or mensuel value with an annual count
    wording, a volume above 208 hours, or a weekly value above 108 hours. The
    mensuel values of 108-208 hours are monthly-smoothed hourly rates and are
    kept. A weekly value between 49 and 108 hours without any period wording
    is sent to re-reading (volume_hors_bande). Trimestriel and semestriel
    values are never corrected by the volume.

    A row that no rule determines takes the reference period named by its own
    citation as a last resort: a unique "N semaines" count (1-13, 26; 12 is
    the 420 h statutory quarter, 26 a half year) or, without any count, a
    period word (trimestre*, quadrimestre*, quatorzaine, 6 mois,
    par/chaque mois). Several distinct signals leave the row undetermined.
    Rows whose LLM value is kept and the sans_valeur rows are not touched, so
    an undetermined mention without rank or volume stays blank.

    A row the LLM read as trimestriel without a confirming rule stays in the
    re-reading queue unless its own tier pins a period: a tier base of
    419-560 h is trimestriel, 605-747 h quadrimestre, a volume-only tier of
    420-559 h is trimestriel and one of 1400-1974 h is annual. Period wording
    in the citation (monthly settlement, a 17-18 week period, semestre, 1607
    or 910 hours, a "1er X au 31 Y" window) and an explicit week cycle
    anchored on the tier resolve the rest. A value-less unconfirmed row
    becomes sans_valeur.

    The tiers of a mention count on the same reference period: a mention
    holding the statutory 8/9 scale is weekly (its doubled 16/17 form is
    biweekly), and a mention whose rule-anchored tiers agree on one period of
    a continuous scale carrying at most two rates shares that period with its
    undetermined tiers. As a last resort an undetermined reminder (rappel)
    keeps the period the LLM read from the rule it recalls. An undetermined
    per-hour (1, ∞) tier stated on an annual contingent or quota is annual.

    A mention with no rank or volume value and no LLM value gets the
    sans_valeur statut: it stays in the dataset but out of the re-reading queue.
    """
    df = df.copy()
    llm = df["periode_decompte"].copy()
    # The Arrow string dtype mishandles the inline flags used by the patterns below.
    citations = df["citation_exacte"].fillna("").map(_normalise_citation).astype(object)

    same_start = (
        df["rang_debut"].notna()
        & df["volume_heures_debut"].notna()
        & (df["rang_debut"] == df["volume_heures_debut"])
    )
    same_end = (df["rang_fin"] == df["volume_heures_fin"]) | (
        df["rang_fin"].isna() & df["volume_heures_fin"].isna()
    )
    copied = same_start & same_end

    small_copy = copied & (df["rang_debut"] <= 14)
    chain_copy = copied & ~small_copy & _copy_is_volume_chain(df)
    text_volume = (
        copied & ~small_copy & ~chain_copy & citations.str.contains(PATTERN_COPY_VOLUME, regex=True)
    )
    clear_rank = small_copy | chain_copy | text_volume

    text_rank = copied & ~clear_rank & _copy_text_is_rank(citations)
    base_rank = copied & ~clear_rank & ~text_rank & _rank_after_known_base(df)
    clear_volume = text_rank | base_rank

    doc_contingent = _contains(df["citation_exacte"], r"(?i)contingent").groupby(
        df["reference"]
    ).transform("any")
    contingent_annual = (
        copied
        & ~clear_rank
        & ~clear_volume
        & (df["seuil_declenchement"] > 49)
        & (df["rang_debut"] == df["seuil_declenchement"] + 1)
        & (doc_contingent | df["periode_seuil"].eq("contingent_annuel"))
    )
    unresolved_copy = copied & ~clear_rank & ~clear_volume & ~contingent_annual

    df.loc[clear_rank | contingent_annual, ["rang_debut", "rang_fin"]] = np.nan
    df.loc[clear_volume, ["volume_heures_debut", "volume_heures_fin"]] = np.nan

    ladder = (
        llm.isna()
        & df["volume_heures_debut"].isna()
        & df["volume_heures_fin"].isna()
        & (
            ((df["rang_debut"] == 1) & (df["rang_fin"] == 8))
            | ((df["rang_debut"] == 9) & df["rang_fin"].isna())
        )
    )
    df.loc[ladder, "volume_heures_debut"] = df.loc[ladder, "rang_debut"]
    df.loc[ladder, "volume_heures_fin"] = df.loc[ladder, "rang_fin"]
    df.loc[ladder, ["rang_debut", "rang_fin"]] = np.nan

    base_start = df["rang_debut"] - df["volume_heures_debut"]
    base_end = df["rang_fin"] - df["volume_heures_fin"]
    has_base_start = (
        df["rang_debut"].notna()
        & df["volume_heures_debut"].notna()
        & (df["rang_debut"] != df["volume_heures_debut"])
    )
    has_base_end = (
        df["rang_fin"].notna()
        & df["volume_heures_fin"].notna()
        & (df["rang_fin"] != df["volume_heures_fin"])
    )

    period_start = base_start.map(_period_from_work_hours)
    period_end = base_end.map(_period_from_work_hours)
    conflicting_base = (
        has_base_start
        & has_base_end
        & period_start.notna()
        & period_end.notna()
        & (period_start != period_end)
    )

    inferred = pd.Series(None, index=df.index, dtype=object)
    source = pd.Series(None, index=df.index, dtype=object)

    mask = has_base_start & period_start.notna() & ~conflicting_base
    inferred.loc[mask] = period_start[mask]
    source.loc[mask] = "base"

    mask = inferred.isna() & has_base_end & period_end.notna() & ~conflicting_base
    inferred.loc[mask] = period_end[mask]
    source.loc[mask] = "base_fin"

    period_rank_debut = df["rang_debut"].map(_period_from_work_hours)
    mask = inferred.isna() & period_rank_debut.notna()
    inferred.loc[mask] = period_rank_debut[mask]
    source.loc[mask] = "rang"

    period_rank_fin = df["rang_fin"].map(_period_from_work_hours)
    mask = inferred.isna() & df["rang_debut"].isna() & period_rank_fin.notna()
    inferred.loc[mask] = period_rank_fin[mask]
    source.loc[mask] = "rang_fin"

    inferred.loc[conflicting_base] = None
    source.loc[conflicting_base] = None
    inferred.loc[unresolved_copy] = None
    source.loc[unresolved_copy] = None

    weekly_cycle = citations.str.contains(PATTERN_WEEKLY_CYCLE, regex=True)
    not_month = (inferred == "mensuel") & weekly_cycle
    inferred.loc[not_month] = None
    source.loc[not_month] = None

    volume_weekly = (
        inferred.isna() & llm.isna() & df["rang_debut"].isna() & _small_volume_is_weekly(df)
    )
    inferred.loc[volume_weekly] = "hebdomadaire"
    source.loc[volume_weekly] = "volume_hebdo"

    ladder_weekly = inferred.isna() & ladder
    inferred.loc[ladder_weekly] = "hebdomadaire"
    source.loc[ladder_weekly] = "volume_hebdo"

    contingent_mask = inferred.isna() & contingent_annual
    inferred.loc[contingent_mask] = "annuel"
    source.loc[contingent_mask] = "contingent_annuel"

    tier_max = pd.concat(
        [
            df["rang_debut"],
            df["rang_fin"],
            df["volume_heures_debut"],
            df["volume_heures_fin"],
        ],
        axis=1,
    ).max(axis=1)
    chain_max = tier_max.groupby([df["reference"], df["citation_exacte"]]).transform("max")
    annual_chain = (
        (chain_max > 208) & (chain_max <= 800) & ~weekly_cycle & (tier_max > 119)
    )
    annual_wording = (
        citations.str.contains(PATTERN_ANNUAL_HOURS, regex=True) & (tier_max > 119)
    )
    annual_tier = (annual_chain | annual_wording) & (
        (inferred == "mensuel") | (inferred.isna() & llm.isna())
    )
    inferred.loc[annual_tier] = "annuel"
    source.loc[annual_tier & source.isna()] = "rang"

    # --- Volume-only tiers: the period is decided from the volume alone ---
    volume_only = (
        df["rang_debut"].isna()
        & df["rang_fin"].isna()
        & (df["volume_heures_debut"].notna() | df["volume_heures_fin"].notna())
    )
    vol_max = df[["volume_heures_debut", "volume_heures_fin"]].max(axis=1)
    annual_count = citations.str.contains(PATTERN_ANNUAL_COUNT, regex=True)

    # V1: the row's own annual seuil decides.
    mask = volume_only & inferred.isna() & llm.isna() & df["periode_seuil"].isin(
        ["annuel", "contingent_annuel"]
    )
    inferred.loc[mask] = "annuel"
    source.loc[mask] = "periode_seuil"

    # V2: a weekly seuil with a volume within the weekly overtime bounds.
    mask = (
        volume_only
        & inferred.isna()
        & llm.isna()
        & df["periode_seuil"].eq("hebdomadaire")
        & vol_max.le(49)
    )
    inferred.loc[mask] = "hebdomadaire"
    source.loc[mask] = "periode_seuil"

    # V3: open 9-> tier of the statutory weekly scale.
    mask = (
        volume_only
        & inferred.isna()
        & llm.isna()
        & (df["volume_heures_debut"] == 9)
        & df["volume_heures_fin"].isna()
        & df["periode_seuil"].isna()
        & ~annual_count
    )
    inferred.loc[mask] = "hebdomadaire"
    source.loc[mask] = "volume_hebdo"

    # V4: an explicit annual count wording in the citation.
    mask = volume_only & inferred.isna() & llm.isna() & annual_count
    inferred.loc[mask] = "annuel"
    source.loc[mask] = "citation_annuelle"

    # R4c: the LLM period is contradicted by an annual count wording.
    mask = (
        volume_only
        & inferred.isna()
        & llm.isin(["hebdomadaire", "mensuel"])
        & vol_max.gt(49)
        & annual_count
    )
    inferred.loc[mask] = "annuel"
    source.loc[mask] = "citation_annuelle"

    # R4a: the volume exceeds what a month or a quarter can hold.
    mask = (
        volume_only
        & inferred.isna()
        & llm.isin(["hebdomadaire", "mensuel"])
        & vol_max.gt(208)
        & vol_max.le(800)
        & ~weekly_cycle
    )
    inferred.loc[mask] = "annuel"
    source.loc[mask] = "volume_annuel"

    # R4b: a weekly value above the weekly overtime maximum; mensuel is kept
    # here because 108-208 hours are monthly-smoothed hourly rates.
    mask = (
        volume_only
        & inferred.isna()
        & llm.eq("hebdomadaire")
        & vol_max.gt(108)
        & vol_max.le(208)
        & ~weekly_cycle
    )
    inferred.loc[mask] = "annuel"
    source.loc[mask] = "volume_annuel"

    # R4d: a weekly value a month can hold but a week cannot, with no wording.
    volume_hors_bande = (
        volume_only
        & inferred.isna()
        & llm.eq("hebdomadaire")
        & vol_max.gt(49)
        & vol_max.le(108)
        & ~weekly_cycle
        & ~annual_count
    )

    # Text period: a row that no rule determines takes the reference period
    # named by its own citation as a last resort. The rows whose LLM value is
    # already kept (conserve) and the sans_valeur rows are not touched.
    no_value = (
        df[["rang_debut", "rang_fin", "volume_heures_debut", "volume_heures_fin"]]
        .isna()
        .all(axis=1)
    )
    undetermined = (
        inferred.isna()
        & ~(no_value & llm.isna())
        & (
            llm.isna()
            | llm.eq("trimestriel")
            | conflicting_base
            | unresolved_copy
            | volume_hors_bande
        )
    )
    text_period = citations.map(_text_reference_period)
    text_mask = undetermined & text_period.notna()
    inferred.loc[text_mask] = text_period[text_mask]
    source.loc[text_mask] = "texte"

    # Trimestriel-unconfirmed rows: the LLM read trimestriel and no rule
    # confirmed it. The rows whose own tier or citation pins a period are
    # resolved here; the value-less ones become sans_valeur in the status
    # block. Reminder rows are left to the rappel rule.
    tnc = undetermined & inferred.isna() & llm.eq("trimestriel") & ~no_value
    tnc = tnc & ~df["nature"].eq("rappel")
    tnc_resolved = pd.Series(False, index=df.index)
    if tnc.any():
        tnc_idx = tnc[tnc].index
        bounds = df.loc[
            tnc_idx, ["rang_debut", "rang_fin", "volume_heures_debut", "volume_heures_fin"]
        ]
        rmin = bounds.iloc[:, :2].min(axis=1)
        rmax = bounds.iloc[:, :2].max(axis=1)
        vmin = bounds.iloc[:, 2:].min(axis=1)
        vmax = bounds.iloc[:, 2:].max(axis=1)
        got = pd.Series(
            [
                _unconfirmed_trimestriel_period(cit, a, b, c, d)
                for cit, a, b, c, d in zip(
                    citations.loc[tnc_idx], rmin, rmax, vmin, vmax, strict=True
                )
            ],
            index=tnc_idx,
            dtype=object,
        )
        resolved = got.dropna().index
        inferred.loc[resolved] = [p for p, _ in got.loc[resolved]]
        source.loc[resolved] = [s for _, s in got.loc[resolved]]
        tnc_resolved.loc[resolved] = True

    # Shared period: the tiers of one mention count on the same reference
    # period. A mention holding the statutory 8/9 scale is weekly (16/17 its
    # doubled biweekly form); otherwise its undetermined tiers take the period
    # of their rule-anchored sibling tiers when those form one continuous
    # scale with at most two rates.
    work = df[
        [
            "taux_valeur",
            "volume_heures_debut",
            "volume_heures_fin",
            "rang_debut",
            "rang_fin",
        ]
    ].assign(inferred=inferred, source=source)
    grouped = work.groupby([df["reference"], df["citation_exacte"]], sort=False)
    shared_period = pd.Series(
        {key: _citation_shared_period(g) for key, g in grouped}, dtype=object
    )
    shared_period = pd.Series(
        shared_period.reindex(
            pd.MultiIndex.from_arrays([df["reference"], df["citation_exacte"]])
        ).to_numpy(),
        index=df.index,
        dtype=object,
    )
    shared_mask = undetermined & inferred.isna() & shared_period.notna()
    inferred.loc[shared_mask] = shared_period[shared_mask]
    source.loc[shared_mask] = "bareme"

    # A reminder of a rule keeps the period the LLM read from that rule.
    rappel_mask = undetermined & inferred.isna() & df["nature"].eq("rappel") & llm.notna()
    inferred.loc[rappel_mask] = llm[rappel_mask]
    source.loc[rappel_mask] = "llm"

    # A global per-hour rate stated on an annual contingent or quota is annual.
    volume1 = df[["volume_heures_debut", "volume_heures_fin"]].max(axis=1) == 1
    annual_contingent = citations.str.contains(
        r"(?i)(?:contingent|quota)"
    ) & citations.str.contains(r"(?i)annuel")
    annual_contingent_mask = undetermined & inferred.isna() & volume1 & annual_contingent
    inferred.loc[annual_contingent_mask] = "annuel"
    source.loc[annual_contingent_mask] = "contingent_annuel"

    # Unresolved copy with a known threshold: the tier sits within 10 hours
    # of the threshold, so it belongs to the threshold's period.
    copy_seuil_mask = (
        undetermined
        & inferred.isna()
        & unresolved_copy
        & df["seuil_declenchement"].notna()
        & df["periode_seuil"].notna()
        & (df["rang_debut"] - df["seuil_declenchement"]).le(10)
    )
    inferred.loc[copy_seuil_mask] = df["periode_seuil"][copy_seuil_mask]
    source.loc[copy_seuil_mask] = "copie_seuil"

    has_llm = llm.notna()
    has_inferred = inferred.notna()
    status = pd.Series(None, index=df.index, dtype=object)
    status.loc[has_llm & (~has_inferred | (llm == inferred))] = "conserve"
    status.loc[has_llm & has_inferred & (llm != inferred)] = "corrige"
    status.loc[~has_llm & has_inferred] = "impute"
    status.loc[~has_llm & ~has_inferred] = "ambigu"
    trimestriel_unconfirmed = (llm == "trimestriel") & ~has_inferred
    status.loc[trimestriel_unconfirmed] = "ambigu"
    status.loc[trimestriel_unconfirmed & no_value] = "sans_valeur"
    last_resort = (
        text_mask
        | shared_mask
        | rappel_mask
        | annual_contingent_mask
        | tnc_resolved
        | copy_seuil_mask
    )
    status.loc[conflicting_base & ~last_resort] = "ambigu"
    status.loc[unresolved_copy & ~last_resort] = "ambigu"
    status.loc[volume_hors_bande & ~last_resort] = "ambigu"

    reason = pd.Series(None, index=df.index, dtype=object)
    reason.loc[clear_rank] = "rang_copie"
    reason.loc[df["rang_debut"].between(1, 14)] = "rang_sous_15"
    reason.loc[df["rang_debut"].between(14, 24, inclusive="neither")] = "basse_valeur"
    out_of_band = df["rang_debut"].notna() & (
        df["rang_debut"].between(49, 119)
        | df["rang_debut"].between(209, 399)
        | df["rang_debut"].between(625, 799)
        | df["rang_debut"].between(1249, 1399)
    )
    reason.loc[out_of_band] = "rang_hors_bande"
    reason.loc[df["rang_debut"].between(400, 624)] = "bande_trimestrielle"
    reason.loc[no_value] = "sans_valeur"
    status.loc[~has_llm & ~has_inferred & no_value] = "sans_valeur"
    reason.loc[trimestriel_unconfirmed] = "trimestriel_non_confirme"
    reason.loc[conflicting_base] = "conflit_base"
    reason.loc[unresolved_copy] = "copie_indeterminee"
    reason.loc[volume_hors_bande] = "volume_hors_bande"
    reason.loc[(status == "ambigu") & reason.isna()] = "volume_non_traite"

    df["periode_decompte"] = inferred.where(has_inferred, llm)
    df.loc[status.isin(["ambigu", "sans_valeur"]), "periode_decompte"] = np.nan
    source.loc[has_llm & ~has_inferred] = "llm"
    unresolvable = status.isin(["ambigu", "sans_valeur"])
    source.loc[unresolvable] = reason[unresolvable]
    df["periode_decompte_statut"] = status
    df["periode_decompte_source"] = source
    return df


def resolve_volume_queue(df: pd.DataFrame) -> pd.DataFrame:
    """
    Resolve the volume-only rows that remain in the re-reading queue.

    These rows carry a volume (overtime-hour counter) but no rank and no LLM
    period.  The period is inferred from the volume magnitude, the triggering
    threshold, and period words in the citation.  A volume that is actually a
    rank (hour number in the period) is flagged with ``est_rang`` and
    ``rang_type``.

    Rules (first match wins):
      R1  seuil=mensuel, vmax<=61, no annual wording  -> mensuel
      R2  vmax>800                                    -> annuel
      R3  seuil>=1500                                 -> annuel
      R4  annual word in citation, vmax>=63           -> annuel
      R5  monthly word in citation, vmax<=61          -> mensuel
      R6a weekly word in citation, vmax<=24           -> hebdomadaire
      R6b weekly word in citation, 24<vmax<=50        -> hebdomadaire

    Rank detection (flag, does not change the period):
      rang_annuel   vmin>=1608
      rang_mensuel  vmin in [152,208] + ordinal "Nème heure" (not "suppl.")
      rang_hebdo    vmin in [36,48] + weekly word
    """
    df = df.copy()
    queue = df["periode_decompte_statut"].eq("ambigu")
    vol = (
        queue
        & df["rang_debut"].isna()
        & df["rang_fin"].isna()
        & (df["volume_heures_debut"].notna() | df["volume_heures_fin"].notna())
    )
    if not vol.any():
        return df

    idx = df.index[vol]
    vol_max = df.loc[idx, ["volume_heures_debut", "volume_heures_fin"]].max(axis=1)
    vol_min = df.loc[idx, ["volume_heures_debut", "volume_heures_fin"]].min(axis=1)
    citations = df.loc[idx, "citation_exacte"].fillna("").map(_normalise_citation).astype(object)
    seuil = df.loc[idx, "seuil_declenchement"]
    per_seuil = df.loc[idx, "periode_seuil"]

    has_annual = citations.str.contains(PATTERN_ANNUAL_WORD, regex=True)
    has_monthly = citations.str.contains(PATTERN_MONTHLY_WORD, regex=True)
    has_weekly = citations.str.contains(PATTERN_WEEKLY_WORD, regex=True)
    has_contingent_annual = citations.str.contains(PATTERN_CONTINGENT_ANNUAL, regex=True)

    # --- Period rules (first match wins) ---
    r1 = per_seuil.eq("mensuel") & vol_max.le(61) & ~has_contingent_annual
    r2 = vol_max.gt(800)
    r3 = seuil.notna() & seuil.ge(1500)
    r4 = has_annual & vol_max.ge(63)
    r5 = has_monthly & vol_max.le(61)
    r6a = has_weekly & vol_max.le(24)
    r6b = has_weekly & vol_max.gt(24) & vol_max.le(50)

    period = pd.Series(None, index=idx, dtype=object)
    source = pd.Series(None, index=idx, dtype=object)

    mask = r1
    period[mask] = "mensuel"
    source[mask] = "vol_r1_seuil_mensuel"

    mask = r2 & period.isna()
    period[mask] = "annuel"
    source[mask] = "vol_r2_super_volume"

    mask = r3 & period.isna()
    period[mask] = "annuel"
    source[mask] = "vol_r3_seuil_annuel"

    mask = r4 & period.isna()
    period[mask] = "annuel"
    source[mask] = "vol_r4_annuel_cite"

    mask = r5 & period.isna()
    period[mask] = "mensuel"
    source[mask] = "vol_r5_mensuel_cite"

    mask = r6a & period.isna()
    period[mask] = "hebdomadaire"
    source[mask] = "vol_r6a_hebdo_volume"

    mask = r6b & period.isna()
    period[mask] = "hebdomadaire"
    source[mask] = "vol_r6b_hebdo_rang"

    # --- Rank detection (flag) ---
    est_rang = pd.Series(False, index=idx)
    rang_type = pd.Series(None, index=idx, dtype=object)

    # rang_annuel: vmin >= 1608
    m = vol_min.ge(1608)
    est_rang[m] = True
    rang_type[m] = "rang_annuel"

    # rang_mensuel: vmin in [152, 208] + ordinal "Nème heure" (not "suppl.")
    m = vol_min.between(152, 208)
    if m.any():
        ordinal_ok = citations[m].map(
            lambda c: any(
                mm.group(1) is None for mm in PATTERN_ORDINAL_HEURE.finditer(c.lower())
            )
        )
        m2 = m.copy()
        m2[m] = ordinal_ok
        est_rang[m2] = True
        rang_type[m2] = "rang_mensuel"

    # rang_hebdo: vmin in [36, 48] + weekly word
    m = vol_min.between(36, 48) & has_weekly
    est_rang[m] = True
    rang_type[m] = "rang_hebdo"

    # --- Apply to df ---
    resolved = period.notna()
    if resolved.any():
        df.loc[idx[resolved], "periode_decompte"] = period[resolved]
        df.loc[idx[resolved], "periode_decompte_statut"] = "impute"
        df.loc[idx[resolved], "periode_decompte_source"] = source[resolved]

    if est_rang.any():
        df.loc[idx[est_rang], "est_rang"] = True
        df.loc[idx[est_rang], "rang_type"] = rang_type[est_rang]

    return df


def triage_volume1(df: pd.DataFrame) -> pd.DataFrame:
    """
    Triage the undetermined single-hour (1, ∞) volume rows.

    These rows carry a per-hour unit volume rather than a real volume, so the
    reference period is not readable from the tier. A global rate stated on an
    annual contingent or quota is already handled upstream (annual); a
    forfait-jours rate is out of scope and dropped, its document kept as a
    no-mention row; the remaining one-off rules are left with no period and out
    of the re-reading queue.
    """
    df = df.copy()
    citations = df["citation_exacte"].fillna("").map(_normalise_citation).astype(object)
    undetermined = (
        df["periode_decompte_statut"].eq("ambigu")
        & (df[["volume_heures_debut", "volume_heures_fin"]].max(axis=1) == 1)
    )
    forfait_jour = undetermined & citations.str.contains(
        r"(?i)forfait"
    ) & citations.str.contains(r"(?i)(?:\bjours?\b|journ[ée]es?)")
    bruit = undetermined & ~forfait_jour
    df.loc[bruit, "periode_decompte"] = np.nan
    df.loc[bruit, "periode_decompte_statut"] = "bruit_volume_1"
    df.loc[bruit, "periode_decompte_source"] = "bruit_volume_1"
    if not forfait_jour.any():
        return df
    references = set(df["reference"])
    df = df.drop(index=forfait_jour[forfait_jour].index).reset_index(drop=True)
    orphaned = sorted(references - set(df["reference"]))
    if orphaned:
        df = pd.concat(
            [df, pd.DataFrame({"reference": orphaned, "nature": NO_MENTION_NATURE})],
            ignore_index=True,
        )
    return df


def add_period_seuil(df: pd.DataFrame) -> pd.DataFrame:
    """Classify the triggering threshold period and resolve its edge cases."""
    fixations = df[df["nature"] == "regle_conventionnelle"].copy()
    fixations["periode_seuil"] = [
        _period_from_threshold(value) for value in fixations["seuil_declenchement"]
    ]

    # Thresholds under 35h: part-time, daily hours or an unstated period
    attention = fixations[fixations["periode_seuil"] == "ATTENTION: moins de 35h"]
    complementary = attention[_contains(attention["citation_exacte"], PATTERN_COMPLEMENTARY)].index
    daily = attention[
        attention["periode_decompte"].isna() & (attention["seuil_declenchement"] <= 23)
    ].index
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

    # Thresholds between 200h and 800h: day rates, annual quotas, real quarters
    quarterly = fixations["periode_seuil"] == "trimestriel"
    daily_rate = (
        _contains(fixations["citation_exacte"], r"(?i)jour")
        & fixations["seuil_declenchement"].between(200, 235)
        & ~_contains(fixations["condition_particuliere"], r"(?i)contingent")
    )
    day_rates = fixations[quarterly & daily_rate].index
    fixations = fixations.drop(index=day_rates)
    df = df.drop(index=day_rates)

    quarterly = fixations["periode_seuil"] == "trimestriel"
    quota = _contains(fixations["condition_particuliere"], r"(?i)contingent") | (
        fixations["periode_decompte"] == "annuel"
    )
    quotas = fixations[
        quarterly & ~daily_rate.reindex(fixations.index, fill_value=False) & quota
    ].index
    fixations.loc[quotas, "periode_seuil"] = "contingent_annuel"

    quarterly = fixations["periode_seuil"] == "trimestriel"
    above_quarter = fixations["seuil_declenchement"] > 400
    manual = fixations[quarterly & ~above_quarter].index
    fixations.loc[manual, "periode_seuil"] = MANUAL_PERIOD

    # Thresholds between 900h and 1000h: 26-week reference period
    semester = fixations["seuil_declenchement"].between(900, 1000) & _contains(
        fixations["citation_exacte"], r"(?i)26\s*semaines"
    )
    fixations.loc[semester, "periode_seuil"] = "semestriel"
    unknown_semester = fixations["seuil_declenchement"].between(900, 1000) & ~semester
    fixations.loc[unknown_semester, "periode_seuil"] = MANUAL_PERIOD

    df["periode_seuil"] = pd.Series(np.nan, index=df.index, dtype=object)
    df.loc[fixations.index, "periode_seuil"] = fixations["periode_seuil"]
    return df


def process_year(
    year: int, drop_rcc_only: bool = True, write_llm_cache: bool = False
) -> pd.DataFrame:
    """
    Run the full post-processing for one year.

    The final step is the LLM decision that drops the RCC-only mentions; it is
    cached on S3 and only written when `write_llm_cache` is set.
    """
    raw = load_year(year)
    df, no_mention = split_mentions(raw)
    df = drop_undetailed_duplicates(df)
    df = drop_day_off_rules(df)
    df = split_tiers(df)
    df = drop_uninformative_rules(df)
    df = drop_redundant_reminders(df)
    df = resolve_undetermined(df)
    df = drop_value_less_day_rules(df)
    df = drop_special_hours_mentions(df)
    df = add_period_seuil(df)
    df = drop_intraday_and_part_time_tiers(df)
    df = drop_non_overtime_premiums(df)
    df = normalize_majoration_units(df)
    df = add_periode_decompte(df)
    df = resolve_volume_queue(df)
    if drop_rcc_only:
        df = drop_rcc_only_mentions(df, year=year, write_cache=write_llm_cache)
    df = triage_volume1(df)
    result = pd.concat([df, no_mention], ignore_index=True)
    no_mention_rows = result["nature"] == NO_MENTION_NATURE
    result.loc[no_mention_rows, "periode_decompte_statut"] = "aucune_mention"
    result.loc[no_mention_rows, "periode_decompte_source"] = "aucune_mention"
    return result.sort_values("reference", kind="stable").reset_index(drop=True)


def describe(df: pd.DataFrame) -> str:
    """Build a compact description of a processed year."""
    lines = [
        f"rows: {len(df)}",
        f"references: {df['reference'].nunique()}",
        "",
        "nature:",
        df["nature"].value_counts(dropna=False).to_string(),
        "",
        "periode_seuil:",
        df["periode_seuil"].value_counts(dropna=False).to_string(),
        "",
        "periode_decompte_statut:",
        df["periode_decompte_statut"].value_counts(dropna=False).to_string(),
        "",
        "periode_decompte_source:",
        df["periode_decompte_source"].value_counts(dropna=False).to_string(),
        "",
        "missing values (share of rows):",
        (df.isna().mean().mul(100).round(1).to_string()),
    ]
    return "\n".join(lines)
