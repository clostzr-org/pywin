#Requires -Version 5.1

# ==========================================
# Purge Google Applications for Windows
# ==========================================

# Verify Administrator privileges
$isAdmin = ([Security.Principal.WindowsPrincipal] `
    [Security.Principal.WindowsIdentity]::GetCurrent()
).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)

if (-not $isAdmin) {
    Write-Warning "Please run this script as Administrator."
    Pause
    exit
}

if (-not $isAdmin) {
    Write-Warning "Please run this script as Administrator."
    Pause
    exit
}

Write-Host ""
Write-Host "Scanning for Google applications..." -ForegroundColor Cyan

$uninstallPaths = @(
    "HKLM:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*"
    "HKLM:\SOFTWARE\WOW6432Node\Microsoft\Windows\CurrentVersion\Uninstall\*"
    "HKCU:\SOFTWARE\Microsoft\Windows\CurrentVersion\Uninstall\*"
)

$googleApps = foreach ($path in $uninstallPaths) {

    Get-ItemProperty $path -ErrorAction SilentlyContinue |
    Where-Object {

        $_.UninstallString -and
        (
            ($_.DisplayName -and $_.DisplayName -match 'Google') -or
            (
                $_.Publisher -and
                $_.Publisher -match 'Google|Google LLC|Google Inc'
            )
        )
    } |
    Select-Object @{
        Name = 'Application'
        Expression = { $_.DisplayName }
    }, @{
        Name = 'Publisher'
        Expression = { $_.Publisher }
    }, @{
        Name = 'UninstallString'
        Expression = { $_.UninstallString }
    }
}

if (-not $googleApps) {
    Write-Host ""
    Write-Host "No Google applications found." -ForegroundColor Yellow
    Pause
    exit
}

# Remove duplicates
$googleApps = $googleApps |
    Sort-Object Application -Unique

Write-Host ""
Write-Host "Found $($googleApps.Count) Google-related application(s)." -ForegroundColor Green

# GUI selection window
$selectedApps = $googleApps |
    Sort-Object Application |
    Out-GridView `
        -Title "Select Google Applications to Uninstall (Ctrl/Shift for Multi-Select)" `
        -PassThru

if (-not $selectedApps) {
    Write-Host ""
    Write-Host "No applications selected." -ForegroundColor Yellow
    Pause
    exit
}

Write-Host ""
Write-Host "Selected applications:" -ForegroundColor Cyan
Write-Host ""

$selectedApps |
    Select-Object Application, Publisher |
    Format-Table -AutoSize

$confirm = Read-Host "`nProceed with uninstall? (Y/N)"

if ($confirm -notmatch '^(Y|YES)$') {
    Write-Host ""
    Write-Host "Operation cancelled." -ForegroundColor Yellow
    exit
}

$success = 0
$failed = 0

foreach ($app in $selectedApps) {

    Write-Host ""
    Write-Host "========================================"
    Write-Host "Uninstalling: $($app.Application)"
    Write-Host "Publisher   : $($app.Publisher)"
    Write-Host "========================================"

    try {

        $cmd = $app.UninstallString.Trim()

        if ($cmd.StartsWith('"')) {

            $parts = $cmd -replace '^"([^"]+)"\s*(.*)$', '$1|$2'
            $exe, $args = $parts -split '\|', 2

            Start-Process `
                -FilePath $exe `
                -ArgumentList $args `
                -Verb RunAs `
                -Wait
        }
        else {

            Start-Process `
                -FilePath "cmd.exe" `
                -ArgumentList "/c $cmd" `
                -Verb RunAs `
                -Wait
        }

        Write-Host "Success" -ForegroundColor Green
        $success++
    }
    catch {

        Write-Warning "Failed to uninstall $($app.Application)"
        Write-Warning $_.Exception.Message

        $failed++
    }
}

Write-Host ""
Write-Host "========================================"
Write-Host "UNINSTALL SUMMARY"
Write-Host "========================================"
Write-Host "Successful : $success"
Write-Host "Failed     : $failed"

$cleanup = Read-Host "`nRemove leftover Google folders? (Y/N)"

if ($cleanup -match '^(Y|YES)$') {

    Write-Host ""
    Write-Host "Removing Google folders..." -ForegroundColor Cyan

    $folders = @(
        "$env:LOCALAPPDATA\Google",
        "$env:APPDATA\Google",
        "$env:ProgramFiles\Google",
        "${env:ProgramFiles(x86)}\Google"
    )

    foreach ($folder in $folders) {

        if (Test-Path $folder) {

            try {

                Remove-Item `
                    -Path $folder `
                    -Recurse `
                    -Force `
                    -ErrorAction Stop

                Write-Host "Removed: $folder" -ForegroundColor Green
            }
            catch {

                Write-Warning "Could not remove: $folder"
            }
        }
    }
}

Write-Host ""
Write-Host "Finished." -ForegroundColor Green
Pause