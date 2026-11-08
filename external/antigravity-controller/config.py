"""Configuration management for the Antigravity Automation Controller."""

import os
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, Optional
from dotenv import load_dotenv

# Automatically load .env from project root if present
_env_path = Path(__file__).resolve().parent.parent / ".env"
if _env_path.exists():
    load_dotenv(_env_path)
else:
    load_dotenv()


@dataclass
class ControllerConfig:
    """Settings for the Automation Controller."""

    # Backend provider: "gemini" (Express API key), "vertex", or "local" (OpenAI-compatible server)
    provider: Literal["gemini", "vertex", "local"] = "gemini"

    # API Key for Gemini / Vertex Express Mode
    api_key: Optional[str] = field(
        default_factory=lambda: os.getenv("GEMINI_API_KEY") or os.getenv("GOOGLE_API_KEY")
    )

    # Model name
    model: str = field(
        default_factory=lambda: os.getenv("AGY_MODEL", "gemini-2.5-flash")
    )

    # Local backend settings (used when provider="local")
    local_base_url: str = field(
        default_factory=lambda: os.getenv("LOCAL_MODEL_URL", "http://localhost:11434/v1")
    )
    local_model: str = field(
        default_factory=lambda: os.getenv("LOCAL_MODEL_NAME", "typhoon2.1-gemma3-12b")
    )

    # Policy mode: "autonomous" (allow all tools including shell) or "safe" (require confirmation)
    mode: Literal["autonomous", "safe"] = "autonomous"

    # Primary working directory for automation tasks
    workspace_root: str = field(
        default_factory=lambda: os.getenv("AGY_WORKSPACE_ROOT", r"E:\Dev")
    )

    # System instruction tailored for autonomous execution
    system_instructions: str = (
        "You are an Autonomous Automation Controller built on the Google Antigravity SDK. "
        "Your duty is to reliably plan, execute, and verify system automation workflows, batch jobs, "
        "and administrative tasks.\n\n"
        "Guidelines for Execution:\n"
        "1. Prioritize Safety & Cleanliness: Never delete critical system files. Always respect drive rules "
        "(protect C: drive space, default data/venv/cache to secondary drives like E:).\n"
        "2. Step-by-Step Verification: When executing multi-step tasks, verify intermediate results "
        "before proceeding.\n"
        "3. Clear Telemetry: Provide concise, structured progress updates and output logs."
    )

    @classmethod
    def from_env(cls) -> "ControllerConfig":
        """Instantiate config from environment variables."""
        provider_env = os.getenv("AGY_PROVIDER", "gemini").lower()
        mode_env = os.getenv("AGY_MODE", "autonomous").lower()

        return cls(
            provider="local" if provider_env in ("local", "openai", "ollama") else "gemini",
            mode="safe" if mode_env == "safe" else "autonomous",
        )
