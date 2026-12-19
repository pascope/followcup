# Rinnovo mensile dei dati: fonti -> indici -> numeri -> bollettino -> commit.
#
# È il «primo turno» del rinnovo: il 5 di ogni mese alle 18:00, sul computer, con l'Utilità di
# pianificazione (vedi pianifica_mensile.ps1). Se il computer non lo fa, il 6 lo fa il controllo
# automatico in cloud (.github/workflows/rinnovo-mensile.yml): chi arriva primo lo fa, l'altro lo
# salta — perché il segnale che il lavoro è fatto è il mese pubblicato in questo repository.
#
# Ogni passo scrive nel registro del mese: logs\AAAAMM.log. Se un passo fallisce si ferma lì: un
# bollettino fatto su dati a metà non si pubblica.
#
# Uso:  powershell -File rinnovo_mensile.ps1            (tutto)
#       powershell -File rinnovo_mensile.ps1 -SoloProva (mostra che cosa farebbe, senza fare nulla)
#       powershell -File rinnovo_mensile.ps1 -Mese 2026-12   (per un mese preciso)

param(
    [switch]$SoloProva,
    [string]$Mese = (Get-Date -Format "yyyy-MM")
)

$ErrorActionPreference = "Stop"
$radice = $PSScriptRoot
$registri = Join-Path $radice "logs"
if (-not (Test-Path $registri)) { New-Item -ItemType Directory -Path $registri | Out-Null }
$log = Join-Path $registri "$Mese.log"

function Scrivi([string]$testo) {
    $riga = "[{0}] {1}" -f (Get-Date -Format "yyyy-MM-dd HH:mm:ss"), $testo
    Write-Host $riga
    Add-Content -Path $log -Value $riga -Encoding UTF8
}

function Esegui([string]$titolo, [string[]]$argomenti) {
    Scrivi "== $titolo"
    if ($SoloProva) {
        Scrivi ("   (prova) python $($argomenti -join ' ')")
        return $true
    }
    $uscita = & python @argomenti 2>&1 | ForEach-Object { "$_" }
    $uscita | ForEach-Object { Add-Content -Path $log -Value "   $_" -Encoding UTF8 }
    if ($LASTEXITCODE -ne 0) {
        Scrivi "   FALLITO (codice $LASTEXITCODE): il rinnovo si ferma qui"
        foreach ($riga in $uscita | Select-Object -Last 8) { Write-Host "   $riga" }
        return $false
    }
    return $true
}

Set-Location $radice
Scrivi "RINNOVO MENSILE — mese $Mese"

# 1. le fonti: si chiede al server se sono cambiate, si riscarica solo quello che è cambiato
if (-not (Esegui "fonti (rinnovo)" @("scarica_tutte.py", "--rinnovo"))) { exit 1 }

# 2. indici: il ponte CUP->CIG se manca; l'archivio dei bandi se sono arrivati CIG nuovi
$novita = Join-Path $radice "fonti\novita.json"
$cigNuovi = $false
if (Test-Path $novita) {
    $letto = Get-Content $novita -Raw -Encoding UTF8 | ConvertFrom-Json
    $cigNuovi = @($letto.cambiate | Where-Object { $_.chiave -like "anac_cig_*" }).Count -gt 0
}
if (-not (Esegui "indice CUP->CIG" @("costruisci_indici.py", "--cosa", "cup_cig"))) { exit 1 }
if ($cigNuovi) {
    if (-not (Esegui "archivio dei bandi (ci sono CIG nuovi)" @("costruisci_indici.py", "--cosa", "gare", "--forza"))) { exit 1 }
} else {
    Scrivi "== archivio dei bandi: nessun CIG nuovo, non si ricostruisce"
}

# 3. il ciclo: sentinelle, numeri del mese, flussi, segnali, aste, mappa, controlli e bollettino
if (-not (Esegui "sentinelle" @("ciclo_mensile.py", "--sentinelle", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "istantanea" @("ciclo_mensile.py", "--istantanea", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "flussi" @("flussi.py", "--mesi", "12", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "segnali incrociati" @("segnali.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "aste mese per mese" @("aste.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "mappa delle fonti" @("mappa_fonti.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "validatori e bollettino" @("ciclo_mensile.py", "--bollettino", "--mese", $Mese))) { exit 1 }

# 4. si mette da parte: il repository privato ha il gancio che rifà la suite dei test
if (-not $SoloProva) {
    Scrivi "== commit nel repository privato"
    $repo = Split-Path $radice -Parent
    & git -C $repo add PIPELINE 2>&1 | Out-Null
    $cambiato = & git -C $repo status --porcelain PIPELINE
    if ($cambiato) {
        & git -C $repo commit -q -m "Rinnovo mensile $Mese" 2>&1 | ForEach-Object { Add-Content $log "$_" -Encoding UTF8 }
        Scrivi "   commit fatto"
    } else {
        Scrivi "   niente di nuovo da committare"
    }

    # 5. si pubblica nel repository pubblico. Serve anche come segnale: il controllo automatico su
    #    GitHub guarda se il mese è già lì e, se c'è, non rifà niente. Se questo passo non riesce
    #    (per esempio perché git non ha le credenziali) il rinnovo in cloud rifà il mese da capo.
    #    In un clone singolo la cartella `followcup` non c'è e questo passo si salta da solo.
    Scrivi "== pubblicazione nel repository pubblico"
    $pubblico = Join-Path $repo "followcup"
    if (-not (Test-Path $pubblico)) {
        Scrivi "   non c'è la cartella ${pubblico}: salto la pubblicazione (in un clone singolo è normale)"
    } elseif (-not (Esegui "copia in followcup/pipeline" @("_pubblica_pipeline.py"))) {
        Scrivi "   pubblicazione non riuscita: il mese lo rifarà il controllo automatico su GitHub"
    } else {
        & git -C $pubblico add -A 2>&1 | Out-Null
        $daPub = & git -C $pubblico status --porcelain
        if ($daPub) {
            & git -C $pubblico commit -q -m "Rinnovo mensile $Mese" 2>&1 | ForEach-Object { Add-Content $log "$_" -Encoding UTF8 }
            $spinto = & git -C $pubblico push origin main 2>&1 | ForEach-Object { "$_" }
            $spinto | ForEach-Object { Add-Content -Path $log -Value "   $_" -Encoding UTF8 }
            if ($LASTEXITCODE -eq 0) { Scrivi "   pubblicato su GitHub" }
            else { Scrivi "   push non riuscito: il mese lo rifarà il controllo automatico su GitHub" }
        } else {
            Scrivi "   niente di nuovo da pubblicare"
        }
    }
}

if ($SoloProva) {
    Scrivi "   (prova) commit nel repository privato, _pubblica_pipeline.py, commit e push in quello pubblico"
}

Scrivi "RINNOVO FINITO — registro in $log"
exit 0

