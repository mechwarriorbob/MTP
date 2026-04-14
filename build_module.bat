@echo off
REM ─────────────────────────────────────────────────────────────────────────────
REM  MTP Ignition Project – Build Real Module
REM  1. Compiles Java with Maven (downloads Maven automatically via wrapper)
REM  2. Packages the fat JAR + module.xml + PEA into a .modl file
REM  3. Reports the output path ready for Ignition installation
REM
REM  Prerequisites:  JDK 17  (run install_java.bat first if needed)
REM ─────────────────────────────────────────────────────────────────────────────

setlocal enabledelayedexpansion

echo.
echo  MTP Ignition Project – Build Module
echo  =====================================

REM ── Check Java ────────────────────────────────────────────────────────────────
java -version >nul 2>&1
IF ERRORLEVEL 1 (
    echo  [ERROR] Java not found. Run install_java.bat first, then open a NEW
    echo          terminal window so PATH changes take effect.
    pause
    exit /b 1
)
FOR /F "tokens=*" %%v IN ('java -version 2^>^&1') DO (
    echo  Java: %%v
    goto :java_ok
)
:java_ok

REM ── Find or download Maven ────────────────────────────────────────────────────
SET MVN_CMD=
SET MAVEN_LOCAL=tools\maven\bin\mvn.cmd

REM Try mvn already on PATH
mvn -version >nul 2>&1
IF NOT ERRORLEVEL 1 (
    SET MVN_CMD=mvn
    goto :mvn_ready
)

REM Try locally cached Maven
IF EXIST "%MAVEN_LOCAL%" (
    SET MVN_CMD=%MAVEN_LOCAL%
    goto :mvn_ready
)

REM Download Maven 3.9.6 via PowerShell
echo  Maven not found — downloading Apache Maven 3.9.6...
IF NOT EXIST "tools" mkdir tools
powershell -NoProfile -Command ^
  "Invoke-WebRequest -Uri 'https://archive.apache.org/dist/maven/maven-3/3.9.6/binaries/apache-maven-3.9.6-bin.zip' -OutFile 'tools\maven.zip' -UseBasicParsing"
IF ERRORLEVEL 1 (
    echo  [ERROR] Could not download Maven. Check internet connection.
    pause
    exit /b 1
)
echo  Extracting Maven...
powershell -NoProfile -Command ^
  "Expand-Archive -Path 'tools\maven.zip' -DestinationPath 'tools\maven-extract' -Force"
move "tools\maven-extract\apache-maven-3.9.6" "tools\maven" >nul
rmdir /s /q "tools\maven-extract"
del "tools\maven.zip"
SET MVN_CMD=%MAVEN_LOCAL%
echo  [OK] Maven ready.

:mvn_ready
echo  Maven:
FOR /F "tokens=*" %%v IN ('"%MVN_CMD%" -version 2^>^&1') DO (
    echo    %%v
    goto :show_mvn_done
)
:show_mvn_done

REM ── Clear old incomplete SDK cache, reinstall from local Ignition install ────
echo.
echo  Installing Ignition SDK and Eclipse Milo from local installation...
IF EXIST "%USERPROFILE%\.m2\repository\com\inductiveautomation\ignition\gateway-api\8.1-local" (
    rmdir /s /q "%USERPROFILE%\.m2\repository\com\inductiveautomation\ignition\gateway-api\8.1-local"
)
IF EXIST "%USERPROFILE%\.m2\repository\com\inductiveautomation\ignition\ignition-common\8.1-local" (
    rmdir /s /q "%USERPROFILE%\.m2\repository\com\inductiveautomation\ignition\ignition-common\8.1-local"
)
IF EXIST "%USERPROFILE%\.m2\repository\org\eclipse\milo\sdk-server\1.1.0-local" (
    rmdir /s /q "%USERPROFILE%\.m2\repository\org\eclipse\milo\sdk-server\1.1.0-local"
)
venv\Scripts\python.exe scripts\install_ignition_sdk.py
IF ERRORLEVEL 1 (
    echo  [ERROR] Could not install Ignition SDK JARs.
    pause
    exit /b 1
)

REM ── Maven build ───────────────────────────────────────────────────────────────
echo.
echo  Building Java module...

call "%MVN_CMD%" -f java\pom.xml clean package -q

IF ERRORLEVEL 1 (
    echo.
    echo  [ERROR] Maven build failed. Re-run with full output:
    echo    "%MVN_CMD%" -f java\pom.xml clean package
    pause
    exit /b 1
)

echo  [OK] Java compilation successful.

REM ── Locate compiled JAR ───────────────────────────────────────────────────────
SET JAR_FILE=java\target\mtp-heater-module-0.1.0.jar
IF NOT EXIST "%JAR_FILE%" (
    echo  [ERROR] Expected JAR not found: %JAR_FILE%
    pause
    exit /b 1
)
FOR %%F IN ("%JAR_FILE%") DO SET JAR_SIZE=%%~zF
echo  JAR: %JAR_FILE%  (%JAR_SIZE% bytes)

REM ── Package into .modl using Python (venv) ────────────────────────────────────
echo.
echo  Packaging .modl...

IF NOT EXIST "venv\Scripts\python.exe" (
    echo  [ERROR] Python venv not found. Run setup_env.bat first.
    pause
    exit /b 1
)

venv\Scripts\python.exe scripts\package_modl.py

IF ERRORLEVEL 1 (
    echo  [ERROR] .modl packaging failed.
    pause
    exit /b 1
)

echo.
echo  =====================================
echo  [DONE] Module built successfully.
echo.
echo  Next steps:
echo    1. Open http://localhost:8088/web/config
echo    2. Config ^> System ^> Modules ^> Install or Upgrade a Module
echo    3. Select the .modl file shown above
echo    4. Accept licence ^> confirm status is Running
echo    5. Check OPC-UA at: opc.tcp://localhost:4840/mtp
echo.
pause
