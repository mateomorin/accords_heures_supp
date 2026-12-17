"""Tests for the high-confidence accounting-period treatment."""

import numpy as np
import pandas as pd
from process_majorations import (
    add_periode_decompte,
    drop_intraday_and_part_time_tiers,
    triage_volume1,
)


def _row(**overrides):
    row = {
        "reference": "T00000000001",
        "nature": "regle_conventionnelle",
        "citation_exacte": "",
        "periode_decompte": np.nan,
        "seuil_declenchement": np.nan,
        "periode_seuil": np.nan,
        "rang_debut": np.nan,
        "rang_fin": np.nan,
        "volume_heures_debut": np.nan,
        "volume_heures_fin": np.nan,
        "taux_valeur": np.nan,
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
    result = _treat(_row(volume_heures_debut=1, volume_heures_fin=15))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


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
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "rang"


def test_copied_rank_below_the_annual_band_keeps_its_reason():
    result = _treat(
        _row(
            rang_debut=121,
            rang_fin=140,
            volume_heures_debut=121,
            volume_heures_fin=140,
            citation_exacte=(
                "de la 121ème heure supplémentaire jusqu'à la 140ème heure supplémentaire"
            ),
        )
    )
    assert pd.isna(result.loc[0, "rang_debut"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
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


def test_rank_after_an_ordinal_hour_takes_the_named_cycle():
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
    assert result.loc[0, "periode_decompte"] == "4 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "texte"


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


def test_four_week_rank_corrects_the_trimestriel_llm():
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
    assert result.loc[0, "periode_decompte"] == "4 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "texte"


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


def test_rank_49_is_weekly():
    result = _treat(_row(rang_debut=49))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "rang"


def test_base_below_24_is_ambiguous():
    result = _treat(_row(rang_debut=100, volume_heures_debut=80))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_ladder_first_tier_is_moved_to_the_volume_and_weekly():
    result = _treat(_row(rang_debut=1, rang_fin=8))
    assert pd.isna(result.loc[0, "rang_debut"])
    assert pd.isna(result.loc[0, "rang_fin"])
    assert result.loc[0, "volume_heures_debut"] == 1
    assert result.loc[0, "volume_heures_fin"] == 8
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "volume_hebdo"


def test_ladder_open_tier_is_weekly():
    result = _treat(_row(rang_debut=9))
    assert pd.isna(result.loc[0, "rang_debut"])
    assert result.loc[0, "volume_heures_debut"] == 9
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "impute"


def test_ladder_second_tier_is_not_moved():
    result = _treat(_row(rang_debut=9, rang_fin=17))
    assert result.loc[0, "rang_debut"] == 9
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "rang_sous_15"


def test_ladder_with_an_llm_value_is_not_moved():
    result = _treat(_row(rang_debut=1, rang_fin=8, periode_decompte="hebdomadaire"))
    assert result.loc[0, "rang_debut"] == 1
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_out_of_band_rank_is_ambiguous():
    result = _treat(_row(rang_debut=101))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_quarterly_band_without_llm_is_annual():
    result = _treat(_row(rang_debut=455))
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "rang"


def test_quarterly_band_with_a_llm_value_is_confirmed_by_the_rank():
    result = _treat(_row(rang_debut=455, periode_decompte="trimestriel"))
    assert result.loc[0, "periode_decompte"] == "trimestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "bande_rang"


def test_rank_above_2200_is_annual():
    result = _treat(_row(rang_debut=2233))
    assert result.loc[0, "periode_decompte"] == "annuel"


def test_tier_chain_above_two_hundred_eight_is_annual():
    result = _treat(
        _row(
            reference="TCHAIN",
            citation_exacte="jusqu'à la limite de 320 heures",
            rang_debut=175,
            rang_fin=224,
        ),
        _row(
            reference="TCHAIN",
            citation_exacte="jusqu'à la limite de 320 heures",
            rang_debut=225,
            rang_fin=274,
        ),
        _row(
            reference="TCHAIN",
            citation_exacte="jusqu'à la limite de 320 heures",
            rang_debut=275,
            rang_fin=320,
        ),
    )
    assert result["periode_decompte"].tolist() == ["annuel", "annuel", "annuel"]
    assert result["periode_decompte_statut"].tolist() == ["impute", "impute", "impute"]
    assert result["periode_decompte_source"].tolist() == ["rang", "rang", "rang"]


def test_tier_chain_below_two_hundred_eight_stays_mensuel():
    result = _treat(
        _row(
            reference="TCHAIN",
            citation_exacte="jusqu'à la limite de 200 heures",
            rang_debut=151.67,
            rang_fin=200,
        )
    )
    assert result.loc[0, "periode_decompte"] == "mensuel"


def test_mensual_llm_tier_in_annual_chain_is_corrected():
    result = _treat(
        _row(
            reference="TCHAIN",
            citation_exacte="jusqu'à la limite de 350 heures",
            rang_debut=200,
            rang_fin=250,
            periode_decompte="mensuel",
        ),
        _row(
            reference="TCHAIN",
            citation_exacte="jusqu'à la limite de 350 heures",
            rang_debut=251,
            rang_fin=350,
        ),
    )
    assert result["periode_decompte"].tolist() == ["annuel", "annuel"]
    assert result["periode_decompte_statut"].tolist() == ["corrige", "impute"]


def test_mensual_tier_with_annual_hours_wording_is_annual():
    result = _treat(
        _row(
            rang_debut=131,
            rang_fin=220,
            citation_exacte="de la 131e heure annuelle à la 220e heure annuelle",
        )
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "rang"


def test_monthly_band_on_a_four_week_cycle_takes_the_named_cycle():
    result = _treat(
        _row(
            rang_debut=151.67,
            citation_exacte="sur une période de 4 semaines",
        )
    )
    assert result.loc[0, "periode_decompte"] == "4 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_four_week_chain_is_not_annual_but_named_in_text():
    result = _treat(
        _row(
            rang_debut=141,
            rang_fin=220,
            citation_exacte="au-delà de la 140ème heure sur une période de 4 semaines",
        )
    )
    assert result.loc[0, "periode_decompte"] == "4 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_monthly_band_on_a_four_week_cycle_keeps_an_annual_llm_value():
    result = _treat(
        _row(
            rang_debut=151.67,
            periode_decompte="annuel",
            citation_exacte="sur une période de 4 semaines",
        )
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_monthly_band_on_a_four_week_cycle_with_quarterly_llm_is_corrected():
    result = _treat(
        _row(
            rang_debut=151.67,
            periode_decompte="trimestriel",
            citation_exacte="sur une période de 4 semaines",
        )
    )
    assert result.loc[0, "periode_decompte"] == "4 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_copy_one_above_contingent_threshold_is_annual():
    result = _treat(
        _row(
            reference="TCONT",
            citation_exacte="le contingent annuel est fixé à 200 heures",
            rang_debut=201,
            volume_heures_debut=201,
            seuil_declenchement=200,
        ),
        _row(
            reference="TCONT",
            citation_exacte="au-delà de la 200ème heure",
            rang_debut=201,
            volume_heures_debut=201,
            seuil_declenchement=200,
        ),
    )
    assert pd.isna(result.loc[1, "rang_debut"])
    assert result.loc[1, "volume_heures_debut"] == 201
    assert result.loc[1, "periode_decompte"] == "annuel"
    assert result.loc[1, "periode_decompte_statut"] == "impute"
    assert result.loc[1, "periode_decompte_source"] == "contingent_annuel"


def test_copy_above_a_contingent_seuil_is_annual():
    result = _treat(
        _row(
            rang_debut=221,
            volume_heures_debut=221,
            seuil_declenchement=220,
            periode_seuil="contingent_annuel",
            citation_exacte="au-delà de la 220ème heure",
        )
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "contingent_annuel"


def test_copy_one_above_threshold_without_contingent_stays_ambiguous():
    result = _treat(
        _row(
            rang_debut=201,
            volume_heures_debut=201,
            seuil_declenchement=200,
            citation_exacte="au-delà de la 200ème heure",
        )
    )
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "copie_indeterminee"


def test_copy_one_above_a_weekly_threshold_stays_ambiguous():
    result = _treat(
        _row(
            rang_debut=49,
            volume_heures_debut=49,
            seuil_declenchement=48,
            citation_exacte="au-delà de la 48ème heure",
        )
    )
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "copie_indeterminee"


def test_existing_value_is_conserved_without_high_confidence_evidence():
    result = _treat(_row(periode_decompte="mensuel"))
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "llm"


def test_missing_value_without_evidence_is_sans_valeur():
    result = _treat(_row())
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "sans_valeur"
    assert result.loc[0, "periode_decompte_source"] == "sans_valeur"


def test_existing_quarterly_value_without_a_tier_is_sans_valeur():
    result = _treat(_row(periode_decompte="trimestriel"))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "sans_valeur"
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


# --- Volume-only tiers: period from the volume alone ---


def test_volume_only_annual_seuil_is_annual():
    result = _treat(_row(volume_heures_debut=1, periode_seuil="annuel"))
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "periode_seuil"


def test_volume_only_contingent_annual_seuil_is_annual():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=100, periode_seuil="contingent_annuel")
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "periode_seuil"


def test_annual_seuil_wins_over_annual_wording():
    result = _treat(
        _row(volume_heures_debut=1, citation_exacte="contingent annuel", periode_seuil="annuel")
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "periode_seuil"


def test_volume_only_weekly_seuil_small_volume_is_weekly():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=40, periode_seuil="hebdomadaire")
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "periode_seuil"


def test_volume_only_weekly_seuil_at_49_is_weekly():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=49, periode_seuil="hebdomadaire")
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"


def test_volume_only_weekly_seuil_volume_above_49_stays_ambiguous():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=100, periode_seuil="hebdomadaire")
    )
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "volume_non_traite"


def test_volume_only_open_ninth_tier_is_weekly():
    result = _treat(_row(volume_heures_debut=9))
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "volume_hebdo"


def test_volume_only_open_ninth_tier_with_annual_wording_is_annual():
    result = _treat(
        _row(volume_heures_debut=9, citation_exacte="dans la limite du contingent annuel")
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "citation_annuelle"


def test_volume_only_annual_wording_is_annual():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=130, citation_exacte="130 heures par an")
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "citation_annuelle"


def test_annual_wording_with_a_year_is_not_annual():
    result = _treat(
        _row(
            volume_heures_debut=1,
            volume_heures_fin=90,
            citation_exacte="reglées dans l'année 2024",
        )
    )
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "volume_non_traite"


def test_weekly_llm_with_annual_count_wording_is_annual():
    result = _treat(
        _row(
            volume_heures_debut=1,
            volume_heures_fin=90,
            citation_exacte="jusqu'à 90 heures supplémentaires dans l'année",
            periode_decompte="hebdomadaire",
        )
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "citation_annuelle"


def test_weekly_llm_small_volume_with_annual_wording_is_kept():
    result = _treat(
        _row(
            volume_heures_debut=1,
            volume_heures_fin=8,
            citation_exacte="dans la limite du contingent annuel",
            periode_decompte="hebdomadaire",
        )
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_volume_above_two_hundred_eight_is_annual():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=220, periode_decompte="mensuel")
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "volume_annuel"


def test_volume_above_two_hundred_eight_on_a_cycle_is_not_corrected():
    result = _treat(
        _row(
            volume_heures_debut=1,
            volume_heures_fin=220,
            citation_exacte="sur une période de 5 semaines",
            periode_decompte="hebdomadaire",
        )
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_weekly_llm_with_volume_above_one_hundred_eight_is_annual():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=110, periode_decompte="hebdomadaire")
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "volume_annuel"


def test_monthly_llm_with_smoothed_volume_is_kept():
    # 169 h = 39 h x 52 / 12: a monthly-smoothed hourly rate, not an OT counter.
    result = _treat(_row(volume_heures_debut=1, volume_heures_fin=169, periode_decompte="mensuel"))
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "llm"


def test_weekly_llm_with_volume_between_49_and_108_is_reexamined():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=70, periode_decompte="hebdomadaire")
    )
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "volume_hors_bande"


def test_weekly_llm_with_open_volume_above_49_is_reexamined():
    result = _treat(_row(volume_heures_debut=71, periode_decompte="hebdomadaire"))
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "volume_hors_bande"


def test_monthly_llm_with_volume_between_49_and_108_is_kept():
    result = _treat(_row(volume_heures_debut=1, volume_heures_fin=70, periode_decompte="mensuel"))
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_quarterly_llm_with_a_quarterly_volume_is_confirmed():
    result = _treat(_row(volume_heures_debut=455, periode_decompte="trimestriel"))
    assert result.loc[0, "periode_decompte"] == "trimestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "bande_volume"


def test_semester_llm_with_large_volume_is_kept():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=700, periode_decompte="semestriel")
    )
    assert result.loc[0, "periode_decompte"] == "semestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"


def test_unique_n_semaines_is_imputed_from_the_text():
    result = _treat(
        _row(
            volume_heures_debut=1,
            volume_heures_fin=32,
            citation_exacte="les 32 premières heures (8 heures x 4 semaines)",
        )
    )
    assert result.loc[0, "periode_decompte"] == "4 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_twelve_weeks_is_the_statutory_quarter():
    result = _treat(
        _row(
            rang_debut=421,
            periode_decompte="trimestriel",
            citation_exacte="au-delà de 420 heures sur 12 semaines consécutives",
        )
    )
    assert result.loc[0, "periode_decompte"] == "trimestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_thirteen_weeks_keeps_its_wording():
    result = _treat(
        _row(
            periode_decompte="trimestriel",
            citation_exacte="pour chaque période de référence (13 semaines)",
        )
    )
    assert result.loc[0, "periode_decompte"] == "13 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_twenty_six_weeks_is_semestriel():
    result = _treat(
        _row(
            periode_decompte="trimestriel",
            citation_exacte="au-delà de 910 heures sur la période de référence de 26 semaines",
        )
    )
    assert result.loc[0, "periode_decompte"] == "semestriel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"


def test_one_week_is_hebdomadaire():
    result = _treat(
        _row(
            periode_decompte="trimestriel",
            citation_exacte="au-delà de la durée moyenne sur une semaine",
        )
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"


def test_multiple_n_semaines_is_confirmed_by_the_quarterly_rank():
    result = _treat(
        _row(
            rang_debut=421,
            periode_decompte="trimestriel",
            citation_exacte="en moyenne sur la période de référence de 10 ou 12 semaines",
        )
    )
    assert result.loc[0, "periode_decompte"] == "trimestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "bande_rang"


def test_quatorzaine_is_two_weeks():
    result = _treat(
        _row(
            rang_debut=70,
            rang_fin=86,
            seuil_declenchement=70,
            periode_decompte="trimestriel",
            citation_exacte="entre 70 heures et 86 heures en moyenne sur la quatorzaine",
        )
    )
    assert result.loc[0, "periode_decompte"] == "2 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_quadrimestre_word_is_quadrimestre():
    result = _treat(
        _row(
            periode_decompte="trimestriel",
            citation_exacte="chaque quadrimestre opter pour le paiement de ces heures",
        )
    )
    assert result.loc[0, "periode_decompte"] == "quadrimestre"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_trimestre_word_confirms_the_llm():
    result = _treat(
        _row(
            periode_decompte="trimestriel",
            citation_exacte="au-delà de 455 heures par trimestre",
        )
    )
    assert result.loc[0, "periode_decompte"] == "trimestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_six_mois_is_semestriel():
    result = _treat(
        _row(
            periode_decompte="trimestriel",
            citation_exacte="heures effectuées au-delà de la durée moyenne sur 6 mois",
        )
    )
    assert result.loc[0, "periode_decompte"] == "semestriel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"


def test_par_mois_is_mensuel():
    result = _treat(
        _row(
            periode_decompte="trimestriel",
            citation_exacte="heures supplémentaires majorées et payées chaque mois",
        )
    )
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"


def test_kept_llm_value_is_not_overridden_by_the_text():
    result = _treat(
        _row(
            volume_heures_debut=1,
            volume_heures_fin=32,
            periode_decompte="mensuel",
            citation_exacte="les 32 premières heures sur une période de 4 semaines",
        )
    )
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "llm"


def test_sans_valeur_mention_stays_blank_despite_text():
    result = _treat(
        _row(citation_exacte="les heures de la période de 4 semaines sont majorées")
    )
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "sans_valeur"


def test_legal_eight_nine_pair_is_weekly_for_all_tiers():
    result = _treat(
        _row(periode_decompte="trimestriel", volume_heures_debut=1, volume_heures_fin=8),
        _row(periode_decompte="trimestriel", volume_heures_debut=9),
    )
    for i in (0, 1):
        assert result.loc[i, "periode_decompte"] == "hebdomadaire"
        assert result.loc[i, "periode_decompte_statut"] == "corrige"
        assert result.loc[i, "periode_decompte_source"] == "bareme"


def test_legal_sixteen_seventeen_pair_is_two_weeks():
    result = _treat(
        _row(periode_decompte="trimestriel", volume_heures_debut=1, volume_heures_fin=16),
        _row(periode_decompte="trimestriel", volume_heures_debut=17),
    )
    for i in (0, 1):
        assert result.loc[i, "periode_decompte"] == "2 semaines"
        assert result.loc[i, "periode_decompte_statut"] == "corrige"
        assert result.loc[i, "periode_decompte_source"] == "bareme"


def test_sibling_period_is_shared_on_a_continuous_scale():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=4),
        _row(periode_decompte="trimestriel", volume_heures_debut=5, volume_heures_fin=5),
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[1, "periode_decompte"] == "hebdomadaire"
    assert result.loc[1, "periode_decompte_statut"] == "corrige"
    assert result.loc[1, "periode_decompte_source"] == "bareme"


def test_sibling_period_is_not_shared_across_a_gap():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=4),
        _row(periode_decompte="trimestriel", volume_heures_debut=30, volume_heures_fin=30),
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert pd.isna(result.loc[1, "periode_decompte"])
    assert result.loc[1, "periode_decompte_statut"] == "ambigu"
    assert result.loc[1, "periode_decompte_source"] == "trimestriel_non_confirme"


def test_sibling_period_is_not_shared_with_three_rates():
    result = _treat(
        _row(taux_valeur=25, volume_heures_debut=1, volume_heures_fin=4),
        _row(
            taux_valeur=10,
            periode_decompte="trimestriel",
            volume_heures_debut=5,
            volume_heures_fin=5,
        ),
        _row(
            taux_valeur=33,
            periode_decompte="trimestriel",
            volume_heures_debut=6,
            volume_heures_fin=6,
        ),
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert pd.isna(result.loc[1, "periode_decompte"])
    assert pd.isna(result.loc[2, "periode_decompte"])
    assert result.loc[1, "periode_decompte_statut"] == "ambigu"
    assert result.loc[2, "periode_decompte_statut"] == "ambigu"


def test_sibling_period_is_shared_without_a_measurable_interval():
    result = _treat(
        _row(volume_heures_debut=1, volume_heures_fin=4),
        _row(periode_decompte="trimestriel"),
    )
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[1, "periode_decompte"] == "hebdomadaire"
    assert result.loc[1, "periode_decompte_statut"] == "corrige"


def test_reminder_keeps_the_llm_period():
    result = _treat(
        _row(nature="rappel", periode_decompte="trimestriel"),
    )
    assert result.loc[0, "periode_decompte"] == "trimestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "llm"


def test_legal_pair_beats_the_reminder_llm():
    result = _treat(
        _row(
            nature="rappel",
            periode_decompte="trimestriel",
            volume_heures_debut=1,
            volume_heures_fin=8,
        ),
        _row(nature="rappel", periode_decompte="trimestriel", volume_heures_debut=9),
    )
    for i in (0, 1):
        assert result.loc[i, "periode_decompte"] == "hebdomadaire"
        assert result.loc[i, "periode_decompte_statut"] == "corrige"
        assert result.loc[i, "periode_decompte_source"] == "bareme"


def _triage(*rows):
    return triage_volume1(_treat(*rows))


def test_annual_contingent_rate_on_unit_volume_is_annual():
    result = _treat(
        _row(
            volume_heures_debut=1,
            citation_exacte=(
                "Les heures effectuées au-delà du quota annuel de 160 heures sont "
                "majorées de 33 %."
            ),
        )
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "contingent_annuel"


def test_annual_contingent_rate_corrects_a_trimestriel_llm():
    result = _treat(
        _row(
            volume_heures_debut=1,
            periode_decompte="trimestriel",
            citation_exacte=(
                "Chaque heure réalisée au-delà du contingent annuel de 70 heures "
                "bénéficie d'une majoration de 50 %."
            ),
        )
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "contingent_annuel"


def test_triage_drops_the_forfait_jour_row_of_a_lone_mention():
    result = _triage(
        _row(
            volume_heures_debut=1,
            citation_exacte=(
                "Chaque journée travaillée au-delà du nombre de jours prévu dans "
                "la convention de forfait est majorée de 10 %."
            ),
        )
    )
    assert len(result) == 1
    assert result.loc[0, "reference"] == "T00000000001"
    assert result.loc[0, "nature"] == "aucune_mention"
    assert pd.isna(result.loc[0, "citation_exacte"])


def test_triage_keeps_the_reference_when_other_mentions_survive():
    result = _triage(
        _row(
            volume_heures_debut=1,
            citation_exacte="Chaque journée travaillée au-delà du forfait est majorée de 10 %.",
        ),
        _row(
            volume_heures_debut=1,
            volume_heures_fin=8,
            citation_exacte="Les heures au-delà de huit heures sont majorées de 25 %.",
        ),
    )
    assert len(result) == 1
    assert result.loc[0, "periode_decompte"] == "hebdomadaire"
    assert result.loc[0, "nature"] == "regle_conventionnelle"


def test_triage_marks_the_other_unit_volume_rows_as_noise():
    result = _triage(
        _row(
            volume_heures_debut=1,
            citation_exacte="Les heures supplémentaires sont majorées de 25 %.",
        ),
        _row(
            reference="T00000000002",
            volume_heures_debut=1,
            citation_exacte="Les heures effectuées le samedi sont majorées de 50 %.",
        ),
    )
    assert len(result) == 2
    for i in (0, 1):
        assert result.loc[i, "periode_decompte_statut"] == "bruit_volume_1"
        assert result.loc[i, "periode_decompte_source"] == "bruit_volume_1"
        assert pd.isna(result.loc[i, "periode_decompte"])


def test_triage_ignores_determined_unit_volume_rows():
    # A unit-volume tier already resolved to annual is kept, even when its
    # citation also mentions a forfait jour.
    result = _triage(
        _row(
            volume_heures_debut=1,
            citation_exacte=(
                "Au-delà du quota annuel, chaque journée travaillée au-delà du "
                "forfait est majorée de 10 %."
            ),
        )
    )
    assert len(result) == 1
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "impute"
    assert result.loc[0, "periode_decompte_source"] == "contingent_annuel"


# --- Trimestriel unconfirmed: the LLM said trimestriel, no rule confirmed it ---


def test_unconfirmed_quarterly_rank_band_is_trimestriel():
    result = _treat(_row(rang_debut=456, periode_decompte="trimestriel"))
    assert result.loc[0, "periode_decompte"] == "trimestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "bande_rang"


def test_unconfirmed_quadrimestre_rank_band():
    result = _treat(_row(rang_debut=677, rang_fin=744, periode_decompte="trimestriel"))
    assert result.loc[0, "periode_decompte"] == "quadrimestre"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "bande_rang"


def test_unconfirmed_rank_outside_the_bands_stays_ambiguous():
    result = _treat(_row(rang_debut=400, periode_decompte="trimestriel"))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"
    assert result.loc[0, "periode_decompte_source"] == "trimestriel_non_confirme"


def test_unconfirmed_rank_band_does_not_cross_the_band_end():
    result = _treat(_row(rang_debut=456, rang_fin=650, periode_decompte="trimestriel"))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_unconfirmed_annual_volume_band():
    result = _treat(_row(volume_heures_debut=1607, periode_decompte="trimestriel"))
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "bande_volume"


def test_unconfirmed_volume_outside_the_bands_stays_ambiguous():
    result = _treat(_row(volume_heures_debut=600, periode_decompte="trimestriel"))
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_unconfirmed_monthly_settlement_wording_is_mensuel():
    result = _treat(
        _row(
            volume_heures_debut=11,
            periode_decompte="trimestriel",
            citation_exacte="L'appréciation des heures supplémentaires se fera au mois le mois.",
        )
    )
    assert result.loc[0, "periode_decompte"] == "mensuel"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_unconfirmed_seventeen_eighteen_weeks_is_quadrimestre():
    result = _treat(
        _row(
            rang_debut=775,
            periode_decompte="trimestriel",
            citation_exacte="En fin de période de 17 semaines et de 18 semaines.",
        )
    )
    assert result.loc[0, "periode_decompte"] == "quadrimestre"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_unconfirmed_semester_wording_is_semestriel():
    result = _treat(
        _row(
            volume_heures_debut=271,
            periode_decompte="trimestriel",
            citation_exacte="A défaut de compensation avant la fin du semestre civil.",
        )
    )
    assert result.loc[0, "periode_decompte"] == "semestriel"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_unconfirmed_annual_hours_wording_is_annuel():
    result = _treat(
        _row(
            volume_heures_debut=146,
            periode_decompte="trimestriel",
            citation_exacte="au-delà de 1 607 heures et non rémunérée en cours de mois",
        )
    )
    assert result.loc[0, "periode_decompte"] == "annuel"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_unconfirmed_semester_hours_wording_is_semestriel():
    result = _treat(
        _row(
            volume_heures_debut=1,
            volume_heures_fin=120,
            periode_decompte="trimestriel",
            citation_exacte="Celles accomplies au-delà de 910 heures sur la période de référence.",
        )
    )
    assert result.loc[0, "periode_decompte"] == "semestriel"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_unconfirmed_date_window_is_quadrimestre():
    result = _treat(
        _row(
            volume_heures_debut=568.4,
            periode_decompte="trimestriel",
            citation_exacte=(
                "les heures effectuées au-delà de 568,4H sur la période courant "
                "du 1er septembre au 31 décembre 2020"
            ),
        )
    )
    assert result.loc[0, "periode_decompte"] == "quadrimestre"
    assert result.loc[0, "periode_decompte_source"] == "texte"


def test_unconfirmed_week_cycle_pair_anchors_each_tier():
    citation = (
        "au-delà de 16 heures supplémentaires (cycles de 2 semaines), de 24 heures "
        "(cycles de 3 semaines), de 32 heures (cycles de 4 semaines)"
    )
    result = _treat(
        _row(
            volume_heures_debut=16,
            volume_heures_fin=16,
            periode_decompte="trimestriel",
            citation_exacte=citation,
        ),
        _row(
            volume_heures_debut=24,
            volume_heures_fin=24,
            periode_decompte="trimestriel",
            citation_exacte=citation,
        ),
        _row(
            volume_heures_debut=32,
            volume_heures_fin=32,
            periode_decompte="trimestriel",
            citation_exacte=citation,
        ),
    )
    assert result["periode_decompte"].tolist() == ["2 semaines", "3 semaines", "4 semaines"]
    assert (result["periode_decompte_source"] == "cycle_semaines").all()


def test_unconfirmed_week_cycle_base_with_rank():
    citation = (
        "Les heures comprises entre 134,4h (soit 134h24mn) et 140h (base 4 semaines) "
        "ou entre 168h et 175h (base 5 semaines) sont payées à 100 %."
    )
    result = _treat(
        _row(
            rang_debut=135,
            rang_fin=140,
            volume_heures_debut=134.4,
            volume_heures_fin=140,
            periode_decompte="trimestriel",
            citation_exacte=citation,
        )
    )
    assert result.loc[0, "periode_decompte"] == "4 semaines"
    assert result.loc[0, "periode_decompte_statut"] == "corrige"
    assert result.loc[0, "periode_decompte_source"] == "cycle_semaines"


def test_unconfirmed_cycle_soit_x_heures():
    result = _treat(
        _row(
            rang_debut=106,
            periode_decompte="trimestriel",
            citation_exacte=(
                "les heures qui dépassent la durée de travail effectif attendu "
                "sur le cycle soit 105 heures"
            ),
        )
    )
    assert result.loc[0, "periode_decompte"] == "3 semaines"
    assert result.loc[0, "periode_decompte_source"] == "cycle_semaines"


def test_unconfirmed_au_dela_x_heures_on_the_period():
    citation = "Les heures effectuées au-delà de 70 heures sur la période sont majorées."
    result = _treat(
        _row(rang_debut=71, rang_fin=86, periode_decompte="trimestriel", citation_exacte=citation),
        _row(rang_debut=87, periode_decompte="trimestriel", citation_exacte=citation),
    )
    assert result["periode_decompte"].tolist() == ["2 semaines", "2 semaines"]
    assert (result["periode_decompte_source"] == "cycle_semaines").all()


def test_unconfirmed_cycle_de_n_semaines_anchored_on_the_rank():
    citation = (
        "Dans le cadre d'un cycle de 2 semaines : entre la 71ème heure et la 78ème heure. "
        "Dans le cadre d'un cycle de 3 semaines : entre la 106ème heure et la 117ème heure."
    )
    result = _treat(
        _row(rang_debut=71, rang_fin=78, periode_decompte="trimestriel", citation_exacte=citation),
        _row(
            rang_debut=106,
            rang_fin=117,
            periode_decompte="trimestriel",
            citation_exacte=citation,
        ),
    )
    assert result["periode_decompte"].tolist() == ["2 semaines", "3 semaines"]
    assert (result["periode_decompte_source"] == "cycle_semaines").all()


def test_unconfirmed_cycle_anchor_requires_the_stated_n():
    citation = (
        "Dans le cadre d'un cycle de 2 semaines : entre la 71ème heure et la 78ème heure. "
        "Dans le cadre d'un cycle de 3 semaines : entre la 106ème heure et la 117ème heure."
    )
    result = _treat(
        _row(rang_debut=141, rang_fin=156, periode_decompte="trimestriel", citation_exacte=citation)
    )
    assert pd.isna(result.loc[0, "periode_decompte"])
    assert result.loc[0, "periode_decompte_statut"] == "ambigu"


def test_unconfirmed_au_dela_picks_the_closest_base():
    citation = (
        "Au-delà de 140 heures sur la période de référence de 4 semaines civiles. "
        "Au-delà de 175 heures sur la période de référence de 5 semaines civiles."
    )
    result = _treat(
        _row(
            rang_debut=141,
            volume_heures_debut=141,
            periode_decompte="trimestriel",
            citation_exacte=citation,
        ),
        _row(
            rang_debut=176,
            volume_heures_debut=176,
            periode_decompte="trimestriel",
            citation_exacte=citation,
        ),
    )
    assert result["periode_decompte"].tolist() == ["4 semaines", "5 semaines"]
    assert (result["periode_decompte_source"] == "cycle_semaines").all()


def test_unconfirmed_mixed_cycles_keep_the_weekly_tiers_ambiguous():
    citation = (
        "Au-delà de 140 heures sur la période de référence de 4 semaines civiles. "
        "Au-delà de 175 heures sur la période de référence de 5 semaines civiles. "
        "Au-delà de 43 heures hebdomadaires. Au-delà de 44 heures hebdomadaires."
    )
    rows = [
        _row(
            rang_debut=rd,
            volume_heures_debut=rd,
            periode_decompte="trimestriel",
            citation_exacte=citation,
        )
        for rd in (141, 176, 44, 45)
    ]
    result = _treat(*rows)
    assert result["periode_decompte"].tolist() == ["4 semaines", "5 semaines", np.nan, np.nan]
    assert result["periode_decompte_statut"].tolist() == ["corrige", "corrige", "ambigu", "ambigu"]


def test_rappel_rows_keep_the_llm_trimestriel_value():
    result = _treat(
        _row(
            rang_debut=141,
            volume_heures_debut=141,
            periode_decompte="trimestriel",
            nature="rappel",
            citation_exacte="Toutes les heures effectuées au-delà de 140 heures sont majorées.",
        )
    )
    assert result.loc[0, "periode_decompte"] == "trimestriel"
    assert result.loc[0, "periode_decompte_statut"] == "conserve"
    assert result.loc[0, "periode_decompte_source"] == "llm"


def test_journee_low_rank_tier_is_dropped():
    result = _drop(
        _row(
            reference="T1",
            rang_debut=8,
            rang_fin=9,
            citation_exacte="la 8ème et la 9ème heure de la journée sont majorées de 25 %",
        ),
        _row(reference="T2", rang_debut=36, citation_exacte="au-delà de 35 heures"),
    )
    assert result["reference"].tolist() == ["T2"]


def test_journee_wording_out_of_range_is_kept():
    result = _drop(
        _row(
            reference="T1",
            rang_debut=30,
            citation_exacte="les heures de la journée sont majorées de 25 %",
        )
    )
    assert result["reference"].tolist() == ["T1"]
