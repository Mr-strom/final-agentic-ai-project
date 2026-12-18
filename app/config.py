"""Central configuration loaded from .env with sensible local defaults."""
from functools import lru_cache
from pathlib import Path
from pydantic_settings import BaseSettings, SettingsConfigDict


BASE_DIR = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=str(BASE_DIR / ".env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    # LLM Provider (swappable: ollama | openai | anthropic)
    llm_provider: str = "ollama"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.1:8b"

    openai_api_key: str = ""
    openai_base_url: str = "https://api.openai.com/v1"
    openai_model: str = "gpt-4o-mini"

    anthropic_api_key: str = ""
    anthropic_model: str = "claude-3-5-sonnet-latest"

    # RAG & Vector Store
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    chroma_persist_dir: str = str(BASE_DIR / "data" / "chroma_db")
    chroma_collection: str = "campus_policies"
    sample_docs_dir: str = str(BASE_DIR / "data" / "sample_docs")
    rag_top_k: int = 5
    rag_similarity_threshold: float = 0.35

    # Services
    app_host: str = "0.0.0.0"
    app_port: int = 8000
    specialist_host: str = "0.0.0.0"
    specialist_port: int = 8001
    specialist_a2a_url: str = "http://127.0.0.1:8001"

    # Storage & Logs
    sqlite_db_path: str = str(BASE_DIR / "data" / "helpdesk.db")
    ticket_csv_path: str = str(BASE_DIR / "data" / "ticket_log.csv")
    a2a_log_path: str = str(BASE_DIR / "docs" / "evidence" / "a2a_exchange.jsonl")
    imap_log_path: str = str(BASE_DIR / "docs" / "evidence" / "imap_verification.jsonl")

    # n8n
    n8n_base_url: str = "http://localhost:5678"
    n8n_enquiry_webhook: str = "http://localhost:5678/webhook/helpdesk-enquiry"
    n8n_approval_webhook: str = "http://localhost:5678/webhook/helpdesk-approved"
    fastapi_from_n8n_url: str = "http://host.docker.internal:8000"

    # Email (SMTP + IMAP)
    smtp_host: str = "localhost"
    smtp_port: int = 3025
    smtp_use_tls: bool = False
    smtp_user: str = "helpdesk@campus.local"
    smtp_password: str = "helpdesk123"
    smtp_from: str = "Campus Helpdesk <helpdesk@campus.local>"

    imap_host: str = "localhost"
    imap_port: int = 3143
    imap_use_ssl: bool = False
    imap_user: str = "student@campus.local"
    imap_password: str = "student123"
    imap_folder: str = "INBOX"
    default_test_recipient: str = "student@campus.local"


@lru_cache
def get_settings() -> Settings:
    return Settings()
