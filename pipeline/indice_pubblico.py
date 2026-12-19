# -*- coding: utf-8 -*-
"""L'indice pubblico CUP→CIG: il legame fra un codice progetto e le sue gare, in un file unico.

Che cos'è. Nel dataset ANAC «cup» ogni riga è una coppia CUP–CIG: dice quali gare stanno sotto
un progetto finanziato. Nessuno lo pubblica in una forma comoda: qui diventa un CSV compresso con
due colonne, `cup` e `cig`.

Come nasce. Dalle fonti che stanno in `fonti/anac/cup.zip` (dataset ANAC «cup», licenza CC BY 4.0),
con `costruisci_indici.py`; qui si scrive il file compresso e la pagina di metodo.

Uso: python indice_pubblico.py [--mese 2026-12] [--cartella dist]
Scrive nella cartella di uscita:
  cup_cig_AAAAMM.csv.gz       l'indice (cup;cig)
  INDICE_CUP_CIG.json         che cos'è, quanti record, impronta sha256, data
  INDICE_CUP_CIG.md           la pagina di metodo (va nel repository)
"""
import argparse
import csv
import gzip
import hashlib
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent


def sha256(percorso: Path) -> str:
    h = hashlib.sha256()
    with open(percorso, "rb") as fh:
        for blocco in iter(lambda: fh.read(4 << 20), b""):
            h.update(blocco)
    return h.hexdigest()


def main() -> int:
    ap = argparse.ArgumentParser(description="Prepara l'indice pubblico CUP→CIG.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    ap.add_argument("--cartella", default=str(PIPE / "dist"))
    args = ap.parse_args()

    if not CFG.cup_cig.exists():
        print("manca l'indice CUP→CIG (%s): lancia prima costruisci_indici.py --cosa cup_cig" % CFG.cup_cig)
        return 1
    uscita_dir = Path(args.cartella)
    uscita_dir.mkdir(parents=True, exist_ok=True)
    csv_gz = uscita_dir / ("cup_cig_%s.csv.gz" % args.mese)

    print("perimetri…")

    print("indice: %s" % CFG.cup_cig)
    con = sqlite3.connect("file:%s?mode=ro" % CFG.cup_cig, uri=True)
    righe = 0
    cup_distinti = set()
    with gzip.open(csv_gz, "wt", encoding="utf-8", newline="", compresslevel=9) as fh:
        w = csv.writer(fh, delimiter=";")
        w.writerow(["cup", "cig"])
        for cup, cig in con.execute("select cup, cig from cup_cig"):
            if not cup or not cig:
                continue
            cup_distinti.add(cup)
            righe += 1
            w.writerow([cup, cig])
            if righe % 1_000_000 == 0:
                print("   %s coppie scritte" % format(righe, ","))
    con.close()

    impronta = sha256(csv_gz)
    byte = csv_gz.stat().st_size
    meta = {
        "cosa": "indice CUP→CIG: per ogni CUP i CIG delle sue gare",
        "colonne": ["cup", "cig"],
        "righe": righe,
        "cup_distinti": len(cup_distinti),
        "file": csv_gz.name,
        "byte": byte,
        "sha256": impronta,
        "generato_il": date.today().isoformat(),
        "fonte": "ANAC — Banca Dati Nazionale dei Contratti Pubblici, dataset «cup» (CC BY 4.0)",
        "come_si_rifa": "python scarica_tutte.py --set cup && python costruisci_indici.py --cosa cup_cig "
                        "&& python indice_pubblico.py",
    }
    (uscita_dir / "INDICE_CUP_CIG.json").write_text(
        json.dumps(meta, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    (PIPE / "INDICE_CUP_CIG.md").write_text(pagina(meta), encoding="utf-8")

    print("scritti: %s (%.1f MB, %s coppie, %s CUP distinti) e la pagina di metodo"
          % (csv_gz, byte / 1e6, format(righe, ","), format(len(cup_distinti), ",")))
    return 0


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def pagina(meta: dict) -> str:
    righe = []
    righe.append("# Indice CUP → CIG")
    righe.append("")
    righe.append("*Pagina generata il %s da `indice_pubblico.py`. I numeri vengono dal file, non si "
                 "scrivono a mano.*" % meta["generato_il"])
    righe.append("")
    righe.append("Il legame fra un **CUP** (il codice unico del progetto, cioè l'opera finanziata) e i "
                 "suoi **CIG** (i codici di gara, cioè gli appalti con cui quell'opera si realizza) "
                 "in un file solo, in una forma comoda da usare.")
    righe.append("")
    righe.append("Si scarica dalla pagina delle **release** di questo repository: `%s`" % meta["file"])
    righe.append("")
    righe.append("| | |")
    righe.append("|---|---|")
    righe.append("| righe (coppie CUP–CIG) | **%s** |" % it(meta["righe"]))
    righe.append("| CUP distinti | **%s** |" % it(meta["cup_distinti"]))
    righe.append("| peso del file | **%s MB** |" % it(meta["byte"] / 1e6, 1))
    righe.append("| impronta sha256 | `%s` |" % meta["sha256"])
    righe.append("| licenza | ANAC CC BY 4.0 — i dati sono di ANAC |")
    righe.append("| fonte | ANAC, Banca Dati Nazionale dei Contratti Pubblici, dataset «cup» |")
    righe.append("")
    righe.append("## Le colonne")
    righe.append("")
    righe.append("| colonna | che cos'è |")
    righe.append("|---|---|")
    righe.append("| `cup` | codice unico del progetto (15 caratteri) |")
    righe.append("| `cig` | codice identificativo della gara |")
    righe.append("")
    righe.append("È un CSV con separatore `;`, compresso con gzip, codifica UTF-8. Si legge con "
                 "`pandas.read_csv(..., sep=\";\", dtype=str)` o con `csv` standard.")
    righe.append("")
    righe.append("## Che cosa vuol dire, e che cosa no")
    righe.append("")
    righe.append("- Dice: per quel CUP **esistono** questi CIG nella banca dati ANAC.")
    righe.append("- Non dice: che quell'appalto sia tutto il progetto. Un CUP può avere più CIG (una "
                 "gara per lotto, o più gare in anni diversi) e può non averne nessuno (accordo "
                 "quadro, esecuzione in economia, affidamento sotto soglia senza CIG).")
    righe.append("- Non dice: che quell'appalto abbia un esito. Gli esiti stanno nel dataset «aggiudicazioni», "
                 "i ribassi e le offerte pure.")
    righe.append("- Non contiene importi: la base d'asta (archivio ANAC dei bandi) e l'importo "
                 "aggiudicato (dataset ANAC «aggiudicazioni») stanno in altre due fonti, confrontabili "
                 "con questo indice tramite il CIG.")
    righe.append("")
    righe.append("## Come si rifà")
    righe.append("")
    righe.append("```powershell")
    righe.append("python scarica_tutte.py --set cup          # 84 MB dal sito ANAC")
    righe.append("python costruisci_indici.py --cosa cup_cig")
    righe.append("python indice_pubblico.py                  # scrive il CSV compresso e questo file")
    righe.append("```")
    righe.append("")
    righe.append("Tempo: meno di due minuti. Il file che si ottiene è lo stesso — a parità di dati — di "
                 "quello pubblicato fra le release, e l'impronta sha256 scritta qui sopra serve a "
                 "verificarlo.")
    righe.append("")
    righe.append("---")
    righe.append("")
    righe.append("*Se si usa questo indice, va citata la fonte originale — ANAC, Banca Dati Nazionale dei "
                 "Contratti Pubblici, dataset «cup», licenza CC BY 4.0 — insieme a questa raccolta.*")
    return "\n".join(righe) + "\n"


if __name__ == "__main__":
    sys.exit(main())
