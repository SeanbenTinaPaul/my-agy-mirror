"""Real-time Hugging Face -> Google Drive bandwidth and transfer monitor.

Monitors live Windows network Rx/Tx rates at 1-second resolution alongside
active rclone transfer logs (auto-detected or passed via --log), or launches
a new zero-disk `rclone copyurl` stream directly via --copyurl.
"""

import argparse
import collections
import csv
import ctypes
import ctypes.wintypes as wt
import io
import os
import re
import subprocess
import sys
import threading
import time

SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
DEFAULT_RCLONE = os.path.join(SCRIPT_DIR, "rclone.exe")
DEFAULT_CONF = os.path.join(SCRIPT_DIR, "rclone.conf")
DEFAULT_BRAIN_DIR = os.path.join(
    os.environ.get("USERPROFILE", r"C:\Users\USER"),
    ".gemini",
    "antigravity-cli",
    "brain",
)

SPARK_CHARS = "▁▂▃▄▅▆▇█"
MIB = 1024 * 1024
GIB = 1024 * 1024 * 1024


def configure_console():
    """Ensure UTF-8 output and ANSI VT sequence support on Windows consoles."""
    if sys.platform != "win32":
        return
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            try:
                stream.reconfigure(encoding="utf-8", errors="replace")
            except Exception:
                pass
    try:
        k32 = ctypes.windll.kernel32
        handle = k32.GetStdHandle(-11)  # STD_OUTPUT_HANDLE
        mode = wt.DWORD()
        if k32.GetConsoleMode(handle, ctypes.byref(mode)):
            k32.SetConsoleMode(handle, mode.value | 0x0004)  # ENABLE_VIRTUAL_TERMINAL_PROCESSING
    except Exception:
        pass


class _MibIfRow(ctypes.Structure):
    _fields_ = [
        ("wszName", wt.WCHAR * 256),
        ("dwIndex", wt.DWORD),
        ("dwType", wt.DWORD),
        ("dwMtu", wt.DWORD),
        ("dwSpeed", wt.DWORD),
        ("dwPhysAddrLen", wt.DWORD),
        ("bPhysAddr", wt.BYTE * 8),
        ("dwAdminStatus", wt.DWORD),
        ("dwOperStatus", wt.DWORD),
        ("dwLastChange", wt.DWORD),
        ("dwInOctets", wt.DWORD),
        ("dwInUcastPkts", wt.DWORD),
        ("dwInNUcastPkts", wt.DWORD),
        ("dwInDiscards", wt.DWORD),
        ("dwInErrors", wt.DWORD),
        ("dwInUnknownProtos", wt.DWORD),
        ("dwOutOctets", wt.DWORD),
        ("dwOutUcastPkts", wt.DWORD),
        ("dwOutNUcastPkts", wt.DWORD),
        ("dwOutDiscards", wt.DWORD),
        ("dwOutErrors", wt.DWORD),
        ("dwOutQLen", wt.DWORD),
        ("dwDescrLen", wt.DWORD),
        ("bDescr", wt.BYTE * 256),
    ]


def _read_net_iftable():
    """Return {if_index: (in_octets, out_octets)} via iphlpapi.GetIfTable."""
    iphlp = ctypes.windll.iphlpapi
    size = wt.DWORD(0)
    iphlp.GetIfTable(None, ctypes.byref(size), False)
    if size.value == 0:
        raise OSError("GetIfTable returned size 0")
    buf = ctypes.create_string_buffer(size.value)
    rc = iphlp.GetIfTable(buf, ctypes.byref(size), False)
    if rc != 0:
        raise OSError(f"GetIfTable failed with code {rc}")
    num_entries = wt.DWORD.from_buffer_copy(buf.raw[:4]).value
    row_size = ctypes.sizeof(_MibIfRow)
    counters = {}
    offset = 4
    for i in range(num_entries):
        chunk = buf.raw[offset + i * row_size : offset + (i + 1) * row_size]
        if len(chunk) < row_size:
            break
        row = _MibIfRow.from_buffer_copy(chunk)
        # Skip loopback (24), tunnels, inactive NICs, and NDIS filter sub-layers (-0000).
        if row.dwType not in (6, 71) or (row.dwInOctets == 0 and row.dwOutOctets == 0):
            continue
        descr = bytes(row.bDescr[: row.dwDescrLen]).decode("ascii", "replace").rstrip("\x00")
        if (
            descr.endswith("-0000")
            or "LightWeight Filter" in descr
            or "Filter Driver" in descr
            or "QoS Packet Scheduler" in descr
            or "Npcap Packet Driver" in descr
            or "Hyper-V Virtual" in descr
        ):
            continue
        counters[int(row.dwIndex)] = (int(row.dwInOctets), int(row.dwOutOctets))
    return counters


def _read_net_netstat():
    """Fallback counter reader using `netstat -e` cumulative interface bytes."""
    res = subprocess.run(["netstat", "-e"], capture_output=True, text=True, check=True)
    for line in res.stdout.splitlines():
        if line.strip().lower().startswith("bytes"):
            parts = line.split()
            if len(parts) >= 3:
                return {"total": (int(parts[1]), int(parts[2]))}
    raise RuntimeError("Could not parse netstat -e Bytes row")


def read_net_counters():
    """Read per-interface (rx_bytes, tx_bytes) with GetIfTable and netstat fallback."""
    try:
        data = _read_net_iftable()
        if data:
            return data, "GetIfTable"
    except Exception:
        pass
    return _read_net_netstat(), "netstat -e"


def _counter_step(prev_val, curr_val, is_total, max_delta_bytes):
    if is_total:
        d = max(0, curr_val - prev_val)
    elif curr_val >= prev_val:
        d = curr_val - prev_val
    else:
        wrap = (curr_val - prev_val) & 0xFFFFFFFF
        d = wrap if wrap <= max_delta_bytes else 0
    return d if d <= max_delta_bytes else 0


def compute_net_delta(prev, curr, max_delta_bytes=512 * MIB):
    """Compute (rx_delta, tx_delta) bytes while rejecting NIC resets and sleep spikes."""
    rx_delta = 0
    tx_delta = 0
    for idx, (in_now, out_now) in curr.items():
        if idx not in prev:
            continue
        in_prev, out_prev = prev[idx]
        is_total = idx == "total"
        rx_delta += _counter_step(in_prev, in_now, is_total, max_delta_bytes)
        tx_delta += _counter_step(out_prev, out_now, is_total, max_delta_bytes)
    return rx_delta, tx_delta


def get_rclone_processes():
    """Return active rclone.exe processes via fast CSV tasklist."""
    try:
        res = subprocess.run(
            ["tasklist", "/FI", "IMAGENAME eq rclone.exe", "/FO", "CSV", "/NH"],
            capture_output=True,
            text=True,
            timeout=3,
        )
        procs = []
        for row in csv.reader(io.StringIO(res.stdout)):
            if row and row[0].lower() == "rclone.exe":
                procs.append({"pid": row[1], "mem": row[4] if len(row) > 4 else ""})
        return procs
    except Exception:
        return []


def find_latest_transfer_log(brain_dir=DEFAULT_BRAIN_DIR):
    """Find the most recently modified Antigravity task log for an rclone transfer."""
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
                if task_entry.is_file() and task_entry.name.startswith("task-") and task_entry.name.endswith(".log"):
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


def parse_transfer_lines(lines):
    """Extract stage, active file, rclone progress/rate/ETA, verified files, and warnings."""
    state = {
        "stage": "Unknown / Waiting",
        "current_src": "",
        "current_dest": "",
        "current_bytes": "",
        "attempt": "",
        "progress_pct": None,
        "transferred_str": "",
        "total_str": "",
        "rclone_rate": "",
        "eta": "",
        "elapsed": "",
        "active_item": "",
        "verified": [],
        "warnings": [],
        "finished": False,
    }

    re_stage = re.compile(r"^===\s*(.+?)\s*===$")
    re_xfer = re.compile(r"^\[TRANSFER(?:\s+attempt\s+([^\]]+))?\]\s+(\S+)\s+->\s+(\S+)(?:\s+\(([^)]+)\))?")
    re_stats = re.compile(r"Transferred:\s+([^/]+?)\s*/\s*([^,]+?),\s*(\d+)%,\s*([^,]+),\s*ETA\s*(\S+)")
    re_elapsed = re.compile(r"Elapsed time:\s+(.+)$")
    re_item = re.compile(r"^\s*\*\s+([^:]+):\s*(.+)$")
    re_ok = re.compile(r"^\[(OK|SKIP)\]\s+(.+)$")

    for raw in lines:
        line = raw.rstrip("\r\n")
        m = re_stage.match(line.strip())
        if m:
            state["stage"] = m.group(1)
            continue
        m = re_xfer.match(line.strip())
        if m:
            state["attempt"] = m.group(1) or "1"
            state["current_src"] = m.group(2)
            state["current_dest"] = m.group(3)
            state["current_bytes"] = m.group(4) or ""
            state["progress_pct"] = 0
            state["transferred_str"] = "0 B"
            state["total_str"] = state["current_bytes"]
            state["rclone_rate"] = "starting..."
            state["eta"] = "--"
            state["elapsed"] = "0s"
            state["active_item"] = ""
            continue
        m = re_stats.search(line)
        if m and "%" in line:
            state["transferred_str"] = m.group(1).strip()
            state["total_str"] = m.group(2).strip()
            state["progress_pct"] = int(m.group(3))
            state["rclone_rate"] = m.group(4).strip()
            state["eta"] = m.group(5).strip()
            continue
        m = re_elapsed.search(line)
        if m:
            state["elapsed"] = m.group(1).strip()
            continue
        m = re_item.match(line)
        if m:
            state["active_item"] = f"{m.group(1).strip()}: {m.group(2).strip()}"
            continue
        m = re_ok.match(line.strip())
        if m:
            state["verified"].append(f"[{m.group(1)}] {m.group(2)}")
            continue
        stripped = line.lstrip()
        if (
            stripped.startswith(("[WARN]", "[FATAL]", "[QUOTA-WAIT]", "[NET-WAIT]", "[NET-OK]", "[HINT]"))
            or "ERROR :" in line
        ):
            state["warnings"].append(stripped)
        if "ALL TRANSFERS COMPLETED AND VERIFIED" in line:
            state["finished"] = True

    return state


def make_sparkline(values, width=36):
    """Render a fixed-width Unicode sparkline scaled to the recent peak."""
    if not values:
        return SPARK_CHARS[0] * width
    tail = list(values)[-width:]
    peak = max(max(tail), 1e-6)
    bars = []
    for v in tail:
        idx = int(round((v / peak) * (len(SPARK_CHARS) - 1)))
        idx = max(0, min(len(SPARK_CHARS) - 1, idx))
        bars.append(SPARK_CHARS[idx])
    return "".join(bars).rjust(width, SPARK_CHARS[0])


def make_progress_bar(pct, width=32):
    """Render a clean percentage progress bar."""
    if pct is None:
        return "[" + ("░" * width) + "]   --%"
    clamped = max(0, min(100, pct))
    filled = int(round((clamped / 100.0) * width))
    return f"[{'█' * filled}{'░' * (width - filled)}] {clamped:3d}%"


def format_rate(bps):
    """Format bytes/sec as both MiB/s and Mbps."""
    mibs = bps / MIB
    mbps = (bps * 8.0) / 1_000_000.0
    return f"{mibs:7.2f} MiB/s ({mbps:6.1f} Mbps)"


def read_log_tail(log_path, max_bytes=4 * 1024 * 1024):
    """Read up to the last max_bytes of a log file safely."""
    if not log_path or not os.path.exists(log_path):
        return []
    try:
        size = os.path.getsize(log_path)
        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
            if size > max_bytes:
                f.seek(size - max_bytes)
                f.readline()
            return f.readlines()
    except OSError:
        return []


def render_dashboard(
    rx_bps,
    tx_bps,
    rx_hist,
    tx_hist,
    total_rx,
    total_tx,
    peak_rx,
    peak_tx,
    source_name,
    procs,
    log_label,
    log_state,
    elapsed_sec,
):
    """Build the multi-section live terminal dashboard string."""
    rx15 = rx_hist[-15:]
    tx15 = tx_hist[-15:]
    avg_rx = sum(rx15) / len(rx15) if rx15 else 0.0
    avg_tx = sum(tx15) / len(tx15) if tx15 else 0.0
    proc_text = (
        ", ".join(f"PID {p['pid']} ({p['mem']})" for p in procs)
        if procs
        else "None running"
    )

    lines = [
        "================================================================================",
        f"  HF -> Google Drive Live Bandwidth Monitor   |   {time.strftime('%Y-%m-%d %H:%M:%S')}",
        "================================================================================",
        f"  Net Source : {source_name:<12} | Uptime: {int(elapsed_sec)}s | rclone.exe: {proc_text}",
        f"  Log Source : {log_label}",
        "--------------------------------------------------------------------------------",
        "  LIVE NETWORK BANDWIDTH (1s resolution, 0 local disk writes)",
        f"    HF Download  (Rx) : {format_rate(rx_bps)}  | Avg15: {avg_rx / MIB:6.2f} | Peak: {peak_rx / MIB:6.2f} MiB/s",
        f"    Rx Trend    (36s) : {make_sparkline(rx_hist)}   Session Rx: {total_rx / GIB:6.3f} GiB",
        f"    GDrive Upload(Tx) : {format_rate(tx_bps)}  | Avg15: {avg_tx / MIB:6.2f} | Peak: {peak_tx / MIB:6.2f} MiB/s",
        f"    Tx Trend    (36s) : {make_sparkline(tx_hist)}   Session Tx: {total_tx / GIB:6.3f} GiB",
        "--------------------------------------------------------------------------------",
        f"  ACTIVE TRANSFER  | Stage: {log_state['stage']}",
        f"    Source URL : {log_state['current_src'] or '(waiting / none)'}",
        f"    Dest Drive : {log_state['current_dest'] or '(waiting / none)'}"
        + (f"  [Attempt {log_state['attempt']}]" if log_state["attempt"] else ""),
        f"    Progress   : {make_progress_bar(log_state['progress_pct'])}  "
        f"{log_state['transferred_str']} / {log_state['total_str']}",
        f"    rclone Avg : {log_state['rclone_rate'] or '--'}   | ETA: {log_state['eta'] or '--'}   "
        f"| File Elapsed: {log_state['elapsed'] or '--'}",
    ]
    if log_state["active_item"]:
        lines.append(f"    Chunk Info : {log_state['active_item']}")
    lines.append("--------------------------------------------------------------------------------")
    verified = log_state["verified"]
    lines.append(f"  VERIFIED FILES ({len(verified)} completed this run):")
    if verified:
        for item in verified[-8:]:
            lines.append(f"    {item}")
    else:
        lines.append("    (none verified in current log tail yet)")

    if log_state["warnings"]:
        lines.append("--------------------------------------------------------------------------------")
        lines.append("  RECENT WARNINGS / ERRORS:")
        for w in log_state["warnings"][-3:]:
            lines.append(f"    {w}")

    if log_state["finished"]:
        lines.append("================================================================================")
        lines.append("  STATUS: ALL TRANSFERS COMPLETED AND VERIFIED!")

    lines.append("================================================================================")
    lines.append("  Press Ctrl+C to close monitor (background transfer continues uninterrupted).")
    return "\n".join(lines)


def start_copyurl_worker(url, dest, rclone_bin, rclone_conf, chunk_size, buffer_size, line_buf, lock):
    """Stream HF URL directly to gdrive via rclone copyurl with 1s stats into memory."""
    line_buf.append("=== DIRECT MONITORED STREAM ===")
    line_buf.append(f"[TRANSFER attempt 1/1] {url} -> {dest}")
    cmd = [
        rclone_bin,
        "--config",
        rclone_conf,
        "copyurl",
        url,
        dest,
        "--drive-chunk-size",
        chunk_size,
        "--buffer-size",
        buffer_size,
        "--stats",
        "1s",
        "-v",
    ]
    proc = subprocess.Popen(
        cmd,
        stdout=subprocess.PIPE,
        stderr=subprocess.STDOUT,
        text=True,
        encoding="utf-8",
        errors="replace",
    )

    def _reader():
        for raw in proc.stdout:
            with lock:
                line_buf.append(raw)
        rc = proc.wait()
        with lock:
            if rc == 0:
                line_buf.append(f"[OK] Completed {dest}")
                line_buf.append("ALL TRANSFERS COMPLETED AND VERIFIED")
            else:
                line_buf.append(f"[FATAL] rclone exited with code {rc}")

    thread = threading.Thread(target=_reader, daemon=True)
    thread.start()
    return proc


def main():
    parser = argparse.ArgumentParser(
        description="Real-time Hugging Face -> Google Drive bandwidth and rclone monitor"
    )
    parser.add_argument("--log", help="Explicit rclone / transfer log path to watch")
    parser.add_argument("--interval", type=float, default=1.0, help="Refresh interval in seconds")
    parser.add_argument("--once", action="store_true", help="Sample 1 interval, print snapshot, and exit")
    parser.add_argument(
        "--copyurl",
        nargs=2,
        metavar=("HF_URL", "GDRIVE_DEST"),
        help="Start a new zero-disk rclone copyurl transfer and monitor it live at 1s stats",
    )
    parser.add_argument("--rclone", default=DEFAULT_RCLONE, help="Path to rclone.exe")
    parser.add_argument("--config", default=DEFAULT_CONF, help="Path to rclone.conf")
    parser.add_argument("--chunk-size", default="32M", help="rclone --drive-chunk-size (default 32M)")
    parser.add_argument("--buffer-size", default="64M", help="rclone --buffer-size (default 64M)")
    args = parser.parse_args()

    configure_console()

    copy_proc = None
    mem_lines = collections.deque(maxlen=400)
    mem_lock = threading.Lock()
    if args.copyurl:
        copy_proc = start_copyurl_worker(
            args.copyurl[0],
            args.copyurl[1],
            args.rclone,
            args.config,
            args.chunk_size,
            args.buffer_size,
            mem_lines,
            mem_lock,
        )

    prev_net, source_name = read_net_counters()
    prev_t = time.monotonic()
    start_t = prev_t
    rx_hist = collections.deque(maxlen=36)
    tx_hist = collections.deque(maxlen=36)
    total_rx = 0
    total_tx = 0
    peak_rx = 0.0
    peak_tx = 0.0

    try:
        while True:
            time.sleep(max(0.25, args.interval))
            now_t = time.monotonic()
            curr_net, source_name = read_net_counters()
            dt = max(0.001, now_t - prev_t)
            if dt > max(args.interval * 5.0, 15.0):
                rx_delta, tx_delta = 0, 0
            else:
                rx_delta, tx_delta = compute_net_delta(prev_net, curr_net)
            prev_net = curr_net
            prev_t = now_t

            rx_bps = rx_delta / dt
            tx_bps = tx_delta / dt
            rx_hist.append(rx_bps)
            tx_hist.append(tx_bps)
            total_rx += rx_delta
            total_tx += tx_delta
            peak_rx = max(peak_rx, rx_bps)
            peak_tx = max(peak_tx, tx_bps)

            if args.copyurl:
                with mem_lock:
                    lines = list(mem_lines)
                log_label = f"Live --copyurl ({args.copyurl[1]})"
            else:
                log_path = args.log or find_latest_transfer_log()
                lines = read_log_tail(log_path) if log_path else []
                log_label = log_path or "No active transfer log found"

            log_state = parse_transfer_lines(lines)
            procs = get_rclone_processes()
            screen = render_dashboard(
                rx_bps=rx_bps,
                tx_bps=tx_bps,
                rx_hist=list(rx_hist),
                tx_hist=list(tx_hist),
                total_rx=total_rx,
                total_tx=total_tx,
                peak_rx=peak_rx,
                peak_tx=peak_tx,
                source_name=source_name,
                procs=procs,
                log_label=log_label,
                log_state=log_state,
                elapsed_sec=now_t - start_t,
            )

            # Pass full 36s history to sparklines by updating render call cleanly:
            if not args.once:
                sys.stdout.write("\x1b[2J\x1b[H")
            sys.stdout.write(screen + "\n")
            sys.stdout.flush()

            if args.once:
                break
            if copy_proc is not None and copy_proc.poll() is not None and log_state["finished"]:
                break
    except KeyboardInterrupt:
        print("\nMonitor stopped by user.")


if __name__ == "__main__":
    main()
