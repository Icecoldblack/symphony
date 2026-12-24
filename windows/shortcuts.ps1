# Setup runs this to put "Hey Symphony" on the desktop, and to refresh it in the Startup folder if she is there.
$app = $PSScriptRoot
$system = Join-Path $env:SystemRoot 'System32'
$shell = New-Object -ComObject WScript.Shell

foreach ($place in 'Desktop', 'Startup') {
    $folder = [Environment]::GetFolderPath($place)
    $link = Join-Path $folder 'Hey Symphony.lnk'
    # Older versions used a .bat file here, which flashed a black window
    $old = 'Hey-Symphony.bat', 'Hey-Jarvis.bat' | ForEach-Object { Join-Path $folder $_ } | Where-Object { Test-Path $_ }
    if ($place -eq 'Startup' -and -not $old -and -not (Test-Path $link)) { continue }

    $s = $shell.CreateShortcut($link)
    if ((Test-Path (Join-Path $system 'wscript.exe')) -and (Test-Path (Join-Path $system 'vbscript.dll'))) {
        $s.TargetPath = Join-Path $system 'wscript.exe'
        $s.Arguments = '"' + (Join-Path $app 'Hey-Symphony.vbs') + '"'
    } else {
        # Newer Windows can come without VBScript. Then start it minimized instead.
        $s.TargetPath = Join-Path $app 'Hey-Symphony.bat'
        $s.WindowStyle = 7
    }
    $s.WorkingDirectory = $app
    $s.IconLocation = (Join-Path $system 'SndVol.exe') + ',0'
    $s.Description = 'Start or restart Symphony'
    $s.Save()
    if (Test-Path $link) { $old | Remove-Item }
    Write-Host " Updated Hey Symphony in your $place folder."
}
