# Diskless ARM64 test. No ADB, fastboot, physical USB or virtual disk.
$ErrorActionPreference = 'Stop'
$inputs = Join-Path $PSScriptRoot '..\..\tools\arm64-lab\inputs'
Push-Location -LiteralPath $PSScriptRoot
try {
    python.exe -I board.py
    if ($LASTEXITCODE -ne 0) { throw 'Board validation failed' }
    $built = Join-Path $PSScriptRoot '..\artifacts\vendor-5.10.168-f40cfg-20261224\Image'
    $mainline = Join-Path $PSScriptRoot '..\artifacts\mainline-6.18.0-qemu-baseline-20261224\Image'
    $rmxMainline = Join-Path $PSScriptRoot '..\artifacts\mainline-6.18.0-rmx-headless-config-20261224\Image'
    $rmxUsb = Join-Path $PSScriptRoot '..\artifacts\mainline-6.18.0-rmx-usb-config-20261225\Image'
    python.exe -I build.py (Join-Path $inputs 'boot.img') $inputs --built-image $built --mainline-image $mainline --rmx-mainline-image $rmxMainline --rmx-usb-image $rmxUsb
    if ($LASTEXITCODE -ne 0) { throw 'Initramfs build failed' }
    python.exe -E -s test_boot.py
    if ($LASTEXITCODE -ne 0) { throw 'Boot test failed. Check out/*.log and out/*.json' }
}
finally {
    Pop-Location
}
