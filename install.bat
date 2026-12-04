@echo off
REM ================================================================
REM  asciivideo - установка на Windows в один клик.
REM  Двойной клик по этому файлу. Нужен установленный Python 3.10+.
REM ================================================================
setlocal
cd /d "%~dp0"
chcp 65001 >nul
title asciivideo - установка

echo ================================================
echo   asciivideo - установка для Windows
echo ================================================
echo.

REM --- 1. ищем Python ---
set PY=
where py >nul 2>&1 && set PY=py
if "%PY%"=="" (
  where python >nul 2>&1 && set PY=python
)
if "%PY%"=="" (
  echo [ОШИБКА] Python не найден.
  echo.
  echo 1. Открой https://www.python.org/downloads/windows/
  echo 2. Скачай "Windows installer (64-bit)"
  echo 3. В установщике ОБЯЗАТЕЛЬНО поставь галочку "Add python.exe to PATH"
  echo 4. Перезапусти этот файл
  echo.
  pause
  exit /b 1
)
echo [1/4] Python найден:
%PY% --version
echo.

REM --- 2. виртуальное окружение ---
if not exist ".venv\Scripts\python.exe" (
  echo [2/4] Создаю виртуальное окружение .venv ...
  %PY% -m venv .venv
  if errorlevel 1 (
    echo [ОШИБКА] Не удалось создать venv.
    pause
    exit /b 1
  )
) else (
  echo [2/4] Окружение .venv уже есть, использую его.
)
echo.

REM --- 3. зависимости ---
echo [3/4] Ставлю зависимости (2-4 минуты, нужен интернет) ...
call ".venv\Scripts\activate.bat"
python -m pip install --upgrade pip --quiet
pip install -r requirements.txt
if errorlevel 1 (
  echo.
  echo [ОШИБКА] Не удалось поставить зависимости.
  echo Проверь интернет или VPN/прокси, потом запусти файл снова.
  pause
  exit /b 1
)
echo.

REM --- 4. проверка ---
echo [4/4] Проверяю, что всё работает ...
python -m asciivideo samples\doves.mp4 --info
if errorlevel 1 (
  echo.
  echo [ОШИБКА] Проверка не прошла, смотри сообщение выше.
  pause
  exit /b 1
)

echo.
echo ================================================
echo   ГОТОВО.
echo ================================================
echo.
echo Дальше открой терминал в этой папке и вводи:
echo.
echo   .venv\Scripts\activate
echo   python -m asciivideo samples\doves.mp4 --seconds 5 --charset blocks -o test.mp4
echo.
echo Или просто запускай convert.bat
echo.
pause
