"""Reusable zero-disk Hugging Face -> Google Drive model transfer CLI."""

# === READY-TO-USE HANDOFF & QUICK EXAMPLES ===
# Portable Layout (zero local disk writes, zero C: usage, Python stdlib only):
#   Script / Wrapper : <Drive>:\tools\rclone\hf_to_gdrive.py | hf-to-gdrive.cmd
#   Drive Config     : <Drive>:\tools\rclone\rclone.conf (alongside rclone.exe)
#   Resumable State  : <Drive>:\tools\rclone\hf_to_gdrive_state.json (auto-managed)
#   Live Monitor     : <Drive>:\tools\rclone\hf-gdrive-monitor.cmd
#   0-Token Watchdog : <Drive>:\tools\rclone\transfer_watchdog.py --log <transfer.log> --poll 10 --stall-secs 900
#
# Quick CLI Invocations (PowerShell / cmd):
# 1) Parallel 1-to-1 arrays (safetensors repo + `hf download hf://...` GGUF -> different Drive folders/URLs/IDs):
#    E:\tools\rclone\hf-to-gdrive.cmd ^
#      --models "typhoon-ai/typhoon-ocr2-2b" "hf download hf://typhoon-ai/typhoon-ocr2-2b-GGUF/typhoon-ocr2-2b-f16.gguf" "hf://org/repo/weights.gguf" ^
#      --targets "gdrive:models/phase1_ocr" "gdrive:models/extra_models" "https://drive.google.com/drive/folders/<FOLDER_ID>"
#
# 2) Broadcast single target folder to all models:
#    E:\tools\rclone\hf-to-gdrive.cmd --models "typhoon-ai/typhoon-ocr2-2b" "hf://typhoon-ai/typhoon-ocr2-2b-GGUF/*.gguf" --target gdrive:models/phase1_ocr
#
# 3) JSON couples manifest (`[{"model": "...", "target": "..."}]`, `{"couples": [...]}`, or `{"models": [...], "targets": [...]}`):
#    E:\tools\rclone\hf-to-gdrive.cmd --manifest E:\path\to\couples.json
#
# 4) Interactive mapping + confirmation + export reusable manifest:
#    E:\tools\rclone\hf-to-gdrive.cmd -i --save-manifest E:\path\to\couples.json
#
# 5) Dry-run preflight & post-transfer size verification:
#    E:\tools\rclone\hf-to-gdrive.cmd --manifest E:\path\to\couples.json --dry-run
#    E:\tools\rclone\hf-to-gdrive.cmd --manifest E:\path\to\couples.json --verify-only
#
# --- Cross-Session / Agent Handoff Block ---
# HANDOFF: Use E:\tools\rclone\hf-to-gdrive.cmd (or hf_to_gdrive.py) for all HF -> Drive model transfers (0 local disk).
# - Inputs: Input 1 `--models` (safetensors repo IDs, HF URLs, hf:// file/glob paths, or `hf download ...`) & Input 2 `--targets` (Drive paths/URLs/folder IDs, 1 broadcast or N 1-to-1), or `--manifest <json>`, or `-i`.
# - Engine: Auto-routes <16 MiB via `rclone copyurl` and >=16 MiB via HTTP/1.1 byte-range resumable slices (`1/4/16 MiB` adaptive chunks, DNS wait recovery, jittered Drive 403/429 quota pacing).
# - Env/Auth: Set HF_TOKEN (or pass `--token`) for gated repos. Never share `rclone.conf` or `hf_to_gdrive_state.json`.
# - Quota Tip: If rclone shared client_id (202264815644) throttles 403 RATE_LIMIT_EXCEEDED, configure your own OAuth client_id (`https://rclone.org/drive/#making-your-own-client-id`).
# - Multi-Rig Sync: Run `E:\my-agy-mirror\sync-agy-harness.ps1 -Drive D:` on the Desktop Workstation to sync updated tools.

import argparse
import collections
import concurrent.futures
import configparser
from datetime import datetime, timedelta, timezone
import fnmatch
import http.client
import json
import os
import posixpath
import random
import re
import shutil
import socket
import subprocess
import sys
import time
import urllib.parse

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RCLONE_BIN = (
    os.path.join(SCRIPT_DIR, "rclone.exe")
    if os.path.isfile(os.path.join(SCRIPT_DIR, "rclone.exe"))
    else (shutil.which("rclone") or "rclone")
)
DEFAULT_RCLONE_CONF = os.path.join(SCRIPT_DIR, "rclone.conf")
DEFAULT_STATE_FILE = os.path.join(SCRIPT_DIR, "hf_to_gdrive_state.json")

USER_AGENT = "rclone/1.76.0"
MIB = 1024 * 1024
GIB = 1024 * 1024 * 1024
SMALL_FILE_THRESHOLD = 16 * 1024 * 1024
DEFAULT_CHUNK_SIZE = 16 * 1024 * 1024  # 16 MiB (strict multiple of 256 KiB)
TINY_CHUNK_SIZE = 1 * 1024 * 1024  # 1 MiB (strict multiple of 256 KiB)
MIN_CHUNK_SIZE = 4 * 1024 * 1024  # 4 MiB (strict multiple of 256 KiB)
IO_SLICE_BYTES = 256 * 1024  # 256 KiB socket send/recv slice
FAST_RATE_UP_BPS = int(1.5 * MIB)
SLOW_RATE_DOWN_BPS = int(1.0 * MIB)
VERY_SLOW_DOWN_BPS = 200 * 1024
VERY_SLOW_UP_BPS = 300 * 1024
CDN_TTL_SECONDS = 600
TOKEN_REFRESH_MARGIN_SECONDS = 300
TRANSIENT_WIN_ERRNOS = {11001, 11002, 10051, 10065}
DRIVE_FLAGS = ["--drive-chunk-size", "16M", "--disable-http2", "--bind", "0.0.0.0"]

_REPO_ID_RE = re.compile(r"^[A-Za-z0-9._-]+/[A-Za-z0-9._-]+$")
_DRIVE_ID_RE = re.compile(r"^[A-Za-z0-9_-]{25,60}$")

_printed_shared_client_hint = False

TargetFolder = collections.namedtuple(
    "TargetFolder", ["remote", "base_subpath", "root_folder_id"]
)
TransferItem = collections.namedtuple(
    "TransferItem",
    [
        "group_idx",
        "repo_id",
        "revision",
        "repo_slug",
        "rel_path",
        "expected_size",
        "url",
        "remote_path",
        "target",
    ],
)
DriveContext = collections.namedtuple(
    "DriveContext",
    ["rclone_bin", "rclone_conf", "target", "state_file", "max_quota_hits", "hf_token"],
)


def with_target(ctx, target):
    """Return a copy of ctx bound to the given TargetFolder."""
    return ctx._replace(target=target)


def _strip_matching_quotes(text):
    s = text.strip()
    while len(s) >= 2 and s[0] == s[-1] and s[0] in ('"', "'"):
        s = s[1:-1].strip()
    return s


def _expand_string_or_json_array(raw_items, flag_name):
    out = []
    for raw in raw_items or []:
        if not isinstance(raw, str):
            raise ValueError(f"Expected string in {flag_name}, got {type(raw).__name__}")
        trimmed = raw.strip()
        if trimmed.startswith("["):
            arr = json.loads(trimmed)
            if not isinstance(arr, list) or not all(isinstance(x, str) for x in arr):
                raise ValueError(f"JSON array passed to {flag_name} must contain strings")
            out.extend(arr)
        else:
            out.append(raw)
    return [s for s in out if isinstance(s, str) and s.strip()]


def parse_model_spec(raw, default_revision="main"):
    """Parse HF model repo/file/URL/`hf download` specs into (repo_id, file_pattern, revision)."""
    if not isinstance(raw, str):
        raise ValueError(f"Expected string model spec, got {type(raw).__name__}")
    s = _strip_matching_quotes(raw)
    if not s:
        raise ValueError("Empty model spec")

    cmd_match = re.match(r"^(?:hf|huggingface-cli)\s+download\s+(.+)$", s, re.IGNORECASE)
    if cmd_match:
        s = _strip_matching_quotes(cmd_match.group(1))

    if s.startswith("hf://"):
        s = s[len("hf://") :].lstrip("/")

    revision = default_revision
    file_pattern = None

    if s.startswith(("https://", "http://")):
        parsed = urllib.parse.urlsplit(s)
        host = (parsed.hostname or "").lower()
        if host != "huggingface.co" and not host.endswith(".huggingface.co"):
            raise ValueError(f"Unsupported Hugging Face URL host: {raw!r}")
        parts = [p for p in parsed.path.split("/") if p]
        if len(parts) < 2:
            raise ValueError(f"Invalid Hugging Face model URL: {raw!r}")
        repo_id = f"{parts[0]}/{parts[1]}"
        if len(parts) >= 3:
            action = parts[2]
            if action == "tree":
                revision = parts[3] if len(parts) >= 4 else default_revision
                file_pattern = "/".join(parts[4:]) or None
            elif action in ("resolve", "blob", "raw"):
                if len(parts) < 4:
                    raise ValueError(f"Missing revision in Hugging Face URL: {raw!r}")
                revision = parts[3]
                file_pattern = "/".join(parts[4:]) or None
            else:
                file_pattern = "/".join(parts[2:])
    elif ":" in s:
        left, right = s.split(":", 1)
        left_parts = [p for p in left.strip("/").split("/") if p]
        if len(left_parts) != 2:
            raise ValueError(f"Invalid HF repo in colon spec: {raw!r}")
        repo_id = f"{left_parts[0]}/{left_parts[1]}"
        file_pattern = right.strip().lstrip("/") or None
    else:
        parts = [p for p in s.strip("/").split("/") if p]
        if len(parts) < 2:
            raise ValueError(f"Invalid Hugging Face model spec (expected org/repo): {raw!r}")
        repo_id = f"{parts[0]}/{parts[1]}"
        if len(parts) > 2:
            file_pattern = "/".join(parts[2:])

    if "@" in repo_id:
        repo_id, inline_rev = repo_id.split("@", 1)
        if not inline_rev:
            raise ValueError(f"Empty revision after '@' in: {raw!r}")
        revision = inline_rev

    if not _REPO_ID_RE.match(repo_id):
        raise ValueError(f"Invalid Hugging Face repo_id {repo_id!r} from {raw!r}")

    if file_pattern is not None:
        file_pattern = file_pattern.replace("\\", "/").strip("/") or None

    return repo_id, file_pattern, revision


def parse_models_input(raw_models, models_file=None):
    """Expand shell args, JSON array strings, or a plain manifest file into model spec strings."""
    specs = _expand_string_or_json_array(raw_models, "--models")
    file_target = None

    if models_file:
        with open(models_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            for entry in data:
                if not isinstance(entry, str):
                    raise ValueError(f"Expected string in models file list, got {type(entry).__name__}")
                if entry.strip():
                    specs.append(entry)
        elif isinstance(data, dict):
            file_target = data.get("target")
            raw_list = data.get("models")
            if not isinstance(raw_list, list):
                raise ValueError("JSON manifest object must contain a 'models' array")
            for entry in raw_list:
                if not isinstance(entry, str):
                    raise ValueError(f"Expected string in 'models' array, got {type(entry).__name__}")
                if entry.strip():
                    specs.append(entry)
        else:
            raise ValueError("--models-file must contain a JSON array or object")

    if not specs:
        raise ValueError("At least one model spec must be supplied via --models or --models-file")
    return specs, file_target


def parse_targets_input(raw_targets):
    """Expand shell args or JSON array strings into target Google Drive folder strings."""
    return _expand_string_or_json_array(raw_targets, "--targets")


def parse_target_folder(raw, default_remote="gdrive"):
    """Parse a Google Drive remote:path, relative path, folder ID, or Drive URL."""
    if not isinstance(raw, str):
        raise ValueError(f"Expected string target folder, got {type(raw).__name__}")
    s = _strip_matching_quotes(raw)
    if not s:
        raise ValueError("Empty --targets Google Drive folder")

    if s.startswith(("https://", "http://")):
        parsed = urllib.parse.urlsplit(s)
        if "drive.google.com" not in (parsed.hostname or "").lower():
            raise ValueError(f"Unsupported URL in --targets (expected drive.google.com): {raw!r}")
        m = re.search(r"/folders/([A-Za-z0-9_-]{10,})", parsed.path)
        folder_id = m.group(1) if m else None
        if not folder_id:
            qs_ids = urllib.parse.parse_qs(parsed.query).get("id")
            if qs_ids and re.match(r"^[A-Za-z0-9_-]{10,}$", qs_ids[0]):
                folder_id = qs_ids[0]
        if not folder_id:
            raise ValueError(f"Could not extract Google Drive folder ID from URL: {raw!r}")
        return TargetFolder(default_remote, "", folder_id)

    if ":" in s:
        left, right = s.split(":", 1)
        left_clean = left.strip()
        right_clean = right.replace("\\", "/").strip("/")
        if _DRIVE_ID_RE.match(left_clean) and not left_clean.isalpha():
            return TargetFolder(default_remote, right_clean, left_clean)
        if not left_clean:
            raise ValueError(f"Missing remote name before ':' in target: {raw!r}")
        return TargetFolder(left_clean, right_clean, None)

    if _DRIVE_ID_RE.match(s) and not s.isalpha():
        return TargetFolder(default_remote, "", s)

    return TargetFolder(default_remote, s.replace("\\", "/").strip("/"), None)


def format_target_display(target, subfolder=""):
    """Format a TargetFolder (and optional subfolder) cleanly for logs/manifests."""
    joined = join_remote_path(target.base_subpath, subfolder)
    if target.root_folder_id:
        prefix = f"{target.remote}[id={target.root_folder_id}]"
    else:
        prefix = target.remote
    return f"{prefix}:{joined}" if joined else f"{prefix}:"


def _format_target_manifest(target):
    """Format a TargetFolder into a round-trip parseable string."""
    if target.root_folder_id:
        return f"{target.root_folder_id}:{target.base_subpath}" if target.base_subpath else target.root_folder_id
    return f"{target.remote}:{target.base_subpath}" if target.base_subpath else f"{target.remote}:"


def _pair_models_and_targets(model_specs, target_strs):
    if not model_specs:
        return []
    if not target_strs:
        raise ValueError("Target Google Drive folder array is required")
    if len(target_strs) == 1:
        parsed_one = parse_target_folder(target_strs[0])
        return [(m, parsed_one) for m in model_specs]
    if len(target_strs) == len(model_specs):
        return [(m, parse_target_folder(t)) for m, t in zip(model_specs, target_strs)]
    raise ValueError(
        f"Target array length ({len(target_strs)}) must be 1 or match models array length ({len(model_specs)})."
    )


def _couples_from_manifest_entries(entries, fallback_target=None):
    couples = []
    for entry in entries:
        if not isinstance(entry, dict):
            raise ValueError(f"Expected object in manifest couples, got {type(entry).__name__}")
        raw_t = entry.get("target") or fallback_target
        if not raw_t:
            raise ValueError(f"Missing 'target' in manifest entry: {entry!r}")
        parsed_t = parse_target_folder(raw_t)
        if "model" in entry and entry["model"]:
            if not isinstance(entry["model"], str):
                raise ValueError("Manifest 'model' field must be a string")
            couples.append((entry["model"], parsed_t))
        elif "models" in entry:
            if not isinstance(entry["models"], list) or not all(isinstance(x, str) for x in entry["models"]):
                raise ValueError("Manifest 'models' field must be a list of strings")
            for m in entry["models"]:
                if m.strip():
                    couples.append((m, parsed_t))
        else:
            raise ValueError(f"Manifest entry must contain 'model' or 'models': {entry!r}")
    return couples


def build_model_target_couples(raw_models, raw_targets, models_file=None):
    """Build [(raw_model_spec, TargetFolder), ...] from CLI arrays and/or JSON manifest."""
    couples = []
    cli_models = _expand_string_or_json_array(raw_models, "--models")
    cli_targets = parse_targets_input(raw_targets)
    manifest_fallback_targets = []

    if models_file:
        with open(models_file, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, list):
            if not data:
                raise ValueError("Manifest list is empty")
            if all(isinstance(x, dict) for x in data):
                couples.extend(_couples_from_manifest_entries(data))
            elif all(isinstance(x, str) for x in data):
                file_models = [x for x in data if x.strip()]
                couples.extend(_pair_models_and_targets(file_models, cli_targets))
            else:
                raise ValueError("Manifest JSON array must contain all objects or all strings")
        elif isinstance(data, dict):
            fallback_t = data.get("target")
            if isinstance(fallback_t, str) and fallback_t.strip():
                manifest_fallback_targets = [fallback_t]
            raw_couples = data.get("couples") if "couples" in data else data.get("mappings")
            if raw_couples is not None:
                if not isinstance(raw_couples, list):
                    raise ValueError("Manifest 'couples'/'mappings' must be a JSON array")
                couples.extend(_couples_from_manifest_entries(raw_couples, fallback_target=fallback_t))
            if "models" in data:
                file_models = data.get("models")
                if not isinstance(file_models, list) or not all(isinstance(x, str) for x in file_models):
                    raise ValueError("Manifest 'models' field must be a list of strings")
                file_models = [x for x in file_models if x.strip()]
                if "targets" in data:
                    file_targets = parse_targets_input(data["targets"])
                elif fallback_t:
                    file_targets = [fallback_t]
                else:
                    file_targets = cli_targets
                couples.extend(_pair_models_and_targets(file_models, file_targets))
            if not couples and not cli_models:
                raise ValueError("Manifest JSON object contained no models/couples")
        else:
            raise ValueError("--models-file/--manifest must contain a JSON array or object")

    if cli_models:
        eff_targets = cli_targets or manifest_fallback_targets
        couples.extend(_pair_models_and_targets(cli_models, eff_targets))

    if not couples:
        raise ValueError("At least one model must be mapped via --models/--targets or --manifest")
    return couples


def interactive_map_couples(initial_models=None, default_target=None, input_fn=input):
    """Interactively collect/map model specs to Google Drive folders before confirmation."""
    models = list(initial_models or [])
    if not models:
        print("Enter target HF model specs one per line (empty line when done):", flush=True)
        while True:
            raw = input_fn(f"  Model #{len(models) + 1}: ").strip()
            if not raw:
                break
            parse_model_spec(raw)  # Validate syntax early
            models.append(raw)
    if not models:
        raise ValueError("No models entered in interactive mode")

    print("\nMap each model to its Google Drive folder:", flush=True)
    couples = []
    prev_target = default_target
    for idx, model in enumerate(models, 1):
        while True:
            hint = f" [{prev_target}]" if prev_target else ""
            raw_t = input_fn(f"  [{idx}/{len(models)}] Drive folder for {model}{hint}: ").strip()
            if not raw_t and prev_target:
                raw_t = prev_target
            try:
                parsed = parse_target_folder(raw_t)
                prev_target = raw_t
                couples.append((model, parsed))
                break
            except ValueError as exc:
                print(f"    Invalid target ({exc}); please try again.", flush=True)

    print("\n=== Model -> Google Drive Mapping ===", flush=True)
    for idx, (model, target) in enumerate(couples, 1):
        print(f"  {idx}. {model} -> {format_target_display(target)}", flush=True)

    confirm = input_fn("\nProceed with all transfers now? [Y/n]: ").strip().lower()
    if confirm not in ("", "y", "yes"):
        raise KeyboardInterrupt("Transfer cancelled by user before start.")
    return couples


def join_remote_path(*parts):
    clean = [p.replace("\\", "/").strip("/") for p in parts if p and p.replace("\\", "/").strip("/")]
    return "/".join(clean)


def format_remote_spec(ctx, remote_rel=""):
    clean = remote_rel.replace("\\", "/").strip("/")
    return f"{ctx.target.remote}:{clean}" if clean else f"{ctx.target.remote}:"


def _is_network_outage(exc):
    """Return True when exc indicates local DNS failure or unreachable network."""
    if isinstance(exc, socket.gaierror):
        return True
    err_no = getattr(exc, "winerror", None) or getattr(exc, "errno", None)
    if err_no in TRANSIENT_WIN_ERRNOS:
        return True
    msg = str(exc).lower()
    return any(
        tok in msg
        for tok in (
            "getaddrinfo failed",
            "name or service not known",
            "network is unreachable",
            "no such host is known",
            "no such host",
        )
    )


def wait_for_network_recovery(hosts=("huggingface.co", "www.googleapis.com"), max_wait_s=7200, poll_s=15):
    """Wait quietly until DNS resolves all target hosts or max_wait_s expires."""
    t0 = time.monotonic()
    last_report = t0
    while True:
        all_ok = True
        for host in hosts:
            try:
                socket.getaddrinfo(host, 443)
            except OSError:
                all_ok = False
                break
        if all_ok:
            waited = int(time.monotonic() - t0)
            print(f"[NET-OK] DNS/network recovered after {waited}s.", flush=True)
            return True
        elapsed = time.monotonic() - t0
        if elapsed >= max_wait_s:
            return False
        if time.monotonic() - last_report >= 180:
            print(f"[NET-WAIT] Waiting for DNS/network recovery ({int(elapsed)}s elapsed)...", flush=True)
            last_report = time.monotonic()
        time.sleep(poll_s)


def _wait_before_retry(label, exc, attempt, max_attempts, outage_waits, hosts, wait_s, max_outage_waits=24):
    """Pause safely on DNS/offline outages without consuming HTTP retries."""
    if _is_network_outage(exc):
        outage_waits += 1
        if outage_waits > max_outage_waits:
            raise exc
        print(f"[NET-WAIT] {label} offline ({exc}); waiting for DNS/network recovery...", flush=True)
        if not wait_for_network_recovery(hosts):
            raise exc
        return attempt, outage_waits
    attempt += 1
    if attempt >= max_attempts:
        raise exc
    print(f"[WARN] {label} attempt {attempt}/{max_attempts} failed ({exc}); waiting {wait_s}s", flush=True)
    time.sleep(wait_s)
    return attempt, outage_waits


def _maybe_print_shared_client_hint(body_text):
    global _printed_shared_client_hint
    if not _printed_shared_client_hint and "202264815644" in (body_text or ""):
        _printed_shared_client_hint = True
        print(
            "[HINT] Google Drive 403 quota hit rclone's shared client_id (project 202264815644). "
            "Configure your own OAuth client_id to avoid global limits: "
            "https://rclone.org/drive/#making-your-own-client-id",
            flush=True,
        )


def _is_rate_limit(status, body_text):
    """Return True when HTTP status/body reflects Google Drive rate limiting."""
    if status == 429:
        return True
    if status != 403:
        return False
    low = (body_text or "").lower()
    is_rl = any(
        tok in low
        for tok in ("ratelimitexceeded", "rate_limit_exceeded", "quota exceeded", "queries")
    )
    if is_rl:
        _maybe_print_shared_client_hint(body_text)
    return is_rl


def _sleep_rate_limit(label, quota_hits, max_quota_hits=360):
    """Sleep with fast initial jitter then 3-5 min gentle polling on Drive quota hits."""
    quota_hits += 1
    if quota_hits > max_quota_hits:
        raise RuntimeError(f"Exceeded {max_quota_hits} consecutive Drive quota waits during {label}")
    wait_s = random.uniform(4.0, 12.0) if quota_hits <= 3 else random.uniform(180.0, 300.0)
    if quota_hits in (1, 4) or quota_hits % 10 == 0:
        print(
            f"[QUOTA-WAIT] {label}: Drive rate-limit (hit {quota_hits}/{max_quota_hits}); retrying in {wait_s:.1f}s",
            flush=True,
        )
    time.sleep(wait_s)
    return quota_hits


def pick_chunk_size(recent_samples, current_chunk_size, max_chunk_size):
    """Adaptively choose 1 MiB, 4 MiB, or 16 MiB chunks based on recent upload rate."""
    if max_chunk_size <= TINY_CHUNK_SIZE:
        return max_chunk_size
    if not recent_samples:
        return min(max_chunk_size, TINY_CHUNK_SIZE)
    tot_dt = sum(dt for dt, _ in recent_samples)
    tot_b = sum(b for _, b in recent_samples)
    if tot_dt <= 0:
        return current_chunk_size
    rate_bps = tot_b / tot_dt
    if rate_bps >= FAST_RATE_UP_BPS:
        return max_chunk_size
    if rate_bps < VERY_SLOW_DOWN_BPS:
        return min(max_chunk_size, TINY_CHUNK_SIZE)
    if current_chunk_size <= TINY_CHUNK_SIZE and rate_bps >= VERY_SLOW_UP_BPS:
        return min(max_chunk_size, MIN_CHUNK_SIZE)
    if current_chunk_size >= max_chunk_size and rate_bps < SLOW_RATE_DOWN_BPS:
        return min(max_chunk_size, MIN_CHUNK_SIZE)
    return current_chunk_size


def format_bytes_human(num_bytes):
    """Format byte count using IEC units matching rclone progress logs."""
    if num_bytes >= GIB:
        return f"{num_bytes / GIB:.3f} GiB"
    if num_bytes >= MIB:
        return f"{num_bytes / MIB:.3f} MiB"
    if num_bytes >= 1024:
        return f"{num_bytes / 1024:.3f} KiB"
    return f"{num_bytes} B"


def format_duration(seconds):
    """Format duration cleanly as rclone-style XhYmZs."""
    seconds = max(0, int(round(seconds)))
    if seconds < 60:
        return f"{seconds}s"
    mins, secs = divmod(seconds, 60)
    if mins < 60:
        return f"{mins}m{secs}s"
    hrs, mins = divmod(mins, 60)
    return f"{hrs}h{mins}m{secs}s"


def parse_iso_expiry(expiry_str):
    """Parse rclone RFC3339 timestamps including >6 fractional second digits."""
    if not expiry_str:
        return None
    s = expiry_str.strip()
    if s.endswith("Z"):
        s = s[:-1] + "+00:00"
    m = re.match(r"^(\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2})\.(\d+)([+-]\d{2}:\d{2})?$", s)
    if m:
        base, frac, tz = m.group(1), m.group(2)[:6].ljust(6, "0"), m.group(3) or "+00:00"
        s = f"{base}.{frac}{tz}"
    dt = datetime.fromisoformat(s)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt


def load_state(state_file):
    """Load persisted resumable session map from state_file."""
    if not os.path.isfile(state_file):
        return {}
    try:
        with open(state_file, "r", encoding="utf-8") as f:
            data = json.load(f)
            return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def save_state(state_file, state):
    """Atomically persist resumable session map to state_file."""
    parent = os.path.dirname(os.path.abspath(state_file))
    if parent:
        os.makedirs(parent, exist_ok=True)
    tmp = f"{state_file}.tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(state, f, indent=2, ensure_ascii=False)
    os.replace(tmp, state_file)


def update_state_entry(state_file, state_key, entry):
    """Insert/update or remove a single state_key entry in state_file."""
    state = load_state(state_file)
    if entry is None:
        if state_key in state:
            del state[state_key]
            save_state(state_file, state)
    else:
        state[state_key] = entry
        save_state(state_file, state)


def _http1_request(method, full_url, headers, body=None, timeout=180):
    """Perform a single HTTP/1.1 HTTPS request without urllib redirect interference."""
    parsed = urllib.parse.urlsplit(full_url)
    if parsed.scheme != "https" or not parsed.hostname:
        raise ValueError(f"Expected HTTPS URL, got: {full_url}")
    path = parsed.path or "/"
    if parsed.query:
        path = f"{path}?{parsed.query}"

    conn = http.client.HTTPSConnection(parsed.hostname, parsed.port or 443, timeout=timeout)
    try:
        if body and len(body) > IO_SLICE_BYTES:
            conn.putrequest(method, path)
            for k, v in headers.items():
                conn.putheader(k, v)
            conn.endheaders()
            mv = memoryview(body)
            for pos in range(0, len(body), IO_SLICE_BYTES):
                conn.send(mv[pos : pos + IO_SLICE_BYTES])
        else:
            conn.request(method, path, body=body, headers=headers)
        resp = conn.getresponse()
        resp_body = resp.read()
        resp_headers = {k.lower(): v for k, v in resp.getheaders()}
        return resp.status, resp_headers, resp_body
    finally:
        conn.close()


def fetch_hf_tree(repo_id, revision="main", hf_token=None, max_attempts=10):
    """Query Hugging Face Hub API for recursive file entries and sizes."""
    q_repo = urllib.parse.quote(repo_id, safe="/")
    q_rev = urllib.parse.quote(revision, safe="")
    next_url = f"https://huggingface.co/api/models/{q_repo}/tree/{q_rev}?recursive=true"
    files = []

    while next_url:
        attempt = 0
        outage_waits = 0
        while True:
            try:
                parsed = urllib.parse.urlsplit(next_url)
                headers = {"User-Agent": USER_AGENT, "Connection": "close"}
                if hf_token and (parsed.hostname or "").lower().endswith("huggingface.co"):
                    headers["Authorization"] = f"Bearer {hf_token}"
                status, hdrs, body = _http1_request("GET", next_url, headers, timeout=60)
                if status in (301, 302, 303, 307, 308):
                    loc = hdrs.get("location")
                    if not loc:
                        raise RuntimeError(f"HF API redirect HTTP {status} missing Location")
                    next_url = urllib.parse.urljoin(next_url, loc)
                    continue
                if status != 200:
                    preview = body[:300].decode("utf-8", "replace")
                    if status == 429 or 500 <= status < 600:
                        raise RuntimeError(f"HF API HTTP {status}: {preview}")
                    raise ValueError(f"HF API HTTP {status} for {repo_id}@{revision}: {preview}")

                payload = json.loads(body.decode("utf-8"))
                if not isinstance(payload, list):
                    raise RuntimeError(f"Unexpected HF tree API payload for {repo_id}")
                for item in payload:
                    if item.get("type") != "file" or not item.get("path"):
                        continue
                    lfs = item.get("lfs")
                    raw_size = lfs.get("size") if isinstance(lfs, dict) and lfs.get("size") is not None else item.get("size")
                    if raw_size is None:
                        raise RuntimeError(f"Missing size for HF file {repo_id}/{item['path']}")
                    files.append((item["path"], int(raw_size)))

                link_hdr = hdrs.get("link", "")
                m_next = re.search(r'<([^>]+)>\s*;\s*rel=["\']next["\']', link_hdr)
                next_url = urllib.parse.urljoin(next_url, m_next.group(1)) if m_next else None
                break
            except ValueError:
                raise
            except Exception as exc:
                wait_s = min(30, 2 ** min(attempt + 1, 5))
                attempt, outage_waits = _wait_before_retry(
                    f"HF tree {repo_id}@{revision}",
                    exc,
                    attempt,
                    max_attempts,
                    outage_waits,
                    ("huggingface.co",),
                    wait_s,
                )

    return files


def _matches_file_pattern(rel_path, pattern):
    if pattern is None:
        return True
    if rel_path == pattern:
        return True
    if fnmatch.fnmatchcase(rel_path, pattern):
        return True
    if "/" not in pattern and any(c in pattern for c in "*?["):
        return fnmatch.fnmatchcase(posixpath.basename(rel_path), pattern)
    return False


def _is_excluded(rel_path, excludes):
    if not excludes:
        return False
    base = posixpath.basename(rel_path)
    return any(
        fnmatch.fnmatchcase(rel_path, pat) or fnmatch.fnmatchcase(base, pat)
        for pat in excludes
    )


def resolve_hf_targets(couples, default_revision="main", excludes=(), hf_token=None, tree_fetcher=None):
    """Resolve [(model_spec, TargetFolder), ...] into a deduplicated, size-sorted TransferItem list."""
    fetcher = tree_fetcher or fetch_hf_tree
    repo_trees = {}
    target_groups = {}
    dedup = {}

    for raw_spec, target in couples:
        repo_id, file_pattern, revision = parse_model_spec(raw_spec, default_revision=default_revision)
        tree_key = (repo_id, revision)
        if tree_key not in repo_trees:
            repo_trees[tree_key] = fetcher(repo_id, revision=revision, hf_token=hf_token)

        target_sig = (target.remote, target.root_folder_id or "", target.base_subpath)
        group_key = (repo_id, revision, target_sig)
        if group_key not in target_groups:
            target_groups[group_key] = len(target_groups)

        group_idx = target_groups[group_key]
        repo_slug = repo_id.split("/", 1)[1].lower()
        tree_files = repo_trees[tree_key]

        matched_before_excl = [
            (rel_path, size)
            for rel_path, size in tree_files
            if _matches_file_pattern(rel_path, file_pattern)
        ]
        if not matched_before_excl:
            raise ValueError(f"No files matched spec {raw_spec!r} in {repo_id}@{revision}")

        matched = [
            (rel_path, size)
            for rel_path, size in matched_before_excl
            if not _is_excluded(rel_path, excludes)
        ]
        if file_pattern is not None and not matched:
            raise ValueError(f"All matched files for spec {raw_spec!r} were excluded by --exclude")

        for rel_path, expected_size in matched:
            dkey = (repo_id, revision, rel_path, target_sig)
            if dkey in dedup:
                continue
            q_repo = urllib.parse.quote(repo_id, safe="/")
            q_rev = urllib.parse.quote(revision, safe="")
            q_path = urllib.parse.quote(rel_path, safe="/")
            url = f"https://huggingface.co/{q_repo}/resolve/{q_rev}/{q_path}"
            remote_path = join_remote_path(target.base_subpath, repo_slug, rel_path)
            dedup[dkey] = TransferItem(
                group_idx=group_idx,
                repo_id=repo_id,
                revision=revision,
                repo_slug=repo_slug,
                rel_path=rel_path,
                expected_size=expected_size,
                url=url,
                remote_path=remote_path,
                target=target,
            )

    items = list(dedup.values())
    items.sort(key=lambda it: (it.group_idx, it.expected_size, it.rel_path))
    return items


def run_rclone(ctx, args, capture=True, check=True):
    cmd = [ctx.rclone_bin, "--config", ctx.rclone_conf]
    if ctx.target.root_folder_id:
        cmd.extend(["--drive-root-folder-id", ctx.target.root_folder_id])
    cmd.extend(args)
    return subprocess.run(
        cmd,
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def _read_rclone_drive_section(ctx):
    cp = configparser.ConfigParser()
    cp.read(ctx.rclone_conf, encoding="utf-8")
    if ctx.target.remote not in cp:
        raise RuntimeError(f"Missing [{ctx.target.remote}] section in {ctx.rclone_conf}")
    return cp[ctx.target.remote]


def get_access_token(ctx, force_refresh=False):
    """Read Drive OAuth access_token from rclone.conf, refreshing via rclone if stale."""
    sec = _read_rclone_drive_section(ctx)
    tok = json.loads(sec.get("token", "{}"))
    access_token = tok.get("access_token")
    expiry = parse_iso_expiry(tok.get("expiry", ""))
    now = datetime.now(timezone.utc)
    needs_refresh = (
        force_refresh
        or not access_token
        or expiry is None
        or expiry <= now + timedelta(seconds=TOKEN_REFRESH_MARGIN_SECONDS)
    )
    if needs_refresh:
        quota_hits = 0
        for attempt in range(1, 11):
            res = run_rclone(ctx, ["about", f"{ctx.target.remote}:"], capture=True, check=False)
            if res.returncode == 0:
                break
            err_msg = (res.stderr or "").strip()
            if _is_rate_limit(403, err_msg):
                quota_hits = _sleep_rate_limit("OAuth refresh about", quota_hits, ctx.max_quota_hits)
                continue
            print(
                f"[NET-WAIT] OAuth refresh via rclone failed ({attempt}/10): {err_msg}; waiting for network...",
                flush=True,
            )
            wait_for_network_recovery(("www.googleapis.com",))
            time.sleep(min(30, attempt * 3))
        else:
            raise RuntimeError("Failed to refresh Google Drive OAuth token via rclone after 10 attempts")
        sec = _read_rclone_drive_section(ctx)
        tok = json.loads(sec.get("token", "{}"))
        access_token = tok.get("access_token")
        if not access_token:
            raise RuntimeError("Failed to obtain access_token from rclone.conf after refresh")
    return access_token


def list_dir_json(ctx, remote_dir):
    """List immediate entries in remote_dir; returns [] when missing or unavailable."""
    target_spec = format_remote_spec(ctx, remote_dir)
    quota_hits = 0
    for attempt in range(1, 6):
        res = run_rclone(ctx, ["lsjson", target_spec], capture=True, check=False)
        if res.returncode == 0:
            if not res.stdout.strip():
                return []
            try:
                return json.loads(res.stdout)
            except json.JSONDecodeError:
                return []
        err_low = (res.stderr or "").lower()
        if res.returncode == 3 or "directory not found" in err_low:
            return []
        if _is_rate_limit(403, res.stderr):
            quota_hits = _sleep_rate_limit(f"lsjson {target_spec}", quota_hits, ctx.max_quota_hits)
            continue
        print(f"[NET-WAIT] Drive lsjson failed ({attempt}/5); waiting for network...", flush=True)
        wait_for_network_recovery(("www.googleapis.com",))
        time.sleep(min(20, attempt * 4))
    return []


def get_remote_sizes(ctx, remote_path):
    """Return matching Drive file sizes for remote_path."""
    clean = remote_path.strip("/")
    parent = posixpath.dirname(clean)
    name = posixpath.basename(clean)
    items = list_dir_json(ctx, parent)
    return [
        it.get("Size")
        for it in items
        if it.get("Name") == name and not it.get("IsDir", False)
    ]


def ensure_dirs(base_ctx, items):
    """Ensure unique destination subdirectories exist cleanly across all target folders."""
    dirs_by_target = collections.defaultdict(set)
    for item in items:
        d = posixpath.dirname(item.remote_path).strip("/")
        if d:
            dirs_by_target[item.target].add(d)

    for target, dirs in dirs_by_target.items():
        t_ctx = with_target(base_ctx, target)
        existing_parents = {}
        for d in sorted(dirs):
            parent = posixpath.dirname(d)
            name = posixpath.basename(d)
            if parent not in existing_parents:
                existing_parents[parent] = {
                    it.get("Name")
                    for it in list_dir_json(t_ctx, parent)
                    if it.get("IsDir", False)
                }
            if name in existing_parents[parent]:
                continue
            run_rclone(t_ctx, ["mkdir", format_remote_spec(t_ctx, d)], capture=True, check=True)
            existing_parents[parent].add(name)


def resolve_drive_folder_id(ctx, remote_dir):
    """Ensure remote_dir exists and return its Google Drive folder ID."""
    clean = remote_dir.strip("/")
    if not clean:
        if ctx.target.root_folder_id:
            return ctx.target.root_folder_id
        sec = _read_rclone_drive_section(ctx)
        root_id = sec.get("root_folder_id", "").strip()
        return root_id or "root"

    run_rclone(ctx, ["mkdir", format_remote_spec(ctx, clean)], capture=True, check=True)
    parent = posixpath.dirname(clean)
    name = posixpath.basename(clean)
    res = run_rclone(
        ctx,
        ["lsjson", "--dirs-only", format_remote_spec(ctx, parent)],
        capture=True,
        check=True,
    )
    items = json.loads(res.stdout)
    for it in items:
        if it.get("IsDir", False) and it.get("Name") == name and it.get("ID"):
            return it["ID"]
    raise RuntimeError(f"Could not resolve Google Drive folder ID for {format_remote_spec(ctx, clean)}")


def parse_drive_range_header(range_val):
    """Parse Drive 308 Range header ('bytes=0-16777215') -> next byte offset."""
    if not range_val:
        return 0
    m = re.search(r"bytes=(\d+)-(\d+)", str(range_val))
    if not m:
        return 0
    first = int(m.group(1))
    last = int(m.group(2))
    if first != 0:
        raise RuntimeError(f"Unexpected non-zero Drive Range start: {range_val}")
    return last + 1


def fetch_hf_range(url, start, end, expected_size, cdn_cache, hf_token=None, max_attempts=20):
    """Fetch exact [start..end] byte slice from Hugging Face over HTTP/1.1 with redirect caching."""
    expected_len = end - start + 1
    attempt = 0
    outage_waits = 0
    while True:
        try:
            cached = cdn_cache.get(url)
            if cached and (time.monotonic() - cached[1]) < CDN_TTL_SECONDS:
                target_url = cached[0]
            else:
                cdn_cache.pop(url, None)
                target_url = url

            cur_url = target_url
            for _ in range(6):
                parsed = urllib.parse.urlsplit(cur_url)
                if parsed.scheme != "https" or not parsed.hostname:
                    raise ValueError(f"Unexpected redirect URL scheme: {cur_url}")
                path = parsed.path or "/"
                if parsed.query:
                    path = f"{path}?{parsed.query}"

                conn = http.client.HTTPSConnection(parsed.hostname, parsed.port or 443, timeout=180)
                try:
                    req_headers = {
                        "User-Agent": USER_AGENT,
                        "Range": f"bytes={start}-{end}",
                        "Accept-Encoding": "identity",
                        "Connection": "close",
                    }
                    if hf_token and parsed.hostname.lower().endswith("huggingface.co"):
                        req_headers["Authorization"] = f"Bearer {hf_token}"
                    conn.request("GET", path, headers=req_headers)
                    resp = conn.getresponse()
                    status = resp.status
                    hdrs = {k.lower(): v for k, v in resp.getheaders()}

                    if status in (301, 302, 303, 307, 308):
                        resp.read()
                        loc = hdrs.get("location")
                        if not loc:
                            raise RuntimeError(f"HTTP {status} redirect missing Location header")
                        cur_url = urllib.parse.urljoin(cur_url, loc)
                        continue

                    if status == 206 or (status == 200 and start == 0 and end + 1 == expected_size):
                        chunks = []
                        while True:
                            part = resp.read(IO_SLICE_BYTES)
                            if not part:
                                break
                            chunks.append(part)
                        data = b"".join(chunks)
                        if len(data) != expected_len:
                            raise RuntimeError(
                                f"Short HTTP {status} slice: got {len(data)} bytes, expected {expected_len}"
                            )
                        cdn_cache[url] = (cur_url, time.monotonic())
                        return data

                    err_preview = resp.read(256).decode("utf-8", "replace")
                    raise RuntimeError(f"Unexpected HTTP {status} from HF range request: {err_preview}")
                finally:
                    conn.close()

            raise RuntimeError("Exceeded maximum HTTP redirects (6) from Hugging Face")
        except Exception as exc:
            cdn_cache.pop(url, None)
            wait_s = min(30, 2 ** min(attempt + 1, 5))
            attempt, outage_waits = _wait_before_retry(
                f"HF byte range {start}-{end}",
                exc,
                attempt,
                max_attempts,
                outage_waits,
                ("huggingface.co",),
                wait_s,
            )


def drive_initiate_session(ctx, folder_id, filename, expected_size):
    """Initiate a Google Drive v3 resumable upload session and return session URI."""
    endpoint = "https://www.googleapis.com/upload/drive/v3/files?uploadType=resumable"
    meta_bytes = json.dumps({"name": filename, "parents": [folder_id]}).encode("utf-8")
    force_refresh = False
    attempt = 0
    outage_waits = 0
    quota_hits = 0

    while attempt < 15:
        try:
            token = get_access_token(ctx, force_refresh=force_refresh)
            force_refresh = False
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Type": "application/json; charset=UTF-8",
                "Content-Length": str(len(meta_bytes)),
                "X-Upload-Content-Type": "application/octet-stream",
                "X-Upload-Content-Length": str(expected_size),
                "Connection": "close",
            }
            status, hdrs, body = _http1_request("POST", endpoint, headers, body=meta_bytes, timeout=60)
            if status in (200, 201):
                loc = hdrs.get("location")
                if not loc:
                    raise RuntimeError("Drive resumable initiate returned 200 without Location header")
                return loc
            if status == 401:
                attempt += 1
                force_refresh = True
                continue
            if status in (403, 429) or 500 <= status < 600:
                preview = body[:400].decode("utf-8", "replace")
                if status in (403, 429) and _is_rate_limit(status, preview):
                    quota_hits = _sleep_rate_limit("Drive initiate", quota_hits, ctx.max_quota_hits)
                    continue
                attempt += 1
                wait_s = min(60, 5 * (2 ** min(attempt - 1, 4)))
                print(
                    f"[WARN] Drive initiate HTTP {status} (attempt {attempt}/15): {preview}; waiting {wait_s}s",
                    flush=True,
                )
                time.sleep(wait_s)
                continue
            raise RuntimeError(f"Drive initiate failed HTTP {status}: {body[:300].decode('utf-8', 'replace')}")
        except Exception as exc:
            wait_s = min(60, 5 * (2 ** min(attempt, 4)))
            attempt, outage_waits = _wait_before_retry(
                "Drive initiate",
                exc,
                attempt,
                15,
                outage_waits,
                ("www.googleapis.com",),
                wait_s,
            )

    raise RuntimeError("Failed to initiate Google Drive resumable upload session")


def drive_query_offset(ctx, session_uri, expected_size):
    """Query Google Drive resumable session status -> ('DONE'|'RESUME'|'EXPIRED', offset)."""
    force_refresh = False
    attempt = 0
    outage_waits = 0
    quota_hits = 0

    while attempt < 20:
        try:
            token = get_access_token(ctx, force_refresh=force_refresh)
            force_refresh = False
            headers = {
                "Authorization": f"Bearer {token}",
                "Content-Length": "0",
                "Content-Range": f"bytes */{expected_size}",
                "Connection": "close",
            }
            status, hdrs, body = _http1_request("PUT", session_uri, headers, body=b"", timeout=60)
            if status in (200, 201):
                return "DONE", expected_size
            if status == 308:
                return "RESUME", parse_drive_range_header(hdrs.get("range"))
            if status in (404, 410):
                return "EXPIRED", 0
            if status == 401:
                attempt += 1
                force_refresh = True
                continue
            if status in (403, 429) or 500 <= status < 600:
                preview = body[:400].decode("utf-8", "replace")
                if status in (403, 429) and _is_rate_limit(status, preview):
                    quota_hits = _sleep_rate_limit("Drive offset query", quota_hits, ctx.max_quota_hits)
                    continue
                attempt += 1
                wait_s = min(60, 5 * (2 ** min(attempt - 1, 4)))
                print(
                    f"[WARN] Drive offset query HTTP {status} (attempt {attempt}/20): {preview}; waiting {wait_s}s",
                    flush=True,
                )
                time.sleep(wait_s)
                continue
            raise RuntimeError(
                f"Drive offset query unexpected HTTP {status}: {body[:200].decode('utf-8', 'replace')}"
            )
        except Exception as exc:
            wait_s = min(60, 5 * (2 ** min(attempt, 4)))
            attempt, outage_waits = _wait_before_retry(
                "Drive offset query",
                exc,
                attempt,
                20,
                outage_waits,
                ("www.googleapis.com",),
                wait_s,
            )

    raise RuntimeError("Failed to query Google Drive resumable upload offset")


def drive_put_chunk(session_uri, offset, chunk, expected_size, token):
    """Upload one aligned chunk to Google Drive resumable session URI."""
    headers = {
        "Authorization": f"Bearer {token}",
        "Content-Type": "application/octet-stream",
        "Content-Length": str(len(chunk)),
        "Content-Range": f"bytes {offset}-{offset + len(chunk) - 1}/{expected_size}",
        "Connection": "close",
    }
    status, hdrs, body = _http1_request("PUT", session_uri, headers, body=chunk, timeout=180)
    return status, hdrs.get("range"), body[:400].decode("utf-8", "replace")


def _emit_progress(filename, offset, expected_size, start_time, recent_samples):
    """Print rclone-compatible progress blocks for hf_gdrive_monitor.py and transfer_watchdog.py."""
    now_dt = datetime.now()
    ts = now_dt.strftime("%Y/%m/%d %H:%M:%S")
    elapsed = max(0.001, time.monotonic() - start_time)

    tot_dt = sum(dt for dt, _ in recent_samples)
    tot_b = sum(b for _, b in recent_samples)
    rate_bps = (tot_b / tot_dt) if tot_dt > 0 else 0.0
    rate_str = f"{rate_bps / MIB:.3f} MiB/s" if rate_bps >= MIB else f"{rate_bps / 1024:.3f} KiB/s"
    remaining_bytes = max(0, expected_size - offset)
    eta_str = format_duration(remaining_bytes / rate_bps) if rate_bps > 0 else "--"
    pct = int((offset * 100) / expected_size) if expected_size > 0 else 100

    xferred_h = format_bytes_human(offset)
    total_h = format_bytes_human(expected_size)
    done_files = "1 / 1, 100%" if offset >= expected_size else "0 / 1, 0%"
    elapsed_h = format_duration(elapsed)

    print(
        f"{ts} INFO  :\n"
        f"Transferred:   \t{xferred_h} / {total_h}, {pct}%, {rate_str}, ETA {eta_str}\n"
        f"Transferred:            {done_files}\n"
        f"Elapsed time:         {elapsed_h}\n"
        f"Transferring:\n"
        f" * {filename:>30}: {pct:2d}% / {total_h}, {rate_str}, {eta_str}\n",
        flush=True,
    )


def transfer_resumable(ctx, url, remote_path, expected_size, chunk_size=DEFAULT_CHUNK_SIZE, allow_session_restart=True):
    """Stream large HF files in adaptive HTTP/1.1 slices directly to Google Drive resumable upload."""
    clean_remote = remote_path.strip("/")
    parent_dir = posixpath.dirname(clean_remote)
    filename = posixpath.basename(clean_remote)
    remote_spec = format_remote_spec(ctx, clean_remote)
    state_key = f"{ctx.target.remote}:{ctx.target.root_folder_id or 'default'}:{clean_remote}"

    existing_sizes = get_remote_sizes(ctx, clean_remote)
    if existing_sizes == [expected_size]:
        update_state_entry(ctx.state_file, state_key, None)
        print(f"[SKIP] {remote_spec} already verified ({expected_size:,} bytes)", flush=True)
        return

    print(
        f"\n[TRANSFER attempt 1/1] {url} -> {remote_spec} ({expected_size:,} bytes)",
        flush=True,
    )

    cdn_cache = {}
    session_restarts = 0

    while True:
        state = load_state(ctx.state_file)
        saved = state.get(state_key)
        session_uri = None
        offset = 0

        if (
            isinstance(saved, dict)
            and saved.get("session_uri")
            and saved.get("expected_size") == expected_size
            and saved.get("url") == url
        ):
            session_uri = saved["session_uri"]
            q_state, q_offset = drive_query_offset(ctx, session_uri, expected_size)
            if q_state == "DONE":
                update_state_entry(ctx.state_file, state_key, None)
                verified = get_remote_sizes(ctx, clean_remote)
                if verified != [expected_size]:
                    raise RuntimeError(
                        f"Drive reported DONE for {remote_spec} but lsjson={verified}, expected=[{expected_size}]"
                    )
                print(f"[OK] Verified {remote_spec} = {expected_size:,} bytes", flush=True)
                return
            if q_state == "RESUME":
                offset = q_offset
                print(
                    f"[RESUME] Continuing {remote_spec} from byte {offset:,}/{expected_size:,}",
                    flush=True,
                )
            else:
                if not allow_session_restart:
                    raise RuntimeError(
                        "Saved Drive upload session expired (--no-session-restart); aborting before re-uploading from byte 0."
                    )
                print(f"[WARN] Saved Drive upload session expired for {remote_spec}; restarting.", flush=True)
                update_state_entry(ctx.state_file, state_key, None)
                session_uri = None

        if session_uri is None:
            if existing_sizes:
                print(
                    f"[CLEAN] Removing partial/mismatched {remote_spec} (sizes={existing_sizes})",
                    flush=True,
                )
                run_rclone(ctx, ["delete", remote_spec], capture=True, check=False)
                existing_sizes = []
            folder_id = resolve_drive_folder_id(ctx, parent_dir)
            session_uri = drive_initiate_session(ctx, folder_id, filename, expected_size)
            update_state_entry(
                ctx.state_file,
                state_key,
                {
                    "session_uri": session_uri,
                    "expected_size": expected_size,
                    "url": url,
                    "updated_at": datetime.now(timezone.utc).isoformat(),
                },
            )
            offset = 0

        start_time = time.monotonic()
        recent_samples = collections.deque(maxlen=6)
        active_chunk_size = min(chunk_size, TINY_CHUNK_SIZE)
        force_refresh = False
        consecutive_errors = 0
        outage_waits = 0
        quota_hits = 0
        restart_needed = False

        with concurrent.futures.ThreadPoolExecutor(max_workers=1) as pool:
            cur_chunk = None
            cur_chunk_offset = None
            prefetch_future = None
            prefetch_offset = None

            while offset < expected_size:
                active_chunk_size = pick_chunk_size(recent_samples, active_chunk_size, chunk_size)
                if expected_size - offset <= chunk_size and consecutive_errors == 0:
                    active_chunk_size = chunk_size
                if cur_chunk is not None and cur_chunk_offset == offset:
                    chunk = cur_chunk
                elif prefetch_future is not None and prefetch_offset == offset:
                    chunk = prefetch_future.result()
                    prefetch_future = None
                else:
                    if prefetch_future is not None:
                        prefetch_future = None
                    chunk_end = min(expected_size - 1, offset + active_chunk_size - 1)
                    chunk = fetch_hf_range(
                        url, offset, chunk_end, expected_size, cdn_cache, hf_token=ctx.hf_token
                    )

                cur_chunk = None
                cur_chunk_offset = None
                next_offset = offset + len(chunk)

                if next_offset < expected_size and prefetch_future is None:
                    active_chunk_size = pick_chunk_size(recent_samples, active_chunk_size, chunk_size)
                    pf_end = min(expected_size - 1, next_offset + active_chunk_size - 1)
                    prefetch_offset = next_offset
                    prefetch_future = pool.submit(
                        fetch_hf_range,
                        url,
                        next_offset,
                        pf_end,
                        expected_size,
                        cdn_cache,
                        ctx.hf_token,
                    )

                t0 = time.monotonic()
                offline_exc = None
                try:
                    token = get_access_token(ctx, force_refresh=force_refresh)
                    force_refresh = False
                    status, range_hdr, preview = drive_put_chunk(
                        session_uri,
                        offset,
                        chunk,
                        expected_size,
                        token,
                    )
                except Exception as exc:
                    if _is_network_outage(exc):
                        offline_exc = exc
                    status = 599
                    range_hdr = None
                    preview = str(exc)

                if offline_exc is not None:
                    outage_waits += 1
                    if outage_waits > 24:
                        raise RuntimeError(
                            f"Exceeded 24 DNS/network outage waits at byte {offset:,}: {offline_exc}"
                        )
                    print(
                        f"[NET-WAIT] Chunk PUT at byte {offset:,} offline ({offline_exc}); waiting for recovery...",
                        flush=True,
                    )
                    if not wait_for_network_recovery(("www.googleapis.com", "huggingface.co")):
                        raise RuntimeError(f"Network did not recover within 2h at byte {offset:,}: {offline_exc}")
                else:
                    if status in (200, 201):
                        dt = max(0.05, time.monotonic() - t0)
                        recent_samples.append((dt, len(chunk)))
                        offset = expected_size
                        _emit_progress(filename, offset, expected_size, start_time, recent_samples)
                        break

                    if status == 308:
                        confirmed = parse_drive_range_header(range_hdr)
                        if confirmed == next_offset:
                            dt = max(0.05, time.monotonic() - t0)
                            recent_samples.append((dt, len(chunk)))
                            consecutive_errors = 0
                            quota_hits = 0
                            offset = confirmed
                            _emit_progress(filename, offset, expected_size, start_time, recent_samples)
                            continue
                        if offset < confirmed < next_offset:
                            dt = max(0.05, time.monotonic() - t0)
                            recent_samples.append((dt, confirmed - offset))
                            consecutive_errors = 0
                            quota_hits = 0
                            cur_chunk = chunk[confirmed - offset :]
                            cur_chunk_offset = confirmed
                            offset = confirmed
                            _emit_progress(filename, offset, expected_size, start_time, recent_samples)
                            continue
                        status = 598
                        preview = f"Unexpected 308 Range header {range_hdr!r} at offset={offset}"

                    if status in (404, 410):
                        if not allow_session_restart:
                            raise RuntimeError(
                                "Saved Drive upload session expired (--no-session-restart); aborting before re-uploading from byte 0."
                            )
                        print(
                            f"[WARN] Drive session expired during chunk upload (HTTP {status}); restarting session.",
                            flush=True,
                        )
                        update_state_entry(ctx.state_file, state_key, None)
                        restart_needed = True
                        break

                    if status == 400:
                        raise RuntimeError(
                            f"Google Drive rejected chunk at byte {offset:,} (HTTP 400): {preview}"
                        )

                    if _is_rate_limit(status, preview):
                        quota_hits = _sleep_rate_limit(
                            f"Chunk PUT at byte {offset:,}", quota_hits, ctx.max_quota_hits
                        )
                    else:
                        consecutive_errors += 1
                        if consecutive_errors > 30:
                            raise RuntimeError(
                                f"Exceeded 30 consecutive chunk upload errors for {remote_spec} at byte {offset:,}: HTTP {status} {preview}"
                            )

                        if status == 401:
                            force_refresh = True
                        else:
                            wait_s = min(60, 5 * (2 ** min(consecutive_errors - 1, 4)))
                            print(
                                f"[WARN] Chunk upload at byte {offset:,} returned HTTP {status} ({preview}); cooling {wait_s}s and querying Drive offset",
                                flush=True,
                            )
                            time.sleep(wait_s)

                q_state, q_offset = drive_query_offset(ctx, session_uri, expected_size)
                if q_state == "DONE":
                    offset = expected_size
                    break
                if q_state == "EXPIRED":
                    if not allow_session_restart:
                        raise RuntimeError(
                            "Saved Drive upload session expired (--no-session-restart); aborting before re-uploading from byte 0."
                        )
                    update_state_entry(ctx.state_file, state_key, None)
                    restart_needed = True
                    break
                if q_offset == offset:
                    cur_chunk = chunk
                    cur_chunk_offset = offset
                elif offset < q_offset < next_offset:
                    cur_chunk = chunk[q_offset - offset :]
                    cur_chunk_offset = q_offset
                    offset = q_offset
                else:
                    offset = q_offset
                    if prefetch_future is not None and prefetch_offset != offset:
                        prefetch_future = None

        if restart_needed:
            session_restarts += 1
            if session_restarts > 3:
                raise RuntimeError(f"Exceeded 3 session restarts for {remote_spec}")
            existing_sizes = get_remote_sizes(ctx, clean_remote)
            continue

        update_state_entry(ctx.state_file, state_key, None)
        verified = get_remote_sizes(ctx, clean_remote)
        if verified != [expected_size]:
            raise RuntimeError(
                f"Post-upload size check failed for {remote_spec}: got {verified}, expected [{expected_size}]"
            )
        print(f"[OK] Verified {remote_spec} = {expected_size:,} bytes", flush=True)
        return


def _cache_key(item):
    parent = posixpath.dirname(item.remote_path)
    return (item.target.remote, item.target.root_folder_id or "", parent)


def transfer_via_rclone_copyurl(ctx, item, dir_cache, max_attempts=5):
    """Stream smaller HF files (< 16 MiB) directly to Drive via rclone copyurl."""
    remote_spec = format_remote_spec(ctx, item.remote_path)
    ckey = _cache_key(item)
    quota_hits = 0

    for attempt in range(1, max_attempts + 1):
        sizes = get_remote_sizes(ctx, item.remote_path)
        if sizes == [item.expected_size]:
            print(f"[SKIP] {remote_spec} already verified ({item.expected_size:,} bytes)", flush=True)
            dir_cache.pop(ckey, None)
            return
        if sizes:
            print(f"[CLEAN] Removing partial/mismatched {remote_spec} (sizes={sizes})", flush=True)
            run_rclone(ctx, ["delete", remote_spec], capture=True, check=False)

        print(
            f"\n[TRANSFER attempt {attempt}/{max_attempts}] {item.url} -> {remote_spec} ({item.expected_size:,} bytes)",
            flush=True,
        )
        args = ["copyurl", item.url, remote_spec, "--stats", "15s", "-v"] + DRIVE_FLAGS
        if ctx.hf_token:
            args.extend(["--header", f"Authorization: Bearer {ctx.hf_token}"])
        res = run_rclone(ctx, args, capture=False, check=False)

        if res.returncode == 0:
            verified = get_remote_sizes(ctx, item.remote_path)
            if verified == [item.expected_size]:
                print(f"[OK] Verified {remote_spec} = {item.expected_size:,} bytes", flush=True)
                dir_cache.pop(ckey, None)
                return
            print(
                f"[WARN] Size check mismatch for {remote_spec}: got {verified}, expected [{item.expected_size}]",
                flush=True,
            )
        else:
            print(f"[WARN] rclone copyurl exited with code {res.returncode} for {remote_spec}", flush=True)

        if attempt < max_attempts:
            quota_hits = _sleep_rate_limit(f"copyurl {item.rel_path}", quota_hits, ctx.max_quota_hits)

    raise RuntimeError(f"Failed to transfer {remote_spec} after {max_attempts} attempts")


def transfer_item(base_ctx, item, dir_cache, chunk_size=DEFAULT_CHUNK_SIZE, allow_session_restart=True):
    """Route a single HF file through cache check, rclone copyurl (<16 MiB), or HTTP/1.1 resumable streamer."""
    item_ctx = with_target(base_ctx, item.target)
    parent = posixpath.dirname(item.remote_path)
    name = posixpath.basename(item.remote_path)
    ckey = _cache_key(item)
    if ckey not in dir_cache:
        dir_cache[ckey] = list_dir_json(item_ctx, parent)
    sizes = [
        it.get("Size")
        for it in dir_cache[ckey]
        if it.get("Name") == name and not it.get("IsDir", False)
    ]
    if sizes == [item.expected_size]:
        print(
            f"[SKIP] {format_remote_spec(item_ctx, item.remote_path)} already verified ({item.expected_size:,} bytes)",
            flush=True,
        )
        return

    if item.expected_size >= SMALL_FILE_THRESHOLD:
        transfer_resumable(
            item_ctx,
            item.url,
            item.remote_path,
            item.expected_size,
            chunk_size=chunk_size,
            allow_session_restart=allow_session_restart,
        )
        dir_cache.pop(ckey, None)
        return

    transfer_via_rclone_copyurl(item_ctx, item, dir_cache)


def verify_items(base_ctx, items, dir_cache=None):
    """Verify every resolved item exists at exact expected byte size on Drive."""
    cache = dir_cache if dir_cache is not None else {}
    ok = 0
    mismatches = []
    for item in items:
        item_ctx = with_target(base_ctx, item.target)
        parent = posixpath.dirname(item.remote_path)
        name = posixpath.basename(item.remote_path)
        ckey = _cache_key(item)
        if ckey not in cache:
            cache[ckey] = list_dir_json(item_ctx, parent)
        sizes = [
            it.get("Size")
            for it in cache[ckey]
            if it.get("Name") == name and not it.get("IsDir", False)
        ]
        if sizes == [item.expected_size]:
            ok += 1
        else:
            mismatches.append((format_remote_spec(item_ctx, item.remote_path), sizes, item.expected_size))
    return ok, mismatches


def _print_manifest(base_ctx, couples, items, dry_run=False):
    total_bytes = sum(it.expected_size for it in items)
    unique_pairs = collections.OrderedDict()
    for raw_spec, target in couples:
        repo_id, _, _ = parse_model_spec(raw_spec)
        repo_slug = repo_id.split("/", 1)[1].lower()
        key = (raw_spec, target)
        unique_pairs[key] = format_target_display(target, repo_slug)

    print("=== Model -> Google Drive Mapping ===", flush=True)
    for idx, ((raw_spec, _), dest_display) in enumerate(unique_pairs.items(), 1):
        print(f"  {idx}. {raw_spec} -> {dest_display}", flush=True)
    print(
        f"Resolved    : {len(items)} files across {len(unique_pairs)} mapped entries "
        f"({format_bytes_human(total_bytes)} / {total_bytes:,} bytes)",
        flush=True,
    )
    if not dry_run:
        return

    dir_cache = {}
    pending_bytes = 0
    skip_count = 0
    for idx, it in enumerate(items, 1):
        item_ctx = with_target(base_ctx, it.target)
        parent = posixpath.dirname(it.remote_path)
        name = posixpath.basename(it.remote_path)
        ckey = _cache_key(it)
        if ckey not in dir_cache:
            dir_cache[ckey] = list_dir_json(item_ctx, parent)
        sizes = [
            entry.get("Size")
            for entry in dir_cache[ckey]
            if entry.get("Name") == name and not entry.get("IsDir", False)
        ]
        if sizes == [it.expected_size]:
            tag = "SKIP"
            skip_count += 1
        else:
            tag = "RESUMABLE" if it.expected_size >= SMALL_FILE_THRESHOLD else "COPYURL"
            pending_bytes += it.expected_size
        print(
            f"  [{idx:02d}/{len(items):02d}] [{tag:<9}] {format_remote_spec(item_ctx, it.remote_path)} ({it.expected_size:,} bytes)",
            flush=True,
        )
    print(
        f"\n[DRY-RUN] Already verified: {skip_count}/{len(items)}; pending upload: {len(items) - skip_count} files ({format_bytes_human(pending_bytes)})",
        flush=True,
    )


def build_parser():
    parser = argparse.ArgumentParser(
        description="Zero-disk Hugging Face -> Google Drive transfer CLI with per-model folder mapping",
    )
    parser.add_argument(
        "--models",
        "-m",
        nargs="+",
        help="Target HF models array (repo IDs, HF URLs, hf:// paths, or 'hf download ...' specs, or JSON array)",
    )
    parser.add_argument(
        "--targets",
        "--target",
        "-t",
        nargs="+",
        help="Target Google Drive folder(s) array (1 to broadcast, N to match --models 1-to-1, or JSON array)",
    )
    parser.add_argument(
        "--models-file",
        "--manifest",
        dest="models_file",
        help="JSON manifest file (couples list [{'model','target'}], {'couples':[...]}, {'models','targets'}, or plain list)",
    )
    parser.add_argument(
        "--interactive",
        "-i",
        action="store_true",
        help="Interactively collect/map model-to-Drive-folder couples and confirm before starting transfers",
    )
    parser.add_argument(
        "--save-manifest",
        help="Save resolved model-to-Drive-folder couples to a JSON manifest file",
    )
    parser.add_argument("--revision", default="main", help="Default HF git revision (default: main)")
    parser.add_argument("--exclude", nargs="*", default=[], help="Glob pattern(s) to exclude")
    parser.add_argument("--token", default=None, help="Optional HF Hub token (defaults to HF_TOKEN env var)")
    parser.add_argument("--rclone-bin", default=DEFAULT_RCLONE_BIN, help="Path to rclone binary")
    parser.add_argument("--rclone-conf", default=DEFAULT_RCLONE_CONF, help="Path to rclone.conf")
    parser.add_argument("--state-file", default=DEFAULT_STATE_FILE, help="Path to resumable upload state JSON")
    parser.add_argument("--chunk-size", type=int, default=DEFAULT_CHUNK_SIZE, help="Max chunk size (multiple of 256 KiB)")
    parser.add_argument("--max-quota-hits", type=int, default=360, help="Max Drive 403/429 quota waits per request")
    parser.add_argument("--no-session-restart", action="store_true", help="Abort instead of restarting expired sessions")
    parser.add_argument("--dry-run", action="store_true", help="Resolve HF tree & check Drive without transferring")
    parser.add_argument("--verify-only", action="store_true", help="Verify all resolved files match exact sizes on Drive")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    if args.interactive:
        init_models = _expand_string_or_json_array(args.models, "--models") if args.models else None
        init_targets = parse_targets_input(args.targets) if args.targets else []
        couples = interactive_map_couples(
            initial_models=init_models,
            default_target=init_targets[0] if init_targets else None,
        )
    else:
        couples = build_model_target_couples(args.models, args.targets, args.models_file)

    if args.save_manifest:
        payload = [{"model": m, "target": _format_target_manifest(t)} for m, t in couples]
        save_dir = os.path.dirname(os.path.abspath(args.save_manifest))
        if save_dir:
            os.makedirs(save_dir, exist_ok=True)
        with open(args.save_manifest, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2, ensure_ascii=False)
        print(f"[SAVED] Mapped manifest written to {args.save_manifest}", flush=True)

    hf_token = args.token or os.environ.get("HF_TOKEN")
    base_ctx = DriveContext(
        rclone_bin=args.rclone_bin,
        rclone_conf=args.rclone_conf,
        target=couples[0][1],
        state_file=args.state_file,
        max_quota_hits=args.max_quota_hits,
        hf_token=hf_token,
    )

    items = resolve_hf_targets(
        couples,
        default_revision=args.revision,
        excludes=args.exclude,
        hf_token=hf_token,
    )

    if args.dry_run:
        _print_manifest(base_ctx, couples, items, dry_run=True)
        return 0

    if args.verify_only:
        _print_manifest(base_ctx, couples, items, dry_run=False)
        ok, mismatches = verify_items(base_ctx, items)
        if mismatches:
            for rspec, got, exp in mismatches[:15]:
                print(f"[MISSING/MISMATCH] {rspec}: got {got}, expected [{exp}]", flush=True)
            print(f"[VERIFY FAILED] {ok}/{len(items)} files verified.", flush=True)
            return 1
        print(f"[OK] Verified all {ok}/{len(items)} files across mapped Google Drive folders.", flush=True)
        return 0

    _print_manifest(base_ctx, couples, items, dry_run=False)
    ensure_dirs(base_ctx, items)

    dir_cache = {}
    for idx, item in enumerate(items, 1):
        print(
            f"\n--- File {idx}/{len(items)}: {format_target_display(item.target, f'{item.repo_slug}/{item.rel_path}')} ---",
            flush=True,
        )
        transfer_item(
            base_ctx,
            item,
            dir_cache,
            chunk_size=args.chunk_size,
            allow_session_restart=not args.no_session_restart,
        )

    ok, mismatches = verify_items(base_ctx, items, dir_cache={})
    if mismatches:
        raise RuntimeError(
            f"Final verification failed ({len(mismatches)} mismatches): {mismatches[:5]}"
        )
    print(f"\nALL TRANSFERS COMPLETED AND VERIFIED ({ok}/{len(items)} files).", flush=True)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"\n[FATAL] {exc}", file=sys.stderr, flush=True)
        sys.exit(1)
