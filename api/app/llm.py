"""Gemini client and structured-output helpers.

Every call in the system goes through here: intake, expansion (both layers),
and cluster labeling. Prompts are versioned files in api/prompts/ and treated
like code (§5).
"""

import asyncio
from functools import cache
from typing import TypeVar

from google import genai
from google.genai import types
from pydantic import BaseModel

from .config import PROMPTS_DIR, settings
from .models import (
    ClusterLabelResult,
    ExpansionResult,
    GeneratedChild,
    IntakeResult,
    NodeType,
    ScenarioIn,
)

T = TypeVar("T", bound=BaseModel)


@cache
def _client() -> genai.Client:
    return genai.Client(api_key=settings.gemini_api_key)


@cache
def load_prompt(name: str) -> str:
    return (PROMPTS_DIR / name).read_text(encoding="utf-8")


async def generate_structured(prompt: str, schema: type[T], *, temperature: float = 0.7) -> T:
    """One structured-output call. Retries once on parse failure."""
    config = types.GenerateContentConfig(
        response_mime_type="application/json",
        response_schema=schema,
        temperature=temperature,
    )
    last_err: Exception | None = None
    for _ in range(2):
        try:
            response = await _client().aio.models.generate_content(
                model=settings.gemini_model,
                contents=prompt,
                config=config,
            )
            parsed = response.parsed
            if isinstance(parsed, schema):
                return parsed
            return schema.model_validate_json(response.text)
        except Exception as err:  # noqa: BLE001 — retry once, then surface
            last_err = err
            await asyncio.sleep(1)
    raise RuntimeError(f"structured generation failed: {last_err}") from last_err


# ---------- intake (§2 step 1) ----------

async def run_intake(scenario: ScenarioIn) -> IntakeResult:
    prompt = load_prompt("intake.txt").format(
        scenario=scenario.scenario,
        actors=", ".join(scenario.actors),
        feared_outcome=scenario.feared_outcome,
        hoped_outcome=scenario.hoped_outcome,
        already_done=scenario.already_done or "nothing yet",
    )
    return await generate_structured(prompt, IntakeResult, temperature=0.3)


# ---------- expansion (§2 step 2) ----------

_LAYER_PROMPTS = {
    NodeType.your_move: "expand_your_move.txt",
    NodeType.their_response: "expand_their_response.txt",
}


async def run_expansion(
    layer: NodeType,
    path_narrative: str,
    state_text: str,
    feared_outcome: str,
    hoped_outcome: str,
    k: int | None = None,
    already_taken: list[str] | None = None,
) -> ExpansionResult:
    """Expand one node into k children of the given layer type.

    `already_taken` is used by the quality gate (§5): when regenerating
    duplicates, it lists the branch kinds already produced so the model
    picks different ones.
    """
    k = k or settings.branching_k
    avoid = ""
    if already_taken:
        avoid = (
            "\nBranches already taken (produce children DIFFERENT in kind from all of these):\n- "
            + "\n- ".join(already_taken)
        )
    prompt = load_prompt(_LAYER_PROMPTS[layer]).format(
        k=k,
        path_narrative=path_narrative,
        state=state_text,
        feared_outcome=feared_outcome,
        hoped_outcome=hoped_outcome,
        avoid=avoid,
    )
    result = await generate_structured(prompt, ExpansionResult)
    result.children = _postprocess(result.children, k)
    return result


def _postprocess(children: list[GeneratedChild], k: int) -> list[GeneratedChild]:
    """Normalize sibling probabilities to sum to 1.0 (LLMs won't do this
    reliably), clamp valence and probability into range (§2 step 2)."""
    children = children[:k]
    for child in children:
        child.probability = min(max(child.probability, 0.001), 1.0)
        child.valence = min(max(child.valence, -1.0), 1.0)
    total = sum(child.probability for child in children)
    for child in children:
        child.probability = round(child.probability / total, 4)
    return children


# ---------- cluster labels (§2 step 5) ----------

async def run_cluster_label(narratives: list[str]) -> ClusterLabelResult:
    prompt = load_prompt("cluster_label.txt").format(
        narratives="\n- " + "\n- ".join(narratives)
    )
    return await generate_structured(prompt, ClusterLabelResult, temperature=0.3)
