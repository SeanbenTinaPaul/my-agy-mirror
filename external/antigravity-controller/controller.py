"""Core Automation Controller implementation using Google Antigravity SDK."""

import asyncio
import os
from pathlib import Path
from typing import Optional, AsyncGenerator

from google.antigravity import Agent, LocalAgentConfig, LocalOpenAIAgentConfig
from google.antigravity.hooks import policy

try:
    from .config import ControllerConfig
    from .tools import system_status, http_dispatch, execute_powershell_script, write_audit_log
except ImportError:
    from config import ControllerConfig
    from tools import system_status, http_dispatch, execute_powershell_script, write_audit_log


class AutomationController:
    """Orchestrates autonomous agents and system workflows using Antigravity SDK."""

    def __init__(self, config: Optional[ControllerConfig] = None):
        self.config = config or ControllerConfig.from_env()
        self._custom_tools = [
            system_status,
            http_dispatch,
            execute_powershell_script,
            write_audit_log,
        ]

    def _build_policies(self):
        """Constructs security policies based on configured mode."""
        if self.config.mode == "autonomous":
            # allow_all() gives autonomous access to run_command and built-in tools
            return [policy.allow_all()]
        else:
            # confirm_run_command() requires approval before executing shell commands
            return [policy.confirm_run_command()]

    def _create_agent_config(self):
        """Builds LocalAgentConfig or LocalOpenAIAgentConfig."""
        policies = self._build_policies()
        workspaces = [self.config.workspace_root] if Path(self.config.workspace_root).exists() else None

        if self.config.provider == "local":
            return LocalOpenAIAgentConfig(
                model=self.config.local_model,
                base_url=self.config.local_base_url,
                system_instructions=self.config.system_instructions,
                tools=self._custom_tools,
                policies=policies,
                workspaces=workspaces,
            )
        else:
            # Gemini / Express mode
            return LocalAgentConfig(
                model=self.config.model,
                api_key=self.config.api_key,
                system_instructions=self.config.system_instructions,
                tools=self._custom_tools,
                policies=policies,
                workspaces=workspaces,
            )

    def health_check(self) -> dict:
        """Inspects controller configuration and returns diagnostic status."""
        tool_names = [t.__name__ for t in self._custom_tools]
        has_api_key = bool(self.config.api_key)

        return {
            "status": "ready",
            "provider": self.config.provider,
            "model": self.config.model if self.config.provider == "gemini" else self.config.local_model,
            "mode": self.config.mode,
            "has_api_key": has_api_key,
            "workspace_root": self.config.workspace_root,
            "registered_tools": tool_names,
        }

    async def execute_task(self, prompt: str) -> str:
        """Executes a single automation task end-to-end.

        Args:
            prompt: Instructions describing what task to automate.

        Returns:
            The complete response text from the agent.
        """
        agent_config = self._create_agent_config()

        async with Agent(agent_config) as agent:
            response = await agent.chat(prompt)
            result_text = await response.text()
            return result_text

    async def run_interactive(self) -> None:
        """Runs an interactive CLI loop allowing continuous automation commands."""
        agent_config = self._create_agent_config()

        print("=" * 60)
        print("  Antigravity Automation Controller (Interactive Mode)")
        print(f"  Provider: {self.config.provider} | Mode: {self.config.mode}")
        print("  Type 'exit' or 'quit' to terminate.")
        print("=" * 60)

        async with Agent(agent_config) as agent:
            while True:
                try:
                    user_input = input("\n[Automation Task] > ").strip()
                    if not user_input:
                        continue
                    if user_input.lower() in ("exit", "quit", "q"):
                        print("Exiting Automation Controller. Goodbye!")
                        break

                    print("\n--- Executing Task ---")
                    response = await agent.chat(user_input)
                    result_text = await response.text()
                    print("\n[Result]:")
                    print(result_text)
                except (KeyboardInterrupt, EOFError):
                    print("\nTerminated by user.")
                    break


def create_controller(config: Optional[ControllerConfig] = None) -> AutomationController:
    """Factory function for creating an AutomationController instance."""
    return AutomationController(config)
