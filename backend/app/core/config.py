from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    # PostgreSQL
    POSTGRES_USER: str
    POSTGRES_PASSWORD: str
    POSTGRES_DB: str
    POSTGRES_HOST: str
    POSTGRES_PORT: int = 5432

    # Redis
    REDIS_URL: str

    # MinIO
    MINIO_ROOT_USER: str
    MINIO_ROOT_PASSWORD: str
    MINIO_URL: str
    # Browser-facing MinIO URL (presigned links). Inside Docker use localhost.
    MINIO_PUBLIC_URL: str = "http://localhost:9000"

    # Qdrant
    QDRANT_HOST: str
    QDRANT_PORT: int = 6333
    # open-clip ViT-B-32 (openai) → 512-d vectors
    CLIP_MODEL_NAME: str = "ViT-B-32"
    CLIP_PRETRAINED: str = "openai"
    CLIP_VECTOR_SIZE: int = 512
    # sentence-transformers all-MiniLM-L6-v2 → 384-d (Person B temp text index)
    TEXT_EMBED_MODEL: str = "sentence-transformers/all-MiniLM-L6-v2"
    TEXT_VECTOR_SIZE: int = 384

    # Shared Ollama (JarvisLabs via SSH tunnel → host.docker.internal:11434)
    # Person A uses OLLAMA_BASE_URL; we accept both names.
    OLLAMA_BASE_URL: str = "http://host.docker.internal:11434"
    OLLAMA_URL: str = ""  # legacy alias — falls back to OLLAMA_BASE_URL
    OLLAMA_MODEL: str = "llama3.1:8b"  # text LLM (Person A / Chat / TTA)
    OLLAMA_VISION_MODEL: str = "llava"  # vision model for Phase 4 re-rank
    OLLAMA_TIMEOUT_SECONDS: int = 180
    USE_LLAVA_RERANK: bool = False
    RERANK_CLIP_WEIGHT: float = 0.35
    RERANK_LLAVA_WEIGHT: float = 0.65
    LLM_MOCK: bool = False

    @property
    def ollama_endpoint(self) -> str:
        """Canonical Ollama base URL for all agents."""
        return (self.OLLAMA_URL or self.OLLAMA_BASE_URL or "").rstrip("/")

    # JWT
    SECRET_KEY: str
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 480

    # Application
    APP_ENV: str = "development"

    # =========================
    # Person A - LLM
    # =========================
    OLLAMA_BASE_URL: str = "http://ollama:11434"
    OLLAMA_MODEL: str = "llama3.1:8b"
    OLLAMA_TIMEOUT_SECONDS: int = 180

    # true on Dell, false on Jarvis
    LLM_MOCK: bool = True

    # TTA
    TTA_MAX_RETRIES: int = 2
    TTA_CACHE_TTL_SECONDS: int = 3600

    @property
    def DATABASE_URL(self) -> str:
        return (
            f"postgresql://{self.POSTGRES_USER}:{self.POSTGRES_PASSWORD}"
            f"@{self.POSTGRES_HOST}:{self.POSTGRES_PORT}/{self.POSTGRES_DB}"
        )

    class Config:
        env_file = ".env"


settings = Settings()