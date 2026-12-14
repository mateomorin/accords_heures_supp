"""Tests for the RCC in natura / pecuniary decision (deterministic parts)."""

import numpy as np
import pandas as pd
from rcc_decision import (
    _vote,
    apply_decisions,
    batch_payload,
    build_candidates,
    chunk_candidates,
)

RCC_CITATION = (
    "Les heures supplémentaires donnent lieu à un repos compensateur de "
    "remplacement majoré de 25 %."
)
MONEY_CITATION = (
    "Les heures supplémentaires sont majorées de 25 % pour les huit premières "
    "heures et de 50 % pour les suivantes."
)
DUAL_CITATION = (
    "Au choix du salarié, les heures supplémentaires sont soit rémunérées "
    "majorées, soit remplacées par un repos compensateur de remplacement."
)


def _mention_row(
    reference="T00000000001",
    citation=RCC_CITATION,
    nature="regle_conventionnelle",
    taux=np.nan,
    type_majoration=None,
):
    return {
        "reference": reference,
        "nature": nature,
        "citation_exacte": citation,
        "taux_valeur": taux,
        "type_majoration": type_majoration,
    }


def _decisions(*rows):
    columns = ["reference", "citation_exacte", "mode", "raison"]
    return pd.DataFrame(rows, columns=columns)


def test_build_candidates_selects_rcc_mentions_only():
    df = pd.DataFrame(
        [
            _mention_row(citation=RCC_CITATION),
            _mention_row(citation=MONEY_CITATION),
            _mention_row(reference="T00000000002", citation=DUAL_CITATION),
            _mention_row(reference="T00000000003", citation=None),
        ]
    )
    candidates = build_candidates(df)
    assert list(candidates["reference"]) == ["T00000000001", "T00000000002"]
    assert list(candidates["citation_exacte"]) == [RCC_CITATION, DUAL_CITATION]


def test_build_candidates_dedupes_and_renders_rates():
    df = pd.DataFrame(
        [
            _mention_row(taux=25, type_majoration="pourcentage"),
            _mention_row(taux=50, type_majoration="pourcentage"),
        ]
    )
    candidates = build_candidates(df)
    assert len(candidates) == 1
    assert candidates["taux"].iloc[0] == "25% | 50%"


def test_build_candidates_renders_coefficient_rates():
    df = pd.DataFrame(
        [
            _mention_row(taux=1.25, type_majoration="coefficient"),
            _mention_row(taux=1.5, type_majoration="coefficient"),
        ]
    )
    candidates = build_candidates(df)
    assert candidates["taux"].iloc[0] == "1,25 (coefficient) | 1,5 (coefficient)"


def test_chunk_candidates_splits_by_batches_of_ten():
    df = pd.DataFrame(
        [
            {
                "reference": f"T{i:011d}",
                "citation_exacte": f"citation {i}",
                "nature": "rappel",
                "taux": "",
            }
            for i in range(23)
        ]
    )
    chunks = chunk_candidates(df)
    assert [len(chunk) for chunk in chunks] == [10, 10, 3]


def test_vote_requires_two_agreeing_passes():
    assert _vote(["in_natura", "in_natura", "pecuniaire"]) == "in_natura"
    assert _vote(["pecuniaire", "in_natura", "in_natura"]) == "in_natura"
    assert _vote(["dual_substitution"] * 3) == "dual_substitution"
    assert _vote(["in_natura", "in_natura", "in_natura"]) == "in_natura"


def test_vote_keeps_on_full_tie_as_dual_substitution():
    assert _vote(["in_natura", "pecuniaire", "dual_substitution"]) == "dual_substitution"
    assert _vote(["pecuniaire", "dual_substitution", "in_natura"]) == "dual_substitution"


def test_vote_keeps_untagged_with_fewer_than_two_passes():
    assert _vote(["in_natura"]) is None
    assert _vote(["in_natura", "pecuniaire"]) is None
    assert _vote([]) is None


def test_batch_payload_numbers_the_mentions():
    batch = pd.DataFrame(
        [
            {
                "reference": "T00000000001",
                "citation_exacte": RCC_CITATION,
                "nature": "rappel",
                "taux": "1,25 (coefficient)",
            },
            {
                "reference": "T00000000002",
                "citation_exacte": DUAL_CITATION,
                "nature": "regle_conventionnelle",
                "taux": "",
            },
        ]
    )
    payload = batch_payload(batch)
    assert "### Mention 0" in payload
    assert "### Mention 1" in payload
    assert "Taux extraits : 1,25 (coefficient)" in payload
    assert "Taux extraits : aucun" in payload


def test_apply_decisions_drops_in_natura_only():
    df = pd.DataFrame(
        [
            _mention_row(reference="T00000000001", citation=RCC_CITATION),
            _mention_row(reference="T00000000002", citation=DUAL_CITATION),
            _mention_row(reference="T00000000003", citation=MONEY_CITATION),
        ]
    )
    decisions = _decisions(
        {
            "reference": "T00000000001",
            "citation_exacte": RCC_CITATION,
            "mode": "in_natura",
            "raison": "contrepartie en temps uniquement",
        },
        {
            "reference": "T00000000002",
            "citation_exacte": DUAL_CITATION,
            "mode": "dual_substitution",
            "raison": "choix entre paiement et repos",
        },
    )
    result = apply_decisions(df, decisions)
    assert result["reference"].tolist() == ["T00000000002", "T00000000003", "T00000000001"]
    assert result["rcc_compensation_mode"].iloc[0] == "dual_substitution"
    assert pd.isna(result["rcc_compensation_mode"].iloc[1])
    # T00000000001 has no surviving mention: it is kept as a no-mention document
    assert result["nature"].iloc[2] == "aucune_mention"
    assert pd.isna(result["citation_exacte"].iloc[2])


def test_apply_decisions_keeps_reference_with_surviving_mentions():
    df = pd.DataFrame(
        [
            _mention_row(reference="T00000000001", citation=RCC_CITATION),
            _mention_row(reference="T00000000001", citation=DUAL_CITATION),
        ]
    )
    decisions = _decisions(
        {
            "reference": "T00000000001",
            "citation_exacte": RCC_CITATION,
            "mode": "in_natura",
            "raison": "contrepartie en temps uniquement",
        },
    )
    result = apply_decisions(df, decisions)
    assert result["reference"].tolist() == ["T00000000001"]
    assert result["citation_exacte"].tolist() == [DUAL_CITATION]
    assert (result["nature"] != "aucune_mention").all()


def test_apply_decisions_keeps_mentions_without_decision():
    df = pd.DataFrame([_mention_row(citation=RCC_CITATION)])
    result = apply_decisions(df, _decisions())
    assert len(result) == 1
    assert result["rcc_compensation_mode"].isna().all()
