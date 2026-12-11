"""Tests for the normalisation of majoration units."""

import numpy as np
import pandas as pd
import pytest
from process_majorations import normalize_majoration_units


def _row(**overrides):
    row = {
        "reference": "T00000000001",
        "taux_valeur": np.nan,
        "type_majoration": np.nan,
    }
    row.update(overrides)
    return row


def _normalize(*rows):
    df = pd.DataFrame(rows)
    df["taux_valeur"] = df["taux_valeur"].astype("float64")
    return normalize_majoration_units(df)


def test_total_rate_as_percentage_becomes_coefficient():
    result = _normalize(_row(taux_valeur=125, type_majoration="pourcentage"))
    assert result["taux_valeur"].iloc[0] == 1.25
    assert result["type_majoration"].iloc[0] == "coefficient"


def test_total_rate_150_becomes_1_5():
    result = _normalize(_row(taux_valeur=150, type_majoration="pourcentage"))
    assert result["taux_valeur"].iloc[0] == 1.5
    assert result["type_majoration"].iloc[0] == "coefficient"


def test_total_rate_200_becomes_2():
    result = _normalize(_row(taux_valeur=200, type_majoration="pourcentage"))
    assert result["taux_valeur"].iloc[0] == 2.0
    assert result["type_majoration"].iloc[0] == "coefficient"


def test_total_rate_with_coefficient_type_is_rescaled():
    result = _normalize(_row(taux_valeur=127, type_majoration="coefficient"))
    assert result["taux_valeur"].iloc[0] == 1.27
    assert result["type_majoration"].iloc[0] == "coefficient"


def test_fractional_total_rate_is_rescaled():
    result = _normalize(_row(taux_valeur=142.85, type_majoration="pourcentage"))
    assert result["taux_valeur"].iloc[0] == pytest.approx(1.4285)
    assert result["type_majoration"].iloc[0] == "coefficient"


def test_decimal_percentage_becomes_coefficient():
    result = _normalize(_row(taux_valeur=1.25, type_majoration="pourcentage"))
    assert result["taux_valeur"].iloc[0] == 1.25
    assert result["type_majoration"].iloc[0] == "coefficient"


def test_decimal_2_becomes_coefficient():
    result = _normalize(_row(taux_valeur=2.0, type_majoration="pourcentage"))
    assert result["taux_valeur"].iloc[0] == 2.0
    assert result["type_majoration"].iloc[0] == "coefficient"


def test_regular_percentages_are_untouched():
    result = _normalize(_row(taux_valeur=25, type_majoration="pourcentage"))
    assert result["taux_valeur"].iloc[0] == 25
    assert result["type_majoration"].iloc[0] == "pourcentage"


def test_100_is_untouched():
    result = _normalize(_row(taux_valeur=100, type_majoration="pourcentage"))
    assert result["taux_valeur"].iloc[0] == 100
    assert result["type_majoration"].iloc[0] == "pourcentage"


def test_forfait_euro_is_untouched():
    result = _normalize(_row(taux_valeur=600, type_majoration="forfait_euro"))
    assert result["taux_valeur"].iloc[0] == 600
    assert result["type_majoration"].iloc[0] == "forfait_euro"


def test_na_taux_is_untouched():
    result = _normalize(_row(type_majoration="pourcentage"))
    assert np.isnan(result["taux_valeur"].iloc[0])
    assert result["type_majoration"].iloc[0] == "pourcentage"


def test_decimal_coefficient_is_untouched():
    result = _normalize(_row(taux_valeur=1.25, type_majoration="coefficient"))
    assert result["taux_valeur"].iloc[0] == 1.25
    assert result["type_majoration"].iloc[0] == "coefficient"


def test_mixed_rows_are_normalised_together():
    result = _normalize(
        _row(reference="T1", taux_valeur=125, type_majoration="pourcentage"),
        _row(reference="T2", taux_valeur=1.5, type_majoration="pourcentage"),
        _row(reference="T3", taux_valeur=25, type_majoration="pourcentage"),
        _row(reference="T4", taux_valeur=100, type_majoration="pourcentage"),
        _row(reference="T5", taux_valeur=45, type_majoration="forfait_euro"),
    )
    expected = {
        "T1": (1.25, "coefficient"),
        "T2": (1.5, "coefficient"),
        "T3": (25, "pourcentage"),
        "T4": (100, "pourcentage"),
        "T5": (45, "forfait_euro"),
    }
    for ref, (taux, typ) in expected.items():
        row = result[result["reference"] == ref].iloc[0]
        assert row["taux_valeur"] == taux
        assert row["type_majoration"] == typ


def test_input_is_not_mutated():
    df = pd.DataFrame([_row(taux_valeur=125.0, type_majoration="pourcentage")])
    normalize_majoration_units(df)
    assert df["taux_valeur"].iloc[0] == 125
    assert df["type_majoration"].iloc[0] == "pourcentage"
