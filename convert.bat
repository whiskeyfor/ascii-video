@echo off
REM ================================================================
REM  Конверт видео в ASCII на Windows.
REM  Перетащи видеофайл МЫШКОЙ прямо на этот .bat - или запусти
REM  без файла и вставь путь вручную.
REM ================================================================
setlocal
cd /d "%~dp0"
chcp 65001 >nul

if not exist ".venv\Scripts\python.exe" (
  echo Сначала запусти install.bat
  pause
  exit /b 1
)

set SRC=%~1
if "%SRC%"=="" (
  echo Перетащи видеофайл на этот файл или вставь путь сюда:
  set /p SRC="Путь к видео: "
)

if not exist "%SRC%" (
  echo [ОШИБКА] Файл не найден: %SRC%
  pause
  exit /b 1
)

echo.
echo Конвертирую: %SRC%
echo.
".venv\Scripts\python.exe" -m asciivideo "%SRC%" --charset blocks --cols 130
echo.
echo Результат лежит в папке output\
pause
