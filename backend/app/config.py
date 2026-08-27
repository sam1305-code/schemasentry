from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

ROOT = Path(__file__).resolve().parents[2]


class Settings(BaseSettings):
    llm_provider: str = "none"
    llm_model: str = ""
    llm_api_key: str = ""
    max_graph_iterations: int = 20
    analysis_timeout_seconds: int = 60
    ecosystem_path: Path = ROOT / "sample_ecosystem"
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")


settings = Settings()
