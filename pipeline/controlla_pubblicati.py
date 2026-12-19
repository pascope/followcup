# -*- coding: utf-8 -*-
"""I numeri pubblicati in `istantanee/` tengono? Si può chiedere senza avere le fonti scaricate.

Serve nel repository pubblico e nei controlli automatici: prende i mesi che hanno una sintesi e
fa i controlli sull'istantanea, sui flussi e sulla data di osservazione — non quelli sulle fonti
(manifest e sentinelle), che hanno senso solo dove le fonti ci sono. Poi fa i controlli sulle
pipeline generiche (qualità del dato, PNRR, appalti, aggiudicatari, stato delle fonti), che ci
sono anche dove le istantanee delle misure non si pubblicano.

Uso: python controlla_pubblicati.py [--mese 2026-12]
"""
import argparse
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import validatori as V  # noqa: E402


def controlla_generiche(mese) -> int:
    """I controlli sulle cinque pipeline generiche: ci sono anche senza le istantanee delle misure."""
    mesi = [p.name for p in sorted(V.ISTANTANEE.iterdir())
            if p.is_dir() and re.match(r"\d{4}-\d{2}$", p.name)] if V.ISTANTANEE.exists() else []
    if mese and mese not in mesi:
        mesi.append(mese)
    if not mesi:
        print("nessun mese da controllare.")
        return 0
    rossi = 0
    for m in sorted(mesi)[-1:]:
        esiti = V.controlla_generiche(m)
        if not esiti:
            print("CONTROLLI — %s: nessun numero delle pipeline generiche da controllare." % m)
            continue
        print("CONTROLLI (pipeline generiche) — %s" % m)
        V.stampa(esiti)
        rossi += V.riepilogo(esiti)["rosso"]
    if rossi:
        print("%d controlli rossi sui numeri pubblicati." % rossi)
        return 1
    print("I numeri pubblicati delle pipeline generiche tengono.")
    return 0


def main() -> int:
    ap = argparse.ArgumentParser(description="Controlla i numeri pubblicati, senza le fonti.")
    ap.add_argument("--mese", help="controlla solo questo mese")
    args = ap.parse_args()

    if not V.ISTANTANEE.exists():
        print("non c'è la cartella delle istantanee: %s" % V.ISTANTANEE)
        return controlla_generiche(args.mese)
    mesi = [p.name for p in sorted(V.ISTANTANEE.iterdir())
            if p.is_dir() and re.match(r"\d{4}-\d{2}$", p.name)
            and (p / "sintesi.json").exists()]
    if args.mese:
        mesi = [m for m in mesi if m == args.mese]
    if not mesi:
        print("nessuna istantanea con una sintesi: passo ai numeri delle pipeline generiche.")
        return controlla_generiche(args.mese)

    rossi_totali = 0
    for mese in mesi:
        esiti = V.controlla_tutto(mese, con_fonti=False)
        r = V.riepilogo(esiti)
        print("CONTROLLI — %s" % mese)
        V.stampa(esiti)
        print()
        rossi_totali += r["rosso"]
    if rossi_totali:
        print("%d controlli rossi: i numeri pubblicati non si possono dire." % rossi_totali)
        return 1
    print("I numeri pubblicati in istantanee/ (%s) tengono." % ", ".join(mesi))
    return 0


if __name__ == "__main__":
    sys.exit(main())
