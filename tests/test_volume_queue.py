import pandas as pd
import numpy as np
import pytest
from src.postprocessing.process_majorations import resolve_volume_queue

def test_resolve_volume_queue_r1_no_false_positives():
    # R1: seuil=mensuel, vmax<=61, no annual wording -> mensuel
    # We want to ensure that if it's resolved, it doesn't have contingent/annuel/31déc
    df = pd.DataFrame({
        "reference": ["ref1"],
        "citation_exacte": ["heures supplémentaires"],
        "volume_heures_debut": [10.0],
        "volume_heures_fin": [20.0],
        "rang_debut": [np.nan],
        "rang_fin": [np.nan],
        "seuil_declenchement": [40.0],
        "periode_seuil": ["mensuel"],
        "periode_decompte_statut": ["ambigu"],
        "periode_decompte": [np.nan],
        "nature": ["indeterminee"]
    })
    
    # Add a case that SHOULD be R1
    df = pd.concat([df, pd.DataFrame({
        "reference": ["ref2"],
        "citation_exacte": ["heures supplémentaires"],
        "volume_heures_debut": [10.0],
        "volume_heures_fin": [20.0],
        "rang_debut": [np.nan],
        "rang_fin": [np.nan],
        "seuil_declenchement": [40.0],
        "periode_seuil": ["mensuel"],
        "periode_decompte_statut": ["ambigu"],
        "periode_decompte": [np.nan],
        "nature": ["indeterminee"]
    })], ignore_index=True)

    # Add a case that SHOULD NOT be R1 (has annual wording)
    df = pd.concat([df, pd.DataFrame({
        "reference": ["ref3"],
        "citation_exacte": ["heures annuelles supplémentaires"],
        "volume_heures_debut": [10.0],
        "volume_heures_fin": [20.0],
        "rang_debut": [np.nan],
        "rang_fin": [np.nan],
        "seuil_declenchement": [40.0],
        "periode_seuil": ["mensuel"],
        "periode_decompte_statut": ["ambigu"],
        "periode_decompte": [np.nan],
        "nature": ["indeterminee"]
    })], ignore_index=True)

    # Add a case that SHOULD NOT be R1 (has contingent)
    df = pd.concat([df, pd.DataFrame({
        "reference": ["ref4"],
        "citation_exacte": ["contingent heures supplémentaires"],
        "volume_heures_debut": [10.0],
        "volume_heures_fin": [20.0],
        "rang_debut": [np.nan],
        "rang_fin": [np.nan],
        "seuil_declenchement": [40.0],
        "periode_seuil": ["mensuel"],
        "periode_decompte_statut": ["ambigu"],
        "periode_decompte": [np.nan],
        "nature": ["indeterminee"]
    })], ignore_index=True)

    # Add a case that SHOULD NOT be R1 (has 31 déc)
    df = pd.concat([df, pd.DataFrame({
        "reference": ["ref5"],
        "citation_exacte": ["heures supplémentaires au 31 décembre"],
        "volume_heures_debut": [10.0],
        "volume_heures_fin": [20.0],
        "rang_debut": [np.nan],
        "rang_fin": [np.nan],
        "seuil_declenchement": [40.0],
        "periode_seuil": ["mensuel"],
        "periode_decompte_statut": ["ambigu"],
        "periode_decompte": [np.nan],
        "nature": ["indeterminee"]
    })], ignore_index=True)

    resolved_df = resolve_volume_queue(df)
    
    # ref1 and ref2 should be mensuel
    assert resolved_df.loc[resolved_df["reference"] == "ref1", "periode_decompte"].iloc[0] == "mensuel"
    assert resolved_df.loc[resolved_df["reference"] == "ref2", "periode_decompte"].iloc[0] == "mensuel"
    
    # ref3, ref4, ref5 should NOT be mensuel via R1 (they might be something else or stay ambiguous)
    # In our current implementation, they will stay ambiguous because they don't match R1-R6b
    # (R1 requires no annual wording, R4 requires annual wording AND vmax >= 63)
    # Since vmax=20, they stay ambiguous.
    assert resolved_df.loc[resolved_df["reference"] == "ref3", "periode_decompte"].iloc[0] is np.nan
    assert resolved_df.loc[resolved_df["reference"] == "ref4", "periode_decompte"].iloc[0] is np.nan
    assert resolved_df.loc[resolved_df["reference"] == "ref5", "periode_decompte"].iloc[0] is np.nan

def test_rank_detection():
    df = pd.DataFrame({
        "reference": ["r_ann", "r_mens", "r_hebdo"],
        "citation_exacte": ["heures", "heures", "heures"],
        "volume_heures_debut": [1610.0, 160.0, 40.0],
        "volume_heures_fin": [1610.0, 160.0, 40.0],
        "rang_debut": [np.nan, np.nan, np.nan],
        "rang_fin": [np.nan, np.nan, np.nan],
        "seuil_declenchement": [0.0, 0.0, 0.0],
        "periode_seuil": [None, None, None],
        "periode_decompte_statut": ["ambigu", "ambigu", "ambigu"],
        "periode_decompte": [np.nan, np.nan, np.nan],
        "nature": ["indeterminee", "indeterminee", "indeterminee"]
    })
    
    # We need to make sure they are detected as ranks.
    # The current implementation of resolve_volume_queue uses vol_min for rank detection.
    # If vol_min is 1610, it's rang_annuel.
    # If vol_min is 160, it's rang_mensuel (if ordinal is present).
    # If vol_min is 40, it's rang_hebdo (if weekly word is present).
    
    df.loc[0, "citation_exacte"] = "heures" # No ordinal, but 1610 is enough for rang_annuel
    df.loc[1, "citation_exacte"] = "160ème heure" # Ordinal
    df.loc[2, "citation_exacte"] = "40 heures hebdomadaires" # Weekly word
    
    resolved_df = resolve_volume_queue(df)
    
    assert resolved_df.loc[resolved_df["reference"] == "r_ann", "est_rang"].iloc[0] == True
    assert resolved_df.loc[resolved_df["reference"] == "r_ann", "rang_type"].iloc[0] == "rang_annuel"
    
    assert resolved_df.loc[resolved_df["reference"] == "r_mens", "est_rang"].iloc[0] == True
    assert resolved_df.loc[resolved_df["reference"] == "r_mens", "rang_type"].iloc[0] == "rang_mensuel"
    
    assert resolved_df.loc[resolved_df["reference"] == "r_hebdo", "est_rang"].iloc[0] == True
    assert resolved_df.loc[resolved_df["reference"] == "r_hebdo", "rang_type"].iloc[0] == "rang_hebdo"

if __name__ == "__main__":
    pytest.main([__file__])
