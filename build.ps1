# 一键构建《沧海行》C++ GDExtension
# 用法: .\build.ps1 [-Target editor|template_debug|template_release] [-Clean]
param(
    [string]$Target = "editor",
    [switch]$Clean
)

$ErrorActionPreference = "Stop"
$Root = $PSScriptRoot

$CMake = "D:\CLion 2026.2.1\bin\cmake\win\x64\bin\cmake.exe"
$Ninja = "D:\CLion 2026.2.1\bin\ninja\win\x64\ninja.exe"
$MingwBin = "D:\CLion 2026.2.1\bin\mingw\bin"

foreach ($p in @($CMake, $Ninja, "$MingwBin\g++.exe")) {
    if (-not (Test-Path $p)) { throw "找不到工具链文件: $p" }
}

$env:PATH = "$MingwBin;" + $env:PATH

$BuildDir = Join-Path $Root "build\$Target"
if ($Clean -and (Test-Path $BuildDir)) {
    Write-Host "清理 $BuildDir ..." -ForegroundColor Yellow
    Remove-Item -Recurse -Force $BuildDir
}

Write-Host "==> 配置 ($Target)" -ForegroundColor Cyan
& $CMake -S $Root -B $BuildDir -G Ninja `
    "-DCMAKE_MAKE_PROGRAM=$Ninja" `
    "-DCMAKE_BUILD_TYPE=Release" `
    "-DCMAKE_C_COMPILER=$MingwBin\gcc.exe" `
    "-DCMAKE_CXX_COMPILER=$MingwBin\g++.exe" `
    "-DGODOTCPP_TARGET=$Target" `
    "-DGODOTCPP_API_VERSION=4.7"
if ($LASTEXITCODE -ne 0) { throw "CMake 配置失败" }

Write-Host "==> 编译" -ForegroundColor Cyan
& $CMake --build $BuildDir --parallel 16
if ($LASTEXITCODE -ne 0) { throw "编译失败" }

$Dll = Join-Path $Root "godot\bin\libcanghai.windows.editor.x86_64.dll"
if (Test-Path $Dll) {
    $size = [math]::Round((Get-Item $Dll).Length / 1MB, 2)
    Write-Host "==> 构建成功: $Dll ($size MB)" -ForegroundColor Green
} else {
    throw "未找到产物: $Dll"
}
