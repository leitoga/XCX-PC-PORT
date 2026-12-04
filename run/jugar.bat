@echo off
setlocal
cd /d "%~dp0"
set "XCX_EXE=..\build\boot-win\xcx_boot.exe"
if not exist "%XCX_EXE%" set "XCX_EXE=xcx_boot.exe"
if not exist "%XCX_EXE%" (
  echo ERROR: xcx_boot.exe not found. Please run XenobladeX-Installer.exe first.
  pause
  exit /b 1
)
if not exist "save" mkdir "save"
for %%I in ("..") do set "PORT_ROOT=%%~fI"
set "XC2_301_BOOTPARAM=1"
set "XC2_301_VAMM=1"
set "NXRT_FS_SAVE_DIR=%CD%\save"
set "NXRT_INI=%CD%\nxrt.ini"
if not defined NXRT_AUDIO_SINK set "NXRT_AUDIO_SINK=auto"
"%XCX_EXE%" --exefs "%PORT_ROOT%\dump\exefs" --gfx window %*
if errorlevel 1 (
  echo.
  echo xcx_boot.exe exited with error code %ERRORLEVEL%. Check run\xcx_boot.log for details.
  pause
)
