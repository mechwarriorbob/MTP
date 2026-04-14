#!/usr/bin/env python3
"""
detect_ignition.py
==================
Detects the running Ignition version by querying the local Gateway,
then maps it to the nearest SDK version available on IA Nexus.

Prints a single version string to stdout (e.g. "8.1.29").
Exit 0 = success, 1 = could not determine version (uses safe default).
"""

import sys
import re
import json
import urllib.request
import urllib.error

# ── Known SDK versions available in inductiveautomation-releases ──────────────
# Extend this list as IA publishes new releases.
KNOWN_SDK_VERSIONS = [
    "8.1.0",  "8.1.1",  "8.1.2",  "8.1.3",  "8.1.4",
    "8.1.5",  "8.1.6",  "8.1.7",  "8.1.8",  "8.1.9",
    "8.1.10", "8.1.11", "8.1.12", "8.1.13", "8.1.14",
    "8.1.15", "8.1.16", "8.1.17", "8.1.18", "8.1.19",
    "8.1.20", "8.1.21", "8.1.22", "8.1.23", "8.1.24",
    "8.1.25", "8.1.26", "8.1.27", "8.1.28", "8.1.29",
    "8.3.0",  "8.3.1",  "8.3.2",  "8.3.3",  "8.3.4",
]
SAFE_DEFAULT = "8.1.29"

GATEWAY_URLS = [
    "http://localhost:8088",
    "http://localhost:8043",
]

def query_gateway_version(base_url: str) -> str | None:
    """Try several endpoints that expose the Ignition version."""
    endpoints = [
        "/system/gateway/getinfo",
        "/data/status",
        "/StatusPing",
    ]
    for ep in endpoints:
        try:
            req = urllib.request.Request(
                base_url + ep,
                headers={"Accept": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=3) as resp:
                body = resp.read().decode(errors="ignore")
                # Look for a version string like 8.1.33 or 8.3.4
                m = re.search(r'"version"\s*:\s*"(\d+\.\d+\.\d+)"', body)
                if m:
                    return m.group(1)
                m = re.search(r'\b(8\.\d+\.\d+)\b', body)
                if m:
                    return m.group(1)
        except Exception:
            continue
    return None

def nearest_sdk_version(version: str) -> str:
    """
    Given an Ignition version like 8.1.33, find the closest
    SDK version that's available in IA Nexus (≤ the installed version).
    """
    if not re.match(r'^\d+\.\d+\.\d+$', version):
        return SAFE_DEFAULT

    major, minor, patch = (int(x) for x in version.split("."))

    # Filter to same major.minor series, pick highest patch ≤ installed
    series = [v for v in KNOWN_SDK_VERSIONS
              if v.startswith(f"{major}.{minor}.")]
    if series:
        candidates = sorted(
            series,
            key=lambda v: int(v.split(".")[2])
        )
        # Pick highest available patch that is ≤ installed patch
        best = [v for v in candidates if int(v.split(".")[2]) <= patch]
        if best:
            return best[-1]
        # If installed patch is below all known, use lowest known
        return candidates[0]

    # Unknown series — fall back to safe default
    return SAFE_DEFAULT

def main():
    detected = None
    for url in GATEWAY_URLS:
        detected = query_gateway_version(url)
        if detected:
            print(f"  [INFO] Gateway reported version: {detected}", file=sys.stderr)
            break

    if not detected:
        print(f"  [WARN] Could not query Gateway — using SDK {SAFE_DEFAULT}",
              file=sys.stderr)
        print(SAFE_DEFAULT)
        sys.exit(0)

    sdk_ver = nearest_sdk_version(detected)
    if sdk_ver != detected:
        print(f"  [INFO] Mapping {detected} → SDK {sdk_ver}", file=sys.stderr)

    print(sdk_ver)  # stdout only — captured by build_module.bat

if __name__ == "__main__":
    main()
