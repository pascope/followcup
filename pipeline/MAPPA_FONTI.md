# Mappa delle fonti

*Pagina generata il 19/12/2026 da `manifest.json` con `mappa_fonti.py`: i numeri, gli indirizzi, le date e le impronte vengono dal catalogo, non si scrivono a mano.*

Che cosa usa il monitoraggio CUP, da dove viene, a che domanda risponde e quanto è fresco. Le fonti sono tutte pubbliche; per ognuna c'è la licenza. Il catalogo completo — con impronta sha256 di ogni file — è `manifest.json`, e si verifica con `python scarica_tutte.py --verifica`.

## Le fonti in locale (105 file, 2.2 GB)

| fonte | che cosa ci si prende | a che domanda risponde | file | peso | licenza | cadenza | scaricati il | freschezza |
|---|---|---|---|---|---|---|---|---|
| **ANAC — Banca Dati Nazionale dei Contratti Pubblici** | i contratti pubblicati mese per mese dal 2019: CIG, stazione appaltante, importo, esito, date, CPV. Dal 2026 il dataset è un **delta** mensile | che cosa è stato bandito, e quando | 93 | 1.692,3 MB | CC BY 4.0 | mensile | 2026-12-19 | ultimo mese presente: **2026_12** |
| **ANAC — dataset «aggiudicatari»** | chi ha vinto le gare, per CIG | chi sono gli aggiudicatari | 1 | 151,2 MB | CC BY 4.0 | mensile | 2026-12-19 | — |
| **ANAC — dataset «aggiudicazioni»** | l'esito dell'aggiudicazione per CIG: importo aggiudicato, ribasso, offerte ammesse, criterio. È **la sola fonte** dell'importo aggiudicato | quanto è stato aggiudicato, e con che sconto sulla base d'asta | 1 | 151,4 MB | CC BY 4.0 | mensile | 2026-12-19 | ultima versione pubblicata: **20261201** |
| **ANAC — dataset «cup»** | il ponte CUP→CIG: per ogni CUP i CIG delle sue gare | quali gare stanno sotto un CUP finanziato | 1 | 84,3 MB | CC BY 4.0 | mensile | 2026-12-19 | — |
| **ANAC — dataset «fonti di finanziamento»** | le fonti di finanziamento dichiarate per CIG | con quali soldi è finanziato un contratto | 1 | 40,5 MB | CC BY 4.0 | mensile | 2026-12-19 | — |
| **ANAC — dataset «lavorazioni»** | le lavorazioni dei contratti nei dati ANAC | che cosa è stato eseguito, nella banca dati ANAC | 1 | 7,8 MB | CC BY 4.0 | mensile | 2026-12-19 | — |
| **ANAC — dataset «stati di avanzamento»** | i SAL per CIG: importi certificati, date di emissione, flag di ritardo | come avanzano i lavori, secondo gli stati di avanzamento | 1 | 29,7 MB | CC BY 4.0 | mensile | 2026-12-19 | — |
| **ANAC — dataset «subappalti»** | i subappalti comunicati per CIG | quanto di un contratto finisce in subappalto | 1 | 26,7 MB | CC BY 4.0 | mensile | 2026-12-19 | — |
| **ISTAT** | i confini amministrativi generalizzati dei comuni | per collocare i progetti su una mappa | 1 | 10,5 MB | CC BY 3.0 IT | annuale | 2026-12-19 | — |
| **ISTAT** | popolazione residente per comune (POSAS 2024) | per leggere i numeri pro capite | 1 | 8,5 MB | CC BY 3.0 IT | annuale | 2026-12-19 | — |
| **ISTAT** | popolazione residente per regione (POSAS 2024) | per leggere i numeri pro capite | 1 | 0,1 MB | CC BY 3.0 IT | annuale | 2026-12-19 | — |
| **Presidenza del Consiglio — Italia Domani / ReGiS** | pagamenti e finanziamenti PNRR per CUP, con la **data di estrazione dentro il file** (colonna «Data di Estrazione») | quanto è stato pagato, e a che punto è la spesa | 1 | 6,4 MB | CC BY 4.0 | a rilascio | 2026-12-19 | estrazione del file: **16/11/2026** (la pagina dichiara 13/06/26) |
| **Presidenza del Consiglio — Italia Domani / ReGiS** | l'anagrafica dei progetti PNRR: CUP, misura, stato, risorse | che cosa finanzia il PNRR, e in che stato sta | 1 | 22,5 MB | CC BY 4.0 | a rilascio | 2026-12-19 | estrazione del file: **16/11/2026** (la pagina dichiara 13/06/26) |

## Fonti a richiesta: non si tengono in locale

| fonte | che cos'è | perché non si tiene | peso | licenza |
|---|---|---|---|---|
| **opencup_complessivo** | archivio OpenCUP completo: 12,2 milioni di CUP × 91 colonne | 3,4 GB — in locale restano l'estratto dei perimetri e i conteggi nazionali | 3,41 GB | CC BY |
| **ispra_pai** | mosaicatura ISPRA della pericolosità da frana (PAI) | 0,75 GB — serve solo per il controllo geometrico delle frane | 0,75 GB | CC BY |

Si riscaricano quando servono: l'indirizzo e l'impronta stanno nel catalogo. La sentinella controlla se sono cambiate senza scaricarle.

## Roba nostra: i file derivati

| file | che cos'è | come nasce | a che domanda risponde |
|---|---|---|---|
| `perimetri/*.csv` | i CUP dei tre perimetri (medie opere, rigenerazione urbana, PUI), con regione e importo dove sta nell'allegato | gli allegati ai decreti del Ministero dell'interno | che cosa finanziano le tre misure |
| `perimetri/_totali.json` | l'importo del perimetro quando non si ricava dai singoli CUP, con la provenienza | decreti e atti | quanto vale una misura |
| `cup_generati_nazionali.json` | quanti CUP nascono ogni mese in tutta Italia (286 mesi) | archivio OpenCUP completo, campo DATA_GENERAZIONE_CUP | quanto è grande il flusso dei CUP |
| `cup_generati_perimetri.csv.gz` | i CUP dei perimetri con la loro data di generazione | estratto OpenCUP dei perimetri | quanti CUP nuovi nascono nei perimetri |
| `indici/anac_cup/cup_cig.sqlite3` | l'indice CUP→CIG (5,4 milioni di coppie) | fonti/anac/cup.zip, con `costruisci_indici.py` | — |
| `indici/anac_bando_cig/archivio_gare.sqlite3` | le gare dei CIG dei perimetri, con esito e importo del lotto | i file mensili ANAC dei CIG, con `costruisci_indici.py` | — |

## Limiti noti e trappole

- **La data del dato si legge nel file, non nella pagina.** Il 19/12/2026 il catalogo di Italia Domani dichiarava `DATA DI OSSERVAZIONE 13/06/26` mentre il file scaricato riportava `Data di Estrazione 16/11/2026`. La data che conta è quella dentro il file.
- **Il percorso generico di Italia Domani è quello aggiornato**, la cartella datata (`opendata_giugno26/…`) è l'archivio di quel rilascio: per i Pagamenti dava il file di giugno contro quello di novembre. Lo scaricatore prende il generico e, se il file che arriva ha una data di estrazione più vecchia di quella che abbiamo, lo scarta.
- **Il dataset ANAC «aggiudicazioni» è in ritardo sul 2026**: 16.666 record datati 2026 contro 1,2 milioni nel 2025. I mesi recenti si riempiono quando ANAC lo aggiorna.
- **La base d'asta non è l'aggiudicato.** L'importo del lotto che sta nell'archivio dei bandi è il prezzo di partenza; l'importo aggiudicato sta solo nel dataset «aggiudicazioni». Sono due campi distinti (`base_asta_lotti_aggiudicati` e `aggiudicato`) e vanno confrontati, non confusi.
- **ANAC risponde vuoto agli agenti utente corti** (269 byte di pagina): serve una stringa da browser, altrimenti si scarica un file vuoto senza nessun errore.
- **ANAC e Italia Domani non rispondono ai server in cloud**: il 19/12/2026, provando a far girare il rinnovo su GitHub Actions, ANAC ha risposto 403 e il sito di Italia Domani non ha risposto. Su 105 file del catalogo, da lì 102 erano irraggiungibili; scaricava solo ISTAT. Il rinnovo perciò si fa da una rete normale, non da un datacenter.
- **OpenBDAP non è raggiungibile** (19/12/2026): ogni indirizzo — CKAN compreso — restituisce la pagina del portale con l'avviso di manutenzione straordinaria. La fonte che funziona, quando c'è, è l'OData proxy.
- **L'archivio OpenCUP completo (3,4 GB) non si tiene**: si tengono l'estratto dei perimetri e i conteggi nazionali. È una fonte «a richiesta».

---

*Le licenze sono quelle dichiarate dai titolari: ANAC CC BY 4.0; Italia Domani CC BY 4.0; ISTAT CC BY 3.0 IT; OpenCUP CC BY. I dati restano dei titolari; qui si tiene solo quello che serve a rifare i conti.*
