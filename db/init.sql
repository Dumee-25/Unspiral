CREATE EXTENSION IF NOT EXISTS vector;

CREATE TABLE graphs (
  id            uuid PRIMARY KEY,
  scenario      jsonb NOT NULL,        -- the intake payload
  status        text NOT NULL,         -- building | settled | offramped
  summary       jsonb,                 -- latest analysis result
  created_at    timestamptz DEFAULT now()
);

CREATE TABLE nodes (
  id            uuid PRIMARY KEY,
  graph_id      uuid REFERENCES graphs(id) ON DELETE CASCADE,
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
  parent_id     uuid REFERENCES nodes(id) ON DELETE CASCADE,
  child_id      uuid REFERENCES nodes(id) ON DELETE CASCADE,
  graph_id      uuid REFERENCES graphs(id) ON DELETE CASCADE,
  PRIMARY KEY (parent_id, child_id)
);

CREATE INDEX ON nodes USING hnsw (state_embedding vector_cosine_ops);
CREATE INDEX ON nodes (graph_id, depth);
CREATE INDEX ON edges (graph_id);
