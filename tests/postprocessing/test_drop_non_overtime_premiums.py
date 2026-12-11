"""Tests for the drop of value-less non-overtime premium mentions."""

import numpy as np
import pandas as pd
from process_majorations import drop_non_overtime_premiums


def _row(**overrides):
    row = {
        "reference": "T00000000001",
        "citation_exacte": "",
        "rang_debut": np.nan,
        "rang_fin": np.nan,
        "volume_heures_debut": np.nan,
        "volume_heures_fin": np.nan,
    }
    row.update(overrides)
    return row


def _drop(*rows):
    return drop_non_overtime_premiums(pd.DataFrame(rows))


def test_time_band_premium_is_dropped():
    citation = "50 % pour les heures effectuées entre 22 heures et 5 heures"
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_midnight_to_morning_premium_is_dropped():
    citation = "225 % pour les heures effectuées de minuit à 6 heures"
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_night_premium_is_dropped():
    result = _drop(_row(citation_exacte="Majoration de 100 % pour le travail de nuit"))
    assert result.empty


def test_holiday_premium_is_dropped():
    citation = "Jour férié : les heures travaillées font l'objet d'une majoration de 50 %"
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_weekend_premium_is_dropped():
    citation = "Majoration forfaitaire au titre d'heure effectuée le week end = + 100 %"
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_poste_premium_is_dropped():
    citation = "Demande de poste dans les 48 heures : poste majoré à 150 %"
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_day_forfait_premium_is_dropped():
    citation = (
        "Les jours réalisés au-delà du forfait en jours annuel font l'objet "
        "d'une rémunération à 125 %"
    )
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_day_rate_premium_is_dropped():
    citation = "chaque journée travaillée sera majorée de 10 % par référence au salaire journalier"
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_complementary_hours_rule_is_dropped():
    citation = "Les heures complémentaires donnent lieu à une majoration de 10 %"
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_part_time_rule_is_dropped():
    citation = "Pour les salariés à temps partiel, les heures de dépassement sont majorées de 10 %"
    result = _drop(_row(citation_exacte=citation))
    assert result.empty


def test_overtime_with_weekend_wording_is_kept():
    citation = "Les heures supplémentaires du samedi sont majorées à 50 %"
    result = _drop(_row(citation_exacte=citation))
    assert result["reference"].tolist() == ["T00000000001"]


def test_hs_abbreviation_is_kept():
    result = _drop(_row(citation_exacte="HS de nuit majorées de 40 %"))
    assert result["reference"].tolist() == ["T00000000001"]


def test_mixed_complementary_and_overtime_is_kept():
    citation = (
        "Les heures complémentaires et supplémentaires sont traitées "
        "conformément aux dispositions légales"
    )
    result = _drop(_row(citation_exacte=citation))
    assert result["reference"].tolist() == ["T00000000001"]


def test_value_row_matching_a_pattern_is_kept():
    citation = "50 % pour les heures effectuées entre 22 heures et 5 heures"
    result = _drop(_row(reference="T1", rang_debut=36, citation_exacte=citation))
    assert result["reference"].tolist() == ["T1"]


def test_flat_overtime_rate_is_kept():
    citation = "Le taux de majoration des heures supplémentaires est fixé à 25 %"
    result = _drop(_row(citation_exacte=citation))
    assert result["reference"].tolist() == ["T00000000001"]


def test_drop_and_keep_are_applied_together():
    citation = "50 % pour les heures effectuées entre 22 heures et 5 heures"
    result = _drop(
        _row(reference="T1", citation_exacte=citation),
        _row(reference="T2", citation_exacte="Les heures complémentaires sont majorées de 10 %"),
        _row(reference="T3", citation_exacte="Les heures supplémentaires sont majorées de 25 %"),
    )
    assert result["reference"].tolist() == ["T3"]
