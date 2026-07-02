# Overthinking Simulator — Workflow Documentation

A tool that takes a social scenario and expands it into a branching graph of possible futures, then analyzes that graph to show the user that the space of outcomes is smaller and more manageable than it feels. The system's job is to impose structure on rumination: generate branches the way an anxious mind would enumerate them, but resolve them the way a planner would.

Domain: social scenarios (conflicts, awkward moments, messages, relationships, group dynamics). This constraint is what makes the schema and prompts tractable.

---

## 1. Core Concepts

### 1.1 Node = narrative + state

Every node in the graph carries two representations of the same moment:

```json
{
  "id": "uuid",
  "narrative": "She replies 'ok.' Just 'ok.' Nothing else.",
  "state": {
    "actors": ["you", "Sena"],
    "relationship_temp": "ambiguous-cool",
    "your_last_move": "apologized over text",
    "unresolved": ["whether she's actually upset"],
    "awaiting": "her elaboration or your follow-up"
  },
  "probability": 0.35,
  "valence": -0.4,
  "controllable": false,
  "node_type": "their_response",
  "depth": 3,
  "parent_ids": ["uuid", "uuid"],
  "status": "expanded"
}
```

The `narrative` is what the user reads on the graph. The `state` is a canonical machine-facing summary whose only purpose is deduplication: it gets embedded, and new nodes that are semantically close to an existing node at comparable depth are merged instead of duplicated. This is why `parent_ids` is a list and why the structure is a DAG, not a tree.

Field semantics:

`probability` is the conditional probability of this node given its parent (LLM-estimated, uncalibrated, used for relative comparison only). `valence` is emotional tone from -1 to +1. `controllable` is true when the node represents a choice the user makes, false when it represents someone else's response or an external event. `node_type` is one of `root`, `your_move`, `their_response`, `outcome`. `status` is one of `frontier` (not yet expanded), `expanded`, `terminal` (reached an outcome or the depth cap), `collapsed` (probability mass too low to invite expansion).

### 1.2 The move taxonomy

Social branches are not arbitrary events. Layers alternate between the user's moves and the world's responses, which gives the graph a game-tree structure and makes controllability tagging automatic.

Your-move layer (controllable, generated from a fixed taxonomy): reach out directly, wait and do nothing, address it in person, act normal and see, ask a third party, over-correct or over-apologize.

Their-response layer (not controllable): warm or reassuring, neutral or brief, cold or distant, silence, escalation, unexpected redirect.

The expansion prompt does not have to use every category each time, but it must pick branches from the correct layer type and must not mix the two in one layer.

### 1.3 Design guardrails

These are enforced in the expansion policy, not left to the prompt:

Hard depth cap of 5–6. Auto-expansion is driven by probability mass, never by negative valence — the tool must not preferentially grow doom branches. Subtrees whose cumulative path probability drops below ~2% are marked `collapsed` and rendered with a "you are now N unlikely things deep" annotation instead of an expand affordance. The analysis summary is always visible; the graph is never shown without it. Intake includes an off-ramp check for scenarios that are heavier than a decision tool should handle.

---

## 2. End-to-End Workflow

```
scenario in → [1 intake] → [2 eager expansion, depth 2] → [3 merge pass]
            → [4 lazy expansion loop] → [5 analysis] → [6 summary + graph out]
```

Steps 2–5 stream results to the client as they happen; the user watches the graph grow.

### Step 1 — Intake and normalization

Input is structured, not a bare text box:

```json
{
  "scenario": "I said something dumb at the club meeting and now I think everyone hates me",
  "actors": ["me", "the committee", "Ravindu"],
  "feared_outcome": "they quietly push me out of the association",
  "hoped_outcome": "nobody actually cares and it blows over",
  "already_done": "nothing yet, meeting was 3 hours ago"
}
```

One LLM call (structured output) produces:

1. The root node: a normalized `state` object plus a neutral one-line `narrative` restating the situation.
2. The immediate decision point: what the very next your-move layer is deciding.
3. A scope verdict: `in_scope`, `out_of_scope` (not a social scenario), or `needs_offramp` (content suggesting the person needs real support rather than a branching simulator — the API returns a gentle message and does not build a graph).

The root node is written to Postgres and the intake service enqueues the first expansion jobs.

### Step 2 — Eager expansion to depth 2

Breadth-first: expand the root into k = 3–4 your-move branches, then expand each of those into 3–4 their-response branches. Worst case ~1 + 4 + 16 = 21 LLM calls; run them with asyncio.gather per level. Every completed node is written to the DB and pushed to the client over SSE immediately — do not wait for the level to finish.

Each expansion call receives:

- the full path narrative from root to the current node (so branches stay consistent with what "already happened" on this path),
- the current node's `state` object,
- the layer type it must generate (`your_move` or `their_response`) and the relevant slice of the move taxonomy,
- the user's feared and hoped outcomes (so the generator can be checked against them later, and so branches stay anchored to what the user actually cares about),
- an explicit distinctness instruction: the k children must differ in the *kind* of move or response, not in wording.

The call returns strict JSON (use the API's structured-output / tool-call mode):

```json
{
  "children": [
    {
      "narrative": "...",
      "state": { },
      "probability": 0.4,
      "valence": 0.1,
      "is_terminal": false
    }
  ]
}
```

Post-processing normalizes the children's probabilities to sum to 1.0 within the sibling set (LLMs will not do this reliably), clamps valence, and assigns `node_type` from the layer.

### Step 3 — Merge pass (runs on every new node)

Before a generated child is inserted as a new node:

1. Serialize its `state` object to a canonical string and embed it (sentence-transformers, small model, runs locally — this is cheap and fast on CPU, no GPU needed).
2. Query pgvector for existing nodes within ±1 depth whose embedding cosine similarity exceeds the merge threshold (start around 0.90 and tune).
3. If a match exists: do not insert. Add an edge from the current parent to the existing node (`parent_ids` grows), and recompute that node's aggregate path probability.
4. If no match: insert as a new node with `status = frontier`.

Merging is what keeps social graphs small — different move sequences constantly land in the same social state ("you're both pretending it's fine"). The threshold is one of the two things to tune empirically before building anything else (see §7).

### Step 4 — Lazy expansion loop

Beyond depth 2, expansion happens through two triggers:

**User-driven:** the user clicks a `frontier` node in the UI. The client sends `POST /graphs/{id}/nodes/{node_id}/expand`; the server runs one expansion call, merges, streams the children back.

**Policy-driven:** after each settled level, the server picks the top-N frontier nodes by cumulative path probability (root-to-node product of edge probabilities) and expands those. Selection is by probability only. Valence is never a selection criterion — this is the anti-rumination rule, in code, not in a prompt.

Termination conditions for any path: the generator marks a child `is_terminal` (the social situation has resolved into a stable outcome), the depth cap is hit, or cumulative probability falls below the collapse threshold (~2%), in which case the node is marked `collapsed` and the subtree is not offered for expansion.

### Step 5 — Analysis

Runs whenever expansion settles (all queued jobs done) and incrementally after user-driven expansions. Four computations:

**Outcome clustering.** Collect all `terminal` and deep-`frontier` leaves, embed their state objects (already embedded from the merge pass — reuse), and run agglomerative clustering with cosine distance. Each cluster gets an LLM-written one-line label ("it blows over within a week", "brief awkwardness, then normal", "an actual conversation happens", "lasting distance"). Target 3–6 clusters; adjust the distance threshold, not the algorithm.

**Probability propagation.** For each leaf, multiply edge probabilities root-to-leaf. Sum per cluster. This yields the headline: "40 paths collapse into 4 outcomes; 78% of probability mass lands on the two neutral-to-good ones."

**Feared-outcome check.** Compare the user's stated feared outcome (embedded) against the clusters. Report which cluster it belongs to and how much probability mass that cluster actually carries — typically the number that does the most work for the user.

**Decision-point extraction.** Walk the your-move layers and rank controllable nodes by how much the downstream outcome distribution differs between their children (a simple divergence between child-subtree cluster distributions works). Surface the top 3 as "the choices that actually change where this goes." Everything else is weather.

The analysis result is stored on the graph record and streamed to the client as a `summary` event.

### Step 6 — Presentation

React Flow renders the DAG (dagre/elkjs for layout, recomputed as nodes stream in). Visual encoding: node color = valence, node opacity or size = cumulative path probability, distinct border or icon = controllable decision point, ghosted style = collapsed subtrees. A persistent side panel shows the analysis summary — outcome clusters with probability bars, the feared-outcome check, and the three decision points. The summary panel is never hidden behind a tab; it is the payload.

---

## 3. Data Model

Postgres with the pgvector extension.

```sql
CREATE TABLE graphs (
  id            uuid PRIMARY KEY,
  scenario      jsonb NOT NULL,        -- the intake payload
  status        text NOT NULL,         -- building | settled | offramped
  summary       jsonb,                 -- latest analysis result
  created_at    timestamptz DEFAULT now()
);

CREATE TABLE nodes (
  id            uuid PRIMARY KEY,
  graph_id      uuid REFERENCES graphs(id),
  narrative     text NOT NULL,
  state         jsonb NOT NULL,
  state_embedding vector(384),
  node_type     text NOT NULL,         -- root | your_move | their_response | outcome
  probability   real NOT NULL,         -- conditional on parent
  valence       real NOT NULL,
  controllable  boolean NOT NULL,
  depth         int NOT NULL,
  status        text NOT NULL,         -- frontier | expanded | terminal | collapsed
  cluster_id    int
);

CREATE TABLE edges (
  parent_id     uuid REFERENCES nodes(id),
  child_id      uuid REFERENCES nodes(id),
  graph_id      uuid REFERENCES graphs(id),
  PRIMARY KEY (parent_id, child_id)
);

CREATE INDEX ON nodes USING hnsw (state_embedding vector_cosine_ops);
```

Cumulative path probability is computed at read time (recursive CTE or in the analysis layer), not stored, because merges invalidate cached values.

---

## 4. API Contract

```
POST /graphs                      -- intake payload → { graph_id } , kicks off steps 1–2
GET  /graphs/{id}                 -- full graph snapshot (nodes, edges, summary)
GET  /graphs/{id}/events          -- SSE stream
POST /graphs/{id}/nodes/{nid}/expand   -- user-driven expansion
```

SSE event types:

```
node_added      { node, parent_ids }
node_merged     { child_of, merged_into }
node_updated    { node_id, fields }          -- e.g. status change to collapsed
summary_updated { summary }
graph_settled   { }
error           { message, node_id? }
```

The client applies events to a local graph store; `GET /graphs/{id}` exists for reload/recovery, not polling.

---

## 5. Expansion Prompt — Requirements

The expansion prompt is the product. Keep it as a versioned file in the repo (`api/prompts/expand_your_move.txt`, `expand_their_response.txt`, `intake.txt`, `cluster_label.txt`) and treat changes like code changes.

The prompt must enforce, in roughly this priority order: (1) branches are distinct in kind, drawn from the layer's taxonomy — if two children would be paraphrases, replace one; (2) narratives are concrete and neutral in tone — specific observable events, no vivid catastrophizing language, no editorializing about what things "mean"; (3) probabilities reflect ordinary social base rates — silence and neutral responses are common, dramatic escalation is rare; (4) the state object is written as if summarizing for a stranger, no pronoun ambiguity, because it drives merging; (5) terminal detection — mark `is_terminal` when the situation has stabilized rather than inventing further drama to keep the branch alive.

A cheap quality gate worth adding early: after generation, embed the k children's states against each other; if any pair exceeds ~0.95 similarity, regenerate the duplicates with an instruction listing the branches already taken.

---

## 6. Repo Shape

```
overthinking/
  docker-compose.yml            # postgres+pgvector, api, web
  api/
    app/
      main.py                   # FastAPI app, routers
      intake.py                 # step 1
      expansion.py              # steps 2–4: engine + policy
      merge.py                  # step 3
      analysis.py               # step 5
      llm.py                    # API client, structured-output helpers
      events.py                 # SSE broker
      models.py                 # SQLAlchemy / pydantic schemas
    prompts/                    # versioned prompt files
    tests/
  web/
    app/                        # Next.js
    components/GraphView.tsx    # React Flow + dagre layout
    components/SummaryPanel.tsx
    lib/eventStream.ts          # SSE → local graph store
```

One process for the API. No task queue infrastructure at first — an in-process asyncio queue for expansion jobs is enough until it isn't.

---

## 7. Build Order

Prototype the two risks before touching the UI:

**Week 0, in a notebook:** (a) run the expansion prompt on 10 realistic social scenarios and check whether children are genuinely distinct or paraphrases — iterate the prompt until distinctness holds without the regenerate crutch; (b) generate ~100 state objects, embed them, and find the merge threshold where merges fire on true duplicates but not on merely-similar states. If either of these can't be made to work, the architecture doesn't matter.

Then: (1) FastAPI skeleton + Postgres schema + intake; (2) expansion engine with eager depth-2 and SSE streaming, verified with a CLI client that just prints events; (3) merge pass; (4) analysis layer with clustering and the probability summary; (5) Next.js + React Flow front end; (6) lazy expansion, collapse policy, decision-point extraction; (7) guardrails polish — off-ramp copy, depth annotations, collapsed-subtree rendering.

---

## 8. Open Questions to Revisit

Whether their-response probability estimates should be conditioned on a short personality sketch of the other actor (adds realism, adds a way for the user's anxiety to bias the input). Whether to let users mark a branch as "this happened" and re-root the graph, turning it into a living scenario tracker. Whether cluster labels should be cached per scenario type. How to evaluate the tool beyond vibes — a small panel of scripted scenarios with expected outcome distributions would make prompt changes testable.
