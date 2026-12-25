# Local ARM64 validation. The only disks the guests can open are project-owned image files.
$ErrorActionPreference = 'Stop'
function Invoke-RmxLabCheck {
    param([string]$Script, [string[]]$Options = @())
    python.exe -E -s -B -u $Script @Options
    if ($LASTEXITCODE -ne 0) { throw "RMX3560 check failed in $Script $Options" }
}

Push-Location -LiteralPath $PSScriptRoot
try {
    Invoke-RmxLabCheck 'board.py'
    Invoke-RmxLabCheck '../scripts/verify_android_return.py'
    Invoke-RmxLabCheck '../scripts/verify_mainline_dtb.py'
    Invoke-RmxLabCheck 'thermal_board.py'
    Invoke-RmxLabCheck 'verify_thermal.py'
    Invoke-RmxLabCheck 'verify_connectivity.py'
    Invoke-RmxLabCheck 'test_thermal.py'
    Invoke-RmxLabCheck 'qemu_thermal.py' @('--control')
    Invoke-RmxLabCheck 'qemu_thermal.py'
    Invoke-RmxLabCheck 'qemu_thermal.py' @('--pmic')
    Invoke-RmxLabCheck 'qemu_thermal.py' @('--timeout')
    Invoke-RmxLabCheck 'debian_server.py' @('--usb')
    Write-Output 'PASS. Local evidence and QEMU integration only. No handset operation.'
}
finally {
    Pop-Location
}
