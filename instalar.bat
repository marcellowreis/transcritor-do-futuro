@echo off
chcp 65001 >nul
title Transcritor do Futuro? - instalacao
cd /d "%~dp0"
echo.
echo  ==========================================================
echo    TRANSCRITOR DO FUTURO? - instalando as bibliotecas
echo  ==========================================================
echo.
where python >nul 2>nul
if errorlevel 1 (
  where py >nul 2>nul
  if errorlevel 1 (
    echo  [ERRO] Python nao encontrado.
    echo  Instale o Python 3.10 ou mais novo em https://www.python.org/downloads/
    echo  e marque a opcao "Add python.exe to PATH" na instalacao.
    echo.
    pause
    exit /b 1
  )
  set PY=py
) else (
  set PY=python
)
%PY% --version
echo.
%PY% -m pip install --upgrade pip
%PY% -m pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo  [ERRO] Nao consegui instalar. Se estiver na rede da empresa, tente:
  echo    %PY% -m pip install --user -r requirements.txt
  echo  ou rode em outra rede.
  echo.
  pause
  exit /b 1
)
echo.
echo  Pronto! Agora abra o robo pelo "Abrir Transcritor.bat"
echo  (ou com dois cliques no "Transcritor do Futuro.pyw").
echo  Na primeira transcricao ele baixa o modelo de IA (uma vez so).
echo.
pause
