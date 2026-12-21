@echo off
title Solar ROI
cd /d "%~dp0"

rem Primeira execucao: cria o ambiente Python do projeto.
if not exist ".venv\Scripts\python.exe" (
    git checkout master >nul 2>&1
    git pull --ff-only origin master >nul 2>&1
    echo Preparando o Solar ROI pela primeira vez. Isso leva alguns minutos...
    py -m venv .venv 2>nul || python -m venv .venv
    if not exist ".venv\Scripts\python.exe" (
        echo Nao encontrei o Python. Instale em python.org e marque "Add Python to PATH".
        pause
        exit /b 1
    )
    ".venv\Scripts\python.exe" -m pip install -q -r requirements.txt
) else (
    rem Atualiza codigo e dependencias via atualizador (fallback silencioso se offline).
    ".venv\Scripts\python.exe" -m solar.atualizador >nul 2>&1
    if errorlevel 1 (
        git checkout master >nul 2>&1
        git pull --ff-only origin master >nul 2>&1
    )
    ".venv\Scripts\python.exe" -m pip install -q --disable-pip-version-check --retries 1 --timeout 5 -r requirements.txt >nul 2>&1
)

rem Usa os dados do executavel antigo (faturas, PDFs, backups) se ele existir, e traz os loggers para la uma unica vez.
if exist "dist\SolarROI\data\solar.db" (
    set "SOLAR_RAIZ_DADOS=%~dp0dist\SolarROI"
    if exist "data\solar.db" if not exist "dist\SolarROI\data\loggers_importados.txt" (
        ".venv\Scripts\python.exe" -m solar.loggers.coleta importar "data\solar.db"
        echo ok> "dist\SolarROI\data\loggers_importados.txt"
    )
)

start "Solar ROI" ".venv\Scripts\pythonw.exe" run_app.py
exit
