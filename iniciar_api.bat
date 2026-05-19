@echo off
REM ===================================================================
REM Iniciar API de detección de plagio (Repositorio OMIE)
REM Requiere: Python 3.10+ instalado en PATH
REM ===================================================================
cd /d "%~dp0"

if not exist ".venv" (
    echo [OMIE] Creando entorno virtual...
    python -m venv .venv
    if errorlevel 1 (
        echo [ERROR] No se pudo crear el entorno virtual. Verifique que Python este instalado.
        pause
        exit /b 1
    )
)

echo [OMIE] Activando entorno virtual...
call .venv\Scripts\activate.bat

echo [OMIE] Instalando dependencias...
python -m pip install --upgrade pip >nul
python -m pip install -r requirements.txt
if errorlevel 1 (
    echo [ERROR] Fallo la instalacion de dependencias.
    pause
    exit /b 1
)

echo.
echo ========================================================
echo  API Plagio OMIE corriendo en  http://127.0.0.1:8000
echo  Documentacion interactiva en  http://127.0.0.1:8000/docs
echo  Presione Ctrl+C para detener.
echo ========================================================
echo.

python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
