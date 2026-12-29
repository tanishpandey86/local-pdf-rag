from pathlib import Path

from pydantic_settings import BaseSettings, SettingsConfigDict

BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=BASE_DIR / ".env", extra="ignore")

    llm_provider: str = "ollama"      # ollama | openai
    embed_provider: str = "ollama"    # ollama | openai

    ollama_url: str = "http://localhost:11434"
    ollama_llm_model: str = "gemma4:e4b"
    ollama_embed_model: str = "embeddinggemma"

    openai_api_key: str = ""
    openai_llm_model: str = "gpt-4o-mini"
    openai_embed_model: str = "text-embedding-3-small"

    semantic_chunks: bool = False
    semantic_threshold: float = 0.65
    rerank: bool = False
    ocr: bool = False
    tables: bool = True
    chunk_words: int = 300
    chunk_overlap_words: int = 40
    top_k: int = 6
    max_distance: float = 0.6
    max_upload_mb: int = 25

    data_dir: Path = BASE_DIR / "data"

    @property
    def chroma_dir(self) -> Path:
        return self.data_dir / "chroma"

    @property
    def pdf_dir(self) -> Path:
        return self.data_dir / "pdfs"


settings = Settings()
settings.pdf_dir.mkdir(parents=True, exist_ok=True)
settings.chroma_dir.mkdir(parents=True, exist_ok=True)
