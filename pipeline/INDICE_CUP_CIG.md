# Indice CUP → CIG

*Pagina generata il 2026-12-19 da `indice_pubblico.py`. I numeri vengono dal file, non si scrivono a mano.*

Il legame fra un **CUP** (il codice unico del progetto, cioè l'opera finanziata) e i suoi **CIG** (i codici di gara, cioè gli appalti con cui quell'opera si realizza) in un file solo, in una forma comoda da usare.

Si scarica dalla pagina delle **release** di questo repository: `cup_cig_2026-12.csv.gz`

| | |
|---|---|
| righe (coppie CUP–CIG) | **5.390.739** |
| CUP distinti | **1.596.964** |
| righe che riguardano le tre misure | **30.225** |
| CUP delle tre misure | **4.611** |
| peso del file | **67,6 MB** |
| impronta sha256 | `e51714c9cd793475659d7096c4a2d776ead804f7585e292a50f84f07c4e2d2f1` |
| licenza | ANAC CC BY 4.0 — i dati sono di ANAC |
| fonte | ANAC, Banca Dati Nazionale dei Contratti Pubblici, dataset «cup» |

## Le colonne

| colonna | che cos'è |
|---|---|
| `cup` | codice unico del progetto (15 caratteri) |
| `cig` | codice identificativo della gara |
| `misura` | `medie_opere`, `rigenerazione_urbana`, `pui` se il CUP appartiene a una delle tre misure del Ministero dell'interno; vuoto se no |

È un CSV con separatore `;`, compresso con gzip, codifica UTF-8. Si legge con `pandas.read_csv(..., sep=";", dtype=str)` o con `csv` standard.

## Che cosa vuol dire, e che cosa no

- Dice: per quel CUP **esistono** questi CIG nella banca dati ANAC.
- Non dice: che quell'appalto sia tutto il progetto. Un CUP può avere più CIG (una gara per lotto, o più gare in anni diversi) e può non averne nessuno (accordo quadro, esecuzione in economia, affidamento sotto soglia senza CIG).
- Non dice: che quell'appalto abbia un esito. Gli esiti stanno nel dataset «aggiudicazioni», i ribassi e le offerte pure.
- Non contiene importi: la base d'asta e l'aggiudicato stanno in altre due fonti. I segnali incrociati che li usano sono in `bollettini/AAAA-MM-segnali.md`.

## Come si rifà

```powershell
python scarica_tutte.py --set cup          # 84 MB dal sito ANAC
python costruisci_indici.py --cosa cup_cig
python indice_pubblico.py                  # scrive il CSV compresso e questo file
```

Tempo: meno di due minuti. Il file che si ottiene è lo stesso — a parità di dati — di quello pubblicato fra le release, e l'impronta sha256 scritta qui sopra serve a verificarlo.

---

*Se si usa questo indice, va citata la fonte originale — ANAC, Banca Dati Nazionale dei Contratti Pubblici, dataset «cup», licenza CC BY 4.0 — insieme a questa raccolta.*
