# Installs (or with -Uninstall, removes) the Zoth Motion bundle and the Zoth Library menu script for the current Windows user.
param([switch]$Uninstall)
$ErrorActionPreference = 'Stop'
$fusion = Join-Path $env:APPDATA 'Blackmagic Design\DaVinci Resolve\Support\Fusion'
$dir = Join-Path $fusion 'Templates'
$target = Join-Path $dir 'ZothMotion.drfx'
$menuDir = Join-Path $fusion 'Scripts\Utility'
$menu = Join-Path $menuDir 'Zoth Library.lua'
$link = Join-Path ([Environment]::GetFolderPath('Programs')) 'Zoth Library.lnk'
if ($Uninstall) {
    $found = @($target, $menu, $link) | Where-Object { Test-Path $_ }
    if ($found) { $found | Remove-Item; 'Removed. Restart Resolve.' } else { 'Not installed.' }
    return
}
New-Item -ItemType Directory -Force $dir, $menuDir | Out-Null
$source = Join-Path $PSScriptRoot 'dist\ZothMotion.drfx'
if (-not (Test-Path $target) -or (Get-FileHash $source).Hash -ne (Get-FileHash $target).Hash) { Copy-Item $source $target -Force }
Copy-Item (Join-Path $PSScriptRoot 'resolve\Zoth Library.lua') $menu -Force
# Start menu shortcut with a hotkey, so the library opens from anywhere, Resolve included. Run install.ps1 again if you move this folder.
$python = Join-Path $PSScriptRoot '.venv\Scripts\pythonw.exe'
$exe = Join-Path $PSScriptRoot 'Zoth Library.exe'
$lnk = (New-Object -ComObject WScript.Shell).CreateShortcut($link)
if (Test-Path $exe) { $lnk.TargetPath = $exe }
elseif (Test-Path $python) { $lnk.TargetPath = $python; $lnk.Arguments = '"' + (Join-Path $PSScriptRoot 'library\app.py') + '"' }
else { $lnk.TargetPath = Join-Path $PSScriptRoot 'Zoth Library.bat' }
$lnk.WorkingDirectory = $PSScriptRoot
$lnk.Hotkey = 'CTRL+ALT+SHIFT+Z'
$lnk.Save()
"Installed to $fusion. If this is the first install, save your project and restart Resolve."
"Open the library with Ctrl+Alt+Shift+Z or from the Start menu."
