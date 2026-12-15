@echo off
chcp 65001 >nul
title Actualizador de Fracciones - PPIWEB
cd /d "%~dp0"

where python >nul 2>&1
if %errorlevel%==0 (
    python "%~dp0agregar_fraccion_ppi.py"
) else (
    where py >nul 2>&1
    if %errorlevel%==0 (
        py -3 "%~dp0agregar_fraccion_ppi.py"
    ) else (
        echo [ERROR] No se encontro Python 3 instalado en el sistema.
        echo Instala Python desde https://www.python.org/downloads/ marcando 'Add Python to PATH'.
    )
)

echo.
pause
