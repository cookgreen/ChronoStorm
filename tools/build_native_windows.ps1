# Build the native runtime with the installed Visual Studio x64 compiler.
$ErrorActionPreference = 'Stop'
$root = Split-Path -Parent $PSScriptRoot
$source = Join-Path $root 'engine/rendering/native_ordered.c'
$dll = Join-Path $root 'engine/rendering/ordered_native.dll'
$temp = Join-Path $root 'build/native'
New-Item -ItemType Directory -Force -Path $temp | Out-Null
$vswhere = Join-Path ${env:ProgramFiles(x86)} 'Microsoft Visual Studio/Installer/vswhere.exe'
if (-not (Test-Path $vswhere)) { throw 'Visual Studio C++ tools (x64) are required for the native build' }
$install = & $vswhere -latest -products '*' -requires Microsoft.VisualStudio.Component.VC.Tools.x86.x64 -property installationPath
if (-not $install) { throw 'MSVC x64 compiler was not found' }
$vcvars = Join-Path $install 'VC/Auxiliary/Build/vcvars64.bat'
if (-not (Test-Path $vcvars)) { throw 'MSVC initialization script was not found' }
$script = Join-Path $temp 'compile.cmd'
@"
@echo off
call "$vcvars"
if errorlevel 1 exit /b %errorlevel%
cd /d "$temp"
cl.exe /nologo /O2 /MT /W3 /std:c11 /LD "$source" /link /OUT:"$dll"
exit /b %errorlevel%
"@ | Set-Content -Encoding ascii $script
& cmd.exe /d /c ('"' + $script + '"')
if ($LASTEXITCODE -ne 0 -or -not (Test-Path $dll)) { throw 'Native ordered DLL build failed' }
Write-Host "Built $dll"
