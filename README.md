# FollowCUP

[![Demo online](https://img.shields.io/badge/demo-online-orange)](https://pascope.github.io/followcup/)
[![Licenza MIT](https://img.shields.io/badge/licenza-MIT-informational)](LICENSE)
[![Valida dati demo](https://github.com/pascope/followcup/actions/workflows/validate-demo-data.yml/badge.svg)](https://github.com/pascope/followcup/actions/workflows/validate-demo-data.yml)

**Demo online:** https://pascope.github.io/followcup/

FollowCUP confronta le fonti ufficiali italiane sulla spesa pubblica, usando il **CUP** (Codice Unico di
Progetto) come chiave di lettura: OpenCUP/PNRR, gare ANAC, monitoraggio MOP (Ragioneria Generale dello
Stato), SILOS (Camera dei Deputati) e Italia Domani/ReGiS. Dal confronto incrociato nasce un verdetto: i
controlli previsti trovano contraddizioni, o no?

**A chi serve.** A chi controlla la spesa pubblica dall'esterno — giornalisti, ricercatori, consiglieri
comunali, cittadini che vogliono capire un'opera del proprio territorio — e a chi ci lavora dentro e vuole
vedere in fretta se i dati che ha davanti dicono la stessa cosa.

## Cos'è questo repository: la demo, non il tool

Questo repository contiene **la demo statica** per GitHub Pages: niente server, solo **3 casi reali già
verificati e precaricati** (uno per ciascun esito possibile). In più, dalla cartella `pipeline/`, contiene il
**monitoraggio mensile** dei CUP delle tre misure del Ministero dell'interno: codice, controlli, numeri e
bollettini — descritto più sotto.

> **La demo mostra confronti già generati e salvati** in `demo-data/`, prodotti da un'istanza locale del tool
> completo. **Non** interroga le banche dati mentre la usi e **non** permette di analizzare un CUP arbitrario:
> i tre casi sono quelli e basta. Il tool completo — backend Python/FastAPI e dataset bulk indicizzati in
> locale — fa la stessa analisi su qualunque CUP, ma resta privato.

Non richiede installazione: basta aprire il link qui sopra.

![Schermata iniziale di FollowCUP](screenshot-hero.png)

![I tre esiti possibili](screenshot-esempi.png)

![Demo in azione: dal caso reale al verdetto](followcup-demo.gif)

## Come funziona (nella demo)

1. **Scegli uno dei 3 casi reali** già pronti (nel tool completo, invece, si incolla un CUP qualsiasi).
2. La pagina mostra il risultato **fonte per fonte**, senza nasconderlo dentro un unico numero: cosa dice
   OpenCUP, cosa dicono le gare ANAC, cosa dicono MOP, SILOS, ReGiS, OpenCoesione.
3. Dal confronto nasce un **verdetto** (vedi sotto).
4. Il progetto è **collocato su una mappa** — al centro del comune, non al cantiere (vedi «Come si legge il
   dato») — insieme al link per scaricare il dossier completo (testo, PDF, Word).

## Le fonti confrontate

Fonti di **verifica incrociata** (possono generare segnali e verdetto):

- **OpenCUP / PNRR** — anagrafica ufficiale dei progetti con Codice Unico di Progetto.
- **ANAC** — gare e appalti pubblici.
- **MOP (Ragioneria Generale dello Stato)** — monitoraggio delle opere pubbliche.
- **SILOS (Camera dei Deputati, Servizio Studi)** — opere e lotti strategici monitorati.
- **Italia Domani / ReGiS** — monitoraggio dedicato ai progetti PNRR.
- **OpenCoesione (Dipartimento per le Politiche di Coesione)** — pagamenti effettivi, trasversali ai cicli
  di programmazione.

Fonti di **contesto** (non entrano nel verdetto, arricchiscono la lettura):

- **OpenCUP, catalogo completo** — stato, natura, settore, costo e finanziamento dichiarati per qualunque CUP.
- **ISPRA IdroGEO** — pericolosità da frana e idraulica e frane censite del comune.

## Come leggere il verdetto

Tre esiti, con lo stesso vocabolario del README, della pagina e dei file JSON:

| esito | che cosa vuol dire |
|---|---|
| **Nessun segnale di attenzione** | i controlli previsti non hanno trovato contraddizioni fra le fonti disponibili. Non è la promessa che tutte le fonti dicano la stessa cosa: è l'assenza di segnali nei controlli fatti |
| **Punti da verificare** | almeno un controllo ha trovato qualcosa che non torna: importi distanti fra fonti, stato dei lavori diverso, CUP non monitorato dove dovrebbe esserlo. Da guardare, non necessariamente un errore |
| **Dati insufficienti** | mancano le fonti per un confronto incrociato: c'è l'anagrafica, non c'è con cui confrontarla |

Le regole esatte — soglie, quali assenze si segnalano e quali no, e perché — sono nella pagina, sotto
**«I criteri esatti, per chi vuole vedere come funziona»**. Il controllo automatico di coerenza fra segnali,
dati e dossier è in [`valida_demo.py`](valida_demo.py).

## Come si legge il dato

- **Mappa = centro del comune.** Le coordinate sono il centro geometrico del comune (`precisione: comune`),
  non la posizione del cantiere: la mappa dice dove, non punta un edificio.
- **Data.** Gli ultimi dati di questa demo sono stati generati il **19 dicembre 2026** (`analisi_generata_il`
  nei file JSON). È il momento dell'analisi, non la data di aggiornamento dei dataset: le fonti hanno
  aggiornamenti diversi e non tutti dichiarati, e per questo non viene promessa una freschezza che non
  sarebbe verificabile.
- **Numeri.** Tutti in formato italiano (`1.234.567 €`), con la fonte accanto.
- **Licenze.** Ogni fonte porta titolare, dataset e licenza. SILOS dichiara i dati come aperti ma non indica
  una licenza formale; OpenCoesione è CC BY-SA; IdroGEO è AGPL-3.0; le altre CC BY / CC BY 4.0.

## Principio guida: mai dati inventati

Ogni numero mostrato riporta la fonte originale, con titolare, dataset e licenza. I dati della demo sono uno
scatto fisso (snapshot), generato da un'istanza locale del tool completo: non si aggiornano da soli. Il tool
completo (non incluso in questo repository) lavora su dataset bulk scaricati e indicizzati in locale, senza
chiamate in tempo reale alle banche dati esterne.

## Dettagli tecnici

Per chi è curioso di come è fatta questa demo:

- **Nessun framework, nessuno step di build**: un singolo file HTML con CSS e JavaScript inline, pensato per
  girare così com'è su GitHub Pages.
- **Nessun server dietro**: ad ogni apertura la pagina prova a contattare un backend dal vivo (`/api/health`);
  se non risponde (come qui, dove non esiste), passa in automatico a leggere i 3 casi precaricati in
  `demo-data/` — stesso codice, stessa interfaccia, solo la fonte dei dati cambia.
- **`demo-data/`** contiene, per ogni CUP demo, un `watchdog.json` (il confronto fonte per fonte e il
  verdetto) più il dossier scaricabile in tre formati (`.txt`, `.pdf`, `.docx`), generati **dalla stessa
  passata**: i numeri nei tre formati e nel JSON vengono dallo stesso risultato.
- **Il tool completo** (non incluso in questo repository: backend Python/FastAPI + dataset bulk delle fonti
  indicizzati in locale) resta privato — qui c'è solo la vetrina statica.
- **Controlli automatici**: `.github/workflows/validate-demo-data.yml` esegue ad ogni push due controlli —
  che i JSON siano ben formati e che ogni caso abbia i quattro file — più il **validatore semantico**
  (`valida_demo.py`): verifica che i segnali non contraddicano i dati, che il verdetto sia coerente con i
  segnali, che ogni fonte presenti la sua attribuzione, che i numeri siano in formato italiano e che il
  dossier dica le stesse cose del JSON.

## `pipeline/` — il monitoraggio mensile, questo sì con dentro il codice

Oltre alla demo, il repository contiene la **pipeline di monitoraggio** con cui si sorvegliano i CUP
dei fondi per la finanza locale del Ministero dell'interno (medie opere, rigenerazione urbana, piani
urbani integrati): si scaricano le fonti pubbliche, si calcolano i numeri del mese, si scrive un
bollettino di **che cosa è cambiato**, e prima di pubblicarlo una batteria di controlli decide se i
numeri si possono dire.

- `pipeline/` è **autosufficiente**: gli indici (CUP→CIG e archivio dei bandi, 1,2 GB in tutto) si
  ricostruiscono dalle fonti con `costruisci_indici.py`. Provato il 19/12/2026: indice CUP→CIG in 65
  secondi, archivio dei bandi in 9 minuti, e l'istantanea di dicembre rifatta così, da zero, è quella
  pubblicata qui.
- `pipeline/LEGGIMI.md` — che cosa fa, come si lancia, quali fonti usa (con licenza), che cosa non è
  incluso (le fonti grezze: 2,3 GB, si riscaricano dal catalogo `manifest.json` con URL e sha256).
- `pipeline/istantanee/` e `pipeline/bollettini/` — i numeri di giugno e dicembre 2026 e il
  bollettino del mese, con l'esito dei 17 controlli in `validazione.json`. Sono **aggregati di fonti
  pubbliche** (ANAC, Italia Domani, OpenCUP, decreti del Ministero dell'interno) sui CUP degli allegati
  ai decreti, che sono elencati in `pipeline/perimetri/`: si possono rifare da zero con gli script qui
  dentro. L'unico dato che non si ripubblica è l'importo per CUP delle medie opere, che viene da un file
  di monitoraggio dell'ufficio: di quello c'è solo il totale del perimetro, con la provenienza scritta.
- `pipeline/validatori.py` con `prova_validatori.py` — i controlli e le loro 14 prove: un controllo
  rosso blocca il bollettino, e le prove dicono che i controlli prendono davvero gli errori.
- **Il rinnovo gira sul computer, non in cloud**: provato il 19/12/2026 con GitHub Actions — i server
  di ANAC rispondono **403** ai runner di GitHub e il sito di Italia Domani non risponde affatto (102
  file su 105 irraggiungibili da lì, scarica solo ISTAT). Quindi il rinnovo è
  `pipeline/rinnovo_mensile.ps1`, il 5 di ogni mese alle 18:00, e il cloud fa da **sentinella**:
  `.github/workflows/controllo-mensile.yml`, il 6, guarda se il mese è pubblicato qui e, se manca,
  apre una segnalazione con le istruzioni. Il rinnovo chiede al server la firma di ogni file (byte
  trasferiti e data di modifica) e riscarica solo ciò che è cambiato.
- **Il turno del computer** sta in `pipeline/rinnovo_mensile.ps1` e `pipeline/pianifica_mensile.ps1`:
  orchestrazione con registro per mese, stop al primo passo che fallisce, prova a vuoto
  (`-SoloProva`), registrazione in Utilità di pianificazione con trigger mensile e recupero se il
  computer era spento. Sono script di Windows e il controllo automatico `pipeline-windows` li esegue
  in sola lettura su `windows-latest` a ogni push. Accanto c'è `confronta_istantanee.py`, che
  confronta due istantanee campo per campo.
- La libreria `FollowCUP` qui sopra (il confronto per singolo CUP) resta **privata**, come detto
  sopra: quello che è pubblico è la demo e questo monitoraggio mensile.

### La pagina del monitoraggio

**https://pascope.github.io/followcup/monitoraggio.html** — i numeri del mese in una pagina che
si legge: le tre misure, che cosa è cambiato dal mese prima, i flussi con il grafico dei CIG
pubblicati mese per mese, i segnali incrociati, il bando e l'aggiudicazione. La genera
`pipeline/pagina_monitoraggio.py` dai JSON del mese: niente JavaScript, niente librerie esterne, si
apre anche da sola. Il collegamento c'è anche dalla pagina della demo.

### Le quattro cose che produce ogni mese

Oltre al bollettino, il rinnovo lascia quattro prodotti. Ognuno ha il suo script, il suo file e i
suoi controlli:

| prodotto | dove | che cosa risponde |
|---|---|---|
| **Segnali incrociati** | `pipeline/bollettini/AAAA-MM-segnali.md` | dove le fonti non dicono la stessa cosa: CUP finanziati senza nessuna gara, gare senza esito, CIG aggiudicati senza stato di avanzamento, SAL senza pagamenti, costo OpenCUP diverso dal decreto, CUP assenti da OpenCUP. Per misura e per regione, ognuno con la frase di che cosa **non** vuol dire |
| **Dal bando all'aggiudicazione** | `pipeline/bollettini/AAAA-MM-aste.md` | base d'asta, aggiudicato, ribasso medio e mediano, offerte — per misura, per mese di pubblicazione del bando, per classe d'importo |
| **La mappa delle fonti** | `pipeline/MAPPA_FONTI.md` | i 105 file in locale: che cosa ci si prende, a che domanda risponde, licenza, cadenza, freschezza; le fonti non tenute; i file derivati; i limiti noti e le trappole |
| **L'indice pubblico CUP→CIG** | release «indice-cup-cig» + `pipeline/INDICE_CUP_CIG.md` | il legame CUP→CIG in un CSV compresso (5,4 milioni di coppie, 67 MB) con la colonna della misura, l'impronta sha256 e la pagina di metodo |

I segnali non attribuiscono colpe: dicono dove guardare. Accanto a ognuno c'è scritto che cosa non
vuol dire — un CUP senza CIG può avere i lavori in economia, un CIG senza SAL può avere una
comunicazione che non è ancora arrivata — e ci sono i numeri che servono a leggere gli altri: per
esempio la copertura degli stati di avanzamento, che è bassa (2,3 % dei CIG per le medie opere,
7,5 % per i PUI, 9 % per la rigenerazione urbana).

## Vuoi contribuire, o rifarlo a casa tua

- **Aprire la pagina in locale**: `python3 -m http.server 8000` nella cartella del repository, poi
  `http://localhost:8000/`. Aprendo il file con doppio clic i `fetch()` dei dati non funzionano: le regole del
  browser li bloccano.
- **Aggiungere un caso**: si crea `demo-data/<CUP>/` con `watchdog.json`, `dossier.txt`, `dossier.pdf`,
  `dossier.docx` e si aggiunge una voce in `demo-data/indice.json`. I file vanno generati da uno snapshot
  reale, non scritti a mano: è il principio del progetto.
- **Controllare prima di proporre**: `python3 valida_demo.py` riproduce i controlli del workflow e dice che
  cosa non torna.
- **Licenza dei dati**: il codice di questa demo è MIT; i dati in `demo-data/` restano alle licenze delle
  fonti originali, indicate in `watchdog.json` fonte per fonte.

## Cos'è e cosa non è

Questo è un progetto personale, non un servizio ufficiale di nessuna pubblica amministrazione. I dati mostrati
provengono da fonti pubbliche open data; le relative licenze e attribuzioni sono indicate in fondo alla pagina
e in ogni file della demo.

## Licenza

Il codice di questa demo è distribuito con licenza [MIT](LICENSE). I dati nella cartella `demo-data/` restano
soggetti alle licenze delle rispettive fonti originali (indicate in pagina).

## Autore

Progetto personale di [@pascope](https://github.com/pascope).
