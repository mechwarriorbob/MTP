#!/usr/bin/env python3
"""
package_modl.py
===============
Called by build_module.bat after Maven compiles the Java sources.
Assembles the final .modl file from:
  - java/target/mtp-heater-module-0.1.0.jar  (compiled fat JAR)
  - java/src/main/resources/module.xml        (module manifest)
  - test_builds/TestHeater_PEA.aml            (AutomationML PEA)
"""

import sys
import zipfile
import hashlib
from pathlib import Path
from datetime import datetime

PROJECT = Path(__file__).resolve().parent.parent
BUILD   = PROJECT / "test_builds"
JAR     = PROJECT / "java" / "target" / "mtp-heater-module-0.1.0.jar"
PEA     = BUILD   / "TestHeater_PEA.aml"
MOD_XML = PROJECT / "java" / "src" / "main" / "resources" / "module.xml"
SAMPLES = PROJECT / "samples"

MODULE_XML_FALLBACK = """\
<?xml version="1.0" encoding="UTF-8"?>
<modules>
  <module>
    <id>com.test.mtp.heater</id>
    <name>MTP Test Heater PEA</name>
    <description>Module Type Package - Heater PEA with OPC-UA server, Ignition tag integration, MTP import/export, and Perspective faceplate generation</description>
    <version>0.1.0</version>
    <requiredIgnitionVersion>8.3.0</requiredIgnitionVersion>
    <requiredFrameworkVersion>8</requiredFrameworkVersion>
    <freeModule>true</freeModule>
    <jar scope="G">mtp-heater-module.jar</jar>
    <hook scope="G">
      <classname>com.test.mtp.heater.GatewayHook</classname>
    </hook>
  </module>
</modules>
"""

def load_module_xml() -> str:
    """Load module.xml from the resources directory, or fall back to inline."""
    if MOD_XML.exists():
        return MOD_XML.read_text(encoding="utf-8")
    return MODULE_XML_FALLBACK

def main():
    BUILD.mkdir(exist_ok=True)

    if not JAR.exists():
        print(f"[ERROR] JAR not found: {JAR}")
        sys.exit(1)

    if not PEA.exists():
        print(f"[WARN] PEA file not found at {PEA} — skipping AML resource.")

    ts       = datetime.now().strftime("%Y%m%d_%H%M%S")
    modl_out = BUILD / f"mtp-heater-real-{ts}.modl"

    with zipfile.ZipFile(modl_out, "w", zipfile.ZIP_DEFLATED) as modl:
        modl.writestr("module.xml", load_module_xml())
        modl.write(JAR, "mtp-heater-module.jar")
        if PEA.exists():
            modl.write(PEA, "resources/TestHeater_PEA.aml")
        # Bundle sample MTP files so they're available for auto-import
        if SAMPLES.exists():
            for sample in SAMPLES.glob("*.aml"):
                modl.write(sample, f"resources/{sample.name}")
            for sample in SAMPLES.glob("*.json"):
                modl.write(sample, f"resources/{sample.name}")
        modl.writestr(
            "README.md",
            f"# MTP Test Heater PEA\n"
            f"Built:   {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
            f"Version: 0.1.0\n"
            f"JAR:     {JAR.name} ({JAR.stat().st_size:,} bytes)\n\n"
            f"## OPC-UA\n"
            f"Endpoint: opc.tcp://localhost:4840/mtp\n"
            f"Namespace: http://test.company.com/mtp/heater\n\n"
            f"## Ignition Tags\n"
            f"Provider: [MTP_Heater]\n"
            f"Tags: HeaterPEA/Temperature, Setpoint, Power, ServiceState, Command\n\n"
            f"## Commands (write to Command tag)\n"
            f"0=START  1=STOP  2=PAUSE  3=RESUME  4=HOLD  5=UNHOLD  6=ABORT  7=RESET\n"
        )

    sha = hashlib.sha256(modl_out.read_bytes()).hexdigest()
    print(f"  Output : {modl_out}")
    print(f"  Size   : {modl_out.stat().st_size:,} bytes")
    print(f"  SHA256 : {sha[:32]}...")

    # List contents
    print("\n  Contents:")
    with zipfile.ZipFile(modl_out) as z:
        for info in z.infolist():
            print(f"    {info.filename}  ({info.file_size:,} bytes)")

if __name__ == "__main__":
    main()
