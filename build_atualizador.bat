@echo off
rem Gera o executavel unico dist\SolarAtualizador.exe para atualizar e abrir o Solar ROI.
setlocal
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo Crie o ambiente Python primeiro: rode iniciar_solar.bat uma vez.
    pause
    exit /b 1
)

echo Verificando PyInstaller...
".venv\Scripts\python.exe" -m PyInstaller --version >nul 2>&1
if errorlevel 1 (
    echo Instalando PyInstaller no ambiente virtual...
    ".venv\Scripts\python.exe" -m pip install -q pyinstaller
)

echo Gerando SolarAtualizador.exe...
".venv\Scripts\python.exe" -m PyInstaller --noconfirm --clean SolarAtualizador.spec
if errorlevel 1 (
    echo Falha ao gerar SolarAtualizador.exe.
    pause
    exit /b 1
)

echo.
echo Pronto. Executavel gerado em dist\SolarAtualizador.exe
pause
