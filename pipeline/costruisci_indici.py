# -*- coding: utf-8 -*-
"""I due indici che servono alla pipeline, costruiti dalle fonti pubbliche già scaricate.

    indice CUP -> CIG   dal dataset ANAC «cup» (fonti/anac/cup.zip): per ogni CUP i suoi CIG
    archivio dei bandi  dai file mensili ANAC dei CIG (fonti/anac/cig_AAAA_MM.zip): solo i CIG
                        che compaiono nell'indice CUP -> CIG, con esito e importo del lotto

Tutti e due sono in SQLite, in `indici/`, e li usano `ciclo_mensile.py` e `flussi.py`. Si può
lanciare anche solo uno dei due:

    python costruisci_indici.py                 # tutti e due
    python costruisci_indici.py --cosa cup_cig  # solo il ponte CUP -> CIG (un paio di minuti)
    python costruisci_indici.py --cosa gare     # solo l'archivio dei bandi (una ventina di minuti)
    python costruisci_indici.py --forza         # ricostruisce anche se ci sono già

Licenza dei dati: ANAC — Banca Dati Nazionale dei Contratti Pubblici, CC BY 4.0.
"""
import argparse
import csv
import io
import json
import sqlite3
import sys
import time
import zipfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

# campi tenuti nel record compatto del bando (nome nel CSV ANAC -> nome nel record)
CAMPI = {
    "cig": "cig",
    "ESITO": "ESITO",
    "importo_complessivo_gara": "importo_complessivo_gara",
    "importo_lotto": "importo_lotto",
    "data_pubblicazione": "data_pubblicazione",
    "anno_pubblicazione": "anno_pubblicazione",
    "mese_pubblicazione": "mese_pubblicazione",
    "flag_prevalente": "flag_prevalente",
    "numero_gara": "numero_gara",
    "n_lotti_componenti": "n_lotti_componenti",
    "denominazione_amministrazione_appaltante": "ente",
    "descrizione_cpv": "cpv",
}


def _apri_zip_csv(percorso: Path):
    """Apre lo zip e restituisce (zip, nome del CSV dentro)."""
    z = zipfile.ZipFile(percorso)
    nomi = [n for n in z.namelist() if n.lower().endswith(".csv")]
    if not nomi:
        z.close()
        raise SystemExit("nessun CSV dentro %s" % percorso)
    return z, nomi[0]


def _importo(record: dict) -> float:
    for campo in ("importo_complessivo_gara", "importo_lotto"):
        try:
            valore = float(str(record.get(campo) or "0").replace(",", "."))
        except (TypeError, ValueError):
            continue
        if valore:
            return round(valore, 2)
    return 0.0


# --------------------------------------------------------------------------- CUP -> CIG
def costruisci_cup_cig(forza: bool = False) -> int:
    sorgente = CFG.fonti / "anac" / "cup.zip"
    uscita = CFG.cup_cig
    if not sorgente.exists():
        print("manca %s: lancia prima scarica_tutte.py" % sorgente)
        return 1
    if uscita.exists() and not forza:
        print("indice CUP -> CIG già presente: %s (--forza per rifarlo)" % uscita)
        return 0

    t0 = time.time()
    uscita.parent.mkdir(parents=True, exist_ok=True)
    if uscita.exists():
        uscita.unlink()
    con = sqlite3.connect(str(uscita))
    con.execute("PRAGMA journal_mode=OFF")
    con.execute("PRAGMA synchronous=OFF")
    con.execute("CREATE TABLE cup_cig (cup TEXT NOT NULL, cig TEXT NOT NULL)")
    coppie, lette, batch = 0, 0, []
    z, nome = _apri_zip_csv(sorgente)
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        for r in csv.DictReader(testo, delimiter=";"):
            lette += 1
            cup = (r.get("CUP") or "").strip().upper()
            cig = (r.get("CIG") or "").strip()
            if len(cup) == 15 and cig:
                batch.append((cup, cig))
                coppie += 1
                if len(batch) >= 20000:
                    con.executemany("INSERT INTO cup_cig VALUES (?, ?)", batch)
                    batch = []
            if lette % 2_000_000 == 0:
                print("   %d righe lette · %d coppie (%.0f s)" % (lette, coppie, time.time() - t0))
    if batch:
        con.executemany("INSERT INTO cup_cig VALUES (?, ?)", batch)
    con.execute("CREATE INDEX idx_cup_cig_cup ON cup_cig (cup)")
    con.commit()
    n = con.execute("SELECT COUNT(*) FROM cup_cig").fetchone()[0]
    con.close()
    z.close()
    print("indice CUP -> CIG: %s coppie in %.0f s -> %s (%.0f MB)"
          % (format(n, ","), time.time() - t0, uscita, uscita.stat().st_size / 1e6))
    return 0


def cig_collegati() -> set:
    con = sqlite3.connect("file:%s?mode=ro" % CFG.cup_cig, uri=True)
    try:
        return {str(r[0]).strip().upper() for r in con.execute("SELECT DISTINCT cig FROM cup_cig") if r[0]}
    finally:
        con.close()


# --------------------------------------------------------------------------- archivio dei bandi
def costruisci_gare(forza: bool = False) -> int:
    cartella = CFG.fonti / "anac"
    uscita = CFG.gare
    files = sorted(cartella.glob("cig_*.zip"))
    if not files:
        print("nessun file mensile in %s: lancia prima scarica_tutte.py" % cartella)
        return 1
    if not CFG.cup_cig.exists():
        print("manca l'indice CUP -> CIG: lancia prima costruisci_indici.py --cosa cup_cig")
        return 1
    if uscita.exists() and not forza:
        print("archivio dei bandi già presente: %s (--forza per rifarlo)" % uscita)
        return 0

    t0 = time.time()
    print("file mensili: %d (%s … %s)" % (len(files), files[0].name, files[-1].name))
    interesse = cig_collegati()
    print("CIG collegati a un CUP: %d (%.0f s)" % (len(interesse), time.time() - t0))

    uscita.parent.mkdir(parents=True, exist_ok=True)
    tmp = uscita.with_suffix(".costruzione")
    if tmp.exists():
        tmp.unlink()
    con = sqlite3.connect(str(tmp))
    con.execute("PRAGMA journal_mode=OFF")
    con.execute("PRAGMA synchronous=OFF")
    con.execute("CREATE TABLE gare (cig TEXT PRIMARY KEY, mese TEXT, esito TEXT, "
                "importo REAL, record TEXT)")
    con.execute("CREATE TABLE meta (chiave TEXT PRIMARY KEY, valore TEXT)")

    righe_lette, mesi = 0, []
    for percorso in files:
        mese = percorso.stem.replace("cig_", "")
        mesi.append(mese)
        # dentro un file mensile un CIG può comparire più volte (rettifiche): vince la riga
        # con flag_prevalente = 1, non l'ultima letta per caso
        per_cig: dict = {}
        lette = 0
        z, nome = _apri_zip_csv(percorso)
        with z.open(nome) as fh:
            testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
            for r in csv.DictReader(testo, delimiter=";"):
                cig = (r.get("cig") or "").strip().upper()
                if not cig or cig not in interesse:
                    continue
                lette += 1
                prevalente = (r.get("flag_prevalente") or "").strip() == "1"
                if cig in per_cig and not prevalente:
                    continue
                record = {}
                for nome_csv, nome_rec in CAMPI.items():
                    if r.get(nome_csv) not in (None, ""):
                        record[nome_rec] = r[nome_csv]
                record.setdefault("mese_pubblicazione", mese)
                esito = (record.get("ESITO") or "").strip().upper()
                per_cig[cig] = (cig, mese, esito, _importo(record),
                                json.dumps(record, ensure_ascii=False))
        z.close()
        batch = list(per_cig.values())
        for i in range(0, len(batch), 20000):
            con.executemany("INSERT OR REPLACE INTO gare VALUES (?,?,?,?,?)", batch[i:i + 20000])
        con.commit()
        righe_lette += lette
        print("   %s: %7d righe lette, %7d gare collegate a un CUP  (%.0f s)"
              % (mese, lette, len(batch), time.time() - t0), flush=True)

    con.execute("CREATE INDEX idx_gare_cig ON gare (cig)")
    con.execute("CREATE INDEX idx_gare_mese ON gare (mese)")
    n_gare = con.execute("SELECT COUNT(*) FROM gare").fetchone()[0]
    esiti = {r[0]: r[1] for r in con.execute(
        "SELECT esito, COUNT(*) FROM gare GROUP BY esito ORDER BY 2 DESC LIMIT 8")}
    meta = {
        "fonte": "ANAC — Banca Dati Nazionale dei Contratti Pubblici, dataset «CIG»",
        "licenza": "CC BY 4.0",
        "costruito_il": time.strftime("%Y-%m-%d"),
        "mesi": json.dumps(mesi),
        "primo_mese": mesi[0], "ultimo_mese": mesi[-1], "n_mesi": str(len(mesi)),
        "righe_lette": str(righe_lette), "gare": str(n_gare),
        "esiti": json.dumps(esiti, ensure_ascii=False),
        "cig_ricercati": str(len(interesse)),
    }
    con.executemany("INSERT OR REPLACE INTO meta VALUES (?,?)", list(meta.items()))
    con.commit()
    con.close()
    if uscita.exists():
        uscita.unlink()
    tmp.replace(uscita)
    print("archivio dei bandi: %d gare in %.0f s -> %s (%.0f MB)"
          % (n_gare, time.time() - t0, uscita, uscita.stat().st_size / 1e6))
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Costruisce gli indici locali della pipeline CUP.")
    ap.add_argument("--cosa", choices=["tutto", "cup_cig", "gare"], default="tutto")
    ap.add_argument("--forza", action="store_true", help="ricostruisce anche se l'indice c'è già")
    args = ap.parse_args()
    esito = 0
    if args.cosa in ("tutto", "cup_cig"):
        esito |= costruisci_cup_cig(args.forza)
    if args.cosa in ("tutto", "gare"):
        esito |= costruisci_gare(args.forza)
    return esito


if __name__ == "__main__":
    sys.exit(main())
