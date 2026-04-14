#!/usr/bin/env python3
"""
install_ignition_sdk.py
=======================
1. Merges Ignition API JARs into a single uber-JAR and installs it as:
     com.inductiveautomation.ignition : gateway-api : 8.1-local

2. Extracts Eclipse Milo classes from the Ignition installation
   (Milo 1.1.0 is bundled by Ignition 8.3.x, not published to Maven Central)
   and installs them as:
     org.eclipse.milo : sdk-server : 1.1.0-local

Called by build_module.bat before the Maven compile step.
"""

import sys, os, shutil, subprocess, zipfile
from pathlib import Path

# ── Ignition SDK coords ────────────────────────────────────────────────────────
IG_GROUP_ID = "com.inductiveautomation.ignition"
IG_ARTIFACT = "gateway-api"
IG_VERSION  = "8.1-local"

# ── Milo coords ───────────────────────────────────────────────────────────────
MILO_GROUP_ID = "org.eclipse.milo"
MILO_ARTIFACT = "sdk-server"
MILO_VERSION  = "1.1.0-local"

SEARCH_PATHS = [
    Path("C:/Program Files/Inductive Automation/Ignition"),
    Path("C:/Program Files (x86)/Inductive Automation/Ignition"),
    Path("D:/Program Files/Inductive Automation/Ignition"),
]

# JARs that are definitely NOT Ignition API (skip to keep Ignition uber-JAR lean)
# NOTE: "milo" is intentionally absent here — we handle it separately below.
IGNITION_SKIP_PATTERNS = [
    "netty", "jetty", "slf4j", "log4j", "logback",
    "jackson", "guava", "commons-", "httpcomponents", "bouncycastle",
    "jython", "groovy", "kotlin", "scala",
    "mysql", "postgresql", "h2-", "derby",
    "sources", "javadoc", "tests",
]

# ─────────────────────────────────────────────────────────────────────────────

def find_ignition() -> Path | None:
    for p in SEARCH_PATHS:
        if p.exists():
            return p
    env = os.environ.get("IGNITION_HOME")
    if env and Path(env).exists():
        return Path(env)
    try:
        import winreg
        key = winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE,
                             r"SOFTWARE\Inductive Automation\Ignition")
        val, _ = winreg.QueryValueEx(key, "InstallDir")
        winreg.CloseKey(key)
        if Path(val).exists():
            return Path(val)
    except Exception:
        pass
    return None


def _jar_contains(jar: Path, prefix: str) -> bool:
    """Return True if the JAR has at least one .class under the given package prefix."""
    try:
        with zipfile.ZipFile(jar) as z:
            return any(n.startswith(prefix) and n.endswith(".class")
                       for n in z.namelist())
    except Exception:
        return False


def is_ignition_jar(jar: Path) -> bool:
    name = jar.name.lower()
    if any(p in name for p in IGNITION_SKIP_PATTERNS):
        return False
    return _jar_contains(jar, "com/inductiveautomation/")


def is_milo_jar(jar: Path) -> bool:
    """Return True if the JAR contains any Eclipse Milo classes."""
    return _jar_contains(jar, "org/eclipse/milo/")


def build_uber_jar(jars: list[Path], out_path: Path,
                   label: str, version: str) -> bool:
    seen: set[str] = set()
    out_path.parent.mkdir(parents=True, exist_ok=True)

    with zipfile.ZipFile(out_path, "w", zipfile.ZIP_DEFLATED) as uber:
        uber.writestr(
            "META-INF/MANIFEST.MF",
            f"Manifest-Version: 1.0\nImplementation-Title: {label}\n"
            f"Implementation-Version: {version}\n",
        )
        for jar in jars:
            try:
                with zipfile.ZipFile(jar) as src:
                    for entry in src.infolist():
                        name = entry.filename
                        if (name in seen
                                or name.startswith("META-INF/")
                                or name == "module-info.class"):
                            continue
                        seen.add(name)
                        uber.writestr(entry, src.read(name))
            except Exception as e:
                print(f"  [WARN] Skipping {jar.name}: {e}", file=sys.stderr)

    size_mb = out_path.stat().st_size / 1_048_576
    print(f"  Uber-JAR: {out_path.name}  ({size_mb:.1f} MB, {len(seen):,} entries)",
          file=sys.stderr)
    return True


def mvn_install(mvn_cmd: str, jar_path: Path,
                group_id: str, artifact_id: str, version: str) -> bool:
    cmd = [
        mvn_cmd, "install:install-file",
        f"-Dfile={jar_path}",
        f"-DgroupId={group_id}",
        f"-DartifactId={artifact_id}",
        f"-Dversion={version}",
        "-Dpackaging=jar", "-q",
    ]
    r = subprocess.run(cmd, capture_output=True, text=True)
    if r.returncode != 0:
        print(f"  [ERROR] install-file failed:\n{r.stderr[:600]}", file=sys.stderr)
        return False
    print(f"  [OK] Installed {group_id}:{artifact_id}:{version}", file=sys.stderr)
    return True


def ig_already_installed() -> bool:
    marker = (Path.home() / ".m2/repository"
              / IG_GROUP_ID.replace(".", "/") / IG_ARTIFACT / IG_VERSION
              / f"{IG_ARTIFACT}-{IG_VERSION}.jar")
    return marker.exists()


def milo_already_installed() -> bool:
    marker = (Path.home() / ".m2/repository"
              / MILO_GROUP_ID.replace(".", "/") / MILO_ARTIFACT / MILO_VERSION
              / f"{MILO_ARTIFACT}-{MILO_VERSION}.jar")
    return marker.exists()


def main():
    project_root = Path(__file__).resolve().parent.parent
    mvn_local    = project_root / "tools" / "maven" / "bin" / "mvn.cmd"
    mvn_cmd      = str(mvn_local) if mvn_local.exists() else shutil.which("mvn") or "mvn"

    # ── Ignition SDK ────────────────────────────────────────────────────────────
    if ig_already_installed():
        print(f"  [OK] Ignition SDK ({IG_VERSION}) already in local Maven cache.",
              file=sys.stderr)
    else:
        ig_dir = find_ignition()
        if not ig_dir:
            print("  [ERROR] Ignition installation not found.\n"
                  "  Set IGNITION_HOME to your Ignition directory and retry.",
                  file=sys.stderr)
            sys.exit(1)

        print(f"  Scanning {ig_dir} for Ignition API JARs...", file=sys.stderr)
        all_jars = list(ig_dir.rglob("*.jar"))
        ig_jars  = [j for j in all_jars if is_ignition_jar(j)]
        print(f"  Found {len(ig_jars)} Ignition API JARs (of {len(all_jars)} total).",
              file=sys.stderr)

        if not ig_jars:
            print("  [ERROR] No Ignition API JARs found.", file=sys.stderr)
            sys.exit(1)

        ig_uber = project_root / "tools" / "ignition-sdk-uber.jar"
        build_uber_jar(ig_jars, ig_uber, "Ignition SDK Uber-JAR", IG_VERSION)

        if not mvn_install(mvn_cmd, ig_uber, IG_GROUP_ID, IG_ARTIFACT, IG_VERSION):
            sys.exit(1)
        if not mvn_install(mvn_cmd, ig_uber, IG_GROUP_ID, "ignition-common", IG_VERSION):
            sys.exit(1)

    # ── Eclipse Milo (bundled in Ignition 8.3.x, not on Maven Central) ─────────
    if milo_already_installed():
        print(f"  [OK] Milo ({MILO_VERSION}) already in local Maven cache.",
              file=sys.stderr)
    else:
        ig_dir = ig_dir if 'ig_dir' in dir() else find_ignition()
        if not ig_dir:
            print("  [ERROR] Ignition installation not found (needed for Milo JARs).",
                  file=sys.stderr)
            sys.exit(1)

        print(f"  Scanning {ig_dir} for Eclipse Milo JARs...", file=sys.stderr)
        all_jars  = list(ig_dir.rglob("*.jar"))
        milo_jars = [j for j in all_jars if is_milo_jar(j)]
        print(f"  Found {len(milo_jars)} JAR(s) containing Milo classes.", file=sys.stderr)

        if not milo_jars:
            print("  [ERROR] No Eclipse Milo classes found in Ignition installation.\n"
                  "  Ensure Ignition 8.3.x is installed.", file=sys.stderr)
            sys.exit(1)

        for j in milo_jars[:5]:
            print(f"    {j.name}", file=sys.stderr)
        if len(milo_jars) > 5:
            print(f"    ... and {len(milo_jars) - 5} more", file=sys.stderr)

        milo_uber = project_root / "tools" / "milo-uber.jar"
        build_uber_jar(milo_jars, milo_uber, "Eclipse Milo Uber-JAR", MILO_VERSION)

        if not mvn_install(mvn_cmd, milo_uber, MILO_GROUP_ID, MILO_ARTIFACT, MILO_VERSION):
            sys.exit(1)

    print("  [DONE] Ignition SDK uber-JAR installed to local Maven cache.", file=sys.stderr)


if __name__ == "__main__":
    main()
