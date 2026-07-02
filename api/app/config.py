from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

PROMPTS_DIR = Path(__file__).resolve().parent.parent / "prompts"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    database_url: str = "postgresql+asyncpg://overthinking:overthinking@localhost:5432/overthinking"

    # Expansion policy (§1.3, §2)
    branching_k: int = 4
    depth_cap: int = 6
    collapse_threshold: float = 0.02   # cumulative path probability
    eager_depth: int = 2
    policy_top_n: int = 3              # frontier nodes auto-expanded per settled level

    # Merge pass (§2 step 3) — threshold to be tuned in Week 0
    merge_threshold: float = 0.90
    sibling_dup_threshold: float = 0.95
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"  # 384 dims


settings = Settings()
