#requires -Version 7.6.6
param(
    [string]$InstallRoot = '',
    [ValidateSet('stable', 'testing')]
    [string]$Channel = 'stable',
    [switch]$NoLaunch,
    [switch]$SkipGuidedSetup,
    [switch]$AutoOpen,
    [switch]$AllUsers,
    [switch]$DesktopShortcut
)

$ErrorActionPreference = 'Stop'

if ($Channel -ne 'stable') { throw 'Testing builds run from a checkout.' }
$manifest = Invoke-RestMethod -Uri 'https://raw.githubusercontent.com/RandomDevelopment/gpu-tester-releases/main/installer/update-stable.json'
$version = $manifest.version
$url = "https://github.com/RandomDevelopment/gpu-tester-releases/releases/download/v$version/RDGpuTester-$version-stable-Setup.exe"
if ($version -isnot [string] -or $version -cnotmatch '\A(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\.(0|[1-9][0-9]*)\z' -or
    $manifest.channel -cne 'stable' -or $manifest.payloadType -cne 'installer-exe' -or
    $manifest.releaseRef -cne "v$version" -or $manifest.installerUrl -isnot [string] -or $manifest.installerUrl -cne $url -or
    $manifest.installerSha256 -isnot [string] -or $manifest.installerSha256 -notmatch '\A[0-9a-fA-F]{64}\z') {
    throw 'Expected a versioned GitHub Setup download with a SHA-256.'
}

$tempPath = Join-Path ([IO.Path]::GetTempPath()) ("rdgpu-$([guid]::NewGuid().ToString('N')).exe")
try {
    Invoke-WebRequest -Uri $url -OutFile $tempPath
    if ((Get-FileHash -LiteralPath $tempPath -Algorithm SHA256).Hash -ne $manifest.installerSha256) {
        throw 'Setup hash mismatch. Nothing was installed.'
    }

    $argumentList = @('/NORESTART')
    if ($SkipGuidedSetup) {
        $argumentList += @('/VERYSILENT', '/SUPPRESSMSGBOXES')
    }

    if ($AllUsers) {
        $argumentList += '/ALLUSERS'
    }
    else {
        $argumentList += '/CURRENTUSER'
    }

    $tasks = @()
    if ($DesktopShortcut) {
        $tasks += 'desktopicon'
    }
    if ($AutoOpen -or -not $NoLaunch) {
        $tasks += 'launchapp'
    }
    if ($tasks.Count -gt 0) {
        $argumentList += ("/TASKS=""{0}""" -f ($tasks -join ','))
    }

    $installer = Start-Process -FilePath $tempPath -ArgumentList $argumentList -PassThru
    $installer.WaitForExit()
    if ($installer.ExitCode -ne 0) { throw "Setup exited with code $($installer.ExitCode)." }
}
finally {
    if (Test-Path -LiteralPath $tempPath) { Remove-Item -LiteralPath $tempPath -Force }
}
