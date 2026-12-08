import os
from dataclasses import dataclass

@dataclass(frozen=True)
class Settings:
    db: str = os.getenv('DB_PATH', 'data/research.db')
    secret: str = os.getenv('JWT_SECRET', '')
    ollama: str = os.getenv('OLLAMA_URL', 'http://localhost:11434')
    model: str = os.getenv('OLLAMA_MODEL', 'qwen2.5:7b')
    search: str = os.getenv('SEARXNG_URL', 'http://localhost:8080')
    demo: bool = os.getenv('DEMO_MODE', 'false').lower() == 'true'
    origins: str = os.getenv('CORS_ORIGINS', 'http://localhost:5173')
    max_jobs: int = 2
