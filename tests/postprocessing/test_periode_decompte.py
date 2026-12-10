"""Tests for the high-confidence accounting-period treatment."""

import numpy as np
import pandas as pd
from process_majorations import add_periode_decompte, drop_intraday_and_part_time_tiers


def _row(**overrides):
    row = {
        "reference": "T00000000001",
        "nature": "regle_conventionnelle",
        "citation_exacte": "",
        "periode_decompte": np.nan,
        "seuil_declenchement": np.nan,
        "rang_debut": np.nan,
        "rang_fin": np.nan,
        "volume_heures_debut": np.nan,
        "volume_heures_fin": np.nan,
    }
    row.update(overrides)
    return row


def _treat(*rows):
    return add_periode_decompte(pd.DataFrame(rows))


def test_base_weekly_is_imputed_from_rank_and_volume():
    result = _treat(_row(rang_debut=36, rang_fin=43, volume_heures_debut=1, volume_heures_fin=8))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "base"


def test_base_annual_is_imputed_from_rank_and_volume():
    result = _treat(_row(rang_debut=1608, volume_heures_debut=1))
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "base"


def test_base_monthly_tolerates_llm_comma_errors():
    result = _treat(_row(rang_debut=152.67, volume_heures_debut=1))
    assert result.loc[0, "periode_decompte"] == "mensuel"


def test_base_semester_is_imputed_from_rank_and_volume():
    result = _treat(_row(rang_debut=911, volume_heures_debut=1))
    assert result.loc[0, "periode_decompte"] == "semestriel"


def test_base_takes_priority_over_rank():
    result = _treat(_row(rang_debut=44, volume_heures_debut=9, periode_decompte="annuel"))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"


def test_base_end_is_used_when_start_is_missing():
    result = _treat(_row(rang_fin=43, volume_heures_fin=8))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_source"] == "base_fin"


def test_rank_fin_is_used_only_when_rank_start_is_missing():
    result = _treat(_row(rang_fin=43))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_source"] == "rang_fin"


def test_rank_fin_does_not_override_a_suspect_rank_start():
    result = _treat(_row(rang_debut=1, rang_fin=43))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_copied_rank_is_removed_and_leaves_no_inference():
    result = _treat(_row(rang_debut=1, rang_fin=20, volume_heures_debut=1, volume_heures_fin=20))
    assert pd.isna(result.loc[0, "rang_debut"])
    assert pd.isna(result.loc[0, "rang_fin"])
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_small_volume_is_weekly_from_its_upper_bound():
    result = _treat(_row(volume_heures_debut=1, volume_heures_fin=8))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "volume_hebdo"


def test_small_volume_is_weekly_without_a_lower_bound():
    result = _treat(_row(volume_heures_fin=14))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"


def test_small_volume_is_weekly_for_the_remaining_tiers():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=4),
        _row(volume_heures_debut=5, volume_heures_fin=8),
    )
    assert result["periode_decompte"].tolist() == ["hebdomadaire", "hebdomadaire"]


def test_small_volume_keeps_an_existing_llm_value():
    result = _treat(_row(volume_heures_debut=1, volume_heures_fin=8, periode_decompte="mensuel"))
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_volume_above_fourteen_hours_stays_ambiguous():
    result = _treat(_row(volume_heures_debut=1, volume_heures_fin=15), _row(volume_heures_debut=9))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert pd.isna(result.loc[1, "periode_decompte"])
    assert result["periode_decompte_statut"].tolist() == ["ambigu", "ambigu"]


def test_copied_rank_keeps_an_existing_llm_value():
    result = _treat(
        _row(
            rang_debut=1,
            rang_fin=20,
            volume_heures_debut=1,
            volume_heures_fin=20,
            periode_decompte="mensuel",
        )
    )
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_contiguous_chain_from_one_clears_the_next_rank():
    result = _treat(
        _row(
            reference="TCHAIN",
            citation_exacte="chain",
            rang_debut=1,
            rang_fin=20,
            volume_heures_debut=1,
            volume_heures_fin=20,
        ),
        _row(
            reference="TCHAIN",
            citation_exacte="chain",
            rang_debut=21,
            volume_heures_debut=21,
        ),
    )
    assert pd.isna(result.loc[0, "rang_debut"])
    assert pd.isna(result.loc[1, "rang_debut"])
    assert result.loc[1, "volume_heures_debut"] == 21
    assert result.loc[1, "periode_decompte_statut"] == "ambigu"
    assert result.loc[1, "periode_decompte_source"] == "rang_copie"


def test_chain_without_a_start_at_one_is_not_a_volume_chain():
    result = _treat(_row(rang_debut=21, volume_heures_debut=21))
    assert result.loc[0, "rang_debut"] == 21
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "copie_indeterminee"


def test_contingent_wording_clears_the_rank():
    result = _treat(
        _row(
            rang_debut=221,
            rang_fin=330,
            volume_heures_debut=221,
            volume_heures_fin=330,
            citation_exacte=(
                "de la 221ème heure supplémentaire jusqu'à la 330ème heure supplémentaire"
            ),
        )
    )
    assert pd.isna(result.loc[0, "rang_debut"])
    assert pd.isna(result.loc[0, "rang_fin"])
    assert result.loc[0, "volume_heures_debut"] == 221
    assert result.loc[0, "periode_decompte_source"] == "rang_copie"


def test_overtime_volume_wording_clears_the_rank():
    result = _treat(
        _row(
            rang_debut=131,
            volume_heures_debut=131,
            periode_decompte="annuel",
            citation_exacte="heures supplémentaires au-delà de 130 heures",
        )
    )
    assert pd.isna(result.loc[0, "rang_debut"])
    assert result.loc[0, "volume_heures_debut"] == 131
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_rank_range_wording_clears_the_volume():
    result = _treat(
        _row(
            rang_debut=1608,
            rang_fin=1790,
            volume_heures_debut=1608,
            volume_heures_fin=1790,
            periode_decompte="annuel",
            citation_exacte="1608 à 1790 heures",
        )
    )
    assert pd.isna(result.loc[0, "volume_heures_debut"])
    assert pd.isna(result.loc[0, "volume_heures_fin"])
    assert result.loc[0, "rang_debut"] == 1608
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "rang"


def test_rank_between_wording_clears_the_volume():
    result = _treat(
        _row(
            rang_debut=1592,
            rang_fin=1607,
            volume_heures_debut=1592,
            volume_heures_fin=1607,
            citation_exacte="entre 1592h et 1607h",
        )
    )
    assert pd.isna(result.loc[0, "volume_heures_debut"])
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "impute"


def test_weekly_base_35_detects_the_rank():
    result = _treat(_row(rang_debut=35, volume_heures_debut=35))
    assert pd.isna(result.loc[0, "volume_heures_debut"])
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "impute"


def test_weekly_base_plus_one_detects_the_rank():
    result = _treat(_row(rang_debut=36, volume_heures_debut=36))
    assert pd.isna(result.loc[0, "volume_heures_debut"])
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"


def test_weekly_chain_after_the_base_detects_the_rank():
    result = _treat(
        _row(
            reference="TCHAIN",
            citation_exacte="chain",
            rang_debut=35,
            rang_fin=40,
            volume_heures_debut=35,
            volume_heures_fin=40,
        ),
        _row(
            reference="TCHAIN",
            citation_exacte="chain",
            rang_debut=41,
            volume_heures_debut=41,
        ),
    )
    assert pd.isna(result.loc[1, "volume_heures_debut"])
    assert result.loc[1, "periode_decompte"] == "hebdomadaire"


def test_weekly_value_away_from_the_base_stays_ambiguous():
    result = _treat(_row(rang_debut=41, volume_heures_debut=41))
    assert result.loc[0, "rang_debut"] == 41
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_monthly_base_detects_the_rank():
    result = _treat(_row(rang_debut=151.67, volume_heures_debut=151.67))
    assert pd.isna(result.loc[0, "volume_heures_debut"])
    assert result.loc[0, "periode_decompte"] == "mensuel"


def test_monthly_base_tolerates_a_rounding_error():
    result = _treat(_row(rang_debut=151.68, volume_heures_debut=151.68))
    assert pd.isna(result.loc[0, "volume_heures_debut"])
    assert result.loc[0, "periode_decompte"] == "mensuel"


def test_monthly_value_away_from_the_base_stays_ambiguous():
    result = _treat(_row(rang_debut=160, volume_heures_debut=160, periode_decompte="mensuel"))
    assert result.loc[0, "rang_debut"] == 160
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_rank_after_an_ordinal_hour_stays_ambiguous():
    result = _treat(
        _row(
            rang_debut=141,
            volume_heures_debut=141,
            seuil_declenchement=140,
            citation_exacte=(
                "Les heures supplémentaires seront comptabilisées au-delà de la "
                "140ème heure sur la période de 4 semaines."
            ),
        )
    )
    assert result.loc[0, "rang_debut"] == 141
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "copie_indeterminee"


def test_annual_threshold_detects_the_rank():
    result = _treat(_row(rang_debut=1608, volume_heures_debut=1608))
    assert pd.isna(result.loc[0, "volume_heures_debut"])
    assert result.loc[0, "periode_decompte"] == "annuel"


def test_annual_base_value_detects_the_rank():
    result = _treat(
        _row(
            rang_debut=1607,
            volume_heures_debut=1607,
            citation_exacte="au-delà de 1 607 heures annuelles",
        )
    )
    assert result.loc[0, "rang_debut"] == 1607
    assert pd.isna(result.loc[0, "volume_heures_debut"])
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "rang"


def test_four_week_rank_stays_ambiguous():
    result = _treat(
        _row(
            rang_debut=141,
            volume_heures_debut=141,
            periode_decompte="trimestriel",
            seuil_declenchement=140,
            citation_exacte="au-delà de la 140ème heure sur une période de 4 semaines",
        )
    )
    assert result.loc[0, "rang_debut"] == 141
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "copie_indeterminee"


def test_unknown_monthly_like_value_stays_ambiguous():
    result = _treat(
        _row(
            rang_debut=201,
            volume_heures_debut=201,
            seuil_declenchement=200,
            citation_exacte="repos compensateur",
        )
    )
    assert result.loc[0, "rang_debut"] == 201
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "copie_indeterminee"


def test_low_weekly_rank_is_ambiguous():
    result = _treat(_row(rang_debut=21))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "basse_valeur"


def test_rank_just_below_24_is_ambiguous():
    result = _treat(_row(rang_debut=23.99))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_source"] == "basse_valeur"


def test_rank_24_is_weekly():
    result = _treat(_row(rang_debut=24))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_source"] == "rang"


def test_rank_48_is_weekly():
    result = _treat(_row(rang_debut=48))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"


def test_base_below_24_is_ambiguous():
    result = _treat(_row(rang_debut=100, volume_heures_debut=80))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_rank_of_nine_is_not_a_worked_hours_rank():
    result = _treat(_row(rang_debut=9))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_out_of_band_rank_is_ambiguous():
    result = _treat(_row(rang_debut=101))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_quarterly_band_is_left_ambiguous():
    result = _treat(_row(rang_debut=455))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_rank_above_2200_is_annual():
    result = _treat(_row(rang_debut=2233))
    assert result.loc[0, "periode_decompte"] == "annuel"


def test_existing_value_is_conserved_without_high_confidence_evidence():
    result = _treat(_row(periode_decompte="mensuel"))
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "llm"


def test_missing_value_without_evidence_is_ambiguous():
    result = _treat(_row())
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_existing_quarterly_value_is_left_ambiguous():
    result = _treat(_row(periode_decompte="trimestriel"))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "trimestriel_non_confirme"


def test_quarterly_value_is_corrected_by_a_high_confidence_rank():
    result = _treat(_row(rang_debut=36, periode_decompte="trimestriel"))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"


def test_conflicting_bases_are_not_resolved():
    result = _treat(
        _row(
            rang_debut=36,
            rang_fin=152,
            volume_heures_debut=1,
            volume_heures_fin=1,
            periode_decompte="hebdomadaire",
        )
    )
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "conflit_base"


def _drop(*rows):
    return drop_intraday_and_part_time_tiers(pd.DataFrame(rows))


def test_intraday_low_rank_tier_is_dropped():
    result = _drop(
        _row(reference="T1", rang_debut=20, rang_fin=24, citation_exacte="de 20h à 24h"),
        _row(reference="T2", rang_debut=36, citation_exacte="au-delà de 35 heures"),
    )
    assert result["reference"].tolist() == ["T2"]


def test_part_time_low_rank_tier_is_dropped():
    result = _drop(
        _row(
            reference="T1",
            rang_debut=21,
            citation_exacte="au-delà de la 20ème heure par semaine",
        ),
        _row(reference="T2", rang_debut=36, citation_exacte="au-delà de 35 heures"),
    )
    assert result["reference"].tolist() == ["T2"]


def test_part_time_24h_weekly_tier_is_dropped():
    result = _drop(
        _row(
            reference="T1",
            rang_debut=23.17,
            rang_fin=35,
            citation_exacte=(
                "entre 23,17 heures de travail effectif (24 heures hebdomadaire) et la 35ème heure"
            ),
        ),
    )
    assert result["reference"].tolist() == []


def test_full_time_weekly_low_rank_tier_is_kept():
    result = _drop(
        _row(
            reference="T1",
            rang_debut=1,
            rang_fin=16.25,
            volume_heures_debut=1,
            volume_heures_fin=16.25,
            citation_exacte=(
                "forfaitaire mensuelle de 167,92 heures correspondant à 38,75 heures hebdomadaires"
            ),
        ),
    )
    assert result["reference"].tolist() == ["T1"]


def test_hour_quantity_is_not_intraday():
    result = _drop(
        _row(reference="T1", rang_debut=20, citation_exacte="majorées à 125% (17h33 heures)"),
    )
    assert result["reference"].tolist() == ["T1"]


def test_annualisation_counter_low_rank_tier_is_kept():
    result = _drop(
        _row(
            reference="T1",
            rang_debut=16,
            rang_fin=30,
            citation_exacte="De la 16ème heure à la 30ème heure récupérée",
        ),
    )
    assert result["reference"].tolist() == ["T1"]


def test_intraday_wording_out_of_range_is_kept():
    result = _drop(
        _row(reference="T1", rang_debut=25, citation_exacte="de 20h à 24h"),
    )
    assert result["reference"].tolist() == ["T1"]
