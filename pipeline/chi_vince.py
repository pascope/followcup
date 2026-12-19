# -*- coding: utf-8 -*-
"""Chi vince gli appalti: quanti bandi per impresa, e quanto è concentrato il mercato.

Fonti ANAC: `aggiudicatari.zip` (per ogni CIG chi ha vinto: codice fiscale, denominazione, ruolo)
e `aggiudicazioni.zip` (quanto è stato aggiudicato).

Si contano i **CIG vinti** (non le righe) e si guarda la mediana degli importi: le somme ANAC
contengono importi sbagliati, quindi i totali si danno solo come ordine di grandezza.

Uso: python chi_vince.py [--mese 2026-12] [--quanti 25]
Scrive `istantanee/AAAAMM/chi_vince.json` e `bollettini/AAAAMM-chi-vince.md`.
"""
import argparse
import csv
import io
import json
import sys
import zipfile
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

ISTANTANEE = CFG.istantanee
BOLLETTINI = CFG.bollettini
FONTI = CFG.fonti
IMPORTO_MASSIMO = 1_000_000_000


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def quota(parte, totale):
    return round(100 * parte / totale, 1) if totale else None


def mediana(valori):
    v = sorted(valori)
    if not v:
        return 0.0
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def numero(v):
    testo = str(v or "0").strip()
    if not testo:
        return 0.0
    if "," in testo:
        testo = testo.replace(".", "").replace(",", ".")
    try:
        return float(testo)
    except ValueError:
        return 0.0


def importi_aggiudicati() -> dict:
    """Per CIG: importo di aggiudicazione (dal dataset «aggiudicazioni»)."""
    percorso = FONTI / "anac" / "aggiudicazioni.zip"
    fuori = {}
    if not percorso.exists():
        return fuori
    z = zipfile.ZipFile(percorso)
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        for r in csv.DictReader(testo, delimiter=";"):
            cig = (r.get("cig") or "").strip()
            if not cig or "AGGIUDICATA" not in (r.get("esito") or "").upper():
                continue
            importo = numero(r.get("importo_aggiudicazione"))
            if importo > 0 and importo <= IMPORTO_MASSIMO:
                if cig not in fuori or importo > fuori[cig]:
                    fuori[cig] = importo
    z.close()
    return fuori


def vincitori() -> tuple:
    """Per codice fiscale: denominazione, CIG vinti (insieme), ruoli."""
    percorso = FONTI / "anac" / "aggiudicatari.zip"
    imprese, righe = {}, 0
    if not percorso.exists():
        return imprese, righe
    z = zipfile.ZipFile(percorso)
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        for r in csv.DictReader(testo, delimiter=";"):
            righe += 1
            cig = (r.get("cig") or "").strip()
            cf = (r.get("codice_fiscale") or "").strip().upper()
            denominazione = (r.get("denominazione") or "").strip()
            if not cig or not (cf or denominazione):
                continue
            chiave = cf or denominazione
            voce = imprese.setdefault(chiave, {"denominazione": denominazione or chiave, "cig": set(),
                                               "ruoli": set(), "tipo": set()})
            voce["cig"].add(cig)
            if (r.get("ruolo") or "").strip():
                voce["ruoli"].add((r.get("ruolo") or "").strip())
            if (r.get("tipo_soggetto") or "").strip():
                voce["tipo"].add((r.get("tipo_soggetto") or "").strip()[:40])
            if not voce["denominazione"] and denominazione:
                voce["denominazione"] = denominazione
    z.close()
    return imprese, righe


def main() -> int:
    ap = argparse.ArgumentParser(description="Chi vince gli appalti: concentrazione degli aggiudicatari.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    ap.add_argument("--quanti", type=int, default=25)
    args = ap.parse_args()

    print("importi aggiudicati…")
    importi = importi_aggiudicati()
    print("   %s CIG con un importo di aggiudicazione plausibile" % it(len(importi)))

    print("aggiudicatari…")
    imprese, righe = vincitori()
    if not imprese:
        print("manca il file degli aggiudicatari: lancia prima scarica_tutte.py")
        return 1
    cig_totali = set()
    for v in imprese.values():
        cig_totali |= v["cig"]
    print("   %s righe · %s imprese · %s CIG aggiudicati distinti"
          % (it(righe), it(len(imprese)), it(len(cig_totali))))

    classifica = []
    for chiave, v in imprese.items():
        quanti = len(v["cig"])
        importi_impresa = [importi[c] for c in v["cig"] if c in importi]
        classifica.append({
            "chiave": chiave, "denominazione": v["denominazione"], "cig_vinti": quanti,
            "importo_mediano": round(mediana(importi_impresa), 2) if importi_impresa else None,
            "importo_totale": round(sum(importi_impresa), 2) if importi_impresa else None,
            "ruoli": sorted(v["ruoli"])[:3],
        })
    classifica.sort(key=lambda x: -x["cig_vinti"])

    # concentrazione: quanti CIG in mano alle prime N imprese
    ordinati = sorted((len(v["cig"]) for v in imprese.values()), reverse=True)
    totale_assegnazioni = sum(ordinati) or 1

    uscita = {
        "mese": args.mese,
        "generato_il": date.today().isoformat(),
        "fonti": {"vincitori": "ANAC — dataset «aggiudicatari» (per CIG: chi ha vinto)",
                  "importi": "ANAC — dataset «aggiudicazioni» (importo aggiudicato)"},
        "nota": "le imprese si riconoscono dal codice fiscale (o dalla denominazione se manca); un "
                "CIG conta una volta per impresa; gli importi oltre il miliardo sono esclusi; "
                "«aggiudicazioni» conta i CIG presenti nel dataset degli aggiudicatari, che è tutto "
                "il mercato nazionale, non solo i nostri perimetri",
        "righe_aggiudicatari": righe,
        "imprese": len(imprese),
        "cig_aggiudicati": len(cig_totali),
        "cig_con_importo": len(importi),
        "concentrazione": {
            "primi_10": {"cig": sum(ordinati[:10]), "quota": quota(sum(ordinati[:10]), totale_assegnazioni)},
            "primi_100": {"cig": sum(ordinati[:100]), "quota": quota(sum(ordinati[:100]), totale_assegnazioni)},
            "primi_1000": {"cig": sum(ordinati[:1000]), "quota": quota(sum(ordinati[:1000]), totale_assegnazioni)},
            "imprese_con_un_solo_cig": sum(1 for x in ordinati if x == 1),
            "quota_imprese_con_un_solo_cig": quota(sum(1 for x in ordinati if x == 1), len(ordinati)),
        },
        "primi": classifica[: args.quanti],
    }
    (ISTANTANEE / args.mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / args.mese / "chi_vince.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-chi-vince.md" % args.mese)
    percorso.write_text(bollettino(uscita), encoding="utf-8")
    print("\nscritti: %s e %s" % (ISTANTANEE / args.mese / "chi_vince.json", percorso))
    return 0


def bollettino(dati: dict) -> str:
    c = dati["concentrazione"]
    righe = ["# Chi vince gli appalti — %s" % dati["mese"], "",
             "*Generato il %s dai dataset ANAC «aggiudicatari» (chi vince, per CIG) e «aggiudicazioni» "
             "(quanto). Imprese riconosciute dal codice fiscale; un CIG conta una volta per impresa.*"
             % dati["generato_il"], "",
             "| | |", "|---|---|",
             "| imprese aggiudicatarie | **%s** |" % it(dati["imprese"]),
             "| CIG aggiudicati | **%s** |" % it(dati["cig_aggiudicati"]),
             "| CIG con un importo plausibile | %s |" % it(dati["cig_con_importo"]),
             "| imprese con **un solo** CIG vinto | %s (%s%% delle imprese) |" % (
                 it(c["imprese_con_un_solo_cig"]), it(c["quota_imprese_con_un_solo_cig"], 1)),
             "",
             "## Quanto è concentrato", "",
             "| | CIG | quota |", "|---|---|---|",
             "| prime 10 imprese | %s | **%s%%** |" % (it(c["primi_10"]["cig"]), it(c["primi_10"]["quota"], 1)),
             "| prime 100 | %s | %s%% |" % (it(c["primi_100"]["cig"]), it(c["primi_100"]["quota"], 1)),
             "| prime 1.000 | %s | %s%% |" % (it(c["primi_1000"]["cig"]), it(c["primi_1000"]["quota"], 1)),
             "",
             "## Le prime %d imprese per numero di CIG vinti" % len(dati["primi"]), "",
             "| impresa | CIG vinti | importo mediano | importo totale |",
             "|---|---|---|---|"]
    for v in dati["primi"]:
        righe.append("| %s | %s | %s € | %s |" % (
            v["denominazione"][:44], it(v["cig_vinti"]),
            it(v["importo_mediano"]) if v["importo_mediano"] is not None else "n.d.",
            milioni(v["importo_totale"]) if v["importo_totale"] is not None else "n.d."))
    righe += ["", "## Come si legge", "",
              "- Il conteggio è su **tutto il mercato nazionale** (tutti i CIG presenti nel dataset "
              "degli aggiudicatari), non su un perimetro: è la fotografia che si può fare senza "
              "scegliere niente.",
              "- **Vincere molti CIG non è un illecito**: ci sono imprese che fanno solo affidamenti "
              "diretti sotto soglia, e lì i CIG sono tanti e piccoli. Per questo accanto al numero "
              "c'è la **mediana dell'importo**: dice se si tratta di mille contrattini o di poche "
              "opere grandi.",
              "- **Un'impresa può comparire con nomi diversi** (cambia ragione sociale, o manca il "
              "codice fiscale in qualche riga): qui si unisce per codice fiscale, il resto resta "
              "distinto.",
              "- **Importi**: come altrove, gli importi ANAC hanno righe sbagliate; qui si escludono "
              "quelli sopra il miliardo e si mostra la mediana. Il totale è un ordine di grandezza.",
              "", "---", "",
              "*Dati: ANAC — Banca Dati Nazionale dei Contratti Pubblici, CC BY 4.0. Questa pagina "
              "li legge e li conta; non formula giudizi su nessuno.*"]
    return "\n".join(righe) + "\n"


if __name__ == "__main__":
    sys.exit(main())
