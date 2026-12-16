$ErrorActionPreference = 'Stop'
Set-Location $PSScriptRoot
& (Join-Path $PSScriptRoot 'tools/build_native_windows.ps1')
$logo = Join-Path $PSScriptRoot 'crs-logo.png'
$expectedLogoHash = 'c2e5d734a206870e78f1a389bb595ff39e02c1b668c807eae9356639620fb982'
if (-not (Test-Path -LiteralPath $logo -PathType Leaf)) { throw 'Missing original crs-logo.png. Upload the approved unchanged file to the repository root.' }
if ((Get-FileHash -LiteralPath $logo -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedLogoHash) { throw 'Approved logo integrity check failed; do not modify or re-encode crs-logo.png.' }
python -m pip install -r requirements.txt 'pyinstaller>=6.11,<7' 'Pillow>=10,<13'
if ($LASTEXITCODE -ne 0) { throw 'Dependency installation failed' }

$iconDir = Join-Path $PSScriptRoot 'build/branding'
New-Item -ItemType Directory -Force -Path $iconDir | Out-Null
$icon = Join-Path $iconDir 'OpenCRS.ico'
python -c "from PIL import Image; import sys; im = Image.open(sys.argv[1]).convert('RGBA'); im.thumbnail((256,256), Image.Resampling.LANCZOS); canvas = Image.new('RGBA',(256,256)); canvas.paste(im,((256-im.width)//2,(256-im.height)//2)); canvas.save(sys.argv[2], sizes=[(16,16),(24,24),(32,32),(48,48),(64,64),(128,128),(256,256)])" $logo $icon
if ($LASTEXITCODE -ne 0) { throw 'Icon conversion failed' }
python -m PyInstaller --icon "$icon" --noconfirm --clean --onedir --console --name OpenCRS --hidden-import data.sidebar_sov --collect-all Crypto windows_player.py
if ($LASTEXITCODE -ne 0) { throw 'PyInstaller failed' }
$out = Join-Path $PSScriptRoot 'dist/OpenCRS'
# Include only project-owned, Git-tracked runtime resources; never copy assets/mix.
git ls-files -- data config campaigns | ForEach-Object {
    $file = $_
    if ($file -match '\.(mix|mmx|yro|shp|vxl|hva|tmp|pal|bag|idx|wav|ogg|pcx)$') { return }
    if (-not (Test-Path -LiteralPath $file -PathType Leaf)) { return }
    $target = Join-Path $out $file
    New-Item -ItemType Directory -Force -Path (Split-Path $target) | Out-Null
    Copy-Item -LiteralPath $file -Destination $target
}
New-Item -ItemType Directory -Force -Path (Join-Path $out 'assets/mix') | Out-Null
Copy-Item LICENSE, README.md -Destination $out
Copy-Item (Join-Path $PSScriptRoot 'engine/rendering/ordered_native.dll') -Destination $out
Copy-Item -LiteralPath $logo -Destination (Join-Path $out 'crs-logo.png')
Copy-Item -LiteralPath $icon -Destination (Join-Path $out 'OpenCRS.ico')
if ((Get-FileHash -LiteralPath (Join-Path $out 'crs-logo.png') -Algorithm SHA256).Hash.ToLowerInvariant() -ne $expectedLogoHash) { throw 'Packaged logo integrity check failed' }
@'
OpenCRS RB14-V.72 Alpha - Windows x64 portable player

1. Extract the entire ZIP into a writable folder.
2. Copy your legally acquired ra2.mix, language.mix and multi.mix into assets/mix.
3. Double-click OpenCRS.exe. Keep the _internal, data and ordered_native.dll
   files/folders alongside the executable. Alternatively select your installed
   game directory when prompted, or choose No to try the built-in prototype.
4. Select Skirmish in the game menu and start a match.

No additional installation required. Original proprietary game files are not
included. This is an unsigned early Alpha; download only from our official page.
If startup fails, check OpenCRS-error.log if present.
Ordered RLE is the default renderer, now with native C acceleration.
'@ | Set-Content -Encoding utf8 (Join-Path $out 'START-HERE.txt')
# Keep a text marker so ZIP archives preserve the optional assets folder.
'Place only your own legally acquired game archives here, or select the installation at startup.' | Set-Content -Encoding utf8 (Join-Path $out 'assets/mix/README.txt')
Write-Host "Player build: $out"
