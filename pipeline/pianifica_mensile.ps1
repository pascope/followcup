# Mette il rinnovo mensile nell'Utilità di pianificazione di Windows.
#
# Il 5 di ogni mese alle 18:00 parte `rinnovo_mensile.ps1`. Se il computer quel giorno è spento,
# Windows lo fa partire al primo avvio utile (StartWhenAvailable); e se il computer non lo fa
# proprio, il 6 alle 6:00 italiane lo fa il controllo automatico su GitHub, che guarda se il mese
# è già pubblicato e altrimenti lo rifà in cloud. In tutti e due i casi il risultato arriva come
# pull request da guardare e approvare.
#
# Uso:  powershell -File pianifica_mensile.ps1              (registra)
#       powershell -File pianifica_mensile.ps1 -Togli       (cancella la registrazione)
#       powershell -File pianifica_mensile.ps1 -Guarda      (mostra com'è registrata)

param(
    [switch]$Togli,
    [switch]$Guarda,
    [int]$Giorno = 5,
    [string]$Ora = "18:00",
    [string]$Nome = "CUP - rinnovo mensile dei dati"
)

$ErrorActionPreference = "Stop"
$script = Join-Path $PSScriptRoot "rinnovo_mensile.ps1"

if (-not (Test-Path $script)) {
    Write-Host "manca $script"
    exit 1
}

if ($Togli) {
    Unregister-ScheduledTask -TaskName $Nome -Confirm:$false
    Write-Host "registrazione tolta: $Nome"
    exit 0
}

if ($Guarda) {
    $t = Get-ScheduledTask -TaskName $Nome -ErrorAction SilentlyContinue
    if (-not $t) { Write-Host "non è registrata nessuna attività «$Nome»"; exit 0 }
    $t | Format-List TaskName, State, @{n = "Azione"; e = { $_.Actions.Execute + " " + $_.Actions.Arguments } }
    $t | Get-ScheduledTaskInfo | Format-List LastRunTime, NextRunTime, LastTaskResult
    exit 0
}

$azione = New-ScheduledTaskAction -Execute "powershell.exe" `
    -Argument "-NoProfile -ExecutionPolicy Bypass -File `"$script`"" `
    -WorkingDirectory $PSScriptRoot

# trigger mensile: il giorno indicato, tutti i mesi, all'ora indicata
$classe = Get-CimClass -ClassName MSFT_TaskMonthlyTrigger -Namespace Root/Microsoft/Windows/TaskScheduler
$quando = New-CimInstance -CimClass $classe -ClientOnly -Property @{
    StartBoundary = (Get-Date -Format "yyyy-MM-dd") + "T" + $Ora + ":00"
    DaysOfMonth   = [uint32[]]@([uint32]$Giorno)
    MonthsOfYear  = [uint16[]]@(1..12)
    Enabled       = $true
    RandomDelay   = "PT15M"
}

$impostazioni = New-ScheduledTaskSettingsSet -StartWhenAvailable `
    -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 6)

Register-ScheduledTask -TaskName $Nome -Action $azione -Trigger $quando `
    -Settings $impostazioni -Description "Rinnova le fonti, rifà i numeri del mese e il bollettino CUP" `
    -Force | Out-Null

Write-Host "registrata: $Nome"
Write-Host "  quando: il giorno $Giorno di ogni mese alle $Ora (+ fino a 15 minuti di attesa a caso)"
Write-Host "          se il computer è spento, parte al primo avvio utile"
Write-Host "  cosa:   powershell -File `"$script`""
Write-Host "  registro: $(Join-Path $PSScriptRoot 'logs')"


