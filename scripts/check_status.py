#!/usr/bin/env python3
"""
check_status.py  -  MTP Module Status Check
Tests: OPC-UA port 4840, Ignition gateway, module status
"""
import socket, sys, struct, time, urllib.request, urllib.parse, urllib.error

GATEWAY   = "http://localhost:8088"
OPC_HOST  = "localhost"
OPC_PORT  = 4840
OPC_EP    = "opc.tcp://localhost:4840/mtp"
USERNAME  = "MinkR"
PASSWORD  = "2~AD#Auzm#.A?JZ"

OK   = "[  OK  ]"
FAIL = "[ FAIL ]"
WARN = "[ WARN ]"

# ── 1. Basic TCP port check ──────────────────────────────────────────────────
print("\n=== MTP Module Status Check ===\n")
print("[1] OPC-UA port 4840 (TCP)...")
try:
    s = socket.create_connection((OPC_HOST, OPC_PORT), timeout=3)
    s.close()
    print(f"  {OK}  Port 4840 is OPEN - something is listening.")
    port_open = True
except Exception as e:
    print(f"  {FAIL} Port 4840 is CLOSED ({e})")
    print("         -> Module is not running or OPC-UA server failed to start.")
    port_open = False

# ── 2. OPC-UA HEL/ACK handshake ─────────────────────────────────────────────
print("\n[2] OPC-UA HEL handshake...")
if port_open:
    try:
        s = socket.create_connection((OPC_HOST, OPC_PORT), timeout=5)
        ep_bytes = OPC_EP.encode("utf-8")
        ep_len   = len(ep_bytes)
        msg_size = 28 + ep_len

        # Build HEL message
        hel  = b"HELF"                             # MessageType + ChunkType
        hel += struct.pack("<I", msg_size)         # MessageSize
        hel += struct.pack("<I", 0)                # ProtocolVersion
        hel += struct.pack("<I", 65536)            # ReceiveBufferSize
        hel += struct.pack("<I", 65536)            # SendBufferSize
        hel += struct.pack("<I", 0)                # MaxMessageSize (0=unlimited)
        hel += struct.pack("<I", 0)                # MaxChunkCount (0=unlimited)
        hel += struct.pack("<I", ep_len)           # EndpointUrl length
        hel += ep_bytes                            # EndpointUrl

        s.sendall(hel)
        resp = s.recv(64)
        s.close()

        if len(resp) >= 4:
            msg_type = resp[:3]
            if msg_type == b"ACK":
                print(f"  {OK}  Server replied ACK - OPC-UA server is FUNCTIONAL.")
            elif msg_type == b"ERR":
                # Still means server is running, just rejected the endpoint
                err_code = struct.unpack("<I", resp[8:12])[0] if len(resp) >= 12 else 0
                print(f"  {WARN} Server replied ERR (code 0x{err_code:08X})")
                print(        "         Server IS running but rejected the endpoint URL.")
                print(        "         This can happen if the path is slightly different.")
            else:
                print(f"  {WARN} Unexpected response: {resp[:8].hex()}")
        else:
            print(f"  {WARN} Short response ({len(resp)} bytes): {resp.hex()}")
    except Exception as e:
        print(f"  {FAIL} Handshake failed: {e}")
else:
    print(f"  {WARN} Skipped (port closed).")

# ── 3. Ignition gateway health ───────────────────────────────────────────────
print("\n[3] Ignition Gateway...")
try:
    r = urllib.request.urlopen(f"{GATEWAY}/StatusPing", timeout=5)
    data = r.read().decode()
    if "RUNNING" in data.upper():
        print(f"  {OK}  Gateway is RUNNING.")
    else:
        print(f"  {WARN} Gateway responded but status unclear: {data[:80]}")
    gw_up = True
except Exception as e:
    print(f"  {FAIL} Gateway not responding: {e}")
    gw_up = False

# ── 4. Module status via REST ────────────────────────────────────────────────
print("\n[4] MTP Module status...")
if gw_up:
    try:
        # Authenticate
        jar = urllib.request.HTTPCookieProcessor()
        opener = urllib.request.build_opener(jar)

        login_data = urllib.parse.urlencode({
            "j_username": USERNAME,
            "j_password": PASSWORD
        }).encode()
        req = urllib.request.Request(f"{GATEWAY}/j_security_check",
                                     data=login_data, method="POST")
        opener.open(req, timeout=10)

        # Try the status/module endpoint
        endpoints = [
            "/rest/config/installed-modules",
            "/data/modules",
            "/system/ModuleStatus",
        ]
        found = False
        for ep in endpoints:
            try:
                resp = opener.open(f"{GATEWAY}{ep}", timeout=5)
                body = resp.read().decode(errors="replace")
                # Look for MTP references
                for line in body.split("\n"):
                    if any(k in line.lower() for k in ["mtp", "heater", "mtp-heater"]):
                        print(f"  {OK}  Found MTP entry via {ep}:")
                        print(f"         {line.strip()[:120]}")
                        found = True
                if not found and resp.status == 200:
                    print(f"  {WARN} {ep} returned 200 but no MTP entry found.")
                    print(        "         Module may not be installed, or name differs.")
                    # Print first 300 chars for debugging
                    print(f"         Response preview: {body[:300]}")
                break
            except urllib.error.HTTPError as he:
                continue

        if not found:
            print(f"  {WARN} Could not query module list via REST.")
            print(        "         Check manually: http://localhost:8088/web/config/system.modules")
    except Exception as e:
        print(f"  {WARN} Auth/module query failed: {e}")
else:
    print(f"  {WARN} Skipped (gateway not reachable).")

# ── Summary ───────────────────────────────────────────────────────────────────
print("\n=== Summary ===")
if port_open:
    print("  OPC-UA server is UP on port 4840.")
else:
    print("  OPC-UA server is DOWN.")
    print()
    print("  Possible causes:")
    print("    - Module not installed / still quarantined")
    print("    - Module installed but threw an exception at startup")
    print("    - Port 4840 in use by something else")
    print()
    print("  To diagnose: open Ignition Gateway logs at")
    print("    http://localhost:8088/web/config/system.modules")
    print("    or check: <Ignition>/logs/wrapper.log")

print()
input("Press Enter to exit...")
