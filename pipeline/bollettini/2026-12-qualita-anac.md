# Quanto è pulito il dato ANAC — 2026-12

*Generato il 2026-12-19 da `qualita_anac.py`. Non dice che cosa succede nel mondo: dice quanto ci si può fidare delle fonti che leggiamo. La finestra sono gli ultimi 4 file mensili dei CIG.*

| mese del file | righe | CIG distinti | righe ripetute | senza luogo | senza importo | data illeggibile | con esito | già visti in un altro mese |
|---|---|---|---|---|---|---|---|---|
| 2026_09 | 168.977 | 162.176 | 4,0% | 2,0% | 0,1% | 0,0% | 84,7% | 0,0% |
| 2026_10 | 565.864 | 544.422 | 3,8% | 1,3% | 0,0% | 0,0% | 76,1% | 5,5% |
| 2026_11 | 122.112 | 118.397 | 3,0% | 5,1% | 0,1% | 0,0% | 73,9% | 25,8% |
| 2026_12 | 241.682 | 232.266 | 3,9% | 2,6% | 0,2% | 0,0% | 89,6% | 11,6% |

## Il dataset «aggiudicazioni»

| | |
|---|---|
| righe | 4.862.077 |
| aggiudicate | 4.846.086 (99,7%) |
| aggiudicate senza importo | 27.592 (0,6% delle aggiudicate) |
| date di aggiudicazione illeggibili | **0,9%** |
| righe senza CIG | 0 |

## Come si legge

- **righe ripetute**: lo stesso CIG più volte nello stesso file mensile. ANAC pubblica solo l'ultima versione buona di un bando e segna le altre con `flag_prevalente`: chi conta le righe invece dei CIG distinti gonfia i numeri.
- **già visti in un altro mese**: dal 2026 i file sono **delta** e contengono anche bandi pubblicati prima. Contare i CIG per mese senza togliere i doppioni gonfia i flussi.
- **il CUP non c'è**: i file mensili dei CIG non hanno la colonna del progetto. È il motivo per cui il legame CUP → CIG si costruisce dal dataset «cup» di ANAC, che è un altro file.
- **senza luogo**: manca il codice ISTAT del comune. Dove c'è, si può dire dove si spende.
- **data illeggibile**: la data non è nella forma `AAAA-MM-GG` (nel dataset delle aggiudicazioni è un problema serio: quelle date si usano poco proprio per questo).

---

*Nessuno di questi numeri è un'accusa ad ANAC: una banca dati grande raccoglie anche quello che le stazioni appaltanti le mandano. Sono i numeri che servono a sapere quanto pesare un dato quando lo si usa.*
