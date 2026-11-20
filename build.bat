@echo off
REM ===========================================================================
REM  CangHai - build GDExtension (called by the CLion "CangHai" build target)
REM
REM  Tools are taken from the CLion installation, so no separate MinGW/MSVC
REM  install is required. Output goes to godot\bin\ (libcanghai....dll).
REM
REM  IMPORTANT: keep this file ASCII-only. cmd.exe renders it with the OEM
REM  codepage (936 on zh-CN), so UTF-8 Chinese here turns into garbage.
REM ===========================================================================
setlocal

set "CLION_BIN=D:\CLion 2026.2.3\bin"
set "CMAKE=%CLION_BIN%\cmake\win\x64\bin\cmake.exe"
set "NINJA=%CLION_BIN%\ninja\win\x64\ninja.exe"
set "MINGW=%CLION_BIN%\mingw\bin"

if not exist "%CMAKE%" (
    echo [ERROR] CMake not found: %CMAKE%
    exit /b 1
)
if not exist "%MINGW%\g++.exe" (
    echo [ERROR] MinGW g++ not found: %MINGW%\g++.exe
    exit /b 1
)

set "PATH=%MINGW%;%PATH%"

REM A running Godot keeps the DLL open, which makes the linker fail with
REM "Permission denied". Close it first.
taskkill /F /IM "Godot_v4.7.2-stable_win64.exe"        >nul 2>&1
taskkill /F /IM "Godot_v4.7.2-stable_win64_console.exe" >nul 2>&1

echo [1/2] Configuring...
"%CMAKE%" -S "%~dp0." -B "%~dp0build\editor" -G Ninja ^
    -DCMAKE_MAKE_PROGRAM="%NINJA%" ^
    -DCMAKE_BUILD_TYPE=Release ^
    -DCMAKE_C_COMPILER="%MINGW%\gcc.exe" ^
    -DCMAKE_CXX_COMPILER="%MINGW%\g++.exe" ^
    -DGODOTCPP_TARGET=editor ^
    -DGODOTCPP_API_VERSION=4.7 ^
    -DGODOTCPP_USE_STATIC_CPP=OFF ^
    -DCMAKE_EXPORT_COMPILE_COMMANDS=ON
if errorlevel 1 (
    echo [ERROR] CMake configure failed.
    exit /b 1
)

echo [2/2] Building...
"%CMAKE%" --build "%~dp0build\editor" --parallel 16
if errorlevel 1 (
    echo [ERROR] Build failed.
    exit /b 1
)

if exist "%~dp0godot\bin\libcanghai.windows.editor.x86_64.dll" (
    echo.
    echo [OK] Build succeeded:
    echo      godot\bin\libcanghai.windows.editor.x86_64.dll
    exit /b 0
) else (
    echo [ERROR] DLL was not produced.
    exit /b 1
)
