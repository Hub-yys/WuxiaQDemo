@echo off
REM ===========================================================================
REM  CangHai - clean build output (called by the CLion "CangHai" clean action)
REM
REM  Deletes build\, the GDExtension DLL and its import lib.
REM  Does NOT touch godot-cpp\ sources or the Godot project itself.
REM ===========================================================================
setlocal

echo [CLEAN] Removing build directory and GDExtension binaries...

if exist "%~dp0build" (
    rmdir /S /Q "%~dp0build"
    echo   removed build\
)

if exist "%~dp0godot\bin\libcanghai.windows.editor.x86_64.dll" (
    del /Q "%~dp0godot\bin\libcanghai.windows.editor.x86_64.dll"
    echo   removed godot\bin\libcanghai.windows.editor.x86_64.dll
)
if exist "%~dp0godot\bin\libcanghai.windows.editor.x86_64.dll.a" (
    del /Q "%~dp0godot\bin\libcanghai.windows.editor.x86_64.dll.a"
    echo   removed import library
)

echo [CLEAN] Done. godot\bin\canghai.gdextension is kept (it is a project file).
exit /b 0
