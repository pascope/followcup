# FollowCUP

[![Demo online](https://img.shields.io/badge/demo-online-orange)](https://pascope.github.io/followcup/)
[![Licenza MIT](https://img.shields.io/badge/licenza-MIT-informational)](LICENSE)
[![Valida dati demo](https://github.com/pascope/followcup/actions/workflows/validate-demo-data.yml/badge.svg)](https://github.com/pascope/followcup/actions/workflows/validate-demo-data.yml)

**Demo online:** https://pascope.github.io/followcup/

FollowCUP confronta le fonti ufficiali italiane sulla spesa pubblica usando il **CUP** (Codice Unico di Progetto) come chiave di lettura. L'obiettivo è semplice: capire se i dati raccontano la stessa storia o se qualcosa va verificato.

Qui trovi solo la **demo statica** per GitHub Pages: 3 casi reali già verificati, uno per ciascun esito possibile. Non serve installare nulla, apri il link qui sopra e prova.

![Schermata iniziale di FollowCUP](screenshot-hero.png)

![I tre esiti possibili](screenshot-esempi.png)

![Demo in azione: dal caso reale al verdetto](followcup-demo.gif)

## Come funziona

1. **Scegli un caso reale** tra i 3 già pronti nella demo.
2. FollowCUP mostra il risultato **fonte per fonte**, senza nascondere i dati in un unico numero.
3. Dal confronto nasce un **verdetto**: coerente, da verificare o dati insufficienti.
4. Quando la fonte dispone della localizzazione, il progetto appare su una **mappa indicativa**, con i link per scaricare il dossier in testo, PDF e Word.

## Le fonti confrontate

- **OpenCUP / PNRR**: anagrafica ufficiale dei progetti con Codice Unico di Progetto.
- **ANAC**: gare e appalti pubblici.
- **MOP (Ragioneria Generale dello Stato)**: monitoraggio delle opere pubbliche.
- **SILOS (Camera dei Deputati, Servizio Studi)**: opere e lotti strategici monitorati.
- **Italia Domani / ReGiS**: monitoraggio dedicato ai progetti PNRR.

## Come leggere il verdetto

Tre esiti possibili:

- **Coerente**: le fonti raccontano la stessa storia (stesso importo, stessa gara, stesso stato dei lavori).
- **Attenzione**: qualcosa non torna del tutto, da controllare (non necessariamente un errore).
- **Parziale**: dati insufficienti in alcune fonti per un giudizio completo.

Nella pagina trovi anche **i criteri esatti**, con le soglie e le regole usate per ogni fonte.

## Principio guida: mai dati inventati

Ogni numero mostrato riporta la fonte originale, con titolare, dataset e licenza. I dati della demo sono una **fotografia fissa**: vengono generati una volta dal tool completo in locale e non si aggiornano da soli. Non mostriamo una data di aggiornamento se non possiamo verificarla. Il tool completo, non incluso in questo repository, usa dataset scaricati e indicizzati in locale, senza chiamare le banche dati in tempo reale.

## Dettagli tecnici

Per chi vuole dare un'occhiata più da vicino:

- **Nessun framework e nessun passaggio di build**: un singolo file HTML con CSS e JavaScript inline, pronto per GitHub Pages.
- **Nessun server dietro**: all'apertura la pagina prova a contattare un backend dal vivo (`/api/health`). Se non risponde, come su GitHub Pages, passa automaticamente ai 3 casi precaricati in `demo-data/`. Stesso codice e stessa interfaccia, cambia solo la fonte dei dati.
- **`demo-data/`** contiene, per ogni CUP demo, un `watchdog.json` con il confronto fonte per fonte e il verdetto, più il dossier scaricabile in `.txt`, `.pdf` e `.docx`. I file sono generati una volta dal tool completo in locale.
- **Il tool completo** usa un backend Python/FastAPI e dataset delle fonti indicizzati in locale. Non è incluso in questo repository: qui trovi solo la demo statica.
- Il workflow GitHub Actions in `.github/workflows/` controlla a ogni push che i JSON siano validi e che ogni caso abbia tutti i file dossier.

## Cos'è e cosa non è

FollowCUP è un progetto personale, non un servizio ufficiale di una pubblica amministrazione. I dati provengono da fonti pubbliche open data e le licenze con le attribuzioni sono indicate in fondo alla pagina.

## Licenza

Il codice di questa demo è distribuito con licenza [MIT](LICENSE). I dati in `demo-data/` mantengono le licenze delle fonti originali, indicate nella pagina.

## Autore

Progetto personale di [@pascope](https://github.com/pascope).
