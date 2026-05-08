<#
.SYNOPSIS
    Create or remove Windows Scheduled Tasks for the Cloud Automation Toolkit.
    Reads tasks from config.yaml.
#>

param(
    [ValidateSet("install", "remove", "list")]
    [string]$Action = "install",
    [string]$TaskName = "",  # Optional specific task name to remove
    [string]$ProjectRoot = (Split-Path -Parent $PSScriptRoot),
    [string]$PythonPath  = "python"
)

if ($PythonPath -eq "python") {
    $allPythons = Get-Command python -All -ErrorAction SilentlyContinue
    foreach ($py in $allPythons) {
        try {
            $testRun = & $py.Source --version 2>&1
            if ($testRun -match "Python") {
                $PythonPath = $py.Source
                Write-Host "[DEBUG] Found working python: $PythonPath"
                break
            }
        } catch {
            Write-Host "[DEBUG] Skipping broken python: $($py.Source)" -ForegroundColor DarkGray
        }
    }
}

$ConfigPath = Join-Path $ProjectRoot "config.yaml"
$Script     = Join-Path $ProjectRoot "scripts\aws_automation.py"
$TaskPrefix = "CloudAutomation"


if ($Action -eq "install") {
    Write-Host "[DEBUG] Fetching tasks from config..."
    $Entries = & $PythonPath "$Script" --config "$ConfigPath" --get-win-tasks
    
    if (-not $Entries) {
        Write-Host "No enabled schedules found in $ConfigPath."
        return
    }

    # Split entries by newline to handle cases where they come back as a single string
    $TaskList = $Entries -split "`r?`n" | Where-Object { $_.Trim() -ne "" }
    Write-Host "[DEBUG] Processing $($TaskList.Count) task(s)..."

    foreach ($line in $TaskList) {
        Write-Host "[DEBUG] Parsing line: $line"
        
        $parts = $line.Split("|")
        if ($parts.Count -lt 4) {
            Write-Host "[!] Skipping invalid line: $line" -ForegroundColor Yellow
            continue
        }

        $name = $parts[0].Trim()
        $sched = $parts[1].Trim()
        $cmdArgs = $parts[2].Trim()
        $intervalSec = [int]($parts[3].Trim())
        $onceFlag = if ($parts.Count -ge 5) { [int]($parts[4].Trim()) } else { 0 }

        $extraArgs = ""
        if ($onceFlag -eq 1) {
            $extraArgs = "--task-name `"$name`" "
        }

        $fullArgs = "`"$Script`" --config `"$ConfigPath`" $extraArgs-y $cmdArgs"
        $act = New-ScheduledTaskAction -Execute $PythonPath -Argument $fullArgs -WorkingDirectory $ProjectRoot
        $principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -RunLevel Limited
        $settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -StartWhenAvailable

        if ($sched.StartsWith("every ")) {
            $raw = $sched.Replace("every ", "")
            if ($raw.EndsWith("s")) {
                $interval = New-TimeSpan -Seconds ($raw.Replace("s", ""))
            } elseif ($raw.EndsWith("m")) {
                $interval = New-TimeSpan -Minutes ($raw.Replace("m", ""))
            } elseif ($raw.EndsWith("h")) {
                $interval = New-TimeSpan -Hours ($raw.Replace("h", ""))
            }
            $trigger = New-ScheduledTaskTrigger -Once -At (Get-Date) -RepetitionInterval $interval
            Write-Host "[+] Configuring INTERVAL task: ${TaskPrefix}_${name} (Every $raw)"
        } else {
            # Standard: Parse Cron-ish hours (e.g. "0 22 * * *")
            $timeParts = $sched.Split(" ")
            $min = $timeParts[0]
            $hour = $timeParts[1]
            
            # Handle wildcards (*) by defaulting to 0 for Task Scheduler
            if ($min -eq "*") { $min = "0" }
            if ($hour -eq "*") { $hour = "0" }
            
            # For "once" tasks in cron format, we use a -Once trigger instead of -Daily
            if ($onceFlag -eq 1) {
                $trigger = New-ScheduledTaskTrigger -Once -At "${hour}:${min}"
                Write-Host "[+] Configuring ONE-TIME task: ${TaskPrefix}_${name} (At ${hour}:${min})"
            } else {
                $trigger = New-ScheduledTaskTrigger -Daily -At "${hour}:${min}"
                Write-Host "[+] Configuring standard task: ${TaskPrefix}_${name} (Daily at ${hour}:${min})"
            }
        }
        
        try {
            Register-ScheduledTask -TaskName "${TaskPrefix}_${name}" -Action $act -Trigger $trigger `
                -Principal $principal -Settings $settings -Description "Cloud Automation Task: $name" -Force -ErrorAction Stop | Out-Null
            Write-Host "    Successfully registered."
        } catch {
            Write-Host "[!] Failed to create task ${name}: $($_.Exception.Message)" -ForegroundColor Red
        }
    }
}
elseif ($Action -eq "remove") {
    if ($TaskName) {
        # Remove a specific task
        $Target = "${TaskPrefix}_$TaskName"
        try {
            Unregister-ScheduledTask -TaskName $Target -Confirm:$false -ErrorAction Stop
            Write-Host "[-] Removed task: $Target"
        } catch {
            Write-Host "[!] Task not found: $Target" -ForegroundColor Yellow
        }
    } else {
        # Remove all CloudAutomation tasks
        $tasksToRemove = Get-ScheduledTask | Where-Object { $_.TaskName -like "${TaskPrefix}*" }
        if ($tasksToRemove) {
            $tasksToRemove | ForEach-Object {
                Unregister-ScheduledTask -TaskName $_.TaskName -Confirm:$false
                Write-Host "[-] Removed task: $($_.TaskName)"
            }
        } else {
            Write-Host "No tasks found to remove." -ForegroundColor Yellow
        }
    }
}
elseif ($Action -eq "list") {
    $tasks = Get-ScheduledTask | Where-Object { $_.TaskName -like "${TaskPrefix}*" }
    if ($tasks) {
        $tasks | Select-Object @{N="TaskName"; E={$_.TaskName.Replace("${TaskPrefix}_", "")}}, State, @{N="Interval"; E={$_.Triggers[0].Repetition.Interval}} |
            Format-Table -AutoSize
    } else {
        Write-Host "No scheduled tasks found with prefix '${TaskPrefix}'." -ForegroundColor Yellow
    }
}


