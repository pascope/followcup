# Avanzamento e ritardi dei lavori — 2026-12

*Generato il 2026-12-20 dal dataset ANAC «stati di avanzamento» (SAL). Un SAL è uno stato di avanzamento: dice quanti lavori sono stati eseguiti a quella data, se sono in orario, e quanto è stato certificato.*

| | |
|---|---|
| CIG con almeno un SAL | **343.824** |
| SAL in tutto il file | **1.274.801** |
| SAL con data credibile | 1.274.556 |
| SAL **in ritardo** | 32.813 (2,6%) |
| SAL in anticipo | 7.050 (0,6%) |
| SAL con pagamento certificato | 710.041 (55,7%) |

## Il ritardo, quando c'è

| | |
|---|---|
| SAL in ritardo con i giorni dichiarati | **28.846** |
| giorni di ritardo, **mediana** | 60 |
| giorni, 9 casi su 10 entro | 260 |
| ritardo più lungo registrato | 3.485 giorni |
| ritardi oltre i 180 giorni | 4.738 |
| ritardi oltre un anno | 1.532 (5,3% dei ritardi) |

## Certificazione e proroghe

| | |
|---|---|
| importo mediano di un SAL certificato | 80.456 € |
| pagato certificato complessivo (ordine di grandezza) | 161.094,9 M€ |
| giorni fra il SAL e la certificazione del pagamento (mediana) | 4 |
| SAL con giorni di proroga | 34.861 (2,7%) |
| proroga mediana | 60 giorni |
| quanti SAL per CIG (mediana) | 2 |

## Anno per anno (gli ultimi sei)

| anno | SAL | in ritardo | quota | importo mediano del SAL | certificati |
|---|---|---|---|---|---|
| 2021 | 68.442 | 1.715 | 2,5% | 251.218 € | 40.075 |
| 2022 | 84.051 | 2.102 | 2,5% | 222.803 € | 47.322 |
| 2023 | 122.531 | 2.691 | 2,2% | 193.368 € | 65.790 |
| 2024 | 159.275 | 3.983 | 2,5% | 62.095 € | 78.772 |
| 2025 | 152.323 | 3.034 | 2,0% | 23.200 € | 67.935 |
| 2026 | 739 | 2 | 0,3% | 13.775 € | 304 |

## Come si legge

- **Un SAL non è un pagamento**: è lo stato di avanzamento che il soggetto attuatore emette quando i lavori procedono. Il *pagamento certificato* è un'altra cosa, e c'è solo per una parte dei SAL.
- **L'importo del SAL è cumulativo** (a tutto il SAL, non a quel SAL): per questo si mostra la **mediana** e non la somma, che conterebbe più volte gli stessi lavori.
- **«In ritardo»** vuol dire che i giorni di scostamento dalla scadenza sono positivi. La mediana dei ritardi è di 60 giorni: la metà dei ritardi sta lì sotto, l'altra metà sopra. Un ritardo lungo non è un reato: può essere una proroga, un fermo, una variante.
- **Le date impossibili sono fuori**: nel file ci sono 245 righe con anni che non esistono (2924, 5025, 9202). Si scartano e si dichiara.
- **Importi**: come altrove, gli importi ANAC hanno righe sbagliate; qui si escludono quelli sopra il miliardo e si mostra la mediana. Il totale certificato è un ordine di grandezza.

---

*Dati: ANAC — Banca Dati Nazionale dei Contratti Pubblici, CC BY 4.0. Questa pagina li legge e li conta; non formula giudizi su nessuno.*
