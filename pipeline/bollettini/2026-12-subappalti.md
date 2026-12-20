# Il subappalto — 2026-12

*Generato il 2026-12-20 dai dataset ANAC «subappalti» (chi subappalta a chi, categoria, data) e «lavorazioni» (che tipo di lavoro è).*

| | |
|---|---|
| autorizzazioni di subappalto | **330.140** |
| gare (CIG) con almeno un subappalto | **121.030** |
| imprese che subappaltano | 12.681 |
| imprese subappaltatrici | **95.372** |
| con un solo subappalto | 52.805 (55,4% delle subappaltatrici) |
| subappalti per gara: mediana | 1 (il massimo: 764) |
| gare con più di dieci subappalti | 3.679 |

## In quali categorie (SOA)

| categoria | subappalti | quota |
|---|---|---|
| **OG1** OG 1 - EDIFICI CIVILI E INDUSTRIALI | 81.165 | 24,3% |
| **OG3** OG 3 - STRADE, AUTOSTRADE, PONTI, VIADOTTI, FERROVIE | 56.924 | 17,0% |
| **FS** FORNITURA DI SERVIZI | 41.785 | 12,5% |
| **OS30** OS 30 - IMPIANTI INTERNI ELETTRICI, TELEFONICI, RADI | 16.021 | 4,8% |
| **OG11** OG 11 - IMPIANTI TECNOLOGICI | 15.341 | 4,6% |
| **OG2** OG 2 - RESTAURO E MANUTENZIONE DEI BENI IMMOBILI SOT | 13.383 | 4,0% |
| **OS6** OS 6 - FINITURE DI OPERE GENERALI IN MATERIALI LIGNE | 12.139 | 3,6% |
| **OS28** OS 28 - IMPIANTI TERMICI E DI CONDIZIONAMENTO | 12.102 | 3,6% |

## Che lavori sono quelli subappaltati

*Il tipo di lavorazione si legge per 106.394 gare su 121.030 con subappalto (87,9%).*

| tipo di lavorazione | gare con subappalto | quota |
|---|---|---|
| MANUTENZIONE STRAORDINARIA | 35.097 | 33,0% |
| COSTRUZIONE | 27.860 | 26,2% |
| RISTRUTTURAZIONE | 13.038 | 12,3% |
| MANUTENZIONE | 10.151 | 9,5% |
| MANUTENZIONE ORDINARIA | 8.192 | 7,7% |
| RESTAURO | 3.847 | 3,6% |
| ACQUISTO | 3.691 | 3,5% |
| RECUPERO | 3.212 | 3,0% |

## Anno per anno

| anno | subappalti | gare |
|---|---|---|
| 2019 | 17.074 | 8.053 |
| 2020 | 19.177 | 9.215 |
| 2021 | 22.411 | 11.276 |
| 2022 | 23.352 | 10.945 |
| 2023 | 26.530 | 12.693 |
| 2024 | 24.730 | 10.782 |
| 2025 | 15.717 | 6.436 |
| 2026 | 44 | 40 |

## Come si legge

- **Questo dataset non ha importi**: dice *quante* autorizzazioni di subappalto sono state date e *fra chi*, non quanti soldi. Nessuna somma di euro, quindi.
- **Subappaltare è legale e regolato**: l'autorizzazione è un passaggio previsto dal codice dei contratti. Qui si contano le autorizzazioni registrate nell'anagrafe ANAC.
- **La categoria SOA** dice che lavori sono: OG 1 sono gli edifici civili, OG 3 le strade, OS 30 gli impianti elettrici. Nel file la stessa categoria è scritta in due modi («OG 1» e «OG1»): qui si unisce.
- **Le date**: 22.174 righe non hanno la data di autorizzazione e 13 hanno un anno che non esiste. Restano fuori dalla lettura per anno, e si dichiara.
- **In 957 righe chi subappalta e chi riceve il lavoro hanno lo stesso codice fiscale**: succede nelle forme consortili. Sono contate e dichiarate, non nascoste.

---

*Dati: ANAC — Banca Dati Nazionale dei Contratti Pubblici, CC BY 4.0. Questa pagina li legge e li conta; non formula giudizi su nessuno.*
