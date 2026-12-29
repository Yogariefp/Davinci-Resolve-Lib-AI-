# Runs inside ZothLibrarySetup.exe (made by tools/make_exe.py), and as the uninstaller from Windows Settings > Apps.
# ZOTH_SETUP_QUIET=1: no messages, and the app isn't opened afterwards.
param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$dir = Join-Path $env:LOCALAPPDATA 'Programs\Zoth Library'
$exe = Join-Path $dir 'Zoth Library.exe'
$key = 'HKCU:\Software\Microsoft\Windows\CurrentVersion\Uninstall\ZothLibrary'
$quiet = $env:ZOTH_SETUP_QUIET -eq '1'
$fusion = Join-Path $env:APPDATA 'Blackmagic Design\DaVinci Resolve\Support\Fusion'
$presets = Join-Path $fusion 'Templates\ZothMotion.drfx'
# The menu script of older versions, removed when updating
$menu = Join-Path $fusion 'Scripts\Utility\Zoth Library.lua'
$link = Join-Path ([Environment]::GetFolderPath('Programs')) 'Zoth Library.lnk'
# resolve and install.ps1 are only here to clean up after older versions
$parts = 'Zoth Library.exe', '_internal', 'dist', 'previews', 'sfx', 'resolve', 'install.ps1', 'setup.ps1'

function Show-Note($text, $icon) {
    if ($quiet) { Write-Output $text; return }
    Add-Type -AssemblyName System.Windows.Forms
    [void][Windows.Forms.MessageBox]::Show($text, 'Zoth Library', 'OK', $icon)
}
function Close-App {
    $running = @(Get-Process | Where-Object { $_.Path -eq $exe })
    $running | ForEach-Object { [void]$_.CloseMainWindow() }
    $running | ForEach-Object { if (-not $_.WaitForExit(8000)) { throw 'Close Zoth Library first, then try again.' } }
}
# Only this program's own files; anything else someone put in the folder stays.
function Remove-Parts { foreach ($p in $parts) { $f = Join-Path $dir $p; if (Test-Path $f) { Remove-Item $f -Recurse -Force } } }

try {
    Close-App
    if ($Uninstall) {
        Set-Location $env:TEMP
        $presets, $menu, $link | Where-Object { Test-Path $_ } | Remove-Item -Force
        Remove-Parts
        if (-not (Get-ChildItem $dir -Force)) { Remove-Item $dir }
        if (Test-Path $key) { Remove-Item $key }
        Show-Note 'Zoth Library was removed. Your folder list and your own files were kept.' 'Information'
        exit 0
    }
    New-Item -ItemType Directory -Force $dir | Out-Null
    Remove-Parts
    Add-Type -AssemblyName System.IO.Compression.FileSystem
    [IO.Compression.ZipFile]::ExtractToDirectory((Join-Path $PSScriptRoot 'payload.zip'), $dir)
    # Presets for Resolve
    New-Item -ItemType Directory -Force (Split-Path $presets) | Out-Null
    $bundle = Join-Path $dir 'dist\ZothMotion.drfx'
    if (-not (Test-Path $presets) -or (Get-FileHash $bundle).Hash -ne (Get-FileHash $presets).Hash) { Copy-Item $bundle $presets -Force }
    if (Test-Path $menu) { Remove-Item $menu -Force }
    # Start menu entry with a hotkey, so the library opens from anywhere, Resolve included
    $lnk = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
    $lnk.TargetPath = $exe; $lnk.WorkingDirectory = $dir; $lnk.Hotkey = 'CTRL+ALT+SHIFT+Z'; $lnk.Save()
    New-Item $key -Force | Out-Null
    $remove = 'powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File "{0}" -Uninstall' -f (Join-Path $dir 'setup.ps1')
    @{ DisplayName = 'Zoth Library'; Publisher = 'Yogazoth'; DisplayIcon = $exe; InstallLocation = $dir; UninstallString = $remove }.GetEnumerator() |
        ForEach-Object { Set-ItemProperty $key $_.Key $_.Value }
    'NoModify', 'NoRepair' | ForEach-Object { Set-ItemProperty $key $_ 1 -Type DWord }
    if (-not $quiet) { Start-Process $exe }
    Show-Note "Installed. Open it from the Start menu or with Ctrl+Alt+Shift+Z.`n`nIf Resolve is open, save your project and restart it to see the presets." 'Information'
} catch { Show-Note "Setup didn't finish: $($_.Exception.Message)" 'Error'; exit 1 }
