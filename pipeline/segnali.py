# -*- coding: utf-8 -*-
"""I segnali incrociati delle tre misure: dove le fonti non dicono la stessa cosa.

Ogni segnale nasce dall'incrocio di due o più fonti, e dice **che cosa si vede**, non che cosa
si sospetta: un CUP senza CIG può voler dire che la gara non è stata bandita, ma anche che i
lavori si fanno in economia o con un accordo quadro. Il bollettino lo scrive accanto a ogni
numero, e non attribuisce colpe.

I segnali (per misura e, dove ha senso, per regione):

  senza_gara            CUP del perimetro senza nessun CIG nell'indice CUP -> CIG
  gara_senza_esito      CUP con almeno un CIG, ma nessun CIG aggiudicato
  aggiudicato_senza_sal CIG aggiudicati di cui non risulta nessuno stato di avanzamento
  sal_senza_pagamenti   CUP con SAL e finanziamento PNRR, ma nessun pagamento PNRR
  costo_diverso         costo OpenCUP diverso dall'importo del decreto oltre il 5 per cento
  assente_da_opencup    CUP del decreto che non compare nell'estratto OpenCUP

Uso: python segnali.py [--mese 2026-12]
Scrive `istantanee/AAAAMM/segnali.json` e `bollettini/AAAAMM-segnali.md`.
"""
import argparse
import csv
import gzip
import io
import json
import re
import sqlite3
import sys
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
ISTANTANEE = CFG.istantanee
BOLLETTINI = CFG.bollettini
FONTI = CFG.fonti
PERIMETRI = CFG.perimetri

PROGRAMMI = {"01_Medie_opere_comma139": "medie_opere",
             "02_Rigenerazione_urbana": "rigenerazione_urbana",
             "03_PUI": "pui"}
NOMI = {"medie_opere": "Medie opere (comma 139)", "rigenerazione_urbana": "Rigenerazione urbana",
        "pui": "Piani Urbani Integrati"}
SOGLIA_COSTO = 5.0          # per cento: sotto è arrotondamento, sopra si segnala
MESI_ATTESA = 18            # mesi dal decreto oltre i quali «senza gara» diventa un segnale

# che cosa vuol dire ciascun segnale, e che cosa NON vuol dire
SIGNIFICATO = {
    "senza_gara": ("CUP finanziati per cui non risulta nessun CIG nell'indice CUP→CIG di ANAC",
                   "che i lavori non si facciano — può essere un accordo quadro, un'esecuzione in "
                   "economia, o un CIG registrato sotto un altro CUP"),
    "gara_senza_esito": ("CUP con almeno un CIG, ma nessuno risulta aggiudicato",
                         "che la gara sia persa — l'aggiudicazione può non essere ancora "
                         "comunicata, o essere in un dataset ANAC in ritardo"),
    "aggiudicato_senza_sal": ("CIG aggiudicati di cui non risulta nessuno stato di avanzamento",
                              "che il lavoro non sia in corso — i SAL vengono trasmessi alla banca "
                              "dati ANAC dalle stazioni appaltanti, e la copertura è bassa"),
    "sal_senza_pagamenti": ("CUP con finanziamento PNRR e almeno un SAL, ma nessun pagamento PNRR",
                            "che nulla sia stato pagato — il pagamento PNRR può essere registrato "
                            "con altro CUP o altro codice locale, o essere in corso"),
    "costo_diverso": ("costo del progetto in OpenCUP diverso dall'importo del decreto per più "
                      "del %d per cento" % int(SOGLIA_COSTO),
                      "che i conti non tornino — l'importo del decreto è il contributo assegnato, "
                      "il costo OpenCUP può comprendere altre fonti di finanziamento"),
    "assente_da_opencup": ("CUP del decreto che non compare nell'estratto OpenCUP dei perimetri",
                           "che il CUP non esista — può essere così recente da non essere ancora "
                           "censito, o avere una diversa intestazione"),
}


# --------------------------------------------------------------------------- letture
def leggi_perimetri() -> tuple:
    """CUP, regione e importo per CUP dei tre perimetri, con la data del decreto."""
    totali = json.loads((PERIMETRI / "_totali.json").read_text(encoding="utf-8"))
    perim = {}
    for nome_prog, chiave in PROGRAMMI.items():
        cup, regione, importo = set(), {}, {}
        with open(PERIMETRI / ("%s.csv" % nome_prog), encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                c = (r.get("cup") or "").strip()
                if not c:
                    continue
                cup.add(c)
                if (r.get("regione") or "").strip():
                    regione[c] = r["regione"].strip().upper()
                if (r.get("importo_assegnato") or "").strip():
                    importo[c] = float(r["importo_assegnato"].replace(".", "").replace(",", "."))
        perim[chiave] = {"cup": cup, "regione": regione, "importo": importo,
                         "decreto": totali.get(nome_prog, {}).get("decreto")}
    return perim, totali


def cig_dei_cup(cup: set, conn: sqlite3.Connection) -> dict:
    """Da ogni CUP ai suoi CIG (indice CUP -> CIG)."""
    fuori = {}
    elenco = sorted(cup)
    for i in range(0, len(elenco), 800):
        blocco = elenco[i:i + 800]
        ph = ",".join("?" * len(blocco))
        for c, g in conn.execute("select distinct cup, cig from cup_cig where cup in (%s)" % ph, blocco):
            if g:
                fuori.setdefault(c, set()).add(g)
    return fuori


def esiti_delle_gare(cig: set, conn: sqlite3.Connection) -> dict:
    """Per CIG: l'esito della gara (dall'archivio dei bandi ANAC)."""
    fuori = {}
    elenco = sorted(cig)
    for i in range(0, len(elenco), 800):
        blocco = elenco[i:i + 800]
        ph = ",".join("?" * len(blocco))
        for g, esito in conn.execute("select cig, esito from gare where cig in (%s)" % ph, blocco):
            fuori[g] = (esito or "").strip().upper()
    return fuori


def cig_con_sal(cig: set) -> set:
    """I CIG che hanno almeno uno stato di avanzamento (dataset ANAC «stati di avanzamento»)."""
    percorso = FONTI / "anac" / "stati-avanzamento.zip"
    trovati = set()
    if not percorso.exists() or not cig:
        return trovati
    with zipfile.ZipFile(percorso) as z:
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(nome) as fh:
            testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
            for r in csv.DictReader(testo, delimiter=";"):
                g = (r.get("cig") or "").strip()
                if g in cig:
                    trovati.add(g)
    return trovati


def pagamenti_pnrr(cup: set) -> dict:
    """Per CUP: finanziamento e pagamento PNRR (file di Italia Domani)."""
    percorso = FONTI / "italia_domani" / "PNRR_Pagamenti_di_Progetto.csv.gz"
    fuori = {}
    if not percorso.exists():
        return fuori
    with gzip.open(percorso, "rt", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            c = (r.get("CUP") or "").strip()
            if c not in cup:
                continue
            voce = fuori.setdefault(c, {"finanziamento": 0.0, "pagato": 0.0, "totale": 0.0})
            try:
                voce["finanziamento"] += float((r.get("Finanziamento PNRR") or "0").replace(",", ".") or 0)
                voce["pagato"] += float((r.get("Pagamento PNRR") or "0").replace(",", ".") or 0)
                voce["totale"] += float((r.get("Pagamento Totale") or "0").replace(",", ".") or 0)
            except ValueError:
                pass
    return fuori


def costo_opencup(cup: set) -> dict:
    """Per CUP: costo del progetto secondo OpenCUP (estratto dei perimetri)."""
    percorso = FONTI / "opencup" / "perimetri_opencup.csv.gz"
    fuori = {}
    if not percorso.exists():
        return fuori
    with gzip.open(percorso, "rt", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            c = (r.get("CUP") or "").strip()
            if c not in cup:
                continue
            try:
                costo = float((r.get("COSTO_PROGETTO") or "0").replace(",", ".") or 0)
            except ValueError:
                costo = 0.0
            if costo > fuori.get(c, 0.0):
                fuori[c] = costo
    return fuori


def mesi_da(data_iso: str, mese: str) -> int:
    """Quanti mesi sono passati da una data 'AAAA-MM-GG' al mese di riferimento."""
    try:
        a, m = (int(x) for x in data_iso.split("-")[:2])
        am, amm = (int(x) for x in mese.split("-"))
        return (am - a) * 12 + (amm - m)
    except Exception:  # noqa: BLE001
        return 0


# --------------------------------------------------------------------------- conti
def main() -> int:
    ap = argparse.ArgumentParser(description="Segnali incrociati delle tre misure.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    args = ap.parse_args()
    mese = args.mese

    print("perimetri…")
    perim, totali = leggi_perimetri()
    tutti_cup = set().union(*(perim[k]["cup"] for k in perim))
    print("   %d CUP nei tre perimetri" % len(tutti_cup))

    print("indice CUP -> CIG e archivio dei bandi…")
    conn_cup_cig = sqlite3.connect("file:%s?mode=ro" % CFG.cup_cig, uri=True)
    conn_gare = sqlite3.connect("file:%s?mode=ro" % CFG.gare, uri=True)
    per_cup = {k: cig_dei_cup(perim[k]["cup"], conn_cup_cig) for k in perim}
    tutti_cig = set().union(*(set().union(*v.values()) if v else set() for v in per_cup.values()))
    esiti = esiti_delle_gare(tutti_cig, conn_gare)
    conn_cup_cig.close()
    conn_gare.close()
    print("   %d CIG collegati ai CUP" % len(tutti_cig))

    print("stati di avanzamento, pagamenti PNRR, costi OpenCUP…")
    con_sal = cig_con_sal(tutti_cig)
    pagamenti = pagamenti_pnrr(tutti_cup)
    costi = costo_opencup(tutti_cup)
    print("   SAL per %d CIG · pagamenti per %d CUP · costi per %d CUP"
          % (len(con_sal), len(pagamenti), len(costi)))

    misure = {}
    for chiave in ("medie_opere", "rigenerazione_urbana", "pui"):
        info = perim[chiave]
        cup = info["cup"]
        cig_di_cup = per_cup[chiave]
        cig_misura = set().union(*cig_di_cup.values()) if cig_di_cup else set()
        aggiudicati = {g for g in cig_misura if esiti.get(g, "").startswith("AGGIUDICATA")}

        senza_gara = sorted(c for c in cup if c not in cig_di_cup)
        gara_senza_esito = sorted(c for c in cup
                                  if c in cig_di_cup and not (cig_di_cup[c] & aggiudicati))
        agg_senza_sal = sorted(g for g in aggiudicati if g not in con_sal)
        sal_senza_pagamenti = sorted(
            c for c in cup
            if (pagamenti.get(c, {}).get("finanziamento") or 0) > 0
            and (pagamenti.get(c, {}).get("pagato") or 0) == 0
            and any(g in con_sal for g in cig_di_cup.get(c, ())))

        # costo OpenCUP contro importo del decreto: si può fare solo dove l'importo per CUP c'è
        costi_diversi, confrontabili = [], 0
        for c, importo_atto in info["importo"].items():
            costo = costi.get(c)
            if not costo or not importo_atto:
                continue
            confrontabili += 1
            scarto = 100 * (costo - importo_atto) / importo_atto
            if abs(scarto) > SOGLIA_COSTO:
                costi_diversi.append({"cup": c, "atto": round(importo_atto, 2),
                                      "opencup": round(costo, 2), "scarto": round(scarto, 1)})
        costi_diversi.sort(key=lambda x: -abs(x["scarto"]))

        assenti = sorted(c for c in cup if c not in costi)

        def per_regione(elenco):
            conta = defaultdict(int)
            for c in elenco:
                conta[info["regione"].get(c) or "n.d."] += 1
            return dict(sorted(conta.items(), key=lambda x: -x[1]))

        misure[chiave] = {
            "cup": len(cup),
            "cig": len(cig_misura),
            "mesi_dal_decreto": mesi_da(info["decreto"] or "", mese),
            "senza_gara": {"cup": len(senza_gara), "quota": round(100 * len(senza_gara) / len(cup), 1),
                           "per_regione": per_regione(senza_gara), "cup_elenco": senza_gara},
            "gara_senza_esito": {"cup": len(gara_senza_esito),
                                 "quota": round(100 * len(gara_senza_esito) / len(cup), 1),
                                 "per_regione": per_regione(gara_senza_esito)},
            "sal_copertura": {"cig_con_sal": len(cig_misura & con_sal), "cig": len(cig_misura),
                              "quota": round(100 * len(cig_misura & con_sal) / len(cig_misura), 1)
                              if cig_misura else None},
            "aggiudicato_senza_sal": {"cig": len(agg_senza_sal),
                                      "quota": round(100 * len(agg_senza_sal) / len(aggiudicati), 1)
                                      if aggiudicati else None,
                                      "cig_aggiudicati": len(aggiudicati)},
            "sal_senza_pagamenti": {"cup": len(sal_senza_pagamenti),
                                    "quota": round(100 * len(sal_senza_pagamenti) / len(cup), 1),
                                    "per_regione": per_regione(sal_senza_pagamenti)},
            "costo_diverso": {"cup": len(costi_diversi), "confrontabili": confrontabili,
                              "soglia_perc": SOGLIA_COSTO, "primi": costi_diversi[:10]},
            "assente_da_opencup": {"cup": len(assenti), "quota": round(100 * len(assenti) / len(cup), 1)},
        }
        print("   %-22s %4d CUP · senza gara %3d · gara senza esito %3d · aggiudicati senza SAL %3d/%3d"
              % (NOME := NOMI[chiave], len(cup), len(senza_gara), len(gara_senza_esito),
                 len(agg_senza_sal), len(aggiudicati)))

    uscita = {
        "mese": mese,
        "generato_il": date.today().isoformat(),
        "fonti": {
            "perimetri": "perimetri/*.csv (allegati ai decreti)",
            "cup_cig": "ANAC — dataset «cup» (indice CUP→CIG)",
            "esiti": "ANAC — file mensili dei CIG (archivio dei bandi)",
            "sal": "ANAC — stati di avanzamento",
            "pagamenti": "Italia Domani — PNRR_Pagamenti_di_Progetto.csv.gz",
            "costi": "OpenCUP — estratto dei perimetri",
        },
        "soglie": {"costo_perc": SOGLIA_COSTO, "mesi_attesa": MESI_ATTESA},
        "significato": {k: {"che_cosa": v[0], "che_cosa_non_vuol_dire": v[1]}
                        for k, v in SIGNIFICATO.items()},
        "misure": misure,
    }
    (ISTANTANEE / mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / mese / "segnali.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")

    testo = bollettino(uscita)
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-segnali.md" % mese)
    percorso.write_text(testo, encoding="utf-8")
    print("\nscritti: %s e %s" % (ISTANTANEE / mese / "segnali.json", percorso))
    return 0


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def bollettino(dati: dict) -> str:
    mese = dati["mese"]
    righe = []
    righe.append("# Segnali incrociati — %s" % mese)
    righe.append("")
    righe.append("*Generato il %s da `segnali.py`. Ogni numero nasce dall'incrocio di due o più "
                 "fonti pubbliche; accanto a ciascuno c'è che cosa vuol dire e che cosa **non** "
                 "vuol dire. I CSV con i dettagli sono in `istantanee/%s/segnali.json`.*"
                 % (dati["generato_il"], mese))
    righe.append("")
    righe.append("| misura | CUP | CIG | senza gara | gara senza esito | aggiudicati senza SAL | SAL senza pagamenti | costo diverso | assenti da OpenCUP |")
    righe.append("|---|---|---|---|---|---|---|---|---|")
    for chiave in ("medie_opere", "rigenerazione_urbana", "pui"):
        m = dati["misure"][chiave]
        righe.append("| **%s** | %s | %s | %s (%s%%) | %s (%s%%) | %s su %s (%s%%) | %s (%s%%) | %s | %s (%s%%) |" % (
            NOMI[chiave], it(m["cup"]), it(m["cig"]),
            it(m["senza_gara"]["cup"]), it(m["senza_gara"]["quota"], 1),
            it(m["gara_senza_esito"]["cup"]), it(m["gara_senza_esito"]["quota"], 1),
            it(m["aggiudicato_senza_sal"]["cig"]), it(m["aggiudicato_senza_sal"]["cig_aggiudicati"]),
            it(m["aggiudicato_senza_sal"]["quota"], 1),
            it(m["sal_senza_pagamenti"]["cup"]), it(m["sal_senza_pagamenti"]["quota"], 1),
            ("—" if not m["costo_diverso"]["confrontabili"]
             else "%s su %s" % (it(m["costo_diverso"]["cup"]), it(m["costo_diverso"]["confrontabili"]))),
            it(m["assente_da_opencup"]["cup"]), it(m["assente_da_opencup"]["quota"], 1)))
    righe.append("")
    righe.append("## Come si legge")
    righe.append("")
    for chiave in ("senza_gara", "gara_senza_esito", "aggiudicato_senza_sal", "sal_senza_pagamenti",
                   "costo_diverso", "assente_da_opencup"):
        s = SIGNIFICATO[chiave]
        righe.append("- **%s** — %s. *Non vuol dire*: %s." % (chiave.replace("_", " "), s[0], s[1]))
    righe.append("")
    righe.append("Da quanto tempo sono finanziati i perimetri: medie opere %d mesi dal decreto, "
                 "rigenerazione urbana %d, PUI %d (soglia di attesa usata qui: %d mesi)."
                 % (dati["misure"]["medie_opere"]["mesi_dal_decreto"],
                    dati["misure"]["rigenerazione_urbana"]["mesi_dal_decreto"],
                    dati["misure"]["pui"]["mesi_dal_decreto"], dati["soglie"]["mesi_attesa"]))
    righe.append("")
    righe.append("**Quanto sono coperti gli stati di avanzamento.** Il segnale «aggiudicati senza "
                 "SAL» va letto con questo numero accanto: la banca dati ANAC degli stati di "
                 "avanzamento copre solo una parte dei contratti, quindi la maggior parte dei CIG "
                 "non ha un SAL semplicemente perché non è stato trasmesso. " +
                 " · ".join("%s **%s%%** (%s su %s CIG)" % (
                     NOMI[k], it(dati["misure"][k]["sal_copertura"]["quota"], 1),
                     it(dati["misure"][k]["sal_copertura"]["cig_con_sal"]),
                     it(dati["misure"][k]["sal_copertura"]["cig"]))
                     for k in ("medie_opere", "rigenerazione_urbana", "pui")) + ".")
    righe.append("")
    for chiave in ("medie_opere", "rigenerazione_urbana", "pui"):
        m = dati["misure"][chiave]
        if not m["costo_diverso"]["primi"]:
            continue
        righe.append("### %s — gli scostamenti di costo più grandi" % NOMI[chiave])
        righe.append("")
        righe.append("| CUP | importo del decreto | costo in OpenCUP | scarto |")
        righe.append("|---|---|---|---|")
        for r in m["costo_diverso"]["primi"][:5]:
            righe.append("| `%s` | %s | %s | %s%% |" % (r["cup"], milioni(r["atto"]),
                                                        milioni(r["opencup"]), it(r["scarto"], 1)))
        righe.append("")
    righe.append("---")
    righe.append("")
    righe.append("_I segnali dicono dove guardare, non che cosa è successo. Un CUP senza CIG può "
                 "avere i lavori in economia; un CIG senza SAL può avere una comunicazione che non "
                 "è ancora arrivata; un costo diverso può comprendere altre fonti di "
                 "finanziamento. Per ognuno di questi casi la domanda giusta è una: chiedere "
                 "all'ente che ha in bilancio l'opera._")
    return "\n".join(righe) + "\n"


if __name__ == "__main__":
    sys.exit(main())
