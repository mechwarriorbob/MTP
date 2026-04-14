#!/usr/bin/env python3
"""
read_logs.py  —  Scan Ignition wrapper.log for MTP module events and errors.
"""
import sys
from pathlib import Path

LOG_PATHS = [
    Path("C:/Program Files/Inductive Automation/Ignition/logs/wrapper.log"),
    Path("C:/Program Files (x86)/Inductive Automation/Ignition/logs/wrapper.log"),
    Path("D:/Program Files/Inductive Automation/Ignition/logs/wrapper.log"),
]

KEYWORDS = [
    "mtp", "heater", "MtpHeater", "GatewayHook",
    "MtpOpcUa", "MtpTagManager", "MtpNamespace",
    "MtpService",
    "ERROR", "Exception", "WARN",
    "4840",
    "module", "Module",
]

def main():
    log_file = None
    for p in LOG_PATHS:
        if p.exists():
            log_file = p
            break

    # Also check env variable
    import os
    home = os.environ.get("IGNITION_HOME")
    if not log_file and home:
        p = Path(home) / "logs" / "wrapper.log"
        if p.exists():
            log_file = p

    if not log_file:
        print("[ERROR] Could not find wrapper.log.")
        print("  Searched:")
        for p in LOG_PATHS:
            print(f"    {p}")
        print("  Set IGNITION_HOME environment variable if Ignition is installed elsewhere.")
        input("\nPress Enter to exit...")
        sys.exit(1)

    print(f"Reading: {log_file}")
    print(f"Size:    {log_file.stat().st_size / 1024:.0f} KB")
    print()

    # Read last 5000 lines (wrapper.log can be large)
    with open(log_file, "r", encoding="utf-8", errors="replace") as f:
        lines = f.readlines()

    tail = lines[-5000:]  # last 5000 lines

    # Find all MTP-related lines and all ERROR/Exception lines nearby
    hits = []
    for i, line in enumerate(tail):
        low = line.lower()
        if any(k.lower() in low for k in KEYWORDS):
            hits.append((i, line.rstrip()))

    if not hits:
        print("No MTP-related or error lines found in the last 5000 log lines.")
        print("This likely means the module was never loaded.")
        print()
        # Print last 30 lines regardless
        print("=== Last 30 log lines ===")
        for line in tail[-30:]:
            print(line.rstrip())
    else:
        # Group consecutive hits and print with context
        print(f"Found {len(hits)} relevant lines. Showing MTP/error entries:\n")
        print("=" * 70)

        # Print last 80 relevant hits (most recent)
        for i, (idx, line) in enumerate(hits[-80:]):
            print(line)

        print("=" * 70)
        print()
        # Also show last 20 lines unconditionally (most recent state)
        print("=== Last 20 log lines (most recent state) ===")
        for line in tail[-20:]:
            print(line.rstrip())

    print()
    input("Press Enter to exit...")

if __name__ == "__main__":
    main()
