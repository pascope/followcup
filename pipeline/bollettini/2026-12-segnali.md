# Segnali incrociati — 2026-12

*Generato il 2026-12-19 da `segnali.py`. Ogni numero nasce dall'incrocio di due o più fonti pubbliche; accanto a ciascuno c'è che cosa vuol dire e che cosa **non** vuol dire. I CSV con i dettagli sono in `istantanee/2026-12/segnali.json`.*

| misura | CUP | CIG | senza gara | gara senza esito | aggiudicati senza SAL | SAL senza pagamenti | costo diverso | assenti da OpenCUP |
|---|---|---|---|---|---|---|---|---|
| **Medie opere (comma 139)** | 1.739 | 7.811 | 57 (3,3%) | 146 (8,4%) | 4.129 su 4.272 (96,7%) | 0 (0,0%) | — | 3 (0,2%) |
| **Rigenerazione urbana** | 2.264 | 16.464 | 17 (0,8%) | 22 (1,0%) | 9.030 su 10.485 (86,1%) | 1 (0,0%) | — | 0 (0,0%) |
| **Piani Urbani Integrati** | 608 | 4.977 | 2 (0,3%) | 4 (0,7%) | 2.944 su 3.313 (88,9%) | 0 (0,0%) | 115 su 608 | 0 (0,0%) |

## Come si legge

- **senza gara** — CUP finanziati per cui non risulta nessun CIG nell'indice CUP→CIG di ANAC. *Non vuol dire*: che i lavori non si facciano — può essere un accordo quadro, un'esecuzione in economia, o un CIG registrato sotto un altro CUP.
- **gara senza esito** — CUP con almeno un CIG, ma nessuno risulta aggiudicato. *Non vuol dire*: che la gara sia persa — l'aggiudicazione può non essere ancora comunicata, o essere in un dataset ANAC in ritardo.
- **aggiudicato senza sal** — CIG aggiudicati di cui non risulta nessuno stato di avanzamento. *Non vuol dire*: che il lavoro non sia in corso — i SAL vengono trasmessi alla banca dati ANAC dalle stazioni appaltanti, e la copertura è bassa.
- **sal senza pagamenti** — CUP con finanziamento PNRR e almeno un SAL, ma nessun pagamento PNRR. *Non vuol dire*: che nulla sia stato pagato — il pagamento PNRR può essere registrato con altro CUP o altro codice locale, o essere in corso.
- **costo diverso** — costo del progetto in OpenCUP diverso dall'importo del decreto per più del 5 per cento. *Non vuol dire*: che i conti non tornino — l'importo del decreto è il contributo assegnato, il costo OpenCUP può comprendere altre fonti di finanziamento.
- **assente da opencup** — CUP del decreto che non compare nell'estratto OpenCUP dei perimetri. *Non vuol dire*: che il CUP non esista — può essere così recente da non essere ancora censito, o avere una diversa intestazione.

Da quanto tempo sono finanziati i perimetri: medie opere 21 mesi dal decreto, rigenerazione urbana 21, PUI 30 (soglia di attesa usata qui: 18 mesi).

**Quanto sono coperti gli stati di avanzamento.** Il segnale «aggiudicati senza SAL» va letto con questo numero accanto: la banca dati ANAC degli stati di avanzamento copre solo una parte dei contratti, quindi la maggior parte dei CIG non ha un SAL semplicemente perché non è stato trasmesso. Medie opere (comma 139) **2,2%** (168 su 7.811 CIG) · Rigenerazione urbana **9,0%** (1.483 su 16.464 CIG) · Piani Urbani Integrati **7,5%** (372 su 4.977 CIG).

### Piani Urbani Integrati — gli scostamenti di costo più grandi

| CUP | importo del decreto | costo in OpenCUP | scarto |
|---|---|---|---|
| `I68E22000020001` | 1,6 M€ | 16,8 M€ | 929,1% |
| `J27H22001730009` | 0,4 M€ | 1,4 M€ | 283,3% |
| `I95I21000020005` | 0,9 M€ | 2,5 M€ | 181,8% |
| `I98C21000020005` | 0,9 M€ | 2,5 M€ | 181,3% |
| `I93C22000030001` | 2,9 M€ | 7,1 M€ | 146,1% |

---

_I segnali dicono dove guardare, non che cosa è successo. Un CUP senza CIG può avere i lavori in economia; un CIG senza SAL può avere una comunicazione che non è ancora arrivata; un costo diverso può comprendere altre fonti di finanziamento. Per ognuno di questi casi la domanda giusta è una: chiedere all'ente che ha in bilancio l'opera._
