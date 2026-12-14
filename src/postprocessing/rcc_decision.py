"""
LLM-based decision for the RCC mentions: in natura (rest time only) or pecuniary.

A mention whose overtime compensation is only a rest time (repos compensateur
de remplacement, contrepartie obligatoire en repos, recuperation) is dropped
from the dataset. Any mention that fixes or references a monetary premium,
alone or in a dual / substitution clause, is kept.

The LLM is called in batches of ten mentions. The model is not deterministic
at temperature 0, so every batch is decided in three independent passes and
the majority vote is kept: a full tie or a single valid vote keeps the
mention, untagged. The decisions are cached on S3 (see config.LLM_CACHE_DIR)
so that re-runs do not pay the tokens again.
"""

import asyncio
import logging
import os
from collections import Counter
from enum import Enum
from pathlib import Path

import config
import mlflow
import numpy as np
import pandas as pd
from dotenv import load_dotenv
from langchain_core.prompts import ChatPromptTemplate
from langchain_core.runnables.base import Runnable
from langchain_openai import ChatOpenAI
from mlflow.langchain.langchain_tracer import MlflowLangchainTracer
from pydantic import BaseModel, Field
from tqdm.asyncio import tqdm_asyncio

load_dotenv()

logger = logging.getLogger(__name__)

SCRIPT_DIR = Path(__file__).parent

# Nature of documents kept without any mention (no_mention rows of process_year).
NO_MENTION_NATURE = "aucune_mention"

# Mention that speaks of a compensatory rest (candidate selection only)
RCC_MARKER = (
    r"(?i)repos\s+compensat|repos\s+de\s+remplacement"
    r"|contrepartie\s+(?:obligatoire\s+)?en\s+repos"
    r"|r[ée]cup[ée]r[ée]s?\s+(?:en|sous\s+forme\s+de)\s+(?:un\s+)?(?:jour\s+de\s+)?repos"
)

BATCH_SIZE = 10
CONCURRENCY = 5
RETRIES = 3
PASSES = 3


class ModeCompensation(str, Enum):
    """Compensation form of an RCC mention."""

    IN_NATURA = "in_natura"
    PECUNIAIRE = "pecuniaire"
    DUAL_SUBSTITUTION = "dual_substitution"


class DecisionRCC(BaseModel):
    """Decision for one mention of a batch."""

    id: int = Field(description="Identifiant de la mention (numéro « Mention N »).")
    mode: ModeCompensation = Field(description="Catégorie de la contrepartie.")
    raison: str = Field(description="Justification d'au plus 25 mots.")


class BatchDecisionsRCC(BaseModel):
    """Decisions of one batch of mentions."""

    decisions: list[DecisionRCC]


def _render_rate(value: float, kind: object) -> str | None:
    """Render one extracted rate the way the LLM should read it."""
    if pd.isna(value):
        return None
    text = str(int(value)) if float(value) == int(value) else str(value).replace(".", ",")
    if kind == "pourcentage":
        return f"{text}%"
    if kind == "coefficient":
        return f"{text} (coefficient)"
    if kind == "forfait_euro":
        return f"{text} euros"
    return text


def _rate_summary(group: pd.DataFrame) -> str:
    """Render the distinct extracted rates of one mention."""
    rates = []
    for value, kind in zip(group["taux_valeur"], group["type_majoration"], strict=True):
        rendered = _render_rate(value, kind)
        if rendered is not None and rendered not in rates:
            rates.append(rendered)
    return " | ".join(rates)


def build_candidates(df: pd.DataFrame) -> pd.DataFrame:
    """Select the RCC mentions, one candidate per (reference, citation)."""
    mentions = df[df["citation_exacte"].notna()]
    mask = mentions["citation_exacte"].astype(object).str.contains(RCC_MARKER, regex=True)
    rows = []
    for (reference, citation), group in mentions[mask].groupby(
        ["reference", "citation_exacte"], sort=True
    ):
        rows.append(
            {
                "reference": reference,
                "citation_exacte": citation,
                "nature": group["nature"].iloc[0],
                "taux": _rate_summary(group),
            }
        )
    return pd.DataFrame(rows, columns=["reference", "citation_exacte", "nature", "taux"])


def chunk_candidates(candidates: pd.DataFrame) -> list[pd.DataFrame]:
    """Split the candidates into batches of at most BATCH_SIZE, in input order."""
    return [candidates.iloc[i : i + BATCH_SIZE] for i in range(0, len(candidates), BATCH_SIZE)]


def batch_payload(batch: pd.DataFrame) -> str:
    """Render one batch of mentions for the user prompt."""
    entries = []
    for position, row in enumerate(batch.itertuples(index=False)):
        entries.append(
            f"### Mention {position}\n"
            f"Nature : {row.nature}\n"
            f"Taux extraits : {row.taux or 'aucun'}\n"
            f"Citation : « {row.citation_exacte} »"
        )
    return "\n\n".join(entries)


def _build_chain() -> Runnable:
    """Build the prompt + LLM chain with structured output and retry."""
    llm = ChatOpenAI(
        base_url=os.environ["LLM_API_URL"],
        api_key=os.environ["LLM_API_KEY"],
        model=config.LLM_MODEL,
        temperature=config.LLM_TEMPERATURE,
        timeout=config.LLM_TIMEOUT,
    )
    prompt_dir = SCRIPT_DIR / "prompts" / "rcc_decision"
    system_prompt = (prompt_dir / "system_prompt.txt").read_text(encoding="utf-8")
    user_prompt = (prompt_dir / "user_prompt.txt").read_text(encoding="utf-8")
    prompt = ChatPromptTemplate.from_messages([("system", system_prompt), ("human", user_prompt)])
    return (prompt | llm.with_structured_output(BatchDecisionsRCC)).with_retry(
        stop_after_attempt=RETRIES, wait_exponential_jitter=True
    )


def _vote(modes: list[str]) -> str | None:
    """
    Majority over the LLM passes of one candidate.

    Returns the mode supported by at least two passes, dual_substitution on a
    full tie (three distinct modes), and None when fewer than two passes
    produced a decision: the mention is then kept, untagged.
    """
    counts = Counter(modes)
    winner, support = max(counts.items(), key=lambda kv: kv[1]) if counts else (None, 0)
    if support >= 2:
        return winner
    if len(modes) >= PASSES:
        return ModeCompensation.DUAL_SUBSTITUTION.value
    return None


async def _decide_batch(
    batch_index: int,
    batch: pd.DataFrame,
    year: int,
    pass_index: int,
    chain: Runnable,
    semaphore: asyncio.Semaphore,
    mlflow_handler: MlflowLangchainTracer,
) -> BatchDecisionsRCC:
    """Ask the LLM for the decisions of one batch in one pass."""
    async with semaphore:
        return await chain.ainvoke(
            {"mentions": batch_payload(batch)},
            config={
                "callbacks": [mlflow_handler],
                "run_name": f"rcc-batch-{year}-{batch_index}-p{pass_index}",
                "metadata": {
                    "year": year,
                    "batch_index": batch_index,
                    "pass": pass_index,
                    "n_mentions": len(batch),
                },
            },
        )


async def _decide_all(
    candidates: pd.DataFrame,
    year: int,
    mlflow_handler: MlflowLangchainTracer,
) -> pd.DataFrame:
    """Run every batch in PASSES passes and keep the majority decision per candidate."""
    chain = _build_chain()
    semaphore = asyncio.Semaphore(CONCURRENCY)
    batches = chunk_candidates(candidates)
    n_batches = len(batches)
    results = await tqdm_asyncio.gather(
        *(
            _decide_batch(batch_index, batch, year, pass_index, chain, semaphore, mlflow_handler)
            for pass_index in range(PASSES)
            for batch_index, batch in enumerate(batches)
        ),
        desc=f"[{year}] RCC decision",
    )
    votes_per_pass = [
        [
            {decision.id: decision for decision in results[p * n_batches + i].decisions}
            for i in range(n_batches)
        ]
        for p in range(PASSES)
    ]
    rows = []
    for batch_index, batch in enumerate(batches):
        for position in range(len(batch)):
            row = batch.iloc[position]
            present = [
                vote
                for vote in (
                    votes_per_pass[pass_index][batch_index].get(position)
                    for pass_index in range(PASSES)
                )
                if vote is not None
            ]
            if not present:
                logger.warning(
                    "[%d] batch %d position %d (%s) has no decision in any pass, kept",
                    year,
                    batch_index,
                    position,
                    row["reference"],
                )
                continue
            mode = _vote([vote.mode.value for vote in present])
            if mode is None:
                continue
            if len(present) == PASSES and len({vote.mode.value for vote in present}) == PASSES:
                modes = " / ".join(v.mode.value for v in present)
                raison = f"vote partagé ({modes}) -> conservée"
            else:
                raison = next(v.raison for v in present if v.mode.value == mode)
            rows.append(
                {
                    "reference": row["reference"],
                    "citation_exacte": row["citation_exacte"],
                    "mode": mode,
                    "raison": raison,
                }
            )
    return pd.DataFrame(rows, columns=["reference", "citation_exacte", "mode", "raison"])


def _cache_path(year: int) -> str:
    return f"{config.LLM_CACHE_DIR}/year={year}/rcc_decisions.parquet"


def _load_cache(year: int) -> pd.DataFrame | None:
    path = _cache_path(year)
    if not config.fs.exists(path):
        return None
    return pd.read_parquet(path, filesystem=config.fs)


def _save_cache(year: int, decisions: pd.DataFrame) -> None:
    path = _cache_path(year)
    decisions.to_parquet(path, filesystem=config.fs)
    logger.info("Wrote %d RCC decisions to %s", len(decisions), path)


def apply_decisions(df: pd.DataFrame, decisions: pd.DataFrame) -> pd.DataFrame:
    """
    Drop the in_natura mentions and tag the surviving candidates.

    A reference whose mentions were all dropped is kept as a document without
    any mention (nature = aucune_mention).
    """
    mode = decisions.drop_duplicates(["reference", "citation_exacte"]).set_index(
        ["reference", "citation_exacte"]
    )["mode"]
    df = df.copy()
    modes = pd.Series(np.nan, index=df.index, dtype=object)
    with_citation = df["citation_exacte"].notna()
    modes.loc[with_citation] = [
        mode.get(key)
        for key in zip(
            df.loc[with_citation, "reference"],
            df.loc[with_citation, "citation_exacte"],
            strict=True,
        )
    ]
    df["rcc_compensation_mode"] = modes
    to_drop = modes.eq(ModeCompensation.IN_NATURA.value)
    result = df.drop(index=to_drop[to_drop].index).reset_index(drop=True)
    orphaned = sorted(set(df["reference"]) - set(result["reference"]))
    if orphaned:
        result = pd.concat(
            [result, pd.DataFrame({"reference": orphaned, "nature": NO_MENTION_NATURE})],
            ignore_index=True,
        )
    return result


def drop_rcc_only_mentions(
    df: pd.DataFrame,
    year: int,
    write_cache: bool = False,
) -> pd.DataFrame:
    """Drop the RCC mentions whose compensation is rest time only (LLM decision)."""
    candidates = build_candidates(df)
    if candidates.empty:
        df = df.copy()
        df["rcc_compensation_mode"] = pd.Series(np.nan, index=df.index, dtype=object)
        return df

    decisions = _load_cache(year)
    if decisions is None:
        logger.info(
            "[%d] %d RCC candidates, %d LLM batch(es)",
            year,
            len(candidates),
            len(chunk_candidates(candidates)),
        )
        mlflow.set_tracking_uri(os.environ["MLFLOW_TRACKING_URI"])
        mlflow.set_experiment(f"postprocess-rcc-{year}")
        mlflow_handler = MlflowLangchainTracer()
        decisions = asyncio.run(_decide_all(candidates, year, mlflow_handler))
        if write_cache:
            _save_cache(year, decisions)
    else:
        covered = candidates.merge(
            decisions, on=["reference", "citation_exacte"], how="inner"
        ).shape[0]
        logger.info(
            "[%d] RCC decisions loaded from cache: %d/%d candidates covered",
            year,
            covered,
            len(candidates),
        )
    return apply_decisions(df, decisions)
