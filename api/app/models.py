import enum
import uuid
from typing import Optional

from pydantic import BaseModel, Field


# ---------- enums (§1.1) ----------

class NodeType(str, enum.Enum):
    root = "root"
    your_move = "your_move"
    their_response = "their_response"
    outcome = "outcome"


class NodeStatus(str, enum.Enum):
    frontier = "frontier"
    expanded = "expanded"
    terminal = "terminal"
    collapsed = "collapsed"


class GraphStatus(str, enum.Enum):
    building = "building"
    settled = "settled"
    offramped = "offramped"


class ScopeVerdict(str, enum.Enum):
    in_scope = "in_scope"
    out_of_scope = "out_of_scope"
    needs_offramp = "needs_offramp"


# ---------- state (§1.1) ----------

class SocialState(BaseModel):
    """Canonical machine-facing summary of a moment. Its only purpose is
    deduplication: it is serialized, embedded, and compared against nearby
    nodes. Written as if summarizing for a stranger — no pronoun ambiguity."""

    actors: list[str]
    relationship_temp: str = Field(description="One short phrase for the current emotional temperature between the actors, e.g. 'ambiguous-cool', 'warm', 'openly tense'.")
    your_last_move: str = Field(description="The last thing the user did on this path, stated plainly.")
    unresolved: list[str] = Field(description="Open questions or tensions still hanging in this moment.")
    awaiting: str = Field(description="What the situation is waiting on next.")

    def canonical_text(self) -> str:
        """Deterministic serialization used for embedding and dedup."""
        return " | ".join([
            "actors: " + ", ".join(sorted(a.strip().lower() for a in self.actors)),
            "temp: " + self.relationship_temp.strip().lower(),
            "last move: " + self.your_last_move.strip().lower(),
            "unresolved: " + "; ".join(sorted(u.strip().lower() for u in self.unresolved)),
            "awaiting: " + self.awaiting.strip().lower(),
        ])


# ---------- intake (§2 step 1) ----------

class ScenarioIn(BaseModel):
    scenario: str
    actors: list[str]
    feared_outcome: str
    hoped_outcome: str
    already_done: str = ""


class IntakeResult(BaseModel):
    """Structured output of the single intake LLM call."""
    scope: ScopeVerdict
    offramp_message: Optional[str] = Field(default=None, description="Only when scope is needs_offramp: a short, warm message pointing the person toward real support.")
    root_narrative: Optional[str] = Field(default=None, description="Neutral one-line restatement of the situation.")
    root_state: Optional[SocialState] = None
    decision_point: Optional[str] = Field(default=None, description="What the very next your-move layer is deciding.")


# ---------- expansion (§2 step 2) ----------

class GeneratedChild(BaseModel):
    narrative: str
    state: SocialState
    probability: float = Field(description="Conditional probability given the parent, 0-1. Siblings should roughly sum to 1.")
    valence: float = Field(description="Emotional tone from -1 to +1.")
    is_terminal: bool = Field(description="True when the situation has stabilized into an outcome.")


class ExpansionResult(BaseModel):
    children: list[GeneratedChild]


# ---------- analysis (§2 step 5) ----------

class ClusterLabelResult(BaseModel):
    label: str = Field(description="One-line label for this outcome cluster, e.g. 'it blows over within a week'.")


# ---------- graph records (API responses) ----------

class NodeOut(BaseModel):
    id: uuid.UUID
    graph_id: uuid.UUID
    narrative: str
    state: SocialState
    node_type: NodeType
    probability: float
    valence: float
    controllable: bool
    depth: int
    status: NodeStatus
    cluster_id: Optional[int] = None
    parent_ids: list[uuid.UUID] = []


class GraphOut(BaseModel):
    id: uuid.UUID
    scenario: ScenarioIn
    status: GraphStatus
    summary: Optional[dict] = None
    nodes: list[NodeOut] = []
