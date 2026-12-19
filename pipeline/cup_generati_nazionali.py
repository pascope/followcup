# -*- coding: utf-8 -*-
"""Quanti CUP nuovi nascono ogni mese, in tutta Italia.

L'unico campo che lo dice è `DATA_GENERAZIONE_CUP`, che sta nell'archivio OpenCUP completo
(3,2 GB, 20 file, 12,1 milioni di CUP) e non nell'indice del backend. Il lavoro si fa una
volta: si scarica l'archivio, se ne contano le righe per mese, si salva il conteggio
(`fonti/opencup/cup_generati_nazionali.json`, pochi KB) e l'archivio si cancella di nuovo.

Uso: python _cup_generati_nazionali.py
"""
import json
import re
import sys
import tempfile
import time
import zipfile
from collections import Counter
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import duckdb  # noqa: E402
import requests  # noqa: E402

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
URL = "https://www.opencup.gov.it/portale/documents/21195/299152/OpendataComplessivo.zip"
TEMP = PIPE / ".tmp"
ARCHIVIO = TEMP / "OpendataComplessivo.zip"
USCITA = CFG.fonti / "opencup" / "cup_generati_nazionali.json"

MESI = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8,
        "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
RX = re.compile(r"^(\d{1,2})-([A-Z]{3})-(\d{4})$")


def scarica():
    TEMP.mkdir(parents=True, exist_ok=True)
    if ARCHIVIO.exists() and ARCHIVIO.stat().st_size > 3_000_000_000:
        print("archivio già presente (%.2f GB)" % (ARCHIVIO.stat().st_size / 1e9))
        return
    print("scarico l'archivio OpenCUP completo (3,2 GB)…", flush=True)
    with requests.get(URL, stream=True, timeout=3600,
                      headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"}) as r:
        r.raise_for_status()
        with open(ARCHIVIO, "wb") as out:
            for blocco in r.iter_content(4 << 20):
                out.write(blocco)
    print("scaricato: %.2f GB" % (ARCHIVIO.stat().st_size / 1e9), flush=True)


def normalizza(valore: str):
    m = RX.match((valore or "").strip().upper())
    if not m:
        return None
    return "%s-%02d" % (m.group(3), MESI[m.group(2)])


def main():
    scarica()
    con = duckdb.connect()
    # L'archivio ha più righe che CUP (27 milioni di righe per 12,1 milioni di CUP): si contano
    # i CUP DISTINTI per mese, non le righe, altrimenti si gonfia il numero.
    con.execute("create table cup_mese(cup varchar, mese varchar)")
    with zipfile.ZipFile(ARCHIVIO) as z:
        nomi = sorted(n for n in z.namelist() if n.lower().endswith(".csv"))
        for i, nome in enumerate(nomi, 1):
            inizio = time.time()
            with tempfile.TemporaryDirectory() as tmp:
                locale = Path(tmp) / "parte.csv"
                with z.open(nome) as dentro, open(locale, "wb") as fuori:
                    while True:
                        blocco = dentro.read(1 << 22)
                        if not blocco:
                            break
                        fuori.write(blocco)
                con.execute(f"create or replace table parte as select CUP as cup, "
                            f"DATA_GENERAZIONE_CUP as data from read_csv('{locale.as_posix()}', delim=';', "
                            f"quote='\"', header=true, all_varchar=true)")
                righe = con.execute("select cup, data from parte").fetchall()
                da_inserire = []
                for cup, data in righe:
                    m = normalizza(data)
                    if m and cup:
                        da_inserire.append((cup, m))
                con.executemany("insert into cup_mese values (?, ?)", da_inserire)
                con.execute("drop table parte")
            print("   %2d/%2d %s  %5.1fs (%d righe con data)"
                  % (i, len(nomi), nome, time.time() - inizio, len(da_inserire)), flush=True)
        conta = {mese: quante for mese, quante in con.execute(
            "select mese, count(distinct cup) from cup_mese group by mese order by mese").fetchall()}
        totale = con.execute("select count(distinct cup) from cup_mese").fetchone()[0]
    con.close()

    USCITA.parent.mkdir(parents=True, exist_ok=True)
    USCITA.write_text(json.dumps({
        "fonte": "OpenCUP, archivio completo: campo DATA_GENERAZIONE_CUP, CUP distinti per mese",
        "scaricato_il": time.strftime("%Y-%m-%d"),
        "cup_distinti": totale,
        "mesi": conta,
    }, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("[OK] %s — %d mesi, %d CUP distinti con data di generazione"
          % (USCITA, len(conta), totale))
    ARCHIVIO.unlink(missing_ok=True)
    print("archivio rimosso di nuovo (restano solo i conteggi)")


if __name__ == "__main__":
    main()
