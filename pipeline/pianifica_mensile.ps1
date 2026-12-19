# Mette il rinnovo mensile nell'Utilità di pianificazione di Windows.
#
# Il 5 di ogni mese alle 18:00 parte `rinnovo_mensile.ps1`. Se il computer quel giorno è spento,
# Windows lo fa partire al primo avvio utile (StartWhenAvailable); e se il computer non lo fa
# proprio, il 6 alle 6:00 italiane il controllo automatico su GitHub guarda se il mese è
# pubblicato e, se manca, apre una segnalazione.
#
# Uso (dalla cartella dello script, dentro PowerShell):
#     .\pianifica_mensile.ps1              registra l'attività
#     .\pianifica_mensile.ps1 -Guarda      mostra com'è registrata e quando parte
#     .\pianifica_mensile.ps1 -Togli       cancella la registrazione
#
# Se il comando `powershell` non viene trovato (succede: la cartella di Windows PowerShell può non
# essere nel PATH) non serve chiamarlo: si è già dentro PowerShell, e si lancia lo script e basta.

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

# l'eseguibile si indica con il percorso completo: su questa macchina la cartella di PowerShell
# non è nel PATH, e un'attività che dice solo «powershell.exe» rischia di non partire
$shell = Join-Path $env:SystemRoot "System32\WindowsPowerShell\v1.0\powershell.exe"
if (-not (Test-Path $shell)) { $shell = "powershell.exe" }

if ($Togli) {
    & schtasks /Delete /TN $Nome /F | Out-Null
    Write-Host "registrazione tolta: $Nome"
    exit 0
}

if ($Guarda) {
    $t = Get-ScheduledTask -TaskName $Nome -ErrorAction SilentlyContinue
    if (-not $t) {
        Write-Host "non è registrata nessuna attività «$Nome»"
        exit 0
    }
    $info = $t | Get-ScheduledTaskInfo
    Write-Host "attività: $($t.TaskName)   stato: $($t.State)"
    Write-Host "  azione:   $($t.Actions[0].Execute) $($t.Actions[0].Arguments)"
    # il giorno del mese si legge dal trigger: l'oggetto CIM non lo espone per il mensile
    $giorno = $Giorno
    try {
        $xml = [xml](Export-ScheduledTask -TaskName $Nome)
        $letto = $xml.Task.Triggers.CalendarTrigger.ScheduleByMonth.DaysOfMonth.Day
        if ($letto) { $giorno = ($letto -join ", ") }
    } catch { }
    Write-Host "  quando:   il giorno $giorno di ogni mese, alle $($t.Triggers[0].StartBoundary.Substring(11,5))"
    Write-Host "  prossima: $($info.NextRunTime.ToString('dd/MM/yyyy HH:mm'))"
    Write-Host "  se il PC è spento parte al primo avvio utile: $($t.Settings.StartWhenAvailable)"
    Write-Host "  limite di esecuzione: $($t.Settings.ExecutionTimeLimit)"
    exit 0
}

# Il trigger mensile si crea con schtasks: la classe CIM MSFT_TaskMonthlyTrigger su questa build
# rifiuta i parametri (MonthOfYear vuole una maschera di bit, DaysOfMonth un valore solo) e la
# registrazione non passa. schtasks fa la stessa cosa e non sbaglia.
$azione = "`"$shell`" -NoProfile -ExecutionPolicy Bypass -File `"$script`""
& schtasks /Create /TN $Nome /TR $azione /SC MONTHLY /D $Giorno /ST $Ora /F | Out-Null
if ($LASTEXITCODE -ne 0) {
    Write-Host "non sono riuscito a registrare l'attività"
    exit 1
}

# e poi le due impostazioni che schtasks non ha: se il computer era spento riparte al primo avvio
# utile, e ha sei ore di tempo per finire
$impostazioni = New-ScheduledTaskSettingsSet -StartWhenAvailable `
    -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries `
    -ExecutionTimeLimit (New-TimeSpan -Hours 6)
Set-ScheduledTask -TaskName $Nome -Settings $impostazioni | Out-Null

$t = Get-ScheduledTask -TaskName $Nome
$info = $t | Get-ScheduledTaskInfo
Write-Host "registrata: $Nome"
Write-Host "  quando:   il giorno $Giorno di ogni mese alle $Ora"
Write-Host "  prossima: $($info.NextRunTime.ToString('dd/MM/yyyy HH:mm'))"
Write-Host "  azione:   $azione"
Write-Host "  registro: $(Join-Path $PSScriptRoot 'logs')"
Write-Host ""
Write-Host "Prova a vuoto, per vedere che cosa farebbe: .\rinnovo_mensile.ps1 -SoloProva"
