@echo off
setlocal
echo Starting the local ARM64 Debian VM. Type exit in the lab shell to shut it down.
python.exe -E -s -B -u "%~dp0debian_server.py" --shell
if errorlevel 1 (
    echo Debian lab stopped with an error. See arm64-lab\out\debian-shell.log
    pause
    exit /b 1
)
