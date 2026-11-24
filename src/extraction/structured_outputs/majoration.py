"""
Pydantic class for majoration extraction.
"""

from enum import Enum

from pydantic import BaseModel, Field


class NatureMention(str, Enum):
    """Nature de la mention."""

    REGLE_CONVENTIONNELLE = "regle_conventionnelle"
    RAPPEL = "rappel"
    INDETERMINEE = "indeterminee"


class TypeMajoration(str, Enum):
    """Unité utilisée pour la majoration."""

    POURCENTAGE = "pourcentage"
    COEFFICIENT = "coefficient"
    FORFAIT_EURO = "forfait_euro"


class PeriodeDecompte(str, Enum):
    """Période de décompte des heures supplémentaires."""

    HEBDOMADAIRE = "hebdomadaire"
    MENSUEL = "mensuel"
    TRIMESTRIEL = "trimestriel"
    ANNUEL = "annuel"


class PalierMajoration(BaseModel):
    """Palier de majoration."""

    periode_decompte: PeriodeDecompte | None = Field(
        default=None,
        description="Période de décompte des heures supplémentaires (hebdomadaire, mensuel, ...)"
    )
    rang_debut: int | float | None = Field(
        default=None,
        description="Numéro de l'heure de début du palier.",
    )
    rang_fin: int | float | None = Field(
        default=None,
        description="Numéro de l'heure de fin du palier. "
        "Null si le palier s'applique sans limite supérieure.",
    )
    volume_heures_debut: int | float | None = Field(
        default=None,
        description="Alternative au rang si le décompte se fait en nombre d'heures supplémentaires."
        " Début du volume d'heures.",
    )
    volume_heures_fin: int | float | None = Field(
        default=None,
        description="Alternative au rang si le décompte se fait en nombre d'heures supplémentaires."
        " Fin du volume d'heures. "
        "Null si le palier s'applique sans limite supérieure.",
    )
    taux_valeur: float | None = Field(
        default=None,
        description="Valeur numérique de la majoration. "
        "Ex: 25.0 pour 25%, 1.25 pour un coefficient 1,25, ou 10.0 pour 10€/h. "
        "Null si le palier est évoqué sans qu'aucun taux ne soit chiffré dans le texte.",
    )
    type_majoration: TypeMajoration | None = Field(
        default=None,
        description="Unité de la valeur numérique renseignée. Null si aucun taux n'est chiffré.",
    )
    application_globale: bool = Field(
        default=False,
        description="True si la majoration s'applique à l'ensemble des heures supplémentaires "
        "sans distinction de palier."
    )
    borne_incomplete: bool = Field(
        default=False,
        description="True si les limites sont incomplètes, floues ou ambigües dans le texte."
    )
    condition_particuliere: str | None = Field(
        default=None,
        description="Condition spécifique au palier (ex: 'Uniquement pour le travail du dimanche', "
        "'De nuit', 'Si dépassement du contingent').",
    )


class MentionMajoration(BaseModel):
    """Mention de Majoration."""

    nature: NatureMention = Field(
        description="Nature de la mention : règle fixée par l'accord, "
        "simple rappel d'un autre texte, ou nature indéterminée."
    )
    population_concernee: str | None = Field(
        default=None,
        description="Population concernée par la majoration.",
    )
    seuil_declenchement: int | float | None = Field(
        default=None,
        description="Durée de travail au-delà de laquelle les heures accomplies sont considérées "
        "comme des heures supplémentaires, en heures (par exemple, 35). "
        "Correspond généralement à la durée légale du travail propre à l'entreprise."
    )
    paliers: list[PalierMajoration] = Field(
        default_factory=list,
        description="Liste ordonnée des paliers de majoration applicables pour une même population."
        " Vide si la mention est un rappel sans aucun taux chiffré.",
    )
    section_ids: list[str] = Field(
        default_factory=list,
        description="Identifiants des sections du contexte d'où provient la mention, recopiés "
        "depuis les crochets des en-têtes (ex: ['S12']). Ne jamais inventer d'identifiant.",
    )
    citation_exacte: str = Field(
        description="Extrait exact du texte source (copié mot à mot) qui justifie la mention."
    )


class ExtractionMajorations(BaseModel):
    """Liste des mentions de majoration."""

    mentions: list[MentionMajoration] = Field(
        default_factory=list,
        description="Toutes les mentions de majoration des heures supplémentaires trouvées dans le "
                    "texte, y compris les simples rappels sans taux chiffré. Liste vide si le "
                    "texte n'en contient aucune.",
    )
