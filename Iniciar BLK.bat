@echo off
setlocal
title BLK Higienizacao
cd /d "%~dp0"

if not exist ".venv\Scripts\python.exe" (
    echo O ambiente da aplicacao nao foi encontrado.
    echo Consulte a secao "Execucao local" do README.md para preparar o projeto.
    pause
    exit /b 1
)

".venv\Scripts\python.exe" -m tcc.launcher
if errorlevel 1 (
    echo.
    echo Nao foi possivel iniciar a BLK. Confira a mensagem acima.
    pause
    exit /b 1
)
endlocal
