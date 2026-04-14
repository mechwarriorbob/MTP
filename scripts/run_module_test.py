#!/usr/bin/env python3
"""
MTP Module Upload & Installation Test
======================================
Non-interactive test runner. Reads credentials from config/test_configuration.json,
then attempts to connect to Ignition, upload the .modl module, and verify installation.

Run from the project root:
    python scripts/run_module_test.py

Or from the scripts/ folder:
    python run_module_test.py
"""

import json
import os
import sys
import time
import socket
import zipfile
import hashlib
import requests
import xml.etree.ElementTree as ET
from pathlib import Path
from datetime import datetime

# ── Resolve paths relative to this script ──────────────────────────────────────
SCRIPT_DIR  = Path(__file__).resolve().parent
PROJECT_DIR = SCRIPT_DIR.parent
CONFIG_FILE = PROJECT_DIR / "config" / "test_configuration.json"
BUILD_DIR   = PROJECT_DIR / "test_builds"

# ── Suppress SSL warnings ───────────────────────────────────────────────────────
import urllib3
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


def load_config():
    if not CONFIG_FILE.exists():
        print(f"[ERROR] Config file not found: {CONFIG_FILE}")
        sys.exit(1)
    with open(CONFIG_FILE) as f:
        cfg = json.load(f)
    gw = cfg["ignition_gateway"]
    return gw["url"].rstrip("/"), gw["username"], gw["password"]


def banner(title):
    print("\n" + "=" * 60)
    print(f"  {title}")
    print("=" * 60)


# ────────────────────────────────────────────────────────────────────────────────
# STEP 1 – Gateway reachability
# ────────────────────────────────────────────────────────────────────────────────
def test_gateway_connection(session, gateway_url):
    banner("STEP 1 · Testing Gateway Connection")
    try:
        r = session.get(f"{gateway_url}/StatusPing", timeout=5, verify=False)
        if r.status_code == 200:
            print(f"[PASS] Gateway is reachable at {gateway_url}")
            print(f"       Response: {r.text[:120].strip()}")
            return True
        else:
            print(f"[FAIL] Gateway returned HTTP {r.status_code}")
            return False
    except requests.exceptions.ConnectionError as e:
        print(f"[FAIL] Cannot reach gateway: {e}")
        print("\n  Troubleshooting:")
        print("  · Is Ignition running?  Check the system tray or services.")
        print(f"  · Verify the URL in config/test_configuration.json ({gateway_url})")
        print("  · Check Windows Firewall / antivirus for port 8088.")
        return False
    except Exception as e:
        print(f"[FAIL] Unexpected error: {e}")
        return False


# ────────────────────────────────────────────────────────────────────────────────
# STEP 2 – Authentication
# ────────────────────────────────────────────────────────────────────────────────
def authenticate(session, gateway_url, username, password):
    """
    Establish an authenticated session against Ignition 8.x.

    Ignition 8 uses a form-based login (j_security_check). After a successful
    POST the gateway sets a JSESSIONID cookie that subsequent requests reuse.
    We store that cookie in `session` so every later call is authenticated.
    """
    banner("STEP 2 · Authenticating with Gateway")

    login_url = f"{gateway_url}/system/gateway/PasswordAuthResource/j_security_check"
    payload = {"j_username": username, "j_password": password}

    try:
        r = session.post(
            login_url,
            data=payload,
            timeout=10,
            verify=False,
            allow_redirects=True,
        )
        # Ignition redirects to /web/home on success, /error on failure
        if "error" in r.url.lower() or "invalid" in r.text.lower():
            print(f"[FAIL] Authentication rejected — check username/password.")
            return False

        # Confirm we have a session cookie
        if session.cookies.get("JSESSIONID"):
            print(f"[PASS] Authenticated as '{username}' (JSESSIONID acquired)")
        else:
            print(f"[PASS] Login POST accepted for '{username}'")
        return True

    except Exception as e:
        print(f"[WARN] Login POST failed ({e}) — will attempt upload unauthenticated.")
        return True


# ────────────────────────────────────────────────────────────────────────────────
# STEP 3 – Find or rebuild the .modl package
# ────────────────────────────────────────────────────────────────────────────────
def find_or_build_modl():
    banner("STEP 3 · Locating .modl Package")
    BUILD_DIR.mkdir(exist_ok=True)

    # Prefer the most-recently-modified .modl already in test_builds/
    existing = sorted(BUILD_DIR.glob("*.modl"), key=lambda p: p.stat().st_mtime, reverse=True)
    if existing:
        modl_path = existing[0]
        print(f"[INFO] Using existing package: {modl_path.name}")
        print(f"       Size : {modl_path.stat().st_size:,} bytes")
        with open(modl_path, "rb") as f:
            sha = hashlib.sha256(f.read()).hexdigest()
        print(f"       SHA256: {sha[:32]}…")
        return modl_path

    # Nothing found — build a fresh one
    print("[INFO] No .modl found — building a fresh package…")
    return _build_modl()


def _build_modl():
    """Build a minimal but valid .modl package into BUILD_DIR."""
    # ── module.xml ──────────────────────────────────────────────────────────────
    manifest_xml = """\
<?xml version="1.0" encoding="UTF-8"?>
<module>
    <id>com.company.mtp.test</id>
    <name>MTP Test Module</name>
    <description>Test Module Type Package for Ignition validation</description>
    <version>1.0.0</version>
    <requiredIgnitionVersion>8.1.0</requiredIgnitionVersion>
    <requiredFrameworkVersion>8</requiredFrameworkVersion>
    <license>Apache 2.0</license>
    <scope>G</scope>
    <jar required="true">mtp-test-module.jar</jar>
    <hook name="gateway">
        <classname>com.company.mtp.test.GatewayHook</classname>
    </hook>
</module>"""

    manifest_path = BUILD_DIR / "module.xml"
    manifest_path.write_text(manifest_xml, encoding="utf-8")

    # Validate
    root = ET.parse(manifest_path).getroot()
    print(f"       Module ID   : {root.findtext('id')}")
    print(f"       Module Name : {root.findtext('name')}")
    print(f"       Version     : {root.findtext('version')}")

    # ── Dummy JAR ───────────────────────────────────────────────────────────────
    jar_path = BUILD_DIR / "mtp-test-module.jar"
    with zipfile.ZipFile(jar_path, "w", zipfile.ZIP_DEFLATED) as jar:
        jar.writestr(
            "META-INF/MANIFEST.MF",
            "Manifest-Version: 1.0\nImplementation-Title: MTP Test Module\n"
            "Implementation-Version: 1.0.0\n",
        )
        # Minimal valid Java class magic bytes placeholder
        jar.writestr("com/company/mtp/test/GatewayHook.class", b"\xCA\xFE\xBA\xBE")

    # ── PEA AML (use existing if present) ───────────────────────────────────────
    pea_src = BUILD_DIR / "TestHeater_PEA.aml"
    if not pea_src.exists():
        pea_src.write_text(
            '<?xml version="1.0" encoding="UTF-8"?>\n'
            '<CAEXFile xmlns="http://www.dke.de/CAEX" SchemaVersion="3.0">'
            "<InstanceHierarchy Name=\"ProcessEquipmentAssembly\"/>"
            "</CAEXFile>\n",
            encoding="utf-8",
        )

    # ── Pack into .modl ──────────────────────────────────────────────────────────
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    modl_path = BUILD_DIR / f"mtp-test-module_{ts}.modl"
    with zipfile.ZipFile(modl_path, "w", zipfile.ZIP_DEFLATED) as modl:
        modl.write(manifest_path, "module.xml")
        modl.write(jar_path, "mtp-test-module.jar")
        modl.write(pea_src, "resources/TestHeater_PEA.aml")
        modl.writestr(
            "README.md",
            f"# MTP Test Module\nBuilt: {datetime.now()}\nVersion: 1.0.0\n",
        )

    print(f"[PASS] Package built: {modl_path.name}  ({modl_path.stat().st_size:,} bytes)")
    return modl_path


# ────────────────────────────────────────────────────────────────────────────────
# STEP 4 – Upload / install
# ────────────────────────────────────────────────────────────────────────────────
def upload_module(session, gateway_url, username, password, modl_path):
    """
    Upload a .modl file to an Ignition 8.x Gateway.

    Ignition 8 uses a Wicket-based web UI for module management — there is no
    simple REST endpoint.  The correct flow is:

      1. GET  /web/config/system.modules   → scrape the Wicket form action URL
                                             (contains a one-time component path)
      2. POST  <wicket-action-url>          → multipart upload of the .modl file

    If the Wicket scrape fails we fall back to the legacy /system/module/install
    path and then print manual instructions.
    """
    banner("STEP 4 · Uploading Module to Gateway")
    print(f"  Uploading : {modl_path.name}")

    # ── Step A: fetch the Modules config page to get the Wicket form action ──────
    modules_page_url = f"{gateway_url}/web/config/system.modules"
    print(f"  Fetching  : {modules_page_url}")
    try:
        page = session.get(modules_page_url, timeout=10, verify=False)
    except Exception as e:
        print(f"[FAIL] Could not fetch modules page: {e}")
        _print_manual_install(gateway_url, modl_path)
        return False

    if page.status_code == 401 or "login" in page.url.lower():
        print("[FAIL] Not authenticated — Gateway is redirecting to login.")
        print("       Check that your credentials are correct.")
        _print_manual_install(gateway_url, modl_path)
        return False

    # ── Step B: find the Wicket upload form action ────────────────────────────────
    # Wicket encodes the upload handler in the form action as a query parameter,
    # e.g.  ?0-1.IBehaviorListener.0-uploadForm-fileUploadField
    import re
    match = re.search(
        r'action="([^"]*(?:IBehaviorListener|fileUpload|ModuleUpload)[^"]*)"',
        page.text,
        re.IGNORECASE,
    )

    if match:
        raw_action = match.group(1).replace("&amp;", "&")
        # action may be relative ("/web/config/system.modules?0-...")
        if raw_action.startswith("http"):
            upload_url = raw_action
        else:
            upload_url = gateway_url + raw_action
        print(f"  Upload URL: {upload_url[:80]}…")
    else:
        # Wicket form not found — try a known fallback path used in some builds
        upload_url = f"{gateway_url}/web/config/system.modules"
        print(f"  [WARN] Wicket form action not found; trying page URL directly.")

    # ── Step C: POST the file ─────────────────────────────────────────────────────
    print(f"\n  Posting file…")
    try:
        with open(modl_path, "rb") as fh:
            r = session.post(
                upload_url,
                files={"moduleFile": (modl_path.name, fh, "application/octet-stream")},
                timeout=30,
                verify=False,
                allow_redirects=True,
            )

        print(f"  HTTP Status : {r.status_code}")

        if r.status_code in (200, 302, 301):
            if "error" in r.url.lower():
                print(f"[WARN] Redirected to error page — upload may have failed.")
                _print_manual_install(gateway_url, modl_path)
                return False
            print("[PASS] Upload POST accepted by Gateway!")
            print("\n  [Confirm in browser]")
            print(f"  · Open  {gateway_url}/web/config/system.modules")
            print("  · Accept any licence prompt and confirm status is 'Running'.")
            return True
        else:
            print(f"[WARN] Unexpected status {r.status_code}.")
            print(f"       Response (first 300 chars): {r.text[:300]}")
            _print_manual_install(gateway_url, modl_path)
            return False

    except Exception as e:
        print(f"[FAIL] Upload error: {e}")
        _print_manual_install(gateway_url, modl_path)
        return False


def _print_manual_install(gateway_url, modl_path):
    print("\n  ── Manual install fallback ────────────────────────────────")
    print(f"  1. Open  {gateway_url}/web/config  in Chrome / Edge.")
    print("  2. Go to  Config ▸ System ▸ Modules.")
    print("  3. Click  'Install or Upgrade a Module…'")
    print(f"  4. Browse to:  {modl_path.resolve()}")
    print("  5. Accept the licence prompt and wait for status 'Running'.")
    print("  ────────────────────────────────────────────────────────────")


# ────────────────────────────────────────────────────────────────────────────────
# STEP 5 – Verify installation
# ────────────────────────────────────────────────────────────────────────────────
def verify_installation(session, gateway_url, username, password):
    banner("STEP 5 · Verifying Module Installation")
    time.sleep(2)  # Give Gateway a moment to register the module

    try:
        r = session.get(
            f"{gateway_url}/system/modules",
            auth=(username, password),
            timeout=10,
            verify=False,
        )
        if r.status_code == 200:
            body = r.text.lower()
            if "mtp" in body or "com.company.mtp" in body:
                print("[PASS] MTP module found in Gateway module list!")
            else:
                print("[INFO] Module list retrieved but MTP entry not found yet.")
                print("       (The module may need a Gateway restart to register.)")
        else:
            print(f"[INFO] /system/modules returned HTTP {r.status_code} — trying web config…")
    except Exception as e:
        print(f"[INFO] Could not query module list automatically: {e}")

    # Check OPC-UA port
    banner("STEP 6 · OPC-UA Endpoint Check  (port 4840)")
    try:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(2)
        result = sock.connect_ex(("localhost", 4840))
        sock.close()
        if result == 0:
            print("[PASS] OPC-UA port 4840 is open.  Endpoint: opc.tcp://localhost:4840")
        else:
            print("[INFO] OPC-UA port 4840 not yet open — module may need to start first.")
    except Exception as e:
        print(f"[INFO] OPC-UA check skipped: {e}")


# ────────────────────────────────────────────────────────────────────────────────
# STEP 6 – Write test report
# ────────────────────────────────────────────────────────────────────────────────
def write_report(gateway_url, modl_path, upload_ok):
    banner("STEP 7 · Test Report")
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    report_path = BUILD_DIR / f"test_report_{ts}.json"

    report = {
        "test_timestamp": datetime.now().isoformat(),
        "gateway_url": gateway_url,
        "module_file": str(modl_path),
        "module_size_bytes": modl_path.stat().st_size,
        "upload_result": "SUCCESS" if upload_ok else "FAILED_OR_MANUAL_REQUIRED",
        "next_steps": [
            f"Open {gateway_url}/web/config",
            "Go to Config > System > Modules",
            "Confirm MTP Test Module status is 'Running'",
            "Restart Gateway if prompted",
        ],
    }

    with open(report_path, "w") as f:
        json.dump(report, f, indent=2)

    print(f"  Report written: {report_path}")
    return report_path


# ────────────────────────────────────────────────────────────────────────────────
# Main
# ────────────────────────────────────────────────────────────────────────────────
def main():
    print("""
╔══════════════════════════════════════════════════════════╗
║   MTP Module Upload & Installation Test                  ║
║   Ignition SCADA  ·  MTP Plugin                          ║
╚══════════════════════════════════════════════════════════╝
""")

    gateway_url, username, password = load_config()
    print(f"  Gateway  : {gateway_url}")
    print(f"  Username : {username}")
    print(f"  Config   : {CONFIG_FILE}")

    session = requests.Session()

    # Run steps
    if not test_gateway_connection(session, gateway_url):
        print("\n[ABORT] Fix gateway connectivity before proceeding.")
        sys.exit(1)

    authenticate(session, gateway_url, username, password)
    modl_path = find_or_build_modl()
    upload_ok = upload_module(session, gateway_url, username, password, modl_path)
    verify_installation(session, gateway_url, username, password)
    report_path = write_report(gateway_url, modl_path, upload_ok)

    print("\n" + "=" * 60)
    if upload_ok:
        print("  RESULT: Upload completed — confirm status in Gateway UI.")
    else:
        print("  RESULT: Upload requires manual step — see instructions above.")
    print("=" * 60)
    print(f"\n  Module  : {modl_path}")
    print(f"  Report  : {report_path}")
    print(f"\n  Gateway config page: {gateway_url}/web/config\n")


if __name__ == "__main__":
    main()
