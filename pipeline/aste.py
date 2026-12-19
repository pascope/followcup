# -*- coding: utf-8 -*-
"""Dal bando all'aggiudicazione, mese per mese: base d'asta, aggiudicato, ribasso, offerte.

Le due grandezze vengono da due fonti diverse e non vanno confuse:
  * la **base d'asta** è l'importo del lotto che sta nell'archivio dei bandi ANAC (`archivio_gare`,
    campo `importo`): è il prezzo di partenza;
  * l'**importo aggiudicato** sta solo nel dataset ANAC «aggiudicazioni», con il ribasso
    dichiarato, le offerte ammesse e il criterio.

Le coppie sono i CIG per cui ci sono tutti e due. Il mese è quello della **pubblicazione del
bando** (`data_pubblicazione`), non dell'aggiudicazione: le date di aggiudicazione del dataset
sono piene di refusi e in parte mancanti.

Uso: python aste.py [--mese 2026-12]
Scrive `istantanee/AAAAMM/aste.json` e `bollettini/AAAAMM-aste.md`.
"""
import argparse
import csv
import io
import json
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

PROGRAMMI = {"01_Medie_opere_comma139": "medie_opere",
             "02_Rigenerazione_urbana": "rigenerazione_urbana",
             "03_PUI": "pui"}
NOMI = {"medie_opere": "Medie opere (comma 139)", "rigenerazione_urbana": "Rigenerazione urbana",
        "pui": "Piani Urbani Integrati"}
CLASSI = [("fino a 150 mila", 0, 150_000),
          ("150-500 mila", 150_000, 500_000),
          ("0,5-1 milione", 500_000, 1_000_000),
          ("1-5 milioni", 1_000_000, 5_000_000),
          ("oltre 5 milioni", 5_000_000, float("inf"))]
MIN_COPPIE_MESE = 5          # sotto questa soglia un mese non si mostra: è rumore


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def numero(v):
    try:
        return float(str(v or "0").replace(",", "."))
    except ValueError:
        return 0.0


def mediana(valori):
    v = sorted(valori)
    if not v:
        return 0.0
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def classe(importo):
    for nome, minimo, massimo in CLASSI:
        if minimo <= importo < massimo:
            return nome
    return CLASSI[-1][0]


# --------------------------------------------------------------------------- letture
def cup_dei_perimetri() -> dict:
    import csv as _csv
    fuori = {}
    for nome_prog, chiave in PROGRAMMI.items():
        cup = set()
        with open(CFG.perimetri / ("%s.csv" % nome_prog), encoding="utf-8-sig", newline="") as fh:
            for r in _csv.DictReader(fh, delimiter=";"):
                if (r.get("cup") or "").strip():
                    cup.add(r["cup"].strip())
        fuori[chiave] = cup
    return fuori


def cig_dei_cup(cup: set, conn: sqlite3.Connection) -> set:
    fuori = set()
    elenco = sorted(cup)
    for i in range(0, len(elenco), 800):
        blocco = elenco[i:i + 800]
        ph = ",".join("?" * len(blocco))
        fuori |= {g for (g,) in conn.execute(
            "select distinct cig from cup_cig where cup in (%s)" % ph, blocco) if g}
    return fuori


def basi_dasta(cig: set, conn: sqlite3.Connection) -> dict:
    """Per CIG: importo del lotto (base d'asta), esito e mese di pubblicazione del bando."""
    fuori = {}
    elenco = sorted(cig)
    for i in range(0, len(elenco), 800):
        blocco = elenco[i:i + 800]
        ph = ",".join("?" * len(blocco))
        for g, esito, importo, record in conn.execute(
                "select cig, esito, importo, record from gare where cig in (%s)" % ph, blocco):
            mese = None
            try:
                mese = (json.loads(record or "{}").get("data_pubblicazione") or "")[:7] or None
            except (ValueError, TypeError):
                mese = None
            fuori[g] = {"base": importo or 0.0, "esito": (esito or "").upper(), "mese": mese}
    return fuori


def aggiudicazioni(cig: set) -> dict:
    """Per CIG: importo aggiudicato, ribasso dichiarato, offerte ammesse, criterio."""
    percorso = FONTI / "anac" / "aggiudicazioni.zip"
    fuori = {}
    if not percorso.exists():
        return fuori
    with zipfile.ZipFile(percorso) as z:
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(nome) as fh:
            testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
            for r in csv.DictReader(testo, delimiter=";"):
                g = (r.get("cig") or "").strip()
                if g not in cig:
                    continue
                if "AGGIUDICATA" not in (r.get("esito") or "").strip().upper():
                    continue
                importo = numero(r.get("importo_aggiudicazione"))
                if importo <= 0:
                    continue
                voce = {"aggiudicato": importo,
                        "ribasso_dichiarato": numero(r.get("ribasso_aggiudicazione")),
                        "offerte": numero(r.get("numero_offerte_ammesse")),
                        "criterio": (r.get("criterio_aggiudicazione") or "").strip()}
                if g not in fuori or importo > fuori[g]["aggiudicato"]:
                    fuori[g] = voce
    return fuori


# --------------------------------------------------------------------------- conti
def main() -> int:
    ap = argparse.ArgumentParser(description="Dal bando all'aggiudicazione, mese per mese.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    args = ap.parse_args()
    mese = args.mese

    print("perimetri e CIG…")
    cup_di = cup_dei_perimetri()
    conn_cup_cig = sqlite3.connect("file:%s?mode=ro" % CFG.cup_cig, uri=True)
    conn_gare = sqlite3.connect("file:%s?mode=ro" % CFG.gare, uri=True)
    cig_di = {k: cig_dei_cup(cup_di[k], conn_cup_cig) for k in cup_di}
    tutti = set().union(*cig_di.values())
    conn_cup_cig.close()
    print("   %d CIG nei tre perimetri" % len(tutti))

    print("basi d'asta (archivio dei bandi)…")
    BASE = basi_dasta(tutti, conn_gare)
    conn_gare.close()
    print("aggiudicazioni (dataset ANAC «aggiudicazioni»)…")
    AGG = aggiudicazioni(tutti)
    print("   basi d'asta per %d CIG · aggiudicazioni per %d CIG" % (len(BASE), len(AGG)))

    misure = {}
    for chiave in ("medie_opere", "rigenerazione_urbana", "pui"):
        coppie = []
        for g in sorted(cig_di[chiave]):
            b = BASE.get(g, {}).get("base", 0.0)
            a = AGG.get(g, {}).get("aggiudicato", 0.0)
            if b > 0 and a > 0:
                coppie.append({"cig": g, "base": b, "aggiudicato": a,
                               "ribasso": 100 * (1 - a / b),
                               "mese": BASE[g]["mese"],
                               "offerte": AGG[g]["offerte"],
                               "criterio": AGG[g]["criterio"]})
        tot_base = sum(c["base"] for c in coppie)
        tot_agg = sum(c["aggiudicato"] for c in coppie)
        ribassi = [c["ribasso"] for c in coppie]
        offerte = [c["offerte"] for c in coppie if c["offerte"] > 0]

        per_mese = defaultdict(list)
        for c in coppie:
            if c["mese"]:
                per_mese[c["mese"]].append(c)
        serie = []
        for m in sorted(per_mese):
            gruppo = per_mese[m]
            b = sum(c["base"] for c in gruppo)
            a = sum(c["aggiudicato"] for c in gruppo)
            off = [c["offerte"] for c in gruppo if c["offerte"] > 0]
            serie.append({"mese": m, "coppie": len(gruppo),
                          "base": round(b, 2), "aggiudicato": round(a, 2),
                          "ribasso": round(100 * (1 - a / b), 1) if b else 0.0,
                          "ribasso_mediano": round(mediana([c["ribasso"] for c in gruppo]), 1),
                          "offerte_mediane": mediana(off)})

        per_classe = []
        for nome_classe, _, _ in CLASSI:
            gruppo = [c for c in coppie if classe(c["base"]) == nome_classe]
            if not gruppo:
                continue
            b = sum(c["base"] for c in gruppo)
            a = sum(c["aggiudicato"] for c in gruppo)
            per_classe.append({"classe": nome_classe, "coppie": len(gruppo),
                               "base": round(b, 2), "aggiudicato": round(a, 2),
                               "ribasso": round(100 * (1 - a / b), 1) if b else 0.0})

        misure[chiave] = {
            "cig": len(cig_di[chiave]),
            "coppie": len(coppie),
            "quota_coppie": round(100 * len(coppie) / len(cig_di[chiave]), 1) if cig_di[chiave] else None,
            "base_asta": round(tot_base, 2),
            "aggiudicato": round(tot_agg, 2),
            "ribasso_medio": round(100 * (1 - tot_agg / tot_base), 1) if tot_base else 0.0,
            "ribasso_mediano": round(mediana(ribassi), 1),
            "cig_sopra_base": sum(1 for c in coppie if c["aggiudicato"] > c["base"]),
            "offerte_mediane": mediana(offerte),
            "cig_con_una_offerta": sum(1 for o in offerte if o == 1),
            "serie_mensile": serie,
            "per_classe": per_classe,
        }
        print("   %-22s %6d coppie (%.1f%% dei CIG) · base %s · aggiudicato %s · ribasso medio %.1f%% "
              "(mediano %.1f%%)"
              % (NOMI[chiave], len(coppie), misure[chiave]["quota_coppie"] or 0,
                 milioni(tot_base), milioni(tot_agg), misure[chiave]["ribasso_medio"],
                 misure[chiave]["ribasso_mediano"]))

    uscita = {
        "mese": mese,
        "generato_il": date.today().isoformat(),
        "fonti": {"base_asta": "ANAC — file mensili dei CIG (archivio dei bandi), importo del lotto",
                  "aggiudicato": "ANAC — dataset «aggiudicazioni», importo di aggiudicazione",
                  "cup": "perimetri/*.csv e indice CUP→CIG"},
        "nota_mese": "il mese è quello di pubblicazione del bando (data_pubblicazione), non quello "
                     "dell'aggiudicazione: le date di aggiudicazione del dataset ANAC sono piene "
                     "di refusi e in parte mancanti",
        "soglia_mesi_mostrati": MIN_COPPIE_MESE,
        "misure": misure,
    }
    (ISTANTANEE / mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / mese / "aste.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-aste.md" % mese)
    percorso.write_text(bollettino(uscita), encoding="utf-8")
    print("\nscritti: %s e %s" % (ISTANTANEE / mese / "aste.json", percorso))
    return 0


def bollettino(dati: dict) -> str:
    mese = dati["mese"]
    righe = []
    righe.append("# Dal bando all'aggiudicazione — %s" % mese)
    righe.append("")
    righe.append("*Generato il %s da `aste.py`. Base d'asta: importo del lotto nell'archivio ANAC dei "
                 "bandi. Importo aggiudicato: dataset ANAC «aggiudicazioni». Il mese è quello di "
                 "**pubblicazione del bando**.*" % dati["generato_il"])
    righe.append("")
    righe.append("| misura | CIG | coppie con base e aggiudicato | base d'asta | aggiudicato | ribasso medio | ribasso mediano | offerte mediane |")
    righe.append("|---|---|---|---|---|---|---|---|")
    for chiave in ("medie_opere", "rigenerazione_urbana", "pui"):
        m = dati["misure"][chiave]
        righe.append("| **%s** | %s | %s (%s%%) | %s | %s | %s%% | %s%% | %s |" % (
            NOMI[chiave], it(m["cig"]), it(m["coppie"]), it(m["quota_coppie"], 1),
            milioni(m["base_asta"]), milioni(m["aggiudicato"]),
            it(m["ribasso_medio"], 1), it(m["ribasso_mediano"], 1), it(m["offerte_mediane"], 1)))
    righe.append("")
    righe.append("_Le «coppie» sono i CIG per cui esistono tutti e due i dati: la quota dice quanto "
                 "del perimetro si riesce a leggere in questo modo. Un ribasso mediano a zero "
                 "vuol dire che almeno la metà dei lotti è stata aggiudicata al prezzo di partenza._")
    righe.append("")
    for chiave in ("medie_opere", "rigenerazione_urbana", "pui"):
        m = dati["misure"][chiave]
        serie = [r for r in m["serie_mensile"] if r["coppie"] >= dati["soglia_mesi_mostrati"]]
        if not serie:
            continue
        righe.append("## %s — gli ultimi mesi" % NOMI[chiave])
        righe.append("")
        righe.append("| mese del bando | coppie | base d'asta | aggiudicato | ribasso | mediano | offerte mediane |")
        righe.append("|---|---|---|---|---|---|---|")
        for r in serie[-12:]:
            righe.append("| %s | %s | %s | %s | %s%% | %s%% | %s |" % (
                r["mese"], it(r["coppie"]), milioni(r["base"]), milioni(r["aggiudicato"]),
                it(r["ribasso"], 1), it(r["ribasso_mediano"], 1), it(r["offerte_mediane"], 1)))
        righe.append("")
        righe.append("### per classe di importo (tutto il periodo)")
        righe.append("")
        righe.append("| classe | coppie | base d'asta | aggiudicato | ribasso |")
        righe.append("|---|---|---|---|---|")
        for r in m["per_classe"]:
            righe.append("| %s | %s | %s | %s | %s%% |" % (
                r["classe"], it(r["coppie"]), milioni(r["base"]), milioni(r["aggiudicato"]),
                it(r["ribasso"], 1)))
        righe.append("")
    righe.append("---")
    righe.append("")
    righe.append("_Due avvertenze. Il dataset ANAC «aggiudicazioni» è in ritardo sul 2026 (16.666 "
                 "record datati 2026 contro 1,2 milioni nel 2025): i mesi recenti si riempiono "
                 "quando ANAC lo aggiorna. E il ribasso qui è quello fra base d'asta e importo "
                 "aggiudicato: non tiene conto di varianti, revisioni prezzi o ribassi successivi._")
    return "\n".join(righe) + "\n"


if __name__ == "__main__":
    sys.exit(main())
