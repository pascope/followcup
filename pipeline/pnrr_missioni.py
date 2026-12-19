# -*- coding: utf-8 -*-
"""Il PNRR per missione: finanziato, pagato, e a che punto sono i progetti.

Le due fonti sono i file di Italia Domani:
  * `PNRR_Progetti.csv.gz` — un progetto per CUP: missione, componente, misura, stato, importi per
    fonte di finanziamento, date di inizio e fine **previste ed effettive**;
  * `PNRR_Pagamenti_di_Progetto.csv.gz` — pagato e finanziato per CUP, con la data di estrazione
    scritta dentro il file.

Da qui: per missione (e per componente) quanto è finanziato, quanto è pagato, quanti progetti sono
in corso e quanti hanno già passato la data di fine prevista senza una data effettiva.

Uso: python pnrr_missioni.py [--mese 2026-12]
Scrive `istantanee/AAAAMM/pnrr.json` e `bollettini/AAAAMM-pnrr.md`.
"""
import argparse
import csv
import gzip
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

ISTANTANEE = CFG.istantanee
BOLLETTINI = CFG.bollettini
FONTI = CFG.fonti

NOMI_MISSIONI = {
    "M1": "Digitalizzazione, innovazione, competitività e cultura",
    "M2": "Rivoluzione verde e transizione ecologica",
    "M3": "Infrastrutture per una mobilità sostenibile",
    "M4": "Istruzione e ricerca",
    "M5": "Inclusione e coesione",
    "M6": "Salute",
    "M7": "Coesione e inclusione (REPowerEU)",
}


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def quota(parte, totale):
    return round(100 * parte / totale, 1) if totale else None


def numero(v):
    """Numero, in tutti e due i formati: ANAC scrive 1215000.0, Italia Domani 8026,14."""
    testo = str(v or "0").strip()
    if not testo:
        return 0.0
    if "," in testo:
        testo = testo.replace(".", "").replace(",", ".")
    try:
        return float(testo)
    except ValueError:
        return 0.0


def data_di(testo: str):
    """'19/12/2026' oppure '2026-12-19' → date. None se non si legge."""
    testo = (testo or "").strip()
    if not testo:
        return None
    m = re.match(r"^(\d{2})/(\d{2})/(\d{4})$", testo)
    if m:
        try:
            return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
        except ValueError:
            return None
    m = re.match(r"^(\d{4})-(\d{2})-(\d{2})", testo)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    return None


def leggi_progetti() -> tuple:
    """Un record per CUP (la prima riga che si incontra), con la missione e le date."""
    percorso = FONTI / "italia_domani" / "PNRR_Progetti.csv.gz"
    progetti, estrazione, righe = {}, None, 0
    if not percorso.exists():
        return progetti, estrazione, righe
    with gzip.open(percorso, "rt", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            righe += 1
            if estrazione is None:
                estrazione = (r.get("Data di Estrazione") or "").strip() or None
            cup = (r.get("CUP") or "").strip()
            if not cup or cup in progetti:
                continue
            progetti[cup] = {
                "missione": (r.get("Missione") or "").strip(),
                "componente": (r.get("Componente") or "").strip(),
                "misura": (r.get("Descrizione Misura") or "").strip(),
                "stato": (r.get("Stato Avanzamento Progetto") or "").strip(),
                "finanziamento_pnrr": numero(r.get("Finanziamento PNRR")),
                "finanziamento_totale": numero(r.get("Finanziamento Totale")),
                "fine_prevista": data_di(r.get("Data Fine Progetto Prevista")),
                "fine_effettiva": data_di(r.get("Data Fine Progetto Effettiva")),
            }
    return progetti, estrazione, righe


def leggi_pagamenti(cup_cercati: set) -> tuple:
    percorso = FONTI / "italia_domani" / "PNRR_Pagamenti_di_Progetto.csv.gz"
    pagato, estrazione = defaultdict(float), None
    if not percorso.exists():
        return pagato, estrazione
    with gzip.open(percorso, "rt", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            if estrazione is None:
                estrazione = (r.get("Data di Estrazione") or "").strip() or None
            cup = (r.get("CUP") or "").strip()
            if cup in cup_cercati:
                pagato[cup] += numero(r.get("Pagamento PNRR"))
    return pagato, estrazione


def main() -> int:
    ap = argparse.ArgumentParser(description="Il PNRR per missione: finanziato, pagato, a che punto.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    args = ap.parse_args()
    oggi = date.today()

    print("progetti PNRR (Italia Domani)…")
    progetti, estrazione_progetti, righe = leggi_progetti()
    if not progetti:
        print("manca il file dei progetti: lancia prima scarica_tutte.py")
        return 1
    print("   %s righe · %s CUP distinti · estrazione %s" % (it(righe), it(len(progetti)), estrazione_progetti))

    print("pagamenti PNRR…")
    pagato, estrazione_pagamenti = leggi_pagamenti(set(progetti))
    print("   %s CUP con pagamenti · estrazione %s" % (it(len(pagato)), estrazione_pagamenti))

    per_missione = defaultdict(lambda: {"cup": 0, "in_corso": 0, "conclusi": 0, "scaduti": 0,
                                        "finanziamento_pnrr": 0.0, "finanziamento_totale": 0.0,
                                        "pagato": 0.0})
    componenti = defaultdict(lambda: {"cup": 0, "finanziamento_pnrr": 0.0, "pagato": 0.0, "scaduti": 0})
    for cup, p in progetti.items():
        m = per_missione[p["missione"] or "n.d."]
        m["cup"] += 1
        m["finanziamento_pnrr"] += p["finanziamento_pnrr"]
        m["finanziamento_totale"] += p["finanziamento_totale"]
        m["pagato"] += pagato.get(cup, 0.0)
        stato = (p["stato"] or "").lower()
        if "concluso" in stato:
            m["conclusi"] += 1
        elif "corso" in stato:
            m["in_corso"] += 1
        # scaduto: la data di fine prevista è passata e non c'è una data effettiva
        if p["fine_prevista"] and p["fine_prevista"] < oggi and not p["fine_effettiva"]:
            m["scaduti"] += 1
            c = componenti[(p["missione"] or "n.d.")]
            c["cup"] += 1
            c["finanziamento_pnrr"] += p["finanziamento_pnrr"]
            c["pagato"] += pagato.get(cup, 0.0)
            c["scaduti"] += 1
        else:
            c = componenti[(p["missione"] or "n.d.")]
            c["cup"] += 1
            c["finanziamento_pnrr"] += p["finanziamento_pnrr"]
            c["pagato"] += pagato.get(cup, 0.0)

    misure = {}
    totale = {"cup": 0, "finanziamento_pnrr": 0.0, "finanziamento_totale": 0.0, "pagato": 0.0,
              "in_corso": 0, "conclusi": 0, "scaduti": 0}
    for chiave in sorted(per_missione):
        m = per_missione[chiave]
        voce = {
            "missione": chiave,
            "nome": NOMI_MISSIONI.get(chiave, chiave),
            "cup": m["cup"], "in_corso": m["in_corso"], "conclusi": m["conclusi"], "scaduti": m["scaduti"],
            "finanziamento_pnrr": round(m["finanziamento_pnrr"], 2),
            "finanziamento_totale": round(m["finanziamento_totale"], 2),
            "pagato": round(m["pagato"], 2),
            "quota_pagata": quota(m["pagato"], m["finanziamento_pnrr"]),
            "quota_scaduti": quota(m["scaduti"], m["cup"]),
        }
        misure[chiave] = voce
        for k in ("cup", "in_corso", "conclusi", "scaduti"):
            totale[k] += m[k]
        for k in ("finanziamento_pnrr", "finanziamento_totale", "pagato"):
            totale[k] += m[k]
        print("   %-4s %7s CUP · finanziato %s · pagato %s (%s%%) · scaduti %s"
              % (chiave, it(m["cup"]), milioni(m["finanziamento_pnrr"]), milioni(m["pagato"]),
                 it(voce["quota_pagata"], 1), it(m["scaduti"])))

    uscita = {
        "mese": args.mese,
        "generato_il": oggi.isoformat(),
        "fonti": {"progetti": "Italia Domani — PNRR_Progetti.csv.gz",
                  "pagamenti": "Italia Domani — PNRR_Pagamenti_di_Progetto.csv.gz",
                  "estrazione_progetti": estrazione_progetti,
                  "estrazione_pagamenti": estrazione_pagamenti},
        "nota": "un progetto per CUP (la prima riga che si incontra: %d righe per %d CUP); "
                "«scaduto» vuol dire data di fine prevista passata e nessuna data effettiva; "
                "«pagato» è il pagamento PNRR del file dei pagamenti" % (righe, len(progetti)),
        "totale": {k: (round(v, 2) if isinstance(v, float) else v) for k, v in totale.items()},
        "totale_quota_pagata": quota(totale["pagato"], totale["finanziamento_pnrr"]),
        "missioni": misure,
    }
    (ISTANTANEE / args.mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / args.mese / "pnrr.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-pnrr.md" % args.mese)
    percorso.write_text(bollettino(uscita), encoding="utf-8")
    print("\nscritti: %s e %s" % (ISTANTANEE / args.mese / "pnrr.json", percorso))
    return 0


def bollettino(dati: dict) -> str:
    t = dati["totale"]
    righe = ["# Il PNRR per missione — %s" % dati["mese"], "",
             "*Generato il %s. Progetti e finanziamenti: file di Italia Domani con estrazione del "
             "**%s**; pagamenti: estrazione del **%s**. Un progetto per CUP.*"
             % (dati["generato_il"], dati["fonti"]["estrazione_progetti"] or "n.d.",
                dati["fonti"]["estrazione_pagamenti"] or "n.d."), "",
             "| | |", "|---|---|",
             "| progetti (CUP) | **%s** |" % it(t["cup"]),
             "| finanziato PNRR | **%s** |" % milioni(t["finanziamento_pnrr"]),
             "| finanziato totale (tutte le fonti) | %s |" % milioni(t["finanziamento_totale"]),
             "| pagato PNRR | **%s** (%s%%) |" % (milioni(t["pagato"]), it(dati["totale_quota_pagata"], 1)),
             "| in corso / conclusi | %s / %s |" % (it(t["in_corso"]), it(t["conclusi"])),
             "| **scaduti** (fine prevista passata, nessuna data effettiva) | **%s** |" % it(t["scaduti"]),
             "",
             "## Per missione", "",
             "| missione | progetti | finanziato PNRR | pagato PNRR | quota pagata | in corso | conclusi | scaduti |",
             "|---|---|---|---|---|---|---|---|"]
    for chiave, m in dati["missioni"].items():
        righe.append("| **%s** — %s | %s | %s | %s | %s%% | %s | %s | %s |" % (
            chiave, m["nome"], it(m["cup"]), milioni(m["finanziamento_pnrr"]), milioni(m["pagato"]),
            it(m["quota_pagata"], 1), it(m["in_corso"]), it(m["conclusi"]), it(m["scaduti"])))
    righe += ["",
              "## Come si legge", "",
              "- **finanziato PNRR** è quanto il PNRR finanzia quel progetto; **finanziato totale** "
              "comprende anche Stato, Regioni, Comuni, fondi UE e privati: per questo la quota pagata "
              "si calcola sul primo e non sul secondo.",
              "- **scaduto** vuol dire che la data di fine prevista è già passata e il progetto non "
              "ha ancora una data di fine effettiva. Non vuol dire che sia fermo: vuol dire che non "
              "è chiuso, e la data va guardata.",
              "- **Attenzione alla data dell'anagrafica**: i progetti sono quelli del file con "
              "estrazione scritta in testa. Un progetto la cui fine prevista cade **dopo** quella "
              "data risulta «scaduto» anche se nel frattempo è stato chiuso: la data effettiva non "
              "è ancora arrivata nel file. Con un'anagrafica di giugno, i mesi estivi contano di più.",
              "- I due file sono di rilasci diversi (progetti e pagamenti hanno estrazioni distinte): "
              "i pagamenti possono essere più freschi delle anagrafiche o viceversa. Le due date "
              "sono scritte in testa a questa pagina apposta.",
              "", "---", "",
              "*Dati dei titolari: Presidenza del Consiglio dei ministri — Italia Domani / ReGiS, "
              "CC BY 4.0. Questo foglio li legge e li somma; non aggiunge nulla.*"]
    return "\n".join(righe) + "\n"


if __name__ == "__main__":
    sys.exit(main())
