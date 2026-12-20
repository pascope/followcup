# Rinnovo mensile dei dati: fonti -> indici -> numeri -> bollettino -> pubblicazione.
#
# È **il** rinnovo: gira sul computer, il 5 di ogni mese alle 18:00, con l'Utilità di pianificazione
# (vedi pianifica_mensile.ps1). Non può girare in cloud: il 19/12/2026 si è provato e i server di
# ANAC rispondono 403 ai runner di GitHub (102 file su 105 irraggiungibili da lì, solo ISTAT
# scarica). Il controllo in cloud (.github/workflows/controllo-mensile.yml) perciò non rinnova:
# il 6 guarda se il mese è pubblicato e, se non lo è, apre una segnalazione.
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
    # uno script che non c'è si salta: in un repository senza i perimetri (quello pubblico) i passi
    # che li usano non esistono, e il rinnovo deve poter girare lo stesso
    $script = $argomenti[0]
    if (-not (Test-Path (Join-Path $radice $script))) {
        Scrivi "   ($script non c'è: salto questo passo)"
        return $true
    }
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
if (-not (Esegui "flussi" @("flussi.py", "--mesi", "12", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "mappa delle fonti" @("mappa_fonti.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "stato delle fonti" @("stato_fonti.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "qualita del dato ANAC" @("qualita_anac.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "PNRR per missione" @("pnrr_missioni.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "appalti comune per comune" @("appalti_comune.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "chi vince gli appalti" @("chi_vince.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "avanzamento e ritardi dei lavori" @("avanzamento.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "chi paga le opere" @("fonti_finanziamento.py", "--mese", $Mese))) { exit 1 }
if (-not (Esegui "il subappalto" @("subappalti.py", "--mese", $Mese))) { exit 1 }

# 4. si mette da parte: il repository privato ha il gancio che rifà la suite dei test
if (-not $SoloProva) {
    $repo = Split-Path $radice -Parent
    & git -C $repo add PIPELINE 2>&1 | Out-Null
    $cambiato = & git -C $repo status --porcelain PIPELINE
    if ($cambiato) {
        & git -C $repo commit -q -m "Rinnovo mensile $Mese" 2>&1 | ForEach-Object { Add-Content $log "$_" -Encoding UTF8 }
        Scrivi "   commit fatto"
    } else {
        Scrivi "   niente di nuovo da committare"
    }

    # 5. si pubblica nel repository pubblico: è anche il segnale che il mese è stato fatto (il
    #    controllo in cloud del 6 guarda se il mese è lì e, se manca, apre una segnalazione).
    #    In un clone singolo la cartella `followcup` non c'è e questo passo si salta da solo.
    Scrivi "== pubblicazione nel repository pubblico"
    $pubblico = Join-Path $repo "followcup"
    if (-not (Test-Path $pubblico)) {
        Scrivi "   non c'è la cartella ${pubblico}: salto la pubblicazione (in un clone singolo è normale)"
        Scrivi "   pubblicazione non riuscita: il mese resta solo in locale"
    } else {
        & git -C $pubblico add -A 2>&1 | Out-Null
        $daPub = & git -C $pubblico status --porcelain
        if ($daPub) {
            & git -C $pubblico commit -q -m "Rinnovo mensile $Mese" 2>&1 | ForEach-Object { Add-Content $log "$_" -Encoding UTF8 }
            $spinto = & git -C $pubblico push origin main 2>&1 | ForEach-Object { "$_" }
            $spinto | ForEach-Object { Add-Content -Path $log -Value "   $_" -Encoding UTF8 }
            if ($LASTEXITCODE -eq 0) { Scrivi "   pubblicato su GitHub" }
            else { Scrivi "   push non riuscito: il mese resta solo in locale" }
        } else {
            Scrivi "   niente di nuovo da pubblicare"
        }
    }

    # 6. l'indice pubblico CUP->CIG: si costruisce qui (in cloud ANAC non risponde) e si pubblica
    #    fra le release di GitHub. Il file pesa 67 MB e non entra nel repository; gli allegati
    #    vecchi della release si tolgono da soli.
    Scrivi "== indice pubblico CUP->CIG"
    if (-not (Esegui "indice pubblico" @("indice_pubblico.py", "--mese", $Mese))) {
        Scrivi "   indice non costruito: la release resta quella del mese scorso"
    } elseif (-not (Esegui "pubblicazione della release" @("pubblica_indice.py", "--mese", $Mese))) {
        Scrivi "   indice non pubblicato: la release resta quella del mese scorso"
    }
}

if ($SoloProva) {
    Scrivi "   (prova) indice_pubblico.py e pubblica_indice.py (la release con l'indice CUP->CIG)"
}

Scrivi "RINNOVO FINITO — registro in $log"
exit 0

