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

## In English (short)

FollowCUP is a personal, 100% local tool that cross-checks Italian public-spending open data using the
**CUP** (the national project code) as the reading key: OpenCUP/PNRR projects, ANAC tenders, MOP
public-works monitoring (State Accountant General), SILOS strategic works (Chamber of Deputies) and
Italia Domani/ReGiS payments. Cross-checks produce a verdict: do the sources agree, or not?

This repository holds a **static demo** (three real, already-computed cases) and the **monthly pipeline**
that rebuilds the numbers straight from the public sources and publishes them on the
[numbers page](https://pascope.github.io/followcup/numeri.html). Monthly updates are also available as a
feed: [`feed.xml`](https://pascope.github.io/followcup/feed.xml).

Everything runs locally in Python — no server, no cloud — and the data stays under each owner's open
licence (ANAC CC BY 4.0, Italia Domani CC BY 4.0, ISTAT CC BY 3.0 IT, OpenCUP CC BY). Code: MIT. The rest
of this document is in Italian.

## Cos'è questo repository: la demo, non il tool

Questo repository contiene **la demo statica** per GitHub Pages: niente server, solo **3 casi reali già
verificati e precaricati** (uno per ciascun esito possibile). In più, dalla cartella `pipeline/`, contiene il
**monitoraggio mensile dei dati aperti**: i numeri del mese (appalti pubblici, PNRR per missione, appalti
comune per comune, chi vince gli appalti, qualità del dato ANAC), i controlli che li tengono onesti, la
pagina [`numeri.html`](https://pascope.github.io/followcup/numeri.html) e l'**indice CUP→CIG** in CSV —
descritto più sotto. Il monitoraggio delle misure del Ministero dell'interno è lavoro dell'ufficio e vive
nel repository privato: qui non c'è.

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

## `pipeline/` — le fonti pubbliche, gli indici, i controlli

Oltre alla demo, il repository contiene lo **scaffale dei dati** su cui il progetto sta in piedi:
si scaricano le fonti pubbliche sui contratti e sui progetti italiani, si costruiscono due indici,
si pubblica il legame **CUP → CIG**, e prima di dire un numero una batteria di controlli decide se
il numero si può dire.

- `pipeline/LEGGIMI.md` — che cosa fa, come si lancia, quali fonti usa (con licenza), che cosa non è
  incluso (le fonti grezze: 2,3 GB, si riscaricano dal catalogo `manifest.json` con URL e sha256).
- `pipeline/MAPPA_FONTI.md` — la mappa delle fonti, **generata dal catalogo**: 105 file in 13
  famiglie, che cosa ci si prende da ognuna, a che domanda risponde, licenza, cadenza, freschezza,
  e i limiti noti.
- **L'indice CUP → CIG** — 5,4 milioni di coppie in un CSV compresso (67 MB), fra gli allegati
  della release [`indice-cup-cig`](https://github.com/pascope/followcup/releases/tag/indice-cup-cig),
  con l'impronta sha256 e la pagina di metodo `pipeline/INDICE_CUP_CIG.md`. Si rifà in meno di due
  minuti dalle fonti.
### La pagina dei numeri

**https://pascope.github.io/followcup/numeri.html** — gli appalti, il PNRR, gli aggiudicatari, la
qualità del dato e lo stato delle fonti in una pagina **nello stile della demo**: fondo scuro,
testo color crema, accento arancione, etichette in monospazio. La genera `pipeline/pagina_numeri.py`
dai JSON del mese (niente JavaScript, niente librerie) e il rinnovo la rifà ogni volta. Il
collegamento è anche nella pagina della demo.

Chi vuole seguire i numeri senza tornare a guardare la pagina si iscrive al **feed RSS**:
[`feed.xml`](https://pascope.github.io/followcup/feed.xml). Un elemento per ogni mese chiuso, con i
numeri di testa (CIG pubblicati, bando tipico, quanti affidamenti diretti). Lo genera
`pipeline/feed_rss.py` dagli stessi JSON della pagina, quindi non può dire una cosa diversa.

![La pagina dei numeri di FollowCUP](screenshot-numeri.png)

### Otto cose che escono ogni mese, tutte fuori dal perimetro dell'ufficio

| | dove | che cosa risponde |
|---|---|---|
| **Stato delle fonti** | `pipeline/STATO_FONTI.md` | a che punto sono i dati e chi non risponde (il 19/12/2026 OpenBDAP era in manutenzione straordinaria) |
| **Qualità del dato ANAC** | `pipeline/bollettini/AAAA-MM-qualita-anac.md` | righe ripetute, CIG senza luogo o importo, date illeggibili: quanto ci si può fidare |
| **Il PNRR per missione** | `pipeline/bollettini/AAAA-MM-pnrr.md` | 286 mila progetti, 7 missioni: finanziato, pagato, scaduti |
| **Gli appalti per comune** | `pipeline/bollettini/AAAA-MM-appalti.md` | bandi per comune, importo mediano, **quota di affidamenti diretti**, classifica del mese chiuso |
| **Chi vince** | `pipeline/bollettini/AAAA-MM-chi-vince.md` | 522 mila imprese, concentrazione del mercato, prime per CIG vinti |
| **Avanzamento e ritardi** | `pipeline/bollettini/AAAA-MM-avanzamento.md` | 1,27 milioni di stati di avanzamento su 344 mila CIG: quanti **in ritardo** (2,6%), di quanti giorni (mediana 60), quanto **certificato**, quante proroghe |
| **Chi paga le opere** | `pipeline/bollettini/AAAA-MM-finanziamento.md` | 2,4 milioni di CIG con la composizione del finanziamento: l'ente che appalta 37,5% dei soldi, lo Stato 35,0%, le risorse vincolate (PNRR compreso) 13,1%, i privati 1,0% |
| **Il subappalto** | `pipeline/bollettini/AAAA-MM-subappalti.md` | 330 mila autorizzazioni su 121 mila gare, categorie SOA (edifici civili 24,3%, strade 17,0%), 95 mila imprese subappaltatrici e che lavori sono: manutenzione straordinaria 33,0%. Senza importi: il dataset non li ha |

Due cose imparate leggendo i dati: **gli importi ANAC non sono affidabili** (in un mese 833 bandi
sopra il miliardo, valori ripetuti a milioni: per questo si mostra la mediana e non la somma), e
**i file mensili non contengono il CUP** — il legame CUP→CIG si fa solo dal dataset «cup».

- `pipeline/validatori.py` con `prova_validatori.py` — **34 controlli** (30 sull'istantanea
  completa, quattro per quando un pezzo manca) e **29 prove**: un controllo rosso blocca la
  pubblicazione, e le prove dicono che i controlli prendono davvero gli errori (costruiscono dati
  sbagliati apposta e verificano che vengano fermati).
- `pipeline/` è **autosufficiente**: gli indici (CUP→CIG e archivio dei bandi, 1,2 GB) si
  ricostruiscono dalle fonti con `costruisci_indici.py`.
- **Il rinnovo gira sul computer, non in cloud**: provato il 19/12/2026 con GitHub Actions — i server
  di ANAC rispondono **403** ai runner di GitHub e il sito di Italia Domani non risponde affatto
  (102 file su 105 irraggiungibili da lì, scarica solo ISTAT). Il rinnovo è
  `pipeline/rinnovo_mensile.ps1` (pianificato il 5 di ogni mese alle 18:00), e il cloud fa da
  **sentinella**: `.github/workflows/controllo-mensile.yml`, il 6, guarda se il mese è stato fatto e,
  se manca, apre una segnalazione. I due script di Windows li esegue in sola lettura il controllo
  `pipeline-windows` su `windows-latest` a ogni push.

Che cosa **non** sta qui: i numeri delle misure del Ministero dell'interno (perimetri, bollettini,
segnali) — sono il lavoro dell'ufficio e vivono nel repository privato. Qui c'è la macchina.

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
