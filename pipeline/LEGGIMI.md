# Pipeline CUP — le fonti pubbliche, gli indici, i controlli

Lo **scaffale dei dati** su cui sta il resto del progetto: si scaricano le fonti pubbliche sui
contratti e sui progetti italiani, si costruiscono due indici (CUP → CIG, e l'archivio delle gare),
si pubblica l'indice CUP → CIG in una forma comoda, e prima di dire un numero una batteria di
controlli decide se il numero si può dire.

Qui non ci sono i numeri di una misura o di un perimetro: questa è la parte **generica**, quella che
chiunque può rifare da zero partendo dagli indirizzi pubblici.

## Come si usa

```powershell
pip install -r requirements.txt    # requests e duckdb, nient'altro

python scarica_tutte.py            # scarica le fonti (ANAC, Italia Domani, ISTAT)
python scarica_tutte.py --rinnovo  # oppure: chiede al server se sono cambiate, e scarica solo quelle
python costruisci_indici.py        # i due indici SQLite dalle fonti appena scaricate
python flussi.py --mesi 12         # che cosa è nuovo mese per mese: CUP, CIG, gare, SAL
python stato_fonti.py              # lo stato delle fonti (STATO_FONTI.md)
python qualita_anac.py             # quanto è pulito il dato ANAC, mese per mese
python pnrr_missioni.py            # il PNRR per missione: finanziato, pagato, a che punto
python appalti_comune.py           # gli appalti comune per comune, con la quota di affidamenti diretti
python chi_vince.py                # concentrazione degli aggiudicatari
python indice_pubblico.py          # l'indice CUP→CIG da pubblicare (CSV compresso + pagina di metodo)
python mappa_fonti.py              # la mappa delle fonti (MAPPA_FONTI.md)
python validatori.py --mese 2026-12    # i controlli a mano
python prova_validatori.py         # 29 prove: i controlli prendono gli errori?
```

Il primo giro è lungo (le fonti sono circa 2,3 GB, gli indici una decina di minuti). Dopo, un
rinnovo è questione di minuti: `scarica_tutte.py --rinnovo` chiede al server la **firma** di ogni
file (byte trasferiti e data di modifica) e riscarica solo ciò che è cambiato; la prima volta
registra le firme senza scaricare nulla. L'esito sta in `fonti/novita.json`.

Tutti i percorsi sono relativi a questa cartella: `config.json` dice dove stanno le cose.

## Le fonti (tutte pubbliche)

| fonte | che cosa ci si prende | licenza |
|---|---|---|
| **ANAC — Banca Dati Nazionale dei Contratti Pubblici** | i CIG pubblicati mese per mese dal 2019, il dataset «aggiudicazioni» (importo aggiudicato, ribasso, offerte), gli «stati di avanzamento», il ponte CUP→CIG (dataset «cup») | CC BY 4.0 |
| **Italia Domani (PNRR)** | pagamenti e finanziamenti per CUP, con la data di estrazione dentro il file | dati aperti |
| **OpenCUP (DIPE)** | quanti CUP nascono ogni mese in tutta Italia (`DATA_GENERAZIONE_CUP`) | CC BY |
| **ISTAT** | confini amministrativi e popolazione per comune | CC BY 3.0 IT |

`manifest.json` è il catalogo: per ogni file l'indirizzo, la data, i byte, lo sha256, il titolare e
la licenza. Si verifica con `python scarica_tutte.py --verifica`. La pagina **`MAPPA_FONTI.md`**,
generata dal catalogo (non scritta a mano), dice per ogni fonte che cosa ci si prende, a che domanda
risponde, quanto è fresca — e i limiti noti.

## La pagina dei numeri

Gli otto prodotti qui sotto non restano file nel repository: `pagina_numeri.py` li mette in una
pagina — **numeri.html**, nello stile della demo, senza JavaScript né librerie — che il rinnovo
rifà ogni mese. La tavolozza e i caratteri sono quelli di `index.html` (fondo scuro, testo color
crema, accento arancione, monospazio per le etichette): le due pagine sono la stessa cosa.

Chi vuole seguire i numeri senza tornare a guardare la pagina si iscrive al feed:
`feed_rss.py` scrive **feed.xml** (RSS 2.0), un elemento per ogni mese chiuso con i numeri di
testa — CIG pubblicati, bando tipico, quanti affidamenti diretti, quanti bandi oltre i 50
milioni — e il collegamento alla pagina. I numeri si leggono dagli stessi JSON di `istantanee/`
che usa la pagina, quindi il feed non può dire una cosa diversa; la pagina dichiara il feed con
`<link rel="alternate">`. Nessun server: è un file fermo nel repository, come la pagina.

## Le otto cose che escono ogni mese

Oltre all'indice, il rinnovo lascia otto prodotti, ognuno con il suo script, il suo file e il suo
controllo.

| prodotto | file | che cosa risponde |
|---|---|---|
| **Stato delle fonti** | `STATO_FONTI.md` | a che punto sono i dati: per ogni fonte che cosa contiene oggi, quanto è fresca, e chi non risponde (il 19/12/2026 OpenBDAP era in manutenzione straordinaria). È la pagina dei limiti dichiarati prima che li trovi qualcuno |
| **Qualità del dato ANAC** | `bollettini/AAAA-MM-qualita-anac.md` | quanto ci si può fidare delle fonti: righe ripetute, CIG senza luogo o senza importo, date illeggibili, quanti CIG ricompaiono in un altro mese perché i file sono delta |
| **Il PNRR per missione** | `bollettini/AAAA-MM-pnrr.md` | 286 mila progetti in 7 missioni: finanziato, pagato, in corso, conclusi, e quanti hanno già passato la data di fine prevista |
| **Gli appalti per comune** | `bollettini/AAAA-MM-appalti.md` | quanti bandi, quanto è grande quello tipico (mediana), **quanta parte è affidamento diretto**, e la classifica dei comuni del mese chiuso |
| **Chi vince** | `bollettini/AAAA-MM-chi-vince.md` | 522 mila imprese aggiudicatarie, quanto è concentrato il mercato, e le prime per numero di CIG vinti |
| **Avanzamento e ritardi** | `bollettini/AAAA-MM-avanzamento.md` | 1,27 milioni di stati di avanzamento (SAL) su 344 mila CIG: quanti sono **in ritardo** (2,6%), di quanti giorni (mediana 60), quanto è stato **certificato** e quanti SAL hanno una proroga. Le date impossibili si scartano e si dichiara |
| **Chi paga le opere** | `bollettini/AAAA-MM-finanziamento.md` | 2,4 milioni di CIG con la composizione del finanziamento in tredici voci: l'ente che appalta 37,5% dei soldi, lo Stato 35,0%, le risorse vincolate (dove passano PNRR e fondi europei) 13,1%, i privati 1,0%. Il 96,2% delle opere ha **una sola** fonte |
| **Il subappalto** | `bollettini/AAAA-MM-subappalti.md` | 330 mila autorizzazioni su 121 mila gare: categoria SOA (edifici civili 24,3%, strade 17,0%), 95 mila imprese subappaltatrici (il 55,4% ne riceve uno solo) e — dal dataset «lavorazioni» — **che lavori sono**: manutenzione straordinaria 33,0%. Nessun importo: il dataset non li ha |

Due cose imparate leggendo i dati, che valgono più delle tabelle:

- **gli importi ANAC non sono affidabili**: in un solo mese 833 bandi risultano sopra il miliardo
  di euro, con valori ripetuti a milioni. Per questo dove si parla di soldi si mostra la
  **mediana** e non la somma, e gli importi sopra il miliardo si escludono dichiarandolo;
- **i file mensili non hanno il CUP**: il legame CUP → CIG si può fare solo dal dataset «cup» di
  ANAC, che è un altro file. È il motivo per cui l'indice si costruisce da lì;
- **l'importo di un SAL è cumulativo** (a tutto lo stato di avanzamento, non a quel SAL): sommarlo
  conterebbe più volte gli stessi lavori. Per questo anche lì si mostra la mediana. E un SAL non è
  un pagamento: il pagamento certificato c'è solo per poco più di metà dei SAL;
- **il dataset delle fonti di finanziamento non ha una colonna «PNRR»**: il finanziamento europeo
  si legge nella famiglia delle «risorse vincolate» (comunitarie e trasferimenti vincolati). E non
  ha nemmeno le date: l'anno di un'opera si prende dall'archivio dei bandi, quindi la lettura per
  anno copre solo le opere che stanno in tutt'e due i dataset (il 21,9%);
- **il dataset dei subappalti non ha importi** e la categoria è scritta in due modi («OG 1» e
  «OG1»): si conta e si normalizza, non si fanno somme di euro. Le date mancanti sono 22.174
  righe su 334.301 e restano fuori dalla lettura per anno.

## L'indice CUP → CIG

Il legame fra un **CUP** (il codice del progetto, cioè l'opera) e i suoi **CIG** (i codici di gara,
cioè gli appalti) in un file unico: 5,4 milioni di coppie, due colonne `cup` e `cig`. Sta fra gli
allegati della release **indice-cup-cig**, non nel repository (67 MB); la pagina di metodo è
`INDICE_CUP_CIG.md`, con l'impronta sha256 per verificarlo. Si rifà in meno di due minuti:

```powershell
python scarica_tutte.py --set cup      # 84 MB dal sito ANAC
python costruisci_indici.py --cosa cup_cig
python indice_pubblico.py              # scrive il CSV compresso e la pagina di metodo
```

## I controlli

`validatori.py` ha **34 controlli distinti** su fonti, numeri, flussi e testi: 30 girano
sull'istantanea completa, gli altri quattro esistono per quando un pezzo manca (istantanea,
flussi, segnali, aste). Ognuno risponde **ok**, **attenzione** o **rosso**, e un rosso ferma la
pubblicazione. Nascono da errori veri, non da un elenco teorico: l'importo dei lotti aggiudicati
che in realtà era la **base d'asta** (ora sono due campi distinti), una quota pagata stampata in
milioni, un file ANAC scaricato a metà, la pagina del catalogo che dichiara una data diversa da
quella scritta dentro il file, i CUP generati contati come righe invece che come CUP distinti.

`prova_validatori.py` costruisce dati sbagliati apposta — 29 prove — e verifica che i controlli li
prendano: si lancia quando si aggiunge o si cambia un controllo. Gira a ogni push.

## Si rinnova da solo, ma non in cloud

Il 19/12/2026 si è provato a far girare il rinnovo su GitHub Actions: **non si può**. I server di
ANAC rispondono `403` ai runner di GitHub e il sito di Italia Domani non risponde affatto: su 105
file del catalogo, da lì 102 sono irraggiungibili (scarica solo ISTAT). Le banche dati pubbliche
italiane non si fanno scaricare da un datacenter.

Quindi il rinnovo gira **sul computer** (`rinnovo_mensile.ps1`, con la sua pianificazione:
`pianifica_mensile.ps1` registra l'attività il 5 di ogni mese alle 18:00), e il cloud fa da
**sentinella**: `.github/workflows/controllo-mensile.yml`, il 6, guarda se il mese è stato fatto e,
se manca, apre una segnalazione con le istruzioni.

```powershell
cd C:\...\CUP\PIPELINE                        # dalla cartella dello script
.\pianifica_mensile.ps1                      # registra l'attività mensile
.\rinnovo_mensile.ps1                        # oppure lo si lancia a mano
.\rinnovo_mensile.ps1 -SoloProva              # dice che cosa farebbe, senza fare nulla
.\pianifica_mensile.ps1 -Guarda               # com'è registrata; -Togli la cancella
```

`rinnovo_mensile.ps1` fa in fila i passi che ci sono: fonti (`--rinnovo`) → indice CUP→CIG →
archivio dei bandi (solo se sono arrivati CIG nuovi) → flussi → mappa delle fonti → controlli →
indice pubblico. Scrive un registro per mese in `logs\AAAAMM.log`, **si ferma al primo passo che
fallisce**, e salta i passi il cui script non c'è. Se il comando `powershell` non viene trovato non è un problema: su molte macchine la cartella di
Windows PowerShell non è nel PATH, ma si è già dentro PowerShell e lo script si lancia lo stesso
(`.\pianifica_mensile.ps1`). L'attività registrata punta a PowerShell con il **percorso completo**
(`%SystemRoot%\System32\WindowsPowerShell\v1.0\powershell.exe`), e il trigger mensile si crea con
`schtasks` perché la classe CIM `MSFT_TaskMonthlyTrigger` su certe build rifiuta i parametri.

Due cose da sapere se si modifica: i `.ps1`
vogliono il **BOM UTF-8** (PowerShell 5.1 altrimenti li legge come ANSI), e dopo il nome di una
variabile non si può mettere `:` senza graffe (`"${cartella}: fatto"`).

Il controllo automatico `pipeline-windows` esegue i due script in **sola lettura** su
`windows-latest` a ogni push; `pipeline-validatori` esegue le 29 prove.

## Che cosa non sta qui

- **Le fonti grezze** (`fonti/`): 2,3 GB, si riscaricano con `scarica_tutte.py` — nel catalogo
  restano URL e impronte, che è quello che serve per rifare i conti.
- **Gli indici** (`indici/`): si costruiscono con `costruisci_indici.py`.
- **L'archivio OpenCUP completo** (3,4 GB): si tengono solo i conteggi nazionali dei CUP nati per
  mese (`cup_generati_nazionali.json`, 6 KB) e l'estratto dei perimetri, che non si pubblica.
- **I numeri delle misure del Ministero dell'interno**: stanno nel repository privato, con i
  perimetri e i bollettini. Qui c'è la macchina, non il suo prodotto interno.
