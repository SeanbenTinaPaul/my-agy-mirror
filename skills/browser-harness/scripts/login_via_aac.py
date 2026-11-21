"""Zero-LLM-leak authenticated browser login helper backed by Bitwarden Agent Access (aac).

Modes:
1. Wrapper mode (default when --domain or --id is provided):
   Invokes `aac run` so credentials are injected ONLY into the child process
   environment and never touch stdout, disk, or LLM context.
2. Browser-fill mode (--from-env):
   Pops credentials from the environment, connects to isolated Agent Chrome via
   CDP (127.0.0.1:9333 by default), fills login/TOTP fields (converting Bitwarden
   raw TOTP seeds to 6-digit codes in memory), submits, and prints sanitized JSON.
3. Self-test mode (--self-test):
   Runs deterministic offline unit checks without touching Chrome or aac.
"""

from __future__ import annotations

import argparse
import asyncio
from contextlib import nullcontext
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import time
from urllib.parse import urlparse

import httpx
import pyotp
import websockets


if sys.platform == "win32":
    for _stream in (sys.stdout, sys.stderr):
        if hasattr(_stream, "reconfigure"):
            try:
                _stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass

os.environ["ANONYMIZED_TELEMETRY"] = "false"
os.environ["BROWSER_USE_TELEMETRY"] = "false"

CDP_HOST = "127.0.0.1"
DEFAULT_PORT = 9333
DEFAULT_AAC_FALLBACK = Path(r"E:\tools\agent-access\aac.exe")

ENV_USER = "LOGIN_USER"
ENV_PASS = "LOGIN_PASS"
ENV_TOTP = "LOGIN_TOTP"

USER_SELECTORS = [
    'input[autocomplete="username"]',
    'input[type="email"]',
    'input[name*="user" i]',
    'input[name*="email" i]',
    'input[name*="login" i]',
    'input[id*="user" i]',
    'input[id*="email" i]',
    'input[id*="login" i]',
    'input[type="text"]:not([name*="search" i]):not([aria-label*="search" i])',
]

PASS_SELECTORS = [
    'input[type="password"]',
]

TOTP_SELECTORS = [
    'input[autocomplete="one-time-code"]',
    'input[name*="totp" i]',
    'input[name*="otp" i]',
    'input[name*="code" i]',
    'input[name*="mfa" i]',
    'input[name*="2fa" i]',
    'input[id*="totp" i]',
    'input[id*="otp" i]',
    'input[inputmode="numeric"]',
]

SUBMIT_SELECTORS = [
    'button[type="submit"]',
    'input[type="submit"]',
    'button[name*="login" i]',
    'button[name*="submit" i]',
    'button[id*="login" i]',
    'button[id*="submit" i]',
]


def resolve_totp_code(raw: str) -> str:
    """Convert a 6-8 digit TOTP, otpauth:// URI, or Base32 secret into a live code."""
    cleaned = raw.strip()
    if not cleaned:
        raise ValueError("Empty TOTP secret or code")
    if cleaned.isdigit() and 6 <= len(cleaned) <= 8:
        return cleaned
    if cleaned.lower().startswith("otpauth://"):
        parsed = pyotp.parse_uri(cleaned)
        if not hasattr(parsed, "now"):
            raise ValueError("Unsupported otpauth URI type")
        return str(parsed.now())
    b32 = "".join(cleaned.split()).replace("-", "").upper()
    return str(pyotp.TOTP(b32).now())


def pop_login_secrets() -> tuple[str | None, str | None, str | None]:
    """Read and immediately remove login secrets from process environment."""
    user = os.environ.pop(ENV_USER, None) or None
    secret = os.environ.pop(ENV_PASS, None) or None
    totp = os.environ.pop(ENV_TOTP, None) or None
    return user, secret, totp


def sanitize_result(
    *,
    ok: bool,
    initial_url: str | None = None,
    final_url: str | None = None,
    title: str | None = None,
    filled_username: bool = False,
    filled_password: bool = False,
    filled_totp: bool = False,
    submitted: bool = False,
    error: str | None = None,
) -> dict:
    """Build a secret-free status payload for stdout."""
    payload: dict[str, object] = {
        "ok": ok,
        "initial_url": initial_url,
        "final_url": final_url,
        "title": title,
        "filled_username": filled_username,
        "filled_password": filled_password,
        "filled_totp": filled_totp,
        "submitted": submitted,
    }
    if error:
        payload["error"] = error
    return payload


def resolve_aac_path() -> str:
    """Locate aac binary on PATH or fallback install directory."""
    found = shutil.which("aac")
    if found:
        return found
    if DEFAULT_AAC_FALLBACK.exists():
        return str(DEFAULT_AAC_FALLBACK)
    raise FileNotFoundError(
        "aac.exe not found on PATH or at E:\\tools\\agent-access\\aac.exe"
    )


def build_aac_run_command(
    args: argparse.Namespace,
    aac_exe: str,
    script_path: Path,
) -> list[str]:
    """Construct the `aac run` invocation with scoped env injection."""
    cmd: list[str] = [aac_exe, "run"]

    if getattr(args, "proxy_url", None):
        cmd.extend(["--proxy-url", args.proxy_url])
    if getattr(args, "domain", None):
        cmd.extend(["--domain", args.domain])
    elif getattr(args, "id", None):
        cmd.extend(["--id", args.id])
    if getattr(args, "session", None):
        cmd.extend(["--session", args.session])
    if getattr(args, "token", None):
        cmd.extend(["--token", args.token])
    if getattr(args, "ephemeral_connection", False):
        cmd.append("--ephemeral-connection")
    if getattr(args, "timeout", None) is not None:
        cmd.extend(["--timeout", str(args.timeout)])

    cmd.extend(["--env", f"{ENV_USER}=username", "--env", f"{ENV_PASS}=password"])
    if getattr(args, "totp", False):
        cmd.extend(["--env", f"{ENV_TOTP}=totp"])

    cmd.extend(["--", sys.executable, str(script_path), "--from-env", "--port", str(args.port)])

    if getattr(args, "url", None):
        cmd.extend(["--url", args.url])
    if getattr(args, "user_selector", None):
        cmd.extend(["--user-selector", args.user_selector])
    if getattr(args, "pass_selector", None):
        cmd.extend(["--pass-selector", args.pass_selector])
    if getattr(args, "submit_selector", None):
        cmd.extend(["--submit-selector", args.submit_selector])
    if getattr(args, "totp_selector", None):
        cmd.extend(["--totp-selector", args.totp_selector])
    cmd.extend(["--wait", str(args.wait), "--post-wait", str(args.post_wait)])
    if getattr(args, "totp", False):
        cmd.append("--totp")
    if getattr(args, "no_submit", False):
        cmd.append("--no-submit")
    if getattr(args, "darkside", False):
        cmd.append("--darkside")
    if getattr(args, "whiteside", False):
        cmd.append("--whiteside")

    return cmd


class CdpSession:
    """Minimal raw CDP JSON-RPC client over websockets."""

    def __init__(self, ws_url: str) -> None:
        self.ws_url = ws_url
        self._ws = None
        self._next_id = 0

    async def __aenter__(self) -> "CdpSession":
        self._ws = await websockets.connect(self.ws_url, max_size=16 * 1024 * 1024)
        return self

    async def __aexit__(self, exc_type, exc, tb) -> None:
        if self._ws is not None:
            await self._ws.close()
            self._ws = None

    async def call(self, method: str, timeout_sec: float = 15.0, **params) -> dict:
        if self._ws is None:
            raise RuntimeError("CDP websocket not connected")
        self._next_id += 1
        msg_id = self._next_id
        await self._ws.send(json.dumps({"id": msg_id, "method": method, "params": params}))

        async def _wait_reply() -> dict:
            while True:
                raw = await self._ws.recv()
                msg = json.loads(raw)
                if msg.get("id") == msg_id:
                    if "error" in msg:
                        err = msg["error"]
                        raise RuntimeError(f"CDP {method} failed: {err.get('message', err)}")
                    return msg.get("result", {})

        return await asyncio.wait_for(_wait_reply(), timeout=timeout_sec)

    async def run_js(self, expression: str, await_promise: bool = False):
        res = await self.call(
            "Runtime.evaluate",
            expression=expression,
            returnByValue=True,
            awaitPromise=await_promise,
        )
        details = res.get("exceptionDetails")
        if details:
            text = details.get("text") or "JS evaluation error"
            raise RuntimeError(text)
        result = res.get("result", {})
        return result.get("value")


def discover_cdp_ws_url(port: int, target_url: str | None) -> str:
    """Find an existing page tab WS URL on Agent Chrome or open a new tab."""
    base = f"http://{CDP_HOST}:{port}"
    try:
        resp = httpx.get(f"{base}/json/list", timeout=3.0)
        resp.raise_for_status()
        tabs = resp.json()
    except Exception as exc:
        raise RuntimeError(
            f"Agent Chrome CDP unreachable on {base} ({exc}). Launch it with `agent-chrome` first."
        ) from exc

    pages = [t for t in tabs if t.get("type") == "page" and t.get("webSocketDebuggerUrl")]
    if target_url and pages:
        target_host = (urlparse(target_url).hostname or "").lower()
        for tab in pages:
            tab_host = (urlparse(tab.get("url", "")).hostname or "").lower()
            if target_host and tab_host == target_host:
                return str(tab["webSocketDebuggerUrl"])

    if pages:
        return str(pages[0]["webSocketDebuggerUrl"])

    new_tab_url = f"{base}/json/new?about:blank"
    created = httpx.put(new_tab_url, timeout=3.0)
    if created.status_code == 405:
        created = httpx.get(new_tab_url, timeout=3.0)
    created.raise_for_status()
    info = created.json()
    ws_url = info.get("webSocketDebuggerUrl")
    if not ws_url:
        raise RuntimeError("Failed to open a new CDP page tab")
    return str(ws_url)


def _js_is_visible_block() -> str:
    return """
    const isVisible = (el) => {
      if (!el || el.disabled) return false;
      const st = window.getComputedStyle(el);
      if (!st || st.display === 'none' || st.visibility === 'hidden' || st.opacity === '0') return false;
      const r = el.getBoundingClientRect();
      return r.width > 0 && r.height > 0;
    };
    """


async def has_visible_input(
    cdp: CdpSession, selectors: list[str], *, exclude_marked: bool = False
) -> bool:
    expr = f"""(function(sels, excl) {{
      {_js_is_visible_block()}
      for (const s of sels) {{
        try {{
          for (const el of document.querySelectorAll(s)) {{
            if (excl && (el.dataset.bhFilled || el.type === 'password')) continue;
            if (isVisible(el)) return true;
          }}
        }} catch (e) {{}}
      }}
      return false;
    }})({json.dumps(selectors)}, {json.dumps(exclude_marked)})"""
    return bool(await cdp.run_js(expr))


async def wait_for_visible_input(
    cdp: CdpSession, selectors: list[str], timeout_sec: float = 5.0, *, exclude_marked: bool = False
) -> bool:
    deadline = time.monotonic() + timeout_sec
    while time.monotonic() < deadline:
        if await has_visible_input(cdp, selectors, exclude_marked=exclude_marked):
            return True
        await asyncio.sleep(0.25)
    return await has_visible_input(cdp, selectors, exclude_marked=exclude_marked)


async def fill_visible_input(
    cdp: CdpSession,
    selectors: list[str],
    secret_val: str,
    mark: str,
    *,
    exclude_marked: bool = False,
) -> bool:
    expr = f"""(function(sels, val, mark, excl) {{
      {_js_is_visible_block()}
      for (const s of sels) {{
        try {{
          for (const el of document.querySelectorAll(s)) {{
            if (excl && (el.dataset.bhFilled || el.type === 'password')) continue;
            if (!isVisible(el)) continue;
            el.focus();
            const proto = el.tagName === 'TEXTAREA'
              ? window.HTMLTextAreaElement.prototype
              : window.HTMLInputElement.prototype;
            const desc = Object.getOwnPropertyDescriptor(proto, 'value');
            if (desc && desc.set) {{
              desc.set.call(el, val);
            }} else {{
              el.value = val;
            }}
            el.dataset.bhFilled = mark;
            el.dispatchEvent(new Event('input', {{ bubbles: true }}));
            el.dispatchEvent(new Event('change', {{ bubbles: true }}));
            return true;
          }}
        }} catch (e) {{}}
      }}
      return false;
    }})({json.dumps(selectors)}, {json.dumps(secret_val)}, {json.dumps(mark)}, {json.dumps(exclude_marked)})"""
    return bool(await cdp.run_js(expr))


async def submit_login_form(
    cdp: CdpSession, custom_selector: str | None
) -> bool:
    selectors = [custom_selector] if custom_selector else SUBMIT_SELECTORS
    use_text_fallback = custom_selector is None
    expr = f"""(function(sels, useFallback) {{
      {_js_is_visible_block()}
      for (const s of sels) {{
        try {{
          for (const el of document.querySelectorAll(s)) {{
            if (isVisible(el)) {{
              el.focus();
              el.click();
              return true;
            }}
          }}
        }} catch (e) {{}}
      }}
      if (useFallback) {{
        const pat = /^(sign\\s*in|log\\s*in|login|next|continue|verify|submit)$/i;
        const loose = /(sign\\s*in|log\\s*in|next|continue|verify)/i;
        const btns = Array.from(document.querySelectorAll('button, [role="button"], input[type="button"]'));
        for (const el of btns) {{
          if (!isVisible(el)) continue;
          const txt = (el.innerText || el.value || '').trim();
          if (txt && txt.length <= 32 && (pat.test(txt) || loose.test(txt))) {{
            el.focus();
            el.click();
            return true;
          }}
        }}
      }}
      const marked = document.querySelector('[data-bh-filled="pass"], [data-bh-filled="totp"], [data-bh-filled="user"]');
      if (marked) {{
        const form = marked.closest('form');
        if (form) {{
          if (typeof form.requestSubmit === 'function') {{
            form.requestSubmit();
          }} else {{
            form.submit();
          }}
          return true;
        }}
      }}
      return false;
    }})({json.dumps(selectors)}, {json.dumps(use_text_fallback)})"""
    clicked_or_submitted = bool(await cdp.run_js(expr))
    if not clicked_or_submitted:
        await cdp.call("Input.dispatchKeyEvent", type="keyDown", key="Enter", code="Enter", windowsVirtualKeyCode=13)
        await cdp.call("Input.dispatchKeyEvent", type="keyUp", key="Enter", code="Enter", windowsVirtualKeyCode=13)
        return True
    return clicked_or_submitted


async def perform_browser_login(args: argparse.Namespace) -> tuple[dict, int]:
    user_val, pass_val, totp_raw = pop_login_secrets()
    if not user_val and not pass_val and not totp_raw:
        return (
            sanitize_result(
                ok=False,
                error=f"No {ENV_USER}, {ENV_PASS}, or {ENV_TOTP} found in environment",
            ),
            1,
        )

    ws_url = discover_cdp_ws_url(args.port, args.url)
    user_sels = [args.user_selector] if args.user_selector else USER_SELECTORS
    pass_sels = [args.pass_selector] if args.pass_selector else PASS_SELECTORS
    totp_sels = [args.totp_selector] if args.totp_selector else TOTP_SELECTORS

    async with CdpSession(ws_url) as cdp:
        await cdp.call("Page.enable")
        initial_url = str(await cdp.run_js("location.href") or "")

        if args.url:
            await cdp.call("Page.navigate", url=args.url)
            deadline = time.monotonic() + 15.0
            while time.monotonic() < deadline:
                state = await cdp.run_js("document.readyState")
                if state == "complete":
                    break
                await asyncio.sleep(0.2)
            if args.wait > 0:
                await asyncio.sleep(args.wait)
            initial_url = str(await cdp.run_js("location.href") or args.url)

        await wait_for_visible_input(cdp, user_sels + pass_sels, timeout_sec=5.0)

        filled_username = False
        filled_password = False
        filled_totp = False
        submitted = False

        if user_val:
            filled_username = await fill_visible_input(cdp, user_sels, user_val, "user")

        if pass_val:
            pass_ready = await has_visible_input(cdp, pass_sels)
            if not pass_ready and filled_username and not args.no_submit:
                await submit_login_form(cdp, args.submit_selector)
                submitted = True
                pass_ready = await wait_for_visible_input(cdp, pass_sels, timeout_sec=5.0)
            if pass_ready:
                filled_password = await fill_visible_input(cdp, pass_sels, pass_val, "pass")

        if (filled_username or filled_password) and not args.no_submit:
            submitted = await submit_login_form(cdp, args.submit_selector)

        if args.totp and totp_raw:
            totp_code = resolve_totp_code(totp_raw)
            if await wait_for_visible_input(cdp, totp_sels, timeout_sec=5.0, exclude_marked=True):
                filled_totp = await fill_visible_input(
                    cdp, totp_sels, totp_code, "totp", exclude_marked=True
                )
                if filled_totp and not args.no_submit:
                    submitted = await submit_login_form(cdp, args.submit_selector)

        if args.post_wait > 0:
            await asyncio.sleep(args.post_wait)

        meta = await cdp.run_js("({url: location.href, title: document.title})") or {}
        final_url = str(meta.get("url") or initial_url)
        title = str(meta.get("title") or "")

        ok = filled_username or filled_password or filled_totp
        exit_code = 0 if ok else 2
        err = None if ok else "No visible login input fields matched on target page"
        return (
            sanitize_result(
                ok=ok,
                initial_url=initial_url,
                final_url=final_url,
                title=title,
                filled_username=filled_username,
                filled_password=filled_password,
                filled_totp=filled_totp,
                submitted=submitted,
                error=err,
            ),
            exit_code,
        )


def run_self_test() -> int:
    """Run deterministic offline checks on TOTP resolution, CLI building, and secret hygiene."""
    # 1. TOTP checks
    assert resolve_totp_code(" 123456 ") == "123456", "passthrough 6-digit TOTP failed"
    b32_secret = "JBSWY3DPEHPK3PXP"
    code_b32 = resolve_totp_code(b32_secret)
    uri = f"otpauth://totp/Example:user@example.com?secret={b32_secret}&issuer=Example"
    code_uri = resolve_totp_code(uri)
    assert len(code_b32) == 6 and code_b32.isdigit(), "Base32 TOTP did not produce 6 digits"
    assert code_uri == code_b32, "otpauth URI and raw Base32 TOTP mismatch"

    # 2. aac run command construction (no TOTP by default, included when --totp set)
    base_ns = argparse.Namespace(
        domain="example.com",
        id=None,
        session=None,
        token=None,
        proxy_url=None,
        ephemeral_connection=False,
        timeout=90,
        port=9333,
        url="https://example.com/login",
        user_selector=None,
        pass_selector=None,
        submit_selector=None,
        totp_selector=None,
        wait=2.0,
        post_wait=3.0,
        totp=False,
        no_submit=False,
        darkside=False,
        whiteside=False,
    )
    cmd_no_totp = build_aac_run_command(base_ns, "aac.exe", Path("login_via_aac.py"))
    assert f"{ENV_TOTP}=totp" not in cmd_no_totp, "TOTP env leaked when --totp is False"
    assert f"{ENV_USER}=username" in cmd_no_totp and f"{ENV_PASS}=password" in cmd_no_totp
    assert "--from-env" in cmd_no_totp

    base_ns.totp = True
    cmd_with_totp = build_aac_run_command(base_ns, "aac.exe", Path("login_via_aac.py"))
    assert f"{ENV_TOTP}=totp" in cmd_with_totp, "TOTP env missing when --totp is True"

    # 3. Env popping and sanitized result check
    sentinel_u = "test-user-sentinel"
    sentinel_p = "test-secret-sentinel-xyz"
    sentinel_t = "987654"
    os.environ[ENV_USER] = sentinel_u
    os.environ[ENV_PASS] = sentinel_p
    os.environ[ENV_TOTP] = sentinel_t
    u, p, t = pop_login_secrets()
    assert (u, p, t) == (sentinel_u, sentinel_p, sentinel_t)
    assert ENV_USER not in os.environ and ENV_PASS not in os.environ and ENV_TOTP not in os.environ

    res_json = json.dumps(
        sanitize_result(
            ok=True,
            initial_url="https://example.com/login",
            final_url="https://example.com/app",
            title="Dashboard",
            filled_username=True,
            filled_password=True,
            filled_totp=True,
            submitted=True,
        )
    )
    for leaked in (sentinel_u, sentinel_p, sentinel_t, b32_secret):
        assert leaked not in res_json, "Secret leaked into sanitized result JSON"

    print("PASS: resolve_totp_code, build_aac_run_command, pop_login_secrets, sanitize_result")
    return 0


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Authenticated browser login via Bitwarden Agent Access (`aac run`)"
    )
    target = parser.add_mutually_exclusive_group()
    target.add_argument("--domain", help="Vault domain to query via aac")
    target.add_argument("--id", help="Vault item UUID to query via aac")

    parser.add_argument("--session", help="Cached aac session fingerprint or prefix")
    parser.add_argument("--token", help="Pairing token (rendezvous code or PSK token)")
    parser.add_argument(
        "--proxy-url",
        "--relay-url",
        dest="proxy_url",
        help="Override aac relay/proxy WebSocket URL",
    )
    parser.add_argument(
        "--ephemeral-connection",
        action="store_true",
        help="Do not save aac connection state",
    )
    parser.add_argument(
        "--timeout",
        type=int,
        default=120,
        help="Timeout in seconds for aac credential approval (default: 120)",
    )

    parser.add_argument("--url", help="Target login URL to navigate to")
    parser.add_argument(
        "--port", type=int, default=DEFAULT_PORT, help=f"Agent Chrome CDP port (default: {DEFAULT_PORT})"
    )
    parser.add_argument("--user-selector", help="Override CSS selector for username/email field")
    parser.add_argument("--pass-selector", help="Override CSS selector for password field")
    parser.add_argument("--submit-selector", help="Override CSS selector for submit/next button")
    parser.add_argument("--totp-selector", help="Override CSS selector for 2FA/TOTP field")
    parser.add_argument(
        "--wait", type=float, default=2.0, help="Seconds to wait after navigating to --url (default: 2.0)"
    )
    parser.add_argument(
        "--post-wait", type=float, default=3.0, help="Seconds to wait after submit (default: 3.0)"
    )
    parser.add_argument("--totp", action="store_true", help="Also inject and fill TOTP 2FA code")
    parser.add_argument("--no-submit", action="store_true", help="Fill fields without submitting")
    parser.add_argument("--darkside", action="store_true", help="Keep Chrome offscreen if windows module available")
    parser.add_argument("--whiteside", action="store_true", help="Keep Chrome onscreen if windows module available")

    parser.add_argument("--from-env", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--self-test", action="store_true", help="Run offline self-tests and exit")
    return parser.parse_args()


def main() -> int:
    args = parse_args()
    if args.self_test:
        return run_self_test()

    if args.from_env:
        window_ctx = nullcontext()
        if sys.platform == "win32" and (args.darkside or args.whiteside):
            try:
                from browser_harness import windows

                if args.darkside:
                    window_ctx = windows.darkside_scope()
                elif args.whiteside:
                    window_ctx = windows.whiteside_scope()
            except Exception:
                pass
        try:
            with window_ctx:
                payload, code = asyncio.run(perform_browser_login(args))
        except Exception as exc:
            payload = sanitize_result(ok=False, error=str(exc))
            code = 1
        print(json.dumps(payload))
        return code

    if not args.domain and not args.id:
        print(
            json.dumps(sanitize_result(ok=False, error="Provide --domain or --id (or --self-test)")),
        )
        return 1

    try:
        aac_exe = resolve_aac_path()
    except FileNotFoundError as exc:
        print(json.dumps(sanitize_result(ok=False, error=str(exc))))
        return 1

    cmd = build_aac_run_command(args, aac_exe, Path(__file__).resolve())
    proc_timeout = (args.timeout or 120) + 15
    try:
        completed = subprocess.run(cmd, timeout=proc_timeout, check=False)
        return completed.returncode
    except subprocess.TimeoutExpired:
        print(
            json.dumps(
                sanitize_result(
                    ok=False,
                    error=f"aac run timed out after {proc_timeout}s (relay or approval unresponsive)",
                )
            )
        )
        return 124


if __name__ == "__main__":
    sys.exit(main())
