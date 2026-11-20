# =====================================================================
#  CANGHAI - Final acceptance check
#  Usage: powershell -NoProfile -ExecutionPolicy Bypass -File verify.ps1
#
#  NOTE: This file is intentionally ASCII-only.
#  Windows PowerShell 5.1 reads .ps1 files using the system ANSI codepage
#  (GBK on zh-CN), so UTF-8 Chinese inside the script causes parse errors.
# =====================================================================
$ErrorActionPreference = "Continue"

# Godot prints UTF-8 Chinese to stdout. PowerShell 5.1 decodes native command
# output with the console codepage (GBK on zh-CN), which mangles it and breaks
# any regex that looks for Chinese words. Force UTF-8 both ways.
try {
    [Console]::OutputEncoding = [System.Text.Encoding]::UTF8
    [Console]::InputEncoding  = [System.Text.Encoding]::UTF8
} catch { }
$OutputEncoding = [System.Text.Encoding]::UTF8

$Root  = $PSScriptRoot
$Proj  = Join-Path $Root "godot"
$Godot = "D:\Godot 4.7\Godot_v4.7.2-stable_win64_console.exe"
$Dll   = Join-Path $Proj "bin\libcanghai.windows.editor.x86_64.dll"

$script:fail = 0
$script:warn = 0
function Pass($m) { Write-Host "  [OK]   $m" -ForegroundColor Green }
function Fail($m) { Write-Host "  [FAIL] $m" -ForegroundColor Red; $script:fail++ }
function Warn($m) { Write-Host "  [WARN] $m" -ForegroundColor Yellow; $script:warn++ }
function KillGodot { Get-Process -Name "Godot*" -EA SilentlyContinue | Stop-Process -Force -EA SilentlyContinue }

Write-Host ""
Write-Host "========== 1. Build artifacts ==========" -ForegroundColor Cyan
if (Test-Path $Dll) {
    $mb = [math]::Round((Get-Item $Dll).Length / 1MB, 2)
    Pass "libcanghai.dll present ($mb MB)"
} else { Fail "missing $Dll" }

foreach ($f in @("canghai.gdextension", "libwinpthread-1.dll")) {
    if (Test-Path (Join-Path $Proj "bin\$f")) { Pass "$f present" }
    else { Fail "missing bin/$f" }
}

Write-Host ""
Write-Host "========== 2. Data files ==========" -ForegroundColor Cyan
$tables = [ordered]@{ "skills" = 14; "items" = 12; "enemies" = 8; "npcs" = 7; "quests" = 5; "dialogues" = 38 }
foreach ($k in $tables.Keys) {
    $p = Join-Path $Proj "data\$k.json"
    if (-not (Test-Path $p)) { Fail "missing data/$k.json"; continue }
    $raw = [System.IO.File]::ReadAllBytes($p)
    if ($raw.Length -ge 3 -and $raw[0] -eq 0xEF -and $raw[1] -eq 0xBB -and $raw[2] -eq 0xBF) {
        Fail "data/$k.json has UTF-8 BOM"
        continue
    }
    try {
        $j = [System.IO.File]::ReadAllText($p, [System.Text.Encoding]::UTF8) | ConvertFrom-Json
        $n = @($j).Count
        if ($n -eq $tables[$k]) { Pass "$k.json  $n entries" }
        else { Warn "$k.json  $n entries (expected $($tables[$k]))" }
    } catch { Fail "data/$k.json invalid JSON" }
}

Write-Host ""
Write-Host "========== 3. Art assets ==========" -ForegroundColor Cyan
$expect = [ordered]@{ "char" = 15; "portrait" = 7; "tiles" = 18; "ui" = 32; "bg" = 3; "fx" = 4; "deco" = 20 }
foreach ($k in $expect.Keys) {
    $d = Join-Path $Proj "assets\$k"
    if (-not (Test-Path $d)) { Fail "missing assets/$k/"; continue }
    $n = (Get-ChildItem $d -Filter *.png -ErrorAction SilentlyContinue).Count
    if ($n -ge $expect[$k]) { Pass "assets/$k/  $n png" }
    else { Warn "assets/$k/  $n png (expected >= $($expect[$k]))" }
}

Write-Host ""
Write-Host "========== 4. GDScript parse ==========" -ForegroundColor Cyan
$scripts = Get-ChildItem (Join-Path $Proj "scripts") -Recurse -Filter *.gd
$bad = 0
foreach ($s in $scripts) {
    $rel = "res://" + $s.FullName.Replace("$Proj\", "").Replace("\", "/")
    $out = & $Godot --headless --path $Proj --check-only --script $rel 2>&1 | Out-String
    if ($out -match "Parse Error|Failed to load") {
        Fail "$($s.Name) parse error"
        $bad++
    }
}
if ($bad -eq 0) { Pass "all $($scripts.Count) scripts parse clean" }
KillGodot

Write-Host ""
Write-Host "========== 5. Chapter end-to-end (real C++ systems) ==========" -ForegroundColor Cyan
$e2eScript = Join-Path $Proj "tests\chapter_e2e.gd"
if (Test-Path $e2eScript) {
    $e2e = & $Godot --headless --path $Proj --script res://tests/chapter_e2e.gd 2>&1 | Out-String
    KillGodot
    $summary = $null
    foreach ($ln in ($e2e -split "`n")) {
        if ($ln -match "PASSED\s+\d+\s*/\s*FAILED\s+\d+") { $summary = $ln }
    }
    if ($summary -and $summary -match "PASSED\s+(\d+)\s*/\s*FAILED\s+(\d+)") {
        $good = [int]$Matches[1]; $badCount = [int]$Matches[2]
        if ($badCount -eq 0) { Pass "chapter E2E: $good passed / $badCount failed" }
        else {
            Fail "chapter E2E: $badCount failed (passed $good)"
            ($e2e -split "`n") | Where-Object { $_ -match "\[FAIL\]" } | Select-Object -First 12
        }
    } else {
        Fail "chapter E2E produced no summary"
        Write-Host ($e2e -split "`n" | Select-Object -Last 20)
    }
} else {
    Warn "tests/chapter_e2e.gd not found (skipped)"
}

Write-Host ""
Write-Host "========== 6. C++ core boot ==========" -ForegroundColor Cyan
$boot = & $Godot --headless --path $Proj --quit-after 300 2>&1 | Out-String
KillGodot
if ($boot -match "C\+\+ GDExtension") { Pass "boots with C++ core" }
elseif ($boot -match "GDScript") { Fail "fell back to GDScript (C++ not loaded)" }
else { Fail "core status not detected" }
if ($boot -match "GDExtension") { Pass "GDExtension loaded" } else { Fail "GDExtension not loaded" }
# The boot log prints a data summary; check for the ASCII table names instead of
# any Chinese word so this script stays ASCII-only.
if ($boot -match "skills=14" -or $boot -match "table sizes") {
    Pass "data tables loaded at boot"
} else { Warn "data load line not detected" }

$runtimeErrors = @(($boot -split "`n") | Where-Object { $_ -match "SCRIPT ERROR|Parse Error|ERROR:" })
if ($runtimeErrors.Count -eq 0) {
    Pass "no runtime errors during boot"
} else {
    Fail "runtime errors during boot:"
    $runtimeErrors | Select-Object -First 8
}

Write-Host ""
Write-Host "============================================" -ForegroundColor Cyan
if ($script:fail -eq 0) {
    Write-Host "  ACCEPTANCE PASSED  (warnings: $($script:warn))" -ForegroundColor Green
    exit 0
} else {
    Write-Host "  ACCEPTANCE FAILED  (errors: $script:fail, warnings: $script:warn)" -ForegroundColor Red
    exit 1
}
