# Stato delle fonti

*Pagina generata il 19/12/2026 da `stato_fonti.py` sulle sentinelle del 2026-12: non si scrive a mano.*

## A che punto sono i dati

| fonte | che cosa contiene oggi | nota | stato |
|---|---|---|---|
| **ANAC — CIG mensili** | ultimo mese presente: **2026_12** | 9 mesi in elenco | ok |
| **ANAC — aggiudicazioni** | ultima versione pubblicata: **20261201** | 9 versioni in elenco | in ritardo sul 2026: il dataset si riempie dopo |
| **Italia Domani — pagamenti PNRR** | estrazione del file: **16/11/2026** | versione del catalogo: 6.0 | la pagina dichiara 13/06/26, il file è del 16/11/2026 |
| **Italia Domani — progetti PNRR** | estrazione del file: **13/06/2026** | anagrafica, stato e finanziamenti dei progetti | ok |
| **OpenCUP — archivio completo** | 3,44 GB dichiarati | conteggi nazionali: 286 mesi, 12.208.256 CUP | a richiesta: si scarica quando serve |
| **ISTAT — confini e popolazione** | POSAS 2024 (popolazione), limiti generalizzati | cadenza annuale | ok |
| **OpenBDAP — pagamenti opere pubbliche** | ogni indirizzo risponde con la pagina del portale | dataset «Progetti Opere Pubbliche MOP» via OData | **in manutenzione straordinaria** |
| **Ministero dell'interno — decreti DAIT** | ultimo visto: **16 dicembre 2026** | 17 decreti in pagina | si leggono a mano: è l'evento che cambia un perimetro |

## Che cosa non risponde, e perché conta

- **OpenBDAP è in manutenzione straordinaria**: il catalogo risponde a ogni indirizzo — CKAN compreso — con la pagina del portale che lo dice. La fonte che funziona, quando torna, è l'OData proxy (`/ODataProxy/MdData('<dataset>@rgs')/DataRows`). Finché dura, i pagamenti delle opere pubbliche non si possono leggere dal vivo.
- **Le banche dati italiane non si lasciano scaricare da un datacenter**: il 19/12/2026, provando a far girare il rinnovo su GitHub Actions, ANAC ha risposto `403` e il sito di Italia Domani non ha risposto (102 file su 105 irraggiungibili da lì). Per questo il rinnovo si fa da una rete normale.

---

*Le date che contano sono quelle scritte dentro i file: la pagina del catalogo di Italia Domani può dichiarare una data diversa da quella dell'estrazione, e vale la seconda. Il catalogo completo delle fonti, con indirizzi e impronte, è `manifest.json`; la descrizione di ognuna è in `MAPPA_FONTI.md`.*
