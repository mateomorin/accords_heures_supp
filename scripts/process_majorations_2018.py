#!/usr/bin/env python3
"""
Script de traitement des données de majoration pour l'année 2018.
Ce script reproduit le traitement initial du notebook et ajoute des vérifications
pour les cas indéterminés et la cohérence des périodes.
"""

import pandas as pd
import s3fs
import numpy as np
import re
from pathlib import Path

# Configuration
YEAR = 2018
SHARD_PATH = f"s3://mateomorin/legifrance/extraction/majoration/year={YEAR}/shards/"
OUTPUT_DIR = Path("temp/majoration_2018")
OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

# Initialiser S3
fs = s3fs.S3FileSystem(
    endpoint_url="https://minio.lab.sspcloud.fr",
    client_kwargs={"region_name": "us-east-1"},
)

print("=" * 80)
print("DEBUT DU TRAITEMENT POUR 2018")
print("=" * 80)

# ============================================================================
# ÉTAPE 1 : CHARGEMENT DES DONNÉES
# ============================================================================
print("\n[1] Chargement des données...")

# Charger les shards
majorations = []
for file in fs.ls(SHARD_PATH):
    majorations.append(pd.read_parquet(file, filesystem=fs))

majorations = pd.concat(majorations)
print(f"  - Lignes chargées: {len(majorations)}")

# Filtrer les erreurs
majorations = majorations[pd.col("erreur").isna()]
print(f"  - Après filtrage erreur: {len(majorations)}")

# Charger les métadonnées
metadata = pd.read_parquet(f"s3://mateomorin/legifrance/metadata/acco_metadata_{YEAR}.parquet")
print(f"  - Métadonnées chargées: {len(metadata)}")

# Séparer
majorations_metadata = majorations.drop(columns=["mentions"])
majorations = majorations[["reference", "mentions"]]
print(f"  - Shape final: {majorations.shape}")

# ============================================================================
# ÉTAPE 2 : TRAITEMENT INITIAL (comme dans le notebook)
# ============================================================================
print("\n[2] Traitement initial...")

# Explode mentions
majorations = majorations.explode("mentions")
majorations = pd.concat(
    [
        majorations.drop(columns=["mentions"]),
        pd.json_normalize(majorations["mentions"])
    ],
    axis=1
)
majorations.reset_index(drop=True, inplace=True)
print(f"  - Après explosion mentions: {len(majorations)}")

# Supprimer les doublons non informatifs
same_kind_cols = ["reference", "nature", "population_concernee"]
duplicated_same_kind = majorations[majorations[same_kind_cols].duplicated(keep=False)]
ref_dup_with_paliers = duplicated_same_kind[pd.col("paliers").apply(len) >= 1]["reference"].to_list()
empty_but_dup_with_paliers = duplicated_same_kind[
    pd.col("reference").isin(ref_dup_with_paliers) & (pd.col("paliers").apply(len) == 0)
].index

print(f"  - Lignes supprimées (doublons non détaillés): {len(empty_but_dup_with_paliers)}")
majorations.drop(index=empty_but_dup_with_paliers, inplace=True)

# Supprimer les mentions week-ends/jours fériés sans heures sup
pattern_day_off = r"(?i)\b(?:week-?ends?|fins?\s+de\s+semaine|jours?\s+fériés?|samedis?|dimanches?)\b"
pattern_overtime = r"(?i)\b(?:heures?\s+supp?(?:l[ée]mentaires?)?|h\.?\s*supp?\.?|hs|temps\s+supp?(?:l[ée]mentaire)?)\b"

day_off = majorations[pd.col("citation_exacte").str.contains(pattern_day_off)]
day_off_not_overtime = day_off[~pd.col("citation_exacte").str.contains(pattern_overtime)].index

print(f"  - Lignes supprimées (week-ends/jours fériés sans heures sup): {len(day_off_not_overtime)}")
majorations.drop(index=day_off_not_overtime, inplace=True)

# Explode paliers
majorations = majorations.explode("paliers")
majorations = pd.concat(
    [
        majorations.drop(columns=["paliers"]),
        pd.json_normalize(majorations["paliers"])
    ],
    axis=1
)
print(f"  - Après explosion paliers: {len(majorations)}")

# Supprimer les règles non informatives
new_rules = majorations[pd.col("nature") == "regle_conventionnelle"]
informative_col = ["rang_debut", "rang_fin", "volume_heures_debut", "volume_heures_fin", "taux_valeur"]
uninformative_rules = new_rules[new_rules[informative_col].isna().all(axis=1)].index

print(f"  - Lignes supprimées (règles non informatives): {len(uninformative_rules)}")
majorations.drop(index=uninformative_rules, inplace=True)

# Traiter les rappels redondants
majorations.reset_index(drop=True, inplace=True)

default_premium_mask_1 = (
    (pd.col("volume_heures_debut") == 1)
    & (pd.col("volume_heures_fin") == 8)
    & (pd.col("taux_valeur") == 25)
)

default_premium_mask_2 = (
    (pd.col("volume_heures_debut") == 9)
    & (pd.col("volume_heures_fin").isna())
    & (pd.col("taux_valeur") == 50)
)

old_and_new = majorations.groupby(['reference', 'population_concernee']).filter(
    lambda g: set(['rappel', 'regle_conventionnelle']).issubset(g['nature'])
)
old_and_new = old_and_new.assign(is_m1=default_premium_mask_1, is_m2=default_premium_mask_2)

new_but_old = old_and_new.groupby(["reference", "population_concernee"]).filter(
    lambda g: g["is_m1"].any() and g["is_m2"].any()
)

remove_old = new_but_old[pd.col("nature") == "rappel"].index
fix_new = new_but_old[
    (pd.col("nature") == "regle_conventionnelle")
    & (pd.col("is_m1") | pd.col("is_m2"))
].index

print(f"  - Lignes supprimées (rappels redondants): {len(remove_old)}")
print(f"  - Lignes mises à jour en rappel: {len(fix_new)}")

majorations.loc[fix_new, "nature"] = "rappel"
majorations.drop(index=remove_old, inplace=True)

print(f"\n  => Dataset après traitement initial: {len(majorations)} lignes")

# ============================================================================
# ÉTAPE 3 : TRAITEMENT DES INDÉTERMINÉS
# ============================================================================
print("\n[3] Traitement des indéterminés...")

# Séparer les indéterminés
indetermines = majorations[pd.col("nature") == "indeterminee"].copy()
print(f"  - Nombre d'indéterminés: {len(indetermines)}")

# Vérifier ceux avec champs informatifs
has_info = indetermines[informative_col].notna().any(axis=1)
indetermines_with_info = indetermines[has_info]
indetermines_no_info = indetermines[~has_info]

print(f"  - Avec champs informatifs: {len(indetermines_with_info)}")
print(f"  - Sans champs informatifs: {len(indetermines_no_info)}")

# Analyser citation_exacte pour les indéterminés AVEC champs informatifs
pattern_heures_sup = r"(?i)\b(heures?\s+supp(?:l[ée]mentaires?)?|h\.?\s*supp?\.?|hs|majoration\s+(?:des\s+)?heures?\s+supp)\b"
pattern_horaires_particuliers = r"(?i)\b(nuit|après\s+\d{1,2}h|soir|weekend|dimanche|férié|samedi|travail\s+de\s+nuit|horaires?\s+décalés?)\b"

# Cas 1: Mentionne heures sup → garder (déjà avec champs informatifs)
indetermines_heures_sup = indetermines_with_info[
    indetermines_with_info["citation_exacte"].str.contains(pattern_heures_sup, regex=True)
]

# Cas 2: Mentionne horaires particuliers SANS heures sup → supprimer
indetermines_horaires_seulement = indetermines_with_info[
    (~indetermines_with_info["citation_exacte"].str.contains(pattern_heures_sup, regex=True)) &
    (indetermines_with_info["citation_exacte"].str.contains(pattern_horaires_particuliers, regex=True))
]

# Cas 3: Ni l'un ni l'autre → ambigu
indetermines_ambiguous = indetermines_with_info[
    (~indetermines_with_info["citation_exacte"].str.contains(pattern_heures_sup, regex=True)) &
    (~indetermines_with_info["citation_exacte"].str.contains(pattern_horaires_particuliers, regex=True))
]

print(f"\n  Analyse des indéterminés AVEC champs informatifs:")
print(f"    - Mentionnent heures sup: {len(indetermines_heures_sup)}")
print(f"    - Horaires particuliers SEULEMENT: {len(indetermines_horaires_seulement)}")
print(f"    - Ambiguës: {len(indetermines_ambiguous)}")

# CHOIX À VALIDER: Que faire des indéterminés avec champs informatifs ?
# Option A: Tous les reclasser en regle_conventionnelle (comme dans le notebook original)
# Option B: Supprimer ceux qui mentionnent horaires particuliers sans heures sup

print("\n  ⚠️  CHOIX À VALIDER:")
print("    Option A: Reclasser tous les indéterminés avec champs informatifs en 'regle_conventionnelle'")
print("    Option B: Reclasser en 'regle_conventionnelle' SAUF ceux qui mentionnent horaires particuliers sans heures sup")

if len(indetermines_horaires_seulement) > 0:
    print(f"\n  Exemples d'indéterminés à supprimer (horaires particuliers sans heures sup):")
    for idx, row in indetermines_horaires_seulement.head(3).iterrows():
        print(f"    - reference: {row['reference']}")
        print(f"      citation: {row['citation_exacte'][:150]}...")

if len(indetermines_ambiguous) > 0:
    print(f"\n  Exemples d'indéterminés ambigus:")
    for idx, row in indetermines_ambiguous.head(3).iterrows():
        print(f"    - reference: {row['reference']}")
        print(f"      citation: {row['citation_exacte'][:150]}...")

# Pour l'instant, on applique Option B (plus conservatrice)
print("\n  => Application de l'Option B (suppression des horaires particuliers sans heures sup)")
majorations.drop(index=indetermines_no_info.index, inplace=True)  # Supprimer ceux sans info
majorations.drop(index=indetermines_horaires_seulement.index, inplace=True)  # Supprimer horaires particuliers

# Reclasser les autres en regle_conventionnelle
indetermines_to_keep = indetermines_with_info.index.difference(indetermines_horaires_seulement.index)
majorations.loc[indetermines_to_keep, "nature"] = "regle_conventionnelle"

print(f"  - Lignes supprimées (indéterminés): {len(indetermines_no_info) + len(indetermines_horaires_seulement)}")
print(f"  - Lignes reclassées en regle_conventionnelle: {len(indetermines_to_keep)}")

# ============================================================================
# ÉTAPE 4 : VÉRIFICATION DE LA COHÉRENCE DES PÉRIODES
# ============================================================================
print("\n[4] Vérification des périodes...")

# Calculer periode_seuil (comme dans le notebook)
def compute_periode_seuil(x):
    if pd.isna(x):
        return np.nan
    if x < 35:
        return "ATTENTION: moins de 35h"
    if x <= 48:
        return "hebdomadaire"
    if x <= 200:
        return "mensuel"
    if x <= 800:
        return "trimestriel"
    if x <= 2200:
        return "annuel"
    else:
        return "ATTENTION: plus de 2200h"

fixations = majorations[majorations["nature"] == "regle_conventionnelle"].copy()
fixations["periode_seuil"] = fixations["seuil_declenchement"].apply(compute_periode_seuil)

# Vérifier la cohérence avec citation_exacte
pattern_periods = {
    "hebdomadaire": r"(?i)\b(par\s+(?:la\s+)?semaine|hebdomadaire|chaque\s+semaine|par\s+semaine)\b",
    "mensuel": r"(?i)\b(par\s+(?:le\s+)?mois|mensuel|chaque\s+mois|par\s+mois)\b",
    "trimestriel": r"(?i)\b(par\s+trimestre|trimestriel|chaque\s+trimestre)\b",
    "annuel": r"(?i)\b(par\s+(?:l'?|le\s+)?an|annuel|chaque\s+an|par\s+an|sur\s+l'?an|année)\b"
}

print("  - Cohérence entre periode_seuil et citation_exacte:")
coherence_results = {}
for periode, pattern in pattern_periods.items():
    mask = fixations["citation_exacte"].str.contains(pattern, regex=True)
    if mask.sum() > 0:
        match = (fixations.loc[mask, "periode_seuil"] == periode).sum()
        mismatch = (~(fixations.loc[mask, "periode_seuil"] == periode)).sum()
        coherence_results[periode] = {"match": match, "mismatch": mismatch}
        print(f"    {periode}: {match} matchs, {mismatch} incohérences")

# Trouver les incohérences
incoherences = []
for periode, pattern in pattern_periods.items():
    mask = fixations["citation_exacte"].str.contains(pattern, regex=True)
    mismatch = fixations.loc[mask, "periode_seuil"] != periode
    if mismatch.sum() > 0:
        for idx, row in fixations.loc[mask & mismatch].iterrows():
            incoherences.append({
                "reference": row["reference"],
                "citation": row["citation_exacte"][:100],
                "periode_seuil": row["periode_seuil"],
                "seuil_declenchement": row["seuil_declenchement"],
                "expected": periode
            })

print(f"\n  - Nombre total d'incohérences: {len(incoherences)}")

if len(incoherences) > 0:
    print("\n  ⚠️  EXEMPLES D'INCOHÉRENCES:")
    for inc in incoherences[:5]:
        print(f"    - reference: {inc['reference']}")
        print(f"      citation: {inc['citation']}...")
        print(f"      periode_seuil: {inc['periode_seuil']}, attendu: {inc['expected']}")
        print(f"      seuil_declenchement: {inc['seuil_declenchement']}")
        print()

# CHOIX VALIDÉ: Option A - Garder periode_seuil tel quel (basé sur seuil_declenchement)
print("  ✅ CHOIX VALIDÉ: Option A - Garder periode_seuil tel quel (basé sur seuil_declenchement)")

# ============================================================================
# ÉTAPE 5 : SUPPRESSION DES MENTIONS NON PERTINENTES (majorations non-heures sup)
# ============================================================================
print("\n[5] Suppression des mentions non pertinentes...")

# Filtrer les fixations qui pourraient être des majorations non-heures sup
# On cherche dans citation_exacte des mots-clés indiquant des horaires particuliers
pattern_non_heures_sup = r"(?i)\b(nuit|après\s+\d{1,2}h|soir|weekend|dimanche|férié|samedi|travail\s+de\s+nuit|horaires?\s+décalés?|travail\s+nocturne|prime\s+de\s+nuit)\b"

# Mais on veut garder celles qui mentionnent AUSSI heures sup
potential_non_heures_sup = majorations[
    majorations["citation_exacte"].str.contains(pattern_non_heures_sup, regex=True)
]

# Parmi celles-ci, identifier celles qui NE mentionnent PAS heures sup
non_heures_sup = potential_non_heures_sup[
    ~potential_non_heures_sup["citation_exacte"].str.contains(pattern_heures_sup, regex=True)
]

print(f"  - Lignes avec mots-clés 'horaires particuliers': {len(potential_non_heures_sup)}")
print(f"  - Lignes à supprimer (horaires particuliers SANS heures sup): {len(non_heures_sup)}")

if len(non_heures_sup) > 0:
    print("\n  Exemples de lignes supprimées:")
    for idx, row in non_heures_sup.head(5).iterrows():
        print(f"    - reference: {row['reference']}")
        print(f"      citation: {row['citation_exacte'][:150]}...")
        print(f"      type_majoration: {row.get('type_majoration', 'N/A')}")
        print()

print("\n  ✅ CHOIX VALIDÉ: Option A - Supprimer toutes les lignes qui mentionnent horaires particuliers sans heures sup")

# Appliquer la suppression
majorations.drop(index=non_heures_sup.index, inplace=True)
print(f"  - Lignes supprimées: {len(non_heures_sup)}")

# ============================================================================
# ÉTAPE 6 : REDRESSEMENT DE periode_decompte
# ============================================================================
print("\n[6] Redressement de periode_decompte...")

# On travaille uniquement sur les regle_conventionnelle (fixations)
fixations = majorations[majorations["nature"] == "regle_conventionnelle"].copy()

# Fonction pour calculer periode_decompte à partir de rang_debut
def compute_periode_decompte_from_rang(x):
    if pd.isna(x):
        return np.nan
    if x < 35:
        return "ATTENTION: moins de 35h"
    if x <= 48:
        return "hebdomadaire"
    if x <= 200:
        return "mensuel"
    if x <= 800:
        return "trimestriel"
    if x <= 2200:
        return "annuel"
    else:
        return "ATTENTION: plus de 2200h"

# Appliquer sur rang_debut (priorité)
fixations["periode_decompte_redr"] = fixations["rang_debut"].apply(compute_periode_decompte_from_rang).astype(str)

# Pour les lignes où rang_debut est NaN, essayer avec rang_fin
mask_rang_debut_na = fixations["rang_debut"].isna()
rang_fin_periods = fixations.loc[mask_rang_debut_na, "rang_fin"].apply(compute_periode_decompte_from_rang).astype(str)
fixations.loc[mask_rang_debut_na, "periode_decompte_redr"] = rang_fin_periods.values

# Pour les lignes où rang_debut et rang_fin sont NaN, essayer avec volume_heures_debut
def compute_periode_decompte_from_volume(x):
    if pd.isna(x):
        return np.nan
    if x <= 14:
        return "hebdomadaire"
    if x <= 60:
        return "mensuel"
    if x <= 200:
        return "trimestriel"
    if x <= 600:
        return "annuel"
    else:
        return "ATTENTION: plus de 600h"

mask_rang_na = fixations["rang_debut"].isna() & fixations["rang_fin"].isna()
fixations.loc[mask_rang_na, "periode_decompte_redr"] = fixations.loc[mask_rang_na, "volume_heures_debut"].apply(compute_periode_decompte_from_volume)

# Pour les lignes où volume_heures_debut est NaN, essayer avec volume_heures_fin
mask_volume_debut_na = mask_rang_na & fixations["volume_heures_debut"].isna()
fixations.loc[mask_volume_debut_na, "periode_decompte_redr"] = fixations.loc[mask_volume_debut_na, "volume_heures_fin"].apply(compute_periode_decompte_from_volume)

print(f"  - Répartition periode_decompte_redr:")
print(fixations["periode_decompte_redr"].value_counts(dropna=False))

# ============================================================================
# ÉTAPE 7 : CORRECTION DES CAS SPÉCIAUX POUR periode_decompte_redr
# ============================================================================
print("\n[7] Correction des cas spéciaux pour periode_decompte_redr...")

# Cas 1: ATTENTION: moins de 35h
#   - Si volume_heures_debut ou volume_heures_fin est renseigné, c'est probablement du volume
#   - Sinon, on regarde citation_exacte

# D'abord, identifier les lignes avec "ATTENTION: moins de 35h"
attention_moins_35 = fixations[fixations["periode_decompte_redr"] == "ATTENTION: moins de 35h"]
print(f"  - Lignes avec 'ATTENTION: moins de 35h': {len(attention_moins_35)}")

# Parmi celles-ci, celles qui ont volume_heures_debut ou volume_heures_fin renseigné
has_volume = attention_moins_35["volume_heures_debut"].notna() | attention_moins_35["volume_heures_fin"].notna()
print(f"    - Avec volume_heures_* renseigné: {has_volume.sum()}")

# Pour celles avec volume, on considère que rang_debut était en réalité un volume
# Donc on recalcule periode_decompte_redr à partir de volume_heures_fin (priorité)
for idx, row in attention_moins_35[has_volume].iterrows():
    if pd.notna(row["volume_heures_fin"]):
        fixations.at[idx, "periode_decompte_redr"] = compute_periode_decompte_from_volume(row["volume_heures_fin"])
    elif pd.notna(row["volume_heures_debut"]):
        fixations.at[idx, "periode_decompte_redr"] = compute_periode_decompte_from_volume(row["volume_heures_debut"])

# Pour celles sans volume, on regarde si citation_exacte mentionne une période
pattern_hebdo = r"(?i)\b(par\s+(?:la\s+)?semaine|hebdomadaire|chaque\s+semaine)\b"
pattern_mensuel = r"(?i)\b(par\s+(?:le\s+)?mois|mensuel|chaque\s+mois)\b"
pattern_trim = r"(?i)\b(par\s+trimestre|trimestriel|chaque\s+trimestre)\b"
pattern_annuel = r"(?i)\b(par\s+(?:l'?|le\s+)?an|annuel|chaque\s+an|sur\s+l'?an|année)\b"

no_volume = attention_moins_35[~has_volume]
for idx, row in no_volume.iterrows():
    citation = row["citation_exacte"]
    if pd.notna(citation):
        if re.search(pattern_hebdo, citation):
            fixations.at[idx, "periode_decompte_redr"] = "hebdomadaire"
        elif re.search(pattern_mensuel, citation):
            fixations.at[idx, "periode_decompte_redr"] = "mensuel"
        elif re.search(pattern_trim, citation):
            fixations.at[idx, "periode_decompte_redr"] = "trimestriel"
        elif re.search(pattern_annuel, citation):
            fixations.at[idx, "periode_decompte_redr"] = "annuel"
        else:
            # Par défaut, on met hebdomadaire (comme dans ton notebook)
            fixations.at[idx, "periode_decompte_redr"] = "hebdomadaire"

print(f"  - Après correction des 'ATTENTION: moins de 35h':")
print(fixations["periode_decompte_redr"].value_counts(dropna=False))

# Cas 2: ATTENTION: plus de 2200h
attention_plus_2200 = fixations[fixations["periode_decompte_redr"] == "ATTENTION: plus de 2200h"]
print(f"\n  - Lignes avec 'ATTENTION: plus de 2200h': {len(attention_plus_2200)}")
if len(attention_plus_2200) > 0:
    print("    Exemples:")
    for idx, row in attention_plus_2200.head(3).iterrows():
        print(f"      - reference: {row['reference']}, rang_debut: {row['rang_debut']}, rang_fin: {row['rang_fin']}")
    # On les met en annuel (comme dans ton notebook)
    fixations.loc[attention_plus_2200.index, "periode_decompte_redr"] = "annuel"
    print("    → Corrigé en 'annuel'")

# ============================================================================
# ÉTAPE 8 : STATISTIQUES FINALES
# ============================================================================
print("\n[8] Statistiques finales...")

# Séparer par nature
rappels = majorations[pd.col("nature") == "rappel"]
fixations_final = majorations[pd.col("nature") == "regle_conventionnelle"]
indeterminees_final = majorations[pd.col("nature") == "indeterminee"]

print(f"\n  Répartition finale:")
print(f"    - rappel: {len(rappels)}")
print(f"    - regle_conventionnelle: {len(fixations_final)}")
print(f"    - indeterminee: {len(indeterminees_final)}")

print(f"\n  Répartition période_seuil (pour fixations):")
if "periode_seuil" in fixations.columns:
    print(fixations["periode_seuil"].value_counts(dropna=False))

print(f"\n  Répartition periode_decompte_redr (pour fixations):")
if "periode_decompte_redr" in fixations.columns:
    print(fixations["periode_decompte_redr"].value_counts(dropna=False))

# Sauvegarder les données finales
majorations.to_parquet(OUTPUT_DIR / "majorations_2018_final.parquet")
fixations.to_parquet(OUTPUT_DIR / "fixations_2018_final.parquet")
print(f"\n  Datasets sauvegardés:")
print(f"    - {OUTPUT_DIR / 'majorations_2018_final.parquet'}")
print(f"    - {OUTPUT_DIR / 'fixations_2018_final.parquet'}")

print("\n" + "=" * 80)
print("TRAITEMENT TERMINÉ")
print("=" * 80)
