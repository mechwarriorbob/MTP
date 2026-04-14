#!/usr/bin/env python3
"""
inspect_milo_api.py
===================
Extracts key Milo classes from the local milo-uber.jar and runs
'javap -p' on them so we can see the EXACT method signatures
before writing code.

Usage:  python scripts/inspect_milo_api.py
Output: scripts/milo_api.txt
"""

import subprocess, zipfile, tempfile, shutil, os, sys
from pathlib import Path

JAR     = Path("tools/milo-uber.jar")
OUT     = Path("scripts/milo_api.txt")
JAVA_BIN = None   # auto-detect

CLASSES = [
    # Server creation
    "org/eclipse/milo/opcua/sdk/server/OpcUaServer",
    "org/eclipse/milo/opcua/sdk/server/api/config/OpcUaServerConfig",
    "org/eclipse/milo/opcua/sdk/server/api/config/OpcUaServerConfigBuilder",
    # Transport
    "org/eclipse/milo/opcua/stack/transport/server/OpcServerTransportFactory",
    # Identity validators
    "org/eclipse/milo/opcua/sdk/server/identity/IdentityValidator",
    "org/eclipse/milo/opcua/sdk/server/identity/AnonymousIdentityValidator",
    "org/eclipse/milo/opcua/sdk/server/identity/CompositeValidator",
    # Address space / namespace
    "org/eclipse/milo/opcua/sdk/server/ManagedAddressSpaceWithLifecycle",
    "org/eclipse/milo/opcua/sdk/server/AddressSpaceManager",
    "org/eclipse/milo/opcua/sdk/server/AddressSpaceComposite",
    "org/eclipse/milo/opcua/sdk/server/AddressSpaceFragment",
    "org/eclipse/milo/opcua/stack/core/NamespaceTable",
    # Node manager
    "org/eclipse/milo/opcua/sdk/server/nodes/UaVariableNode",
    "org/eclipse/milo/opcua/sdk/server/nodes/UaFolderNode",
]

def find_java_bin():
    java_home = os.environ.get("JAVA_HOME")
    if java_home:
        p = Path(java_home) / "bin" / "javap.exe"
        if p.exists():
            return str(p)
    javap = shutil.which("javap")
    if javap:
        return javap
    # try well-known locations
    for base in [
        "C:/Program Files/Eclipse Adoptium",
        "C:/Program Files/Java",
        "C:/Program Files/OpenJDK",
    ]:
        for child in sorted(Path(base).glob("jdk*"), reverse=True):
            p = child / "bin" / "javap.exe"
            if p.exists():
                return str(p)
    return None

def main():
    if not JAR.exists():
        print(f"[ERROR] {JAR} not found — run build_module.bat first to generate it.")
        sys.exit(1)

    javap = find_java_bin()
    if not javap:
        print("[ERROR] javap not found. Set JAVA_HOME or add JDK to PATH.")
        sys.exit(1)

    print(f"Using: {javap}")
    print(f"JAR:   {JAR}")

    lines = []
    with zipfile.ZipFile(JAR) as z:
        all_entries = set(z.namelist())
        with tempfile.TemporaryDirectory() as tmp:
            for cls in CLASSES:
                cfile = cls + ".class"
                if cfile not in all_entries:
                    lines.append(f"\n{'='*60}")
                    lines.append(f"NOT FOUND: {cls.replace('/', '.')}")
                    continue
                dest = Path(tmp) / cfile
                dest.parent.mkdir(parents=True, exist_ok=True)
                dest.write_bytes(z.read(cfile))

                result = subprocess.run(
                    [javap, "-p", str(dest)],
                    capture_output=True, text=True
                )
                lines.append(f"\n{'='*60}")
                lines.append(f"CLASS: {cls.replace('/', '.')}")
                lines.append('='*60)
                output = (result.stdout or result.stderr or "").strip()
                lines.append(output)

    text = "\n".join(lines)
    OUT.write_text(text, encoding="utf-8")
    print(f"\n[DONE] API signatures written to: {OUT}")
    print("       Paste the contents into the chat.\n")
    print(text)

if __name__ == "__main__":
    main()
