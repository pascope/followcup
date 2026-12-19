# Monitoraggio CUP — la pipeline

Come si sorvegliano, mese per mese, i CUP dei fondi per la finanza locale del Ministero
dell'interno (medie opere, rigenerazione urbana, piani urbani integrati) usando **solo fonti
pubbliche**: si scaricano i dati, si calcolano i numeri, si scrive un bollettino di che cosa è
cambiato, e prima di pubblicarlo una batteria di controlli decide se i numeri si possono dire.

Tutto quello che sta qui è verificabile da chiunque: le fonti sono link pubblici con la loro
impronta (`manifest.json`), i perimetri sono i CUP degli allegati ai decreti (`perimetri/`), i
numeri del mese sono in `istantanee/`, il bollettino in `bollettini/`.

## Come si usa

```powershell
pip install -r requirements.txt    # requests e duckdb, nient'altro

python scarica_tutte.py            # scarica le fonti (ANAC, Italia Domani, ISTAT)
python scarica_tutte.py --rinnovo  # oppure: chiede al server se sono cambiate e scarica solo quelle
python costruisci_indici.py        # i due indici SQLite dalle fonti appena scaricate
python ciclo_mensile.py --sentinelle   # che cosa dichiarano le fonti (versioni, mesi nuovi, decreti)
python ciclo_mensile.py --istantanea   # i numeri chiave delle tre misure -> istantanee/AAAAMM/
python ciclo_mensile.py --bollettino   # controlli, confronto col mese prima, bollettino
python flussi.py --mesi 12         # che cosa è NUOVO mese per mese (CUP, CIG, gare, SAL)
python segnali.py --mese 2026-12   # i segnali incrociati delle tre misure
python aste.py --mese 2026-12      # dal bando all'aggiudicazione, mese per mese
python mappa_fonti.py              # la mappa delle fonti (MAPPA_FONTI.md)
python indice_pubblico.py          # l'indice CUP→CIG da pubblicare fra le release
python validatori.py --mese 2026-12    # i controlli a mano
python controlla_pubblicati.py     # i numeri pubblicati in istantanee/: si può fare anche senza fonti
python prova_validatori.py         # 14 prove: i validatori prendono gli errori?
```

Il primo giro è lungo (le fonti sono circa 2,3 GB, gli indici una decina di minuti). Dopo, un
ciclo mensile è questione di minuti. Non serve altro: `config.json` dice dove stanno le cose e
tutti i percorsi sono relativi a questa cartella.

## Il rinnovo gira sul computer, non in cloud — e il perché

Il 19/12/2026 si è provato a far girare il rinnovo su GitHub Actions: **non si può**. I server di
ANAC rispondono `403` ai runner di GitHub e il sito di Italia Domani non risponde affatto. Su 105
file del catalogo, da lì, **102 sono irraggiungibili**; scarica solo ISTAT. Non è un problema di
codice: è che le banche dati pubbliche italiane non si fanno scaricare da un datacenter.

Quindi:

- **il rinnovo è locale**: `rinnovo_mensile.ps1`, il 5 di ogni mese alle 18:00, con la sua
  pianificazione (vedi sotto). Se il computer è spento, Windows lo fa partire al primo avvio utile;
- **il cloud controlla**: `.github/workflows/controllo-mensile.yml`, il 6 alle 5:00 UTC, guarda se
  il mese è pubblicato qui e, se manca, **apre una segnalazione** con le istruzioni per farlo (e il
  lavoro si dichiara rosso, così si vede);
- **l'indice CUP→CIG si pubblica da qui**: `indice_pubblico.py` + `pubblica_indice.py` costruiscono
  il file e lo caricano fra gli allegati della release `indice-cup-cig`, togliendo l'allegato del
  mese prima (67 MB al mese, se no si accumulano).

Il rinnovo non riscarica per forza: chiede al server la firma di ogni file (byte trasferiti e data
di modifica) e scarica solo ciò che è cambiato. La prima volta registra le firme senza scaricare
nulla. L'esito sta in `fonti/novita.json`.

### Il turno del computer (Windows)

Il rinnovo sta in due script PowerShell, qui accanto:

```powershell
powershell -File pianifica_mensile.ps1     # registra l'attività: il 5 di ogni mese alle 18:00
powershell -File rinnovo_mensile.ps1       # oppure lo si lancia a mano
powershell -File rinnovo_mensile.ps1 -SoloProva   # dice che cosa farebbe, senza fare nulla
powershell -File pianifica_mensile.ps1 -Guarda    # com'è registrata; -Togli la cancella
```

`rinnovo_mensile.ps1` fa in fila: fonti (`--rinnovo`) → indice CUP→CIG → archivio dei bandi **solo
se sono arrivati CIG nuovi** → sentinelle → istantanea → flussi → segnali → aste → mappa delle fonti
→ validatori e bollettino → commit → pubblicazione qui → indice pubblico nella release. Scrive un
registro per mese in `logs\AAAAMM.log` e **si ferma al primo passo che fallisce**: un bollettino su
dati a metà non si pubblica. Se accanto al repository esiste una cartella `followcup`, ci copia
dentro la pipeline e la pubblica; se quella cartella non c'è (clone singolo), il passo si salta da
solo.

`pianifica_mensile.ps1` registra l'attività con un trigger **mensile** (classe CIM
`MSFT_TaskMonthlyTrigger`), `StartWhenAvailable` (se il computer è spento recupera al primo avvio),
limite di 6 ore e un ritardo casuale di 15 minuti. Due cose da sapere se si modifica: i file
`.ps1` vogliono il **BOM UTF-8** (PowerShell 5.1 altrimenti li legge come ANSI e le lettere
accentate rompono il parser), e dopo il nome di una variabile non si può mettere `:` senza graffe
(`"${cartella}: fatto"`).

Il controllo automatico `pipeline-windows` (in `validate-demo-data.yml`) esegue i due script in
**sola lettura** su `windows-latest`: la prova a vuoto del rinnovo, `-Guarda` per la registrazione,
e verifica che i passi elencati siano tutti quelli attesi. Nessuna attività viene registrata sul
runner.

## Le fonti (tutte pubbliche)

| fonte | che cosa ci si prende | licenza |
|---|---|---|
| **ANAC — Banca Dati Nazionale dei Contratti Pubblici** | CIG mensili dal 2019, dataset «aggiudicazioni», «stati di avanzamento», ponte CUP→CIG (`cup`) | CC BY 4.0 |
| **Italia Domani (PNRR)** | pagamenti e finanziamenti per CUP, con la data di estrazione dentro il file | dati aperti |
| **OpenCUP (DIPE)** | quanti CUP nascono ogni mese in tutta Italia (`DATA_GENERAZIONE_CUP`) | CC BY |
| **ISTAT** | confini amministrativi e popolazione per comune | CC BY 3.0 IT |
| **Ministero dell'interno — DAIT** | i decreti che finanziano le misure: è l'evento che cambia il perimetro | pubblici |

`manifest.json` è il catalogo: per ogni file l'indirizzo, la data, i byte, lo sha256, il titolare
e la licenza. Si può verificare tutto con `python scarica_tutte.py --verifica`.

## Le quattro cose che questa pipeline produce ogni mese

Oltre al bollettino dei numeri, ogni giro lascia quattro prodotti, ognuno con il suo file:

| prodotto | file | che cosa risponde |
|---|---|---|
| **Segnali incrociati** | `bollettini/AAAAMM-segnali.md`, `istantanee/AAAAMM/segnali.json` | dove le fonti non dicono la stessa cosa: CUP senza gara, gare senza esito, CIG aggiudicati senza SAL, SAL senza pagamenti, costi diversi fra OpenCUP e decreto, CUP assenti da OpenCUP. Per misura e per regione, ognuno con la frase di che cosa **non** vuol dire |
| **Dal bando all'aggiudicazione** | `bollettini/AAAAMM-aste.md`, `istantanee/AAAAMM/aste.json` | base d'asta, importo aggiudicato, ribasso medio e mediano, offerte: per misura, per mese di pubblicazione del bando e per classe di importo |
| **La mappa delle fonti** | `MAPPA_FONTI.md` | che cosa abbiamo, da dove viene, che domanda risponde, licenza, quanto è fresco — e i limiti noti |
| **L'indice pubblico CUP→CIG** | release «indice-cup-cig» + `INDICE_CUP_CIG.md` | il legame CUP→CIG in un CSV compresso (5,4 milioni di coppie) con l'impronta sha256 e la pagina di metodo |

Tutti e quattro si rifanno da zero con gli script qui accanto; il rinnovo mensile li esegue in
fila (`segnali.py`, `aste.py`, `mappa_fonti.py`) e l'indice ha un suo lavoro
(`.github/workflows/indice-cup-cig.yml`) che lo pubblica fra le release.

## I tre livelli dei controlli

`validatori.py` fa 21 controlli; ognuno risponde **ok**, **attenzione** o **rosso**. Se ce n'è
almeno uno rosso, il bollettino **non viene scritto**: lo script stampa che cosa non torna ed
esce con codice 1. Con `--forza` si scrive lo stesso, ma in testa porta il riquadro dei
controlli rossi: chi lo legge deve saperlo. L'esito resta in
`istantanee/AAAAMM/validazione.json`.

I controlli nascono da errori veri, non da un elenco teorico: l'importo dei lotti aggiudicati
che in realtà era la **base d'asta** (ora sono due campi distinti, `base_asta_lotti_aggiudicati`
e `aggiudicato`), una quota pagata stampata in milioni, un file ANAC scaricato a metà, la pagina
del catalogo che dichiara una data diversa da quella scritta dentro il file.

## Che cosa dicono i numeri (dicembre 2026)

| misura | CUP | assegnato | base d'asta dei lotti aggiudicati | importo aggiudicato | pagato PNRR | quota pagata |
|---|---|---|---|---|---|---|
| Medie opere (comma 139) | 1.739 | 1.203,6 M€ | 840,7 M€ | 631,5 M€ | — | — |
| Rigenerazione urbana | 2.264 | 4.212,4 M€ | 4.700,3 M€ | 3.863,1 M€ | 1.645,4 M€ | 82,7 % |
| Piani Urbani Integrati | 608 | 2.555,1 M€ | 2.122,0 M€ | 1.691,8 M€ | 632,2 M€ | 70,3 % |

I numeri del mese stanno in `istantanee/2026-12/sintesi.json`, il confronto con giugno nel
bollettino, i flussi dell'anno in `bollettini/2026-12-flussi.md`.

## Che cosa NON sta qui

- **Le fonti grezze** (`fonti/`): 2 GB, si riscaricano con `scarica_tutte.py` — nel catalogo
  restano URL e impronte, che è quello che serve per rifare i conti.
- **Gli indici** (`indici/`): si costruiscono con `costruisci_indici.py` dalle fonti scaricate.
- **Il file di monitoraggio dell'ufficio** per le medie opere: di quello, per CUP, non si
  pubblica nulla. Nei CSV dei perimetri quell'importo è vuoto; il totale del perimetro è in
  `perimetri/_totali.json` con la sua provenienza.

## Come si legge la data di un dato

La data che conta è quella **dentro il file**, non quella che dichiara la pagina del catalogo:
il 19/12/2026 la pagina di Italia Domani diceva `DATA DI OSSERVAZIONE 13/06/26` mentre il file
scaricato riportava `Data di Estrazione 16/11/2026`. L'istantanea registra tutte e due
(`italia_domani_osservazione_file` e `..._pagina`) e il bollettino usa quella del file.

E i conteggi sono **flussi**, non giacenze: `flussi.py` conta le cose nuove mese per mese (CUP
generati, CIG pubblicati, gare aggiudicate, SAL emessi). Il dataset ANAC «aggiudicazioni» è in
ritardo sul 2026: i mesi recenti si riempiono quando ANAC lo aggiorna, e il bollettino lo dice.
I CUP generati si contano come **CUP distinti**, non come righe dell'archivio OpenCUP (che ha più
righe che CUP): il controllo `cup_generati_coerenti` verifica che la somma dei mesi dia esattamente
il totale dei CUP distinti — è l'errore trovato e corretto il 19/12/2026, quando i numeri del 2026
erano gonfiati di quasi il doppio.
