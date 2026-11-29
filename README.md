# FollowCUP

[![Demo online](https://img.shields.io/badge/demo-online-orange)](https://pianocottura.github.io/followcup/)
[![Licenza MIT](https://img.shields.io/badge/licenza-MIT-informational)](LICENSE)

**Demo online:** https://pianocottura.github.io/followcup/

FollowCUP confronta le fonti ufficiali italiane sulla spesa pubblica, usando il **CUP** (Codice Unico di Progetto) come chiave di lettura: OpenCUP/PNRR, gare ANAC, monitoraggio MOP (Ragioneria Generale dello Stato), SILOS (Camera dei Deputati) e Italia Domani/ReGiS. Dal confronto incrociato nasce un verdetto: le fonti raccontano la stessa storia, o no?

Questo repository contiene solo la **demo statica**, pensata per GitHub Pages: niente server dal vivo, solo 3 casi reali già verificati e precaricati (uno per ciascun esito possibile). Non richiede installazione, basta aprire il link sopra.

![Schermata iniziale di FollowCUP](screenshot-hero.jpg)

![Casi di esempio a griglia](screenshot-esempi.jpg)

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
