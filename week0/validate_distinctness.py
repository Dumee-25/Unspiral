"""Week-0 risk A (§7): are expansion children genuinely distinct in kind,
or paraphrases of each other?

For each of the 10 scenarios: run intake, expand the root into your-move
children, then expand the two most likely of those into their-response
children. For every sibling set, embed the canonical states and report the
max pairwise cosine similarity. Sets with any pair above the sibling-dup
threshold (0.95) fail; the narratives are dumped so distinctness-in-kind
can be judged by eye, which is the real test.

All generated states are appended to results/states.jsonl for reuse by
tune_merge_threshold.py.

Usage:  python week0/validate_distinctness.py
"""

import asyncio
import itertools
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "api"))
sys.path.insert(0, str(Path(__file__).resolve().parent))

from app.config import settings  # noqa: E402
from app.llm import run_expansion, run_intake  # noqa: E402
from app.models import GeneratedChild, NodeType, ScenarioIn, ScopeVerdict  # noqa: E402
from common import RESULTS_DIR, cosine_matrix, embed  # noqa: E402
from scenarios import SCENARIOS  # noqa: E402

STATES_FILE = RESULTS_DIR / "states.jsonl"
REPORT_FILE = RESULTS_DIR / "distinctness_report.md"


def record_states(scenario_idx: int, depth: int, layer: str, children: list[GeneratedChild], sink: list[dict]) -> None:
    for child in children:
        sink.append({
            "scenario": scenario_idx,
            "depth": depth,
            "layer": layer,
            "narrative": child.narrative,
            "canonical": child.state.canonical_text(),
            "probability": child.probability,
            "valence": child.valence,
            "is_terminal": child.is_terminal,
        })


def sibling_report(title: str, children: list[GeneratedChild], lines: list[str]) -> float:
    """Append a section for one sibling set; return its max pairwise sim."""
    texts = [c.state.canonical_text() for c in children]
    sims = cosine_matrix(embed(texts))
    max_sim = 0.0
    worst = ("", "")
    for i, j in itertools.combinations(range(len(children)), 2):
        if sims[i, j] > max_sim:
            max_sim = float(sims[i, j])
            worst = (children[i].narrative, children[j].narrative)
    verdict = "FAIL (paraphrase pair)" if max_sim >= settings.sibling_dup_threshold else "ok"
    lines.append(f"### {title} — max sibling sim {max_sim:.3f} [{verdict}]\n")
    for child in children:
        term = " [terminal]" if child.is_terminal else ""
        lines.append(f"- p={child.probability:.2f} v={child.valence:+.1f}{term} — {child.narrative}")
    if max_sim >= settings.sibling_dup_threshold:
        lines.append(f"\n  Closest pair:\n  1. {worst[0]}\n  2. {worst[1]}")
    lines.append("")
    return max_sim


async def process_scenario(idx: int, scenario: ScenarioIn, lines: list[str], states: list[dict]) -> list[float]:
    lines.append(f"\n## Scenario {idx + 1}: {scenario.scenario}\n")
    intake = await run_intake(scenario)
    if intake.scope != ScopeVerdict.in_scope:
        lines.append(f"Intake verdict: {intake.scope.value} — skipped.")
        return []
    lines.append(f"Root: {intake.root_narrative}")
    lines.append(f"Decision point: {intake.decision_point}\n")
    states.append({
        "scenario": idx, "depth": 0, "layer": "root",
        "narrative": intake.root_narrative,
        "canonical": intake.root_state.canonical_text(),
    })

    max_sims: list[float] = []
    moves = await run_expansion(
        NodeType.your_move,
        path_narrative=intake.root_narrative,
        state_text=intake.root_state.canonical_text(),
        feared_outcome=scenario.feared_outcome,
        hoped_outcome=scenario.hoped_outcome,
    )
    record_states(idx, 1, "your_move", moves.children, states)
    max_sims.append(sibling_report("Your-move layer (depth 1)", moves.children, lines))

    top_moves = sorted(moves.children, key=lambda c: c.probability, reverse=True)[:2]
    responses = await asyncio.gather(*[
        run_expansion(
            NodeType.their_response,
            path_narrative=f"{intake.root_narrative}\nThen: {move.narrative}",
            state_text=move.state.canonical_text(),
            feared_outcome=scenario.feared_outcome,
            hoped_outcome=scenario.hoped_outcome,
        )
        for move in top_moves
    ])
    for move, resp in zip(top_moves, responses):
        record_states(idx, 2, "their_response", resp.children, states)
        max_sims.append(sibling_report(f"Their-response layer after: \"{move.narrative}\"", resp.children, lines))
    return max_sims


async def main() -> None:
    if not settings.gemini_api_key:
        sys.exit("GEMINI_API_KEY is not set (put it in .env at the repo root).")

    lines = ["# Week-0 Distinctness Report\n"]
    states: list[dict] = []
    all_sims: list[float] = []

    for idx, scenario in enumerate(SCENARIOS):
        print(f"[{idx + 1}/{len(SCENARIOS)}] {scenario.scenario[:60]}...")
        try:
            all_sims.extend(await process_scenario(idx, scenario, lines, states))
        except Exception as err:  # noqa: BLE001 — keep going, report at the end
            lines.append(f"ERROR: {err}")
            print(f"  error: {err}")

    n_fail = sum(1 for s in all_sims if s >= settings.sibling_dup_threshold)
    summary = (
        f"\n---\n\nSibling sets checked: {len(all_sims)} | "
        f"paraphrase failures (>= {settings.sibling_dup_threshold}): {n_fail} | "
        f"max sim overall: {max(all_sims):.3f} | mean of per-set max: {sum(all_sims) / len(all_sims):.3f}"
    )
    lines.insert(1, summary)

    REPORT_FILE.write_text("\n".join(lines), encoding="utf-8")
    with STATES_FILE.open("w", encoding="utf-8") as f:
        for s in states:
            f.write(json.dumps(s, ensure_ascii=False) + "\n")

    print(f"\n{len(states)} states saved to {STATES_FILE}")
    print(f"Report: {REPORT_FILE}")
    print(summary)


if __name__ == "__main__":
    asyncio.run(main())
