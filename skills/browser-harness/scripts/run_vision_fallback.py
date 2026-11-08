"""
Browser-Use Visual Agent (Tier 2 Fallback Runner)
Integrates browser-use as an autonomous vision-grounded fallback
for browser-harness, attaching to the dedicated Agent Chrome profile on port 9333.

Architecture:
- Primary Engine: Cloud Frontier (Gemini 2.0 Flash / Pro, GPT-4o, or Claude 3.5)
- Fallback Engine: Local Ollama VLM (Qwen2.5-VL / Llama3.2-Vision)
- Connection: Direct CDP WebSocket to http://127.0.0.1:9333 (agent-chrome-profile)
- Telemetry: Hard-disabled (ANONYMIZED_TELEMETRY=false)
"""

import os
import sys
import json
import asyncio
import argparse
import urllib.request
import urllib.error

# 1. Enforce strict privacy before any framework imports
os.environ["ANONYMIZED_TELEMETRY"] = "false"
os.environ["BROWSER_USE_TELEMETRY"] = "false"

DEFAULT_PORT = 9333

def check_cdp_port(port: int = DEFAULT_PORT) -> bool:
    """Verify that Agent Chrome is active on the designated port."""
    url = f"http://127.0.0.1:{port}/json/version"
    try:
        req = urllib.request.Request(url, headers={"User-Agent": "AgentVisionRunner"})
        with urllib.request.urlopen(req, timeout=3) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            print(f"[+] Connected to Chrome via CDP ({data.get('Browser', 'Chrome')} on port {port})")
            return True
    except Exception as e:
        print(f"[!] No active Chrome session on port {port}: {e}")
        print("[i] Please launch Agent Chrome first using:")
        print("    cmd.exe /c \"C:\\Users\\USER\\.gemini\\config\\skills\\browser-harness\\scripts\\launch_agent_chrome.bat\"")
        return False

def detect_ollama(base_url: str = "http://127.0.0.1:11434") -> str | None:
    """Check if Ollama is running and inspect for vision-capable models."""
    try:
        req = urllib.request.Request(f"{base_url}/api/tags")
        with urllib.request.urlopen(req, timeout=2) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            models = [m.get("name", "") for m in data.get("models", [])]
            # Priority order for vision models
            for candidate in ["qwen2.5-vl", "llama3.2-vision", "llava", "minicpm-v"]:
                for m in models:
                    if candidate in m.lower():
                        return m
            # If any model exists, return the first
            return models[0] if models else None
    except Exception:
        return None

def resolve_llm_hierarchy(force_local: bool = False, model_override: str | None = None):
    """
    Resolve primary and fallback models:
    - Primary: Cloud Frontier (Gemini 2.0 / Flash, GPT-4o, Claude 3.5)
    - Fallback: Local Ollama VLM
    """
    primary_llm = None
    fallback_llm = None
    local_model_name = detect_ollama()

    # Configure local LLM if Ollama is available
    if local_model_name:
        try:
            from langchain_ollama import ChatOllama
            fallback_llm = ChatOllama(
                model=local_model_name,
                base_url="http://127.0.0.1:11434",
                temperature=0.1
            )
            print(f"[*] Detected local Ollama VLM: {local_model_name}")
        except Exception as e:
            print(f"[!] Warning: Failed to initialize Ollama: {e}")

    if force_local:
        if not fallback_llm:
            raise RuntimeError("Force-local specified, but Ollama is not running on http://127.0.0.1:11434")
        return fallback_llm, None

    # Resolve Cloud Frontier Primary
    gemini_key = os.environ.get("GEMINI_API_KEY") or os.environ.get("GOOGLE_API_KEY")
    openai_key = os.environ.get("OPENAI_API_KEY")
    anthropic_key = os.environ.get("ANTHROPIC_API_KEY")

    if gemini_key:
        from langchain_google_genai import ChatGoogleGenerativeAI
        target_model = model_override or "gemini-2.0-flash"
        primary_llm = ChatGoogleGenerativeAI(
            model=target_model,
            google_api_key=gemini_key,
            temperature=0.2
        )
        print(f"[+] Primary Brain: Google Gemini ({target_model})")
    elif openai_key:
        from langchain_openai import ChatOpenAI
        target_model = model_override or "gpt-4o"
        primary_llm = ChatOpenAI(
            model=target_model,
            api_key=openai_key,
            temperature=0.2
        )
        print(f"[+] Primary Brain: OpenAI ({target_model})")
    elif anthropic_key:
        from langchain_anthropic import ChatAnthropic
        target_model = model_override or "claude-3-5-sonnet-20241022"
        primary_llm = ChatAnthropic(
            model=target_model,
            api_key=anthropic_key,
            temperature=0.2
        )
        print(f"[+] Primary Brain: Anthropic ({target_model})")
    else:
        # No cloud keys found; fall back to local Ollama if running
        if fallback_llm:
            print("[i] No cloud API keys found. Operating entirely on local Ollama ($0 API cost).")
            return fallback_llm, None
        else:
            raise RuntimeError(
                "No Cloud API Key (GEMINI_API_KEY / OPENAI_API_KEY / ANTHROPIC_API_KEY) found,\n"
                "and Ollama is not active on http://127.0.0.1:11434.\n"
                "Please set an API key or start your local Ollama instance."
            )

    return primary_llm, fallback_llm

async def run_browser_use(task: str, port: int, force_local: bool, model_name: str | None):
    from browser_use import Agent, Browser

    primary_llm, fallback_llm = resolve_llm_hierarchy(force_local=force_local, model_override=model_name)
    cdp_endpoint = f"http://127.0.0.1:{port}"

    print(f"[*] Attaching browser-use to CDP endpoint: {cdp_endpoint}")
    browser = Browser(cdp_url=cdp_endpoint)

    agent = Agent(
        task=task,
        llm=primary_llm,
        fallback_llm=fallback_llm,
        browser=browser,
        use_vision=True
    )

    print(f"\n[*] Executing autonomous visual task:\n    '{task}'\n")
    history = await agent.run()
    print("\n[+] Task execution completed.")
    return history

def main():
    parser = argparse.ArgumentParser(description="browser-use Visual Agent (browser-harness Tier 2 Fallback)")
    parser.add_argument("--task", type=str, required=True, help="Natural language objective for the visual agent")
    parser.add_argument("--port", type=int, default=DEFAULT_PORT, help=f"Agent Chrome CDP port (default: {DEFAULT_PORT})")
    parser.add_argument("--local", action="store_true", help="Force local Ollama VLM only ($0 API cost, needs VRAM)")
    parser.add_argument("--model", type=str, default=None, help="Override primary cloud model name (e.g. gemini-2.0-flash, gpt-4o)")
    args = parser.parse_args()

    print("===============================================================")
    print(" Browser-Use Visual Agent (Tier 2 Fallback)")
    print("===============================================================")
    print(f"[*] Target CDP Port: {args.port}")
    print(f"[*] Telemetry: Hard-disabled")

    if not check_cdp_port(args.port):
        sys.exit(1)

    asyncio.run(run_browser_use(args.task, args.port, args.local, args.model))

if __name__ == "__main__":
    main()
