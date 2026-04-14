#!/usr/bin/env bash
# ─────────────────────────────────────────────────────────────────────────────
#  MTP Ignition Project – Build Real Module (Linux / macOS)
#  1. Compiles Java with Maven (downloads Maven automatically if needed)
#  2. Packages the fat JAR + module.xml + PEA into a .modl file
#  3. Reports the output path ready for Ignition installation
#
#  Prerequisites:  JDK 17  (e.g. sudo apt install openjdk-17-jdk)
# ─────────────────────────────────────────────────────────────────────────────
set -euo pipefail
cd "$(dirname "$0")"

echo ""
echo "  MTP Ignition Project – Build Module"
echo "  ====================================="

# ── Check Java ────────────────────────────────────────────────────────────────
if ! command -v java &>/dev/null; then
    echo "  [ERROR] Java not found."
    echo "          Install JDK 17: sudo apt install openjdk-17-jdk"
    exit 1
fi
echo "  Java: $(java -version 2>&1 | head -1)"

# ── Find or download Maven ────────────────────────────────────────────────────
MVN_CMD=""
MVN_LOCAL="tools/maven/bin/mvn"

if command -v mvn &>/dev/null; then
    MVN_CMD="mvn"
elif [[ -x "$MVN_LOCAL" ]]; then
    MVN_CMD="$MVN_LOCAL"
else
    echo "  Maven not found — downloading Apache Maven 3.9.6..."
    mkdir -p tools
    curl -sSL "https://archive.apache.org/dist/maven/maven-3/3.9.6/binaries/apache-maven-3.9.6-bin.tar.gz" \
        -o tools/maven.tar.gz
    tar -xzf tools/maven.tar.gz -C tools/
    mv tools/apache-maven-3.9.6 tools/maven
    rm -f tools/maven.tar.gz
    chmod +x tools/maven/bin/mvn
    MVN_CMD="$MVN_LOCAL"
    echo "  [OK] Maven ready."
fi
echo "  Maven: $($MVN_CMD -version 2>&1 | head -1)"

# ── Install Ignition SDK from local installation ─────────────────────────────
echo ""
echo "  Installing Ignition SDK and Eclipse Milo from local installation..."

# Clear stale cached SDK JARs
M2_REPO="$HOME/.m2/repository"
rm -rf "$M2_REPO/com/inductiveautomation/ignition/gateway-api/8.1-local" 2>/dev/null || true
rm -rf "$M2_REPO/com/inductiveautomation/ignition/ignition-common/8.1-local" 2>/dev/null || true
rm -rf "$M2_REPO/org/eclipse/milo/sdk-server/1.1.0-local" 2>/dev/null || true

# Use Python venv if available, fall back to system python3
PYTHON_CMD=""
if [[ -x "venv/bin/python" ]]; then
    PYTHON_CMD="venv/bin/python"
elif command -v python3 &>/dev/null; then
    PYTHON_CMD="python3"
else
    echo "  [ERROR] Python 3 not found. Install python3 or create a venv."
    exit 1
fi

$PYTHON_CMD scripts/install_ignition_sdk.py
echo "  [OK] SDK installation done."

# ── Maven build ───────────────────────────────────────────────────────────────
echo ""
echo "  Building Java module..."

$MVN_CMD -f java/pom.xml clean package -q

echo "  [OK] Java compilation successful."

# ── Locate compiled JAR ──────────────────────────────────────────────────────
JAR_FILE="java/target/mtp-heater-module-0.1.0.jar"
if [[ ! -f "$JAR_FILE" ]]; then
    echo "  [ERROR] Expected JAR not found: $JAR_FILE"
    exit 1
fi
JAR_SIZE=$(stat -c%s "$JAR_FILE" 2>/dev/null || stat -f%z "$JAR_FILE" 2>/dev/null)
echo "  JAR: $JAR_FILE  ($JAR_SIZE bytes)"

# ── Package into .modl using Python ──────────────────────────────────────────
echo ""
echo "  Packaging .modl..."

$PYTHON_CMD scripts/package_modl.py

echo ""
echo "  ====================================="
echo "  [DONE] Module built successfully."
echo ""
echo "  Next steps:"
echo "    1. Open http://localhost:8088/web/config"
echo "    2. Config > System > Modules > Install or Upgrade a Module"
echo "    3. Select the .modl file shown above"
echo "    4. Accept licence > confirm status is Running"
echo "    5. Check OPC-UA at: opc.tcp://localhost:4840/mtp"
echo ""
