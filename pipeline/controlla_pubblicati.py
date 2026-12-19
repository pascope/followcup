# -*- coding: utf-8 -*-
"""I numeri pubblicati in `istantanee/` tengono? Si può chiedere senza avere le fonti scaricate.

Serve nel repository pubblico e nei controlli automatici: prende i mesi che hanno una sintesi e
fa i controlli sull'istantanea, sui flussi e sulla data di osservazione — non quelli sulle fonti
(manifest e sentinelle), che hanno senso solo dove le fonti ci sono.

Uso: python controlla_pubblicati.py [--mese 2026-12]
"""
import argparse
import re
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import validatori as V  # noqa: E402


def main() -> int:
    ap = argparse.ArgumentParser(description="Controlla i numeri pubblicati, senza le fonti.")
    ap.add_argument("--mese", help="controlla solo questo mese")
    args = ap.parse_args()

    if not V.ISTANTANEE.exists():
        print("non c'è la cartella delle istantanee: %s — niente da controllare." % V.ISTANTANEE)
        return 0
    mesi = [p.name for p in sorted(V.ISTANTANEE.iterdir())
            if p.is_dir() and re.match(r"\d{4}-\d{2}$", p.name)
            and (p / "sintesi.json").exists()]
    if args.mese:
        mesi = [m for m in mesi if m == args.mese]
    if not mesi:
        print("nessuna istantanea con una sintesi: niente da controllare.")
        return 0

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
