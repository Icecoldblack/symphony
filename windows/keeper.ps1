# Keeps Symphony running like any other background app. Started hidden by Hey-Symphony.bat.
# It starts her, waits, and starts her again if she ever stops without being told to,
# for example when Linux restarts or something crashes.

$TurnedOff = 77  # run.sh ends with this when you turn her off or a newer copy takes over
$wait = 10

while ($true) {
    $started = Get-Date
    $options = "$env:SYMPHONY_DISTRO --cd ~ -e bash .symphony/run.sh".Trim()
    try {
        $p = Start-Process wsl.exe -WindowStyle Hidden -PassThru -ArgumentList $options
        $null = $p.Handle  # without this, Windows PowerShell forgets the exit code
        $p.WaitForExit()
        if ($p.ExitCode -eq $TurnedOff) { exit }
    } catch { }

    # If she keeps failing right away, wait longer each time, up to 5 minutes
    if (((Get-Date) - $started).TotalSeconds -gt 120) { $wait = 10 } else { $wait = [Math]::Min($wait * 2, 300) }
    Start-Sleep -Seconds $wait
}
