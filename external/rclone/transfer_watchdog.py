"""Zero-token local error, stall, and lag watchdog for long transfer logs.

Tails an active transfer log using Python stdlib only, consuming zero LLM
tokens while healthy. Exits immediately on completion (code 0), fatal/error
bursts (code 2), or sustained stall/lag (code 3) so an agent harness wakes up
reactively to debug or summarize.
"""

import argparse
import collections
import os
import re
import sys
import time

DEFAULT_BRAIN_DIR = os.path.join(
    os.environ.get("USERPROFILE", r"C:\Users\USER"),
    ".gemini",
    "antigravity-cli",
    "brain",
)

SIZE_MULT = {
    "B": 1.0,
    "KiB": 1024.0,
    "MiB": 1024.0**2,
    "GiB": 1024.0**3,
    "TiB": 1024.0**4,
}

RATE_KIB_MULT = {
    "B": 1.0 / 1024.0,
    "KiB": 1.0,
    "MiB": 1024.0,
    "GiB": 1024.0**2,
    "TiB": 1024.0**3,
}

RE_TRANSFERRED = re.compile(
    r"Transferred:\s+([0-9.]+)\s*(B|KiB|MiB|GiB|TiB)\s*/\s*([^,]+),\s*(\d+)%,\s*([0-9.]+)\s*(B|KiB|MiB|GiB|TiB)/s,\s*ETA\s*(\S+)"
)


def find_latest_transfer_log(brain_dir=DEFAULT_BRAIN_DIR):
    """Find the most recently modified Antigravity transfer task log."""
    if not os.path.isdir(brain_dir):
        return None
    candidates = []
    try:
        for conv_entry in os.scandir(brain_dir):
            if not conv_entry.is_dir():
                continue
            tasks_dir = os.path.join(conv_entry.path, ".system_generated", "tasks")
            if not os.path.isdir(tasks_dir):
                continue
            for task_entry in os.scandir(tasks_dir):
                if (
                    task_entry.is_file()
                    and task_entry.name.startswith("task-")
                    and task_entry.name.endswith(".log")
                ):
                    try:
                        candidates.append((task_entry.stat().st_mtime, task_entry.path))
                    except OSError:
                        pass
    except OSError:
        return None

    candidates.sort(reverse=True)
    for _, path in candidates:
        try:
            size = os.path.getsize(path)
            with open(path, "r", encoding="utf-8", errors="replace") as f:
                head = f.read(4096)
                if size > 4096:
                    f.seek(max(0, size - 16384))
                    tail = f.read()
                else:
                    tail = ""
            sample = head + "\n" + tail
            if "[WATCHDOG" in sample:
                continue
            if "[TRANSFER" in sample or "Transferred:" in sample:
                return path
        except OSError:
            continue
    return None


def _read_tail_seed(log_path, max_bytes=16384):
    """Read tail lines for diagnostic context only without firing historical alerts."""
    last_lines = collections.deque(maxlen=10)
    last_xfer = ""
    try:
        size = os.path.getsize(log_path)
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            if size > max_bytes:
                f.seek(size - max_bytes)
                f.readline()
            for raw in f:
                line = raw.rstrip("\r\n")
                if not line.strip():
                    continue
                last_lines.append(line)
                if RE_TRANSFERRED.search(line):
                    last_xfer = line
            pos = f.tell()
    except OSError:
        pos = 0
    return pos, last_xfer, last_lines


def _emit_and_exit(reason, log_path, code, last_xfer, recent_errors, last_lines):
    """Print compact watchdog diagnostic summary and exit."""
    print(f"[WATCHDOG TRIGGER] reason={reason} log={log_path}", flush=True)
    if last_xfer:
        print(f"Last Transferred: {last_xfer}", flush=True)
    if recent_errors:
        print("Recent errors:", flush=True)
        for err in recent_errors:
            print(f"  {err}", flush=True)
    if last_lines:
        print("Last log lines:", flush=True)
        for line in last_lines:
            print(f"  {line}", flush=True)
    sys.exit(code)


def watch_log(args):
    """Tail log_path until completion, error trigger, stall, or lag."""
    log_path = args.log or find_latest_transfer_log()
    if not log_path:
        print("[WATCHDOG TRIGGER] reason=NO_LOG log=None", flush=True)
        sys.exit(2)

    if hasattr(sys.stdout, "reconfigure"):
        try:
            sys.stdout.reconfigure(encoding="utf-8", errors="replace")
        except Exception:
            pass

    if args.from_start:
        pos = 0
        last_xfer = ""
        last_lines = collections.deque(maxlen=10)
    else:
        pos, last_xfer, last_lines = _read_tail_seed(log_path)

    print(
        f"[WATCHDOG STARTED] log={log_path} pos={pos} poll={args.poll}s "
        f"stall={args.stall_secs}s min_kibs={args.min_kibs} streak={args.low_rate_streak} "
        f"burst={args.error_burst}/{args.error_window}s",
        flush=True,
    )

    partial_buf = ""
    last_bytes = None
    stalled_secs = 0.0
    low_rate_count = 0
    error_times = collections.deque()
    recent_errors = collections.deque(maxlen=5)

    while True:
        progressed_this_tick = False
        now = time.time()

        try:
            size = os.path.getsize(log_path)
            if size < pos:
                pos = 0
                partial_buf = ""
                last_bytes = None
                stalled_secs = 0.0
            if size > pos:
                with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                    f.seek(pos)
                    chunk = f.read()
                    pos = f.tell()
                partial_buf += chunk
        except OSError as exc:
            recent_errors.append(f"Log read error: {exc}")

        while "\n" in partial_buf:
            raw_line, partial_buf = partial_buf.split("\n", 1)
            line = raw_line.rstrip("\r")
            if line.strip():
                last_lines.append(line)

            if "ALL TRANSFERS COMPLETED AND VERIFIED" in line:
                _emit_and_exit("COMPLETE", log_path, 0, last_xfer, recent_errors, last_lines)

            if "[FATAL]" in line:
                recent_errors.append(line)
                _emit_and_exit("FATAL", log_path, 2, last_xfer, recent_errors, last_lines)

            if (
                line.lstrip().startswith("[WARN]")
                or "ERROR :" in line
                or "Traceback (most recent call last)" in line
            ):
                recent_errors.append(line)
                error_times.append(now)
                cutoff = now - args.error_window
                while error_times and error_times[0] < cutoff:
                    error_times.popleft()
                if len(error_times) >= args.error_burst:
                    _emit_and_exit("ERROR_BURST", log_path, 2, last_xfer, recent_errors, last_lines)

            if line.lstrip().startswith("[TRANSFER"):
                last_bytes = None
                stalled_secs = 0.0
                low_rate_count = 0
                progressed_this_tick = True

            m = RE_TRANSFERRED.search(line)
            if m:
                last_xfer = line.strip()
                val = float(m.group(1))
                unit = m.group(2)
                rate_val = float(m.group(5))
                rate_unit = m.group(6)

                xferred_bytes = val * SIZE_MULT[unit]
                rate_kibs = rate_val * RATE_KIB_MULT[rate_unit]

                if last_bytes is None or xferred_bytes > last_bytes:
                    last_bytes = xferred_bytes
                    stalled_secs = 0.0
                    progressed_this_tick = True

                if rate_kibs < args.min_kibs:
                    low_rate_count += 1
                    if low_rate_count >= args.low_rate_streak:
                        _emit_and_exit("LAG", log_path, 3, last_xfer, recent_errors, last_lines)
                else:
                    low_rate_count = 0

        loop_t0 = time.time()
        time.sleep(args.poll)
        actual_dt = time.time() - loop_t0

        # Ignore Windows sleep/suspend gaps so wake-ups don't cause false stall alerts.
        if actual_dt > max(args.poll * 6.0, 60.0):
            stalled_secs = 0.0
            low_rate_count = 0
            error_times.clear()
            continue

        if not progressed_this_tick:
            stalled_secs += min(actual_dt, args.poll * 2.0)
            if stalled_secs >= args.stall_secs:
                _emit_and_exit("STALL", log_path, 3, last_xfer, recent_errors, last_lines)


def parse_args():
    parser = argparse.ArgumentParser(description="Zero-token transfer log watchdog")
    parser.add_argument("--log", default=None, help="Explicit transfer log path (auto-detected if omitted)")
    parser.add_argument("--poll", type=float, default=10.0, help="Local sleep poll interval in seconds")
    parser.add_argument("--stall-secs", type=float, default=300.0, help="Zero-progress seconds before STALL exit")
    parser.add_argument("--min-kibs", type=float, default=30.0, help="Minimum healthy rate in KiB/s")
    parser.add_argument("--low-rate-streak", type=int, default=3, help="Consecutive low-rate lines before LAG exit")
    parser.add_argument("--error-burst", type=int, default=3, help="Errors within window before ERROR_BURST exit")
    parser.add_argument("--error-window", type=float, default=300.0, help="Error burst window in seconds")
    parser.add_argument("--from-start", action="store_true", help="Read log from byte 0 instead of current EOF")
    return parser.parse_args()


if __name__ == "__main__":
    watch_log(parse_args())
