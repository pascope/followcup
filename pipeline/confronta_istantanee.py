# -*- coding: utf-8 -*-
"""Confronta due istantanee dello stesso mese: che cosa cambia fra l'una e l'altra.

Serve alla prova di autosufficienza: l'istantanea pubblicata è stata fatta con gli indici del
backend (più vecchi), quella rifatta oggi con gli indici costruiti dalle fonti appena scaricate.
Se i numeri tornano (o se la differenza si spiega con i dati più freschi) il repository pubblico
sta in piedi da solo.

Uso: python _confronta_istantanee.py A.json B.json [--etichette "prima" "dopo"]
"""
import argparse
import json
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

NOMI = {"medie_opere": "Medie opere", "rigenerazione_urbana": "Rigenerazione urbana",
        "pui": "Piani Urbani Integrati"}
PERCENTO = {"quota_pagata"}
CONTA = {"cup", "cig", "gare", "gare_aggiudicate", "cig_con_aggiudicazione", "cig_con_sal",
         "sal", "sal_in_ritardo", "cup_con_pagamenti"}


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def valore(campo, v):
    if v is None:
        return "n.d."
    if campo in PERCENTO:
        return it(v, 1) + " %"
    if campo in CONTA:
        return it(v)
    return it(v / 1e6, 1) + " M€"


def main() -> int:
    ap = argparse.ArgumentParser(description="Confronta due istantanee dello stesso mese.")
    ap.add_argument("a")
    ap.add_argument("b")
    ap.add_argument("--etichette", nargs=2, default=["A", "B"])
    args = ap.parse_args()

    A = json.loads(Path(args.a).read_text(encoding="utf-8"))
    B = json.loads(Path(args.b).read_text(encoding="utf-8"))
    print("A = %s (%s)" % (args.etichette[0], args.a))
    print("B = %s (%s)\n" % (args.etichette[1], args.b))

    uguali, diversi = 0, 0
    for etichetta in A.get("misure", {}):
        a, b = A["misure"][etichetta], B.get("misure", {}).get(etichetta, {})
        righe = []
        for campo in sorted(set(a) | set(b)):
            va, vb = a.get(campo), b.get(campo)
            if va == vb:
                uguali += 1
                continue
            diversi += 1
            delta = ""
            if isinstance(va, (int, float)) and isinstance(vb, (int, float)) and va:
                delta = "%+.1f%%" % ((vb - va) / va * 100)
            righe.append("   %-28s %14s -> %14s  %s" % (campo, valore(campo, va), valore(campo, vb), delta))
        if righe:
            print("%s" % NOMI.get(etichetta, etichetta))
            print("\n".join(righe))
            print()
    print("campi uguali: %d · campi diversi: %d" % (uguali, diversi))
    return 0


if __name__ == "__main__":
    sys.exit(main())
