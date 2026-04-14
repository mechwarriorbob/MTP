@echo off
REM ─────────────────────────────────────────────────────────────────────────────
REM  MTP Ignition Project – JDK 17 Installer
REM  Installs Eclipse Temurin JDK 17 via winget (built into Windows 10/11).
REM ─────────────────────────────────────────────────────────────────────────────

echo.
echo  MTP Ignition Project – JDK 17 Install
echo  ======================================

REM Check if Java is already present
java -version >nul 2>&1
IF NOT ERRORLEVEL 1 (
    echo  [OK] Java is already installed:
    java -version
    echo.
    echo  No action needed. Close this window or press any key to exit.
    pause
    exit /b 0
)

REM Try winget (Windows 10 1709+ / Windows 11)
winget --version >nul 2>&1
IF ERRORLEVEL 1 (
    echo  [WARN] winget not available on this machine.
    echo.
    echo  Please install JDK 17 manually:
    echo    https://adoptium.net/temurin/releases/?version=17
    echo  Choose: Windows x64 .msi installer
    echo  During install, enable "Set JAVA_HOME" and "Add to PATH".
    echo.
    pause
    exit /b 1
)

echo  Installing Eclipse Temurin JDK 17 via winget...
echo  (This may take a few minutes)
echo.
winget install EclipseAdoptium.Temurin.17.JDK --accept-source-agreements --accept-package-agreements

IF ERRORLEVEL 1 (
    echo.
    echo  [WARN] winget install returned an error.
    echo  If Java was already installing or is now present, this may be fine.
    echo  Open a NEW terminal and run:  java -version
    echo.
    echo  If Java is still missing, download manually:
    echo    https://adoptium.net/temurin/releases/?version=17
) ELSE (
    echo.
    echo  [DONE] JDK 17 installed successfully.
    echo.
    echo  IMPORTANT: Open a NEW terminal window before running build_module.bat
    echo  so that PATH changes take effect.
)

echo.
pause
