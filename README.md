# FollowCUP

[![Demo online](https://img.shields.io/badge/demo-online-orange)](https://pascope.github.io/followcup/)
[![Licenza MIT](https://img.shields.io/badge/licenza-MIT-informational)](LICENSE)

**Demo online:** https://pascope.github.io/followcup/

FollowCUP confronta le fonti ufficiali italiane sulla spesa pubblica, usando il **CUP** (Codice Unico di Progetto) come chiave di lettura: OpenCUP/PNRR, gare ANAC, monitoraggio MOP (Ragioneria Generale dello Stato), SILOS (Camera dei Deputati) e Italia Domani/ReGiS. Dal confronto incrociato nasce un verdetto: le fonti raccontano la stessa storia, o no?

Questo repository contiene solo la **demo statica**, pensata per GitHub Pages: niente server dal vivo, solo 3 casi reali già verificati e precaricati (uno per ciascun esito possibile). Non richiede installazione, basta aprire il link sopra.

![Schermata iniziale di FollowCUP](screenshot-hero.png)

![I tre esiti possibili](screenshot-esempi.png)

![Demo in azione: dal caso reale al verdetto](followcup-demo.gif)

## Come funziona

1. **Inserisci un CUP** (o scegli uno dei 3 casi reali già pronti nella demo).
2. FollowCUP interroga ogni fonte singolarmente e mostra il risultato **fonte per fonte**, senza nasconderlo dentro un unico numero.
3. Dal confronto tra le fonti nasce un **verdetto**: coerenti, da verificare, o dati insufficienti.
4. Quando la fonte lo dichiara, il progetto viene anche **collocato su una mappa** (indicativa, non in scala), insieme al link per scaricare il dossier completo (testo, PDF, Word).

## Le fonti confrontate

- **OpenCUP / PNRR** — anagrafica ufficiale dei progetti con Codice Unico di Progetto.
- **ANAC** — gare e appalti pubblici.
- **MOP (Ragioneria Generale dello Stato)** — monitoraggio delle opere pubbliche.
- **SILOS (Camera dei Deputati, Servizio Studi)** — opere e lotti strategici monitorati.
- **Italia Domani / ReGiS** — monitoraggio dedicato ai progetti PNRR.

## Come leggere il verdetto

Tre esiti possibili:

- **Coerente**: le fonti raccontano la stessa storia (stesso importo, stessa gara, stesso stato dei lavori).
- **Attenzione**: qualcosa non torna del tutto, da controllare (non necessariamente un errore).
- **Parziale**: dati insufficienti in alcune fonti per un giudizio completo.

Il metodo esatto (soglie, regole fonte per fonte) è spiegato nella pagina stessa, sotto "I criteri esatti".

## Principio guida: mai dati inventati

Ogni numero mostrato riporta la fonte originale, con titolare, dataset e licenza. I dati della demo sono uno scatto fisso (snapshot), generato una sola volta da un'istanza locale del tool completo: non si aggiornano da soli, e non viene dichiarata una data di aggiornamento che non sarebbe verificabile. Il tool completo (non incluso in questo repository) lavora invece su dataset bulk scaricati e indicizzati in locale, senza chiamate in tempo reale alle banche dati esterne.

## Cos'è e cosa non è

Questo è un progetto personale, non un servizio ufficiale di nessuna pubblica amministrazione. I dati mostrati provengono da fonti pubbliche open data; le relative licenze e attribuzioni sono indicate in fondo alla pagina.

## Licenza

Il codice di questa demo è distribuito con licenza [MIT](LICENSE). I dati nella cartella `demo-data/` restano soggetti alle licenze delle rispettive fonti originali (indicate in pagina).

## Autore

Progetto personale di [@pascope](https://github.com/pascope).
