@echo off
setlocal enabledelayedexpansion

echo.
echo MTP Module Signing
echo ===================
echo.

REM ── Configuration ───────────────────────────────────────────────────────────
set PROJECT_ROOT=%~dp0
set TOOLS_DIR=%PROJECT_ROOT%tools
set SIGN_DIR=%TOOLS_DIR%\signing
set MVN_CMD=%TOOLS_DIR%\maven\bin\mvn.cmd
set KEYSTORE=%SIGN_DIR%\dev-keystore.jks
set CERT_PEM=%SIGN_DIR%\cert.pem
set CERT_P7B=%SIGN_DIR%\cert.p7b
set ALIAS=mtp-dev
set STORE_PASS=changeit
set KEY_PASS=changeit
set SIGNER_JAR=%TOOLS_DIR%\module-signer.jar

REM ── Check prerequisites ─────────────────────────────────────────────────────
where java >nul 2>&1 || (
    echo [ERROR] Java not found on PATH.
    exit /b 1
)
echo Java: OK

if not exist "%MVN_CMD%" (
    echo [ERROR] Maven not found at %MVN_CMD%
    echo         Run build_module.bat first to download Maven.
    exit /b 1
)
echo Maven: OK

where python >nul 2>&1 || (
    echo [ERROR] Python not found on PATH.
    exit /b 1
)
echo Python: OK

REM ── Find latest unsigned .modl ──────────────────────────────────────────────
set LATEST_MODL=
for /f "delims=" %%i in ('dir /b /od "%PROJECT_ROOT%test_builds\mtp-heater-real-*.modl" 2^>nul') do set LATEST_MODL=%%i
if not defined LATEST_MODL (
    echo [ERROR] No .modl file found in test_builds\
    echo         Run build_module.bat first.
    exit /b 1
)
set UNSIGNED=%PROJECT_ROOT%test_builds\%LATEST_MODL%
REM Replace "mtp-heater-real-" with "mtp-heater-signed-" for output name
set SIGNED_NAME=%LATEST_MODL:real-=signed-%
set SIGNED=%PROJECT_ROOT%test_builds\%SIGNED_NAME%
echo.
echo Input:  %UNSIGNED%
echo Output: %SIGNED%
echo.

REM ── Create signing directory ────────────────────────────────────────────────
if not exist "%SIGN_DIR%" mkdir "%SIGN_DIR%"

REM ── Step 1: Generate self-signed keystore ───────────────────────────────────
if not exist "%KEYSTORE%" (
    echo [1/5] Generating self-signed certificate...
    keytool -genkeypair -alias %ALIAS% -keyalg RSA -keysize 2048 -validity 3650 ^
        -keystore "%KEYSTORE%" -storepass %STORE_PASS% -keypass %KEY_PASS% ^
        -dname "CN=MTP Test Heater PEA, OU=Development, O=Test Company, L=City, ST=State, C=US"
    if errorlevel 1 (
        echo [ERROR] Keystore generation failed.
        exit /b 1
    )
    echo   [OK] Keystore created at %KEYSTORE%
) else (
    echo [1/5] Keystore already exists, reusing.
)

REM ── Step 2: Export certificate to PEM ───────────────────────────────────────
echo [2/5] Exporting certificate to PEM...
keytool -exportcert -alias %ALIAS% -keystore "%KEYSTORE%" -storepass %STORE_PASS% -rfc -file "%CERT_PEM%"
if errorlevel 1 (
    echo [ERROR] Certificate export failed.
    exit /b 1
)
echo   [OK] Exported %CERT_PEM%

REM ── Step 3: Create PKCS7 (.p7b) certificate chain ──────────────────────────
echo [3/5] Creating p7b certificate chain...

REM Install cryptography if needed
pip install cryptography -q 2>nul
python "%PROJECT_ROOT%scripts\create_p7b.py" "%CERT_PEM%" "%CERT_P7B%"
if errorlevel 1 (
    echo [ERROR] p7b creation failed. Make sure 'cryptography' is installed:
    echo         pip install cryptography
    exit /b 1
)

REM ── Step 4: Build module-signer from source ─────────────────────────────────
if not exist "%SIGNER_JAR%" (
    echo [4/5] Building module-signer from source...

    set SIGNER_ZIP=%TOOLS_DIR%\module-signer-src.zip
    set SIGNER_SRC=%TOOLS_DIR%\module-signer-src

    REM Download source from GitHub
    echo   Downloading module-signer source...
    powershell -Command "Invoke-WebRequest -Uri 'https://github.com/inductiveautomation/module-signer/archive/refs/heads/master.zip' -OutFile '!SIGNER_ZIP!'" 2>nul
    if not exist "!SIGNER_ZIP!" (
        echo [ERROR] Failed to download module-signer source from GitHub.
        echo         Download manually from: https://github.com/inductiveautomation/module-signer
        echo         Build with: mvn clean package
        echo         Place module-signer-X.X.X-jar-with-dependencies.jar as tools\module-signer.jar
        exit /b 1
    )

    REM Extract
    echo   Extracting...
    if exist "!SIGNER_SRC!" rmdir /s /q "!SIGNER_SRC!"
    powershell -Command "Expand-Archive -Force '!SIGNER_ZIP!' '!SIGNER_SRC!'"

    REM Find the extracted directory (could be module-signer-master or module-signer-main)
    set SIGNER_POM=
    for /f "delims=" %%d in ('dir /b /ad "!SIGNER_SRC!\module-signer-*" 2^>nul') do (
        if exist "!SIGNER_SRC!\%%d\pom.xml" set SIGNER_POM=!SIGNER_SRC!\%%d\pom.xml
    )
    if not defined SIGNER_POM (
        echo [ERROR] Could not find pom.xml in extracted module-signer source.
        exit /b 1
    )

    REM Build with Maven
    echo   Compiling module-signer (this may take a minute)...
    "%MVN_CMD%" -f "!SIGNER_POM!" clean package -q -DskipTests
    if errorlevel 1 (
        echo [WARN] Quiet build failed, retrying with output...
        "%MVN_CMD%" -f "!SIGNER_POM!" clean package -DskipTests
        if errorlevel 1 (
            echo [ERROR] module-signer build failed.
            exit /b 1
        )
    )

    REM Find the built JAR (prefer jar-with-dependencies)
    set BUILT_JAR=
    for /f "delims=" %%j in ('dir /b /s "!SIGNER_SRC!\*jar-with-dependencies*.jar" 2^>nul') do set BUILT_JAR=%%j
    if not defined BUILT_JAR (
        for /f "delims=" %%j in ('dir /b /s "!SIGNER_SRC!\target\module-signer-*.jar" 2^>nul') do set BUILT_JAR=%%j
    )
    if not defined BUILT_JAR (
        echo [ERROR] Built JAR not found in module-signer target directory.
        exit /b 1
    )

    copy "!BUILT_JAR!" "%SIGNER_JAR%" >nul
    echo   [OK] module-signer.jar built and cached.

    REM Cleanup source
    del "!SIGNER_ZIP!" 2>nul
) else (
    echo [4/5] module-signer.jar already cached.
)

REM ── Step 5: Sign the module ─────────────────────────────────────────────────
echo [5/5] Signing module...
echo.

java -jar "%SIGNER_JAR%" ^
    -keystore="%KEYSTORE%" ^
    -keystore-pwd=%STORE_PASS% ^
    -alias=%ALIAS% ^
    -alias-pwd=%KEY_PASS% ^
    -chain="%CERT_P7B%" ^
    -module-in="%UNSIGNED%" ^
    -module-out="%SIGNED%"

if errorlevel 1 (
    echo.
    echo [ERROR] Module signing failed.
    echo         Check the error output above.
    exit /b 1
)

echo.
echo =====================================================
echo [DONE] Signed module: %SIGNED%
echo.
echo Next steps:
echo   1. Open http://localhost:8088/web/config
echo   2. Config ^> System ^> Modules ^> Install or Upgrade
echo   3. Select: %SIGNED_NAME%
echo   4. The module is self-signed, so Ignition will show
echo      a warning but should allow installation.
echo =====================================================
echo.
pause
