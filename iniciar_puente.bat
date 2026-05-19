@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo Instalando dependencias si hace falta...
if not exist node_modules (
  call npm install
  if errorlevel 1 exit /b 1
)
echo.
echo Abra en el navegador: http://127.0.0.1:8765
echo Escanee el QR con WhatsApp ^> Configuración ^> Dispositivos vinculados.
echo.
node server.js
pause
