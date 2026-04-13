from dataclasses import dataclass, field
from pathlib import Path
from dotenv import load_dotenv
import os


@dataclass
class Settings:
    llm_provider: str = "claude"
    anthropic_api_key: str = ""
    openai_api_key: str = ""
    llm_model: str = "claude-sonnet-4-20250514"
    vision_model: str = "claude-sonnet-4-20250514"
    dual_pass_threshold: float = 0.15
    max_retries: int = 3
    retry_backoff: float = 2.0
    upload_dir: Path = field(default_factory=lambda: Path("data/uploads"))
    results_dir: Path = field(default_factory=lambda: Path("data/results"))
    checkpoint_dir: Path = field(default_factory=lambda: Path("data/checkpoints"))
    checkpoint_interval: int = 10

    @classmethod
    def load(cls) -> "Settings":
        load_dotenv()
        return cls(
            llm_provider=os.getenv("LLM_PROVIDER", "claude").lower(),
            anthropic_api_key=os.getenv("ANTHROPIC_API_KEY", ""),
            openai_api_key=os.getenv("OPENAI_API_KEY", ""),
            llm_model=os.getenv("LLM_MODEL", "claude-sonnet-4-20250514"),
            vision_model=os.getenv("VISION_MODEL", "claude-sonnet-4-20250514"),
            dual_pass_threshold=float(os.getenv("DUAL_PASS_THRESHOLD", "0.15")),
            max_retries=int(os.getenv("MAX_RETRIES", "3")),
            retry_backoff=float(os.getenv("RETRY_BACKOFF", "2.0")),
            upload_dir=Path(os.getenv("UPLOAD_DIR", "data/uploads")),
            results_dir=Path(os.getenv("RESULTS_DIR", "data/results")),
            checkpoint_dir=Path(os.getenv("CHECKPOINT_DIR", "data/checkpoints")),
            checkpoint_interval=int(os.getenv("CHECKPOINT_INTERVAL", "10")),
        )

    def ensure_dirs(self):
        for d in (self.upload_dir, self.results_dir, self.checkpoint_dir):
            d.mkdir(parents=True, exist_ok=True)
