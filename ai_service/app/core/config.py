import os
from pathlib import Path
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # ── Hugging Face / LLM ──
    HUGGINGFACE_API_TOKEN: str = ""
    HUGGINGFACE_MODEL: str = "Qwen/Qwen2.5-7B-Instruct"
    HUGGINGFACE_TIMEOUT: float = 300.0

    # ── Whisper ──
    WHISPER_MODEL: str = "base"
    WHISPER_DEVICE: str = "cpu"
    WHISPER_COMPUTE_TYPE: str = "int8"

    # ── Embeddings / RAG ──
    EMBEDDING_MODEL: str = "all-MiniLM-L6-v2"

    # ── Paths ──
    BASE_DIR: str = str(Path(__file__).resolve().parent.parent.parent)
    DATA_DIR: str = ""
    FAISS_INDEX_PATH: str = ""

    def model_post_init(self, __context):
        if not self.DATA_DIR:
            self.DATA_DIR = os.path.join(self.BASE_DIR, "data")
        if not self.FAISS_INDEX_PATH:
            self.FAISS_INDEX_PATH = os.path.join(self.DATA_DIR, "faiss_index")

    class Config:
        env_file = os.path.join(str(Path(__file__).resolve().parent.parent.parent), ".env")
        env_file_encoding = "utf-8"


settings = Settings()
