# -*- coding: utf-8 -*-
"""Avanzamento e ritardi dei lavori: gli stati di avanzamento (SAL) dell'ANAC, contati.

Fonte ANAC: `stati-avanzamento.zip` — per ogni CIG, ogni stato di avanzamento emesso dal
soggetto attuatore: importo dei lavori eseguiti a quel SAL, giorni di scostamento dalla
scadenza, giorni di proroga, pagamento certificato.

Che cosa si può dire, e che cosa no:

  * l'`importo_sal` è **cumulativo** (a tutto il SAL): sommarlo gonfierebbe i totali, quindi si
    guarda la **mediana** dell'ultimo SAL per CIG, non la somma;
  * l'`IMPORTO_CERT_PAGAMENTO` è per singolo SAL: lì la somma ha senso, ma come ordine di
    grandezza (gli importi ANAC contengono righe sbagliate: si escludono quelli oltre il
    miliardo);
  * le date si fidano solo se stanno fra il 2000 e l'anno in corso: nel file ci sono anni
    impossibili (2924, 5025, 9202) e si scartano, dichiarando quanti;
  * i giorni di ritardo e di proroga si accettano fino a dieci anni: oltre è rumore.

Uso: python avanzamento.py [--mese 2026-12]
Scrive `istantanee/AAAAMM/avanzamento.json` e `bollettini/AAAAMM-avanzamento.md`.
"""
import argparse
import csv
import io
import json
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

ISTANTANEE = CFG.istantanee
BOLLETTINI = CFG.bollettini
FONTI = CFG.fonti
IMPORTO_MASSIMO = 1_000_000_000
GIORNI_MASSIMI = 3650            # dieci anni: oltre è rumore
ANNO_MINIMO = 2000
MESI_SERIE = 24


def it(v, dec=0):
    if v is None:
        return "n.d."
    return (format(round(float(v), dec), ",." + str(dec) + "f")
            .replace(",", "§").replace(".", ",").replace("§", "."))


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def quota(parte, totale, dec=1):
    return round(100 * parte / totale, dec) if totale else None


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


def percentile(valori_crescenti, frazione):
    if not valori_crescenti:
        return None
    posizione = min(len(valori_crescenti) - 1, int(len(valori_crescenti) * frazione))
    return valori_crescenti[posizione]


def mediana(valori):
    v = sorted(valori)
    if not v:
        return None
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def giorno(anno: int, testo: str):
    """La data intera (AAAA-MM-GG) se è credibile, altrimenti None."""
    try:
        valore = date.fromisoformat((testo or "").strip()[:10])
    except ValueError:
        return None
    return valore if ANNO_MINIMO <= valore.year <= date.today().year else None


def data_valida(testo: str):
    """«2025-08-08» -> (2025, '2025-08'); None se l'anno non è credibile."""
    testo = (testo or "").strip()[:10]
    if len(testo) < 7 or not testo[:4].isdigit():
        return None
    anno = int(testo[:4])
    if not (ANNO_MINIMO <= anno <= date.today().year):
        return None
    return anno, testo[:7]


def leggi_sal():
    """Una passata sul file: tutti i contatori che servono, niente in memoria di troppo."""
    percorso = FONTI / "anac" / "stati-avanzamento.zip"
    if not percorso.exists():
        return None
    d = {
        "righe": 0, "data_illeggibile": 0, "cig": set(),
        "flag": Counter(), "ritardi": [], "ritardi_oltre": Counter(),
        "proroghe": [], "cert_importi": [], "cert_attese": [],
        "per_anno": defaultdict(lambda: {"sal": 0, "in_linea": 0, "in_ritardo": 0,
                                        "in_anticipo": 0, "senza_flag": 0,
                                        "importi": [], "certificati": 0, "certificato": 0.0}),
        "per_mese": defaultdict(lambda: {"sal": 0, "in_ritardo": 0}),
        "sal_per_cig": Counter(),
        "importi_ultimo_sal": {},
        "importi": [],
    }
    z = zipfile.ZipFile(percorso)
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        for r in csv.DictReader(testo, delimiter=";"):
            d["righe"] += 1
            cig = (r.get("cig") or "").strip()
            if cig:
                d["cig"].add(cig)
            data = data_valida(r.get("data_emissione_sal"))
            if data is None:
                d["data_illeggibile"] += 1
                continue
            anno, mese = data
            flag = (r.get("flag_ritardo") or "").strip().upper()
            if flag not in ("IN LINEA", "IN RITARDO", "IN ANTICIPO"):
                flag = "SENZA FLAG"
            d["flag"][flag] += 1
            voce_anno = d["per_anno"][anno]
            voce_anno["sal"] += 1
            voce_anno[{"IN LINEA": "in_linea", "IN RITARDO": "in_ritardo",
                       "IN ANTICIPO": "in_anticipo"}.get(flag, "senza_flag")] += 1
            voce_mese = d["per_mese"][mese]
            voce_mese["sal"] += 1
            if flag == "IN RITARDO":
                voce_mese["in_ritardo"] += 1

            importo = numero(r.get("importo_sal"))
            if 0 < importo <= IMPORTO_MASSIMO:
                voce_anno["importi"].append(importo)
                d["importi"].append(importo)
                if cig:
                    progressivo = numero(r.get("progressivo_sal"))
                    prima = d["importi_ultimo_sal"].get(cig)
                    if prima is None or progressivo >= prima[0]:
                        d["importi_ultimo_sal"][cig] = (progressivo, importo)

            if flag == "IN RITARDO":
                giorni = numero(r.get("n_giorni_scostamento"))
                if 0 < giorni <= GIORNI_MASSIMI:
                    d["ritardi"].append(giorni)
                    if giorni > 180:
                        d["ritardi_oltre"]["oltre 180 giorni"] += 1
                    if giorni > 365:
                        d["ritardi_oltre"]["oltre un anno"] += 1

            proroga = numero(r.get("GIORNI_PROROGA"))
            if 0 < proroga <= GIORNI_MASSIMI:
                d["proroghe"].append(proroga)

            if (r.get("DATA_CERT_PAGAMENTO") or "").strip():
                certificato = numero(r.get("IMPORTO_CERT_PAGAMENTO"))
                if 0 < certificato <= IMPORTO_MASSIMO:
                    voce_anno["certificati"] += 1
                    voce_anno["certificato"] += certificato
                    d["cert_importi"].append(certificato)
                emesso = giorno(anno, r.get("data_emissione_sal"))
                certificato_il = giorno(anno, r.get("DATA_CERT_PAGAMENTO"))
                if emesso and certificato_il:
                    giorni_attesa = (certificato_il - emesso).days
                    if 0 <= giorni_attesa <= GIORNI_MASSIMI:
                        d["cert_attese"].append(giorni_attesa)

            if cig:
                d["sal_per_cig"][cig] += 1
    z.close()
    return d


def costruisci(d: dict, mese: str) -> dict:
    sal = d["flag"]["IN LINEA"] + d["flag"]["IN RITARDO"] + d["flag"]["IN ANTICIPO"] \
        + d["flag"]["SENZA FLAG"]
    ritardi = sorted(d["ritardi"])
    proroghe = sorted(d["proroghe"])
    certificati = sorted(d["cert_importi"])
    attese = sorted(d["cert_attese"])
    ultimi = sorted(d["importi_ultimo_sal"].values(), key=lambda x: x[1])

    per_anno = []
    for anno in sorted(d["per_anno"]):
        v = d["per_anno"][anno]
        per_anno.append({
            "anno": anno,
            "sal": v["sal"],
            "in_linea": v["in_linea"],
            "in_ritardo": v["in_ritardo"],
            "in_anticipo": v["in_anticipo"],
            "senza_flag": v["senza_flag"],
            "quota_ritardo": quota(v["in_ritardo"], v["sal"]),
            "importo_mediano": round(mediana(v["importi"]), 2) if v["importi"] else None,
            "certificati": v["certificati"],
            "importo_certificato": round(v["certificato"], 2),
        })

    mesi = sorted(d["per_mese"])[-MESI_SERIE:]
    quanti = sorted(d["sal_per_cig"].values())
    return {
        "mese": mese,
        "generato_il": date.today().isoformat(),
        "fonti": {"sal": "ANAC — Banca Dati Nazionale dei Contratti Pubblici, dataset «stati di "
                         "avanzamento» (SAL): per CIG ogni stato di avanzamento emesso, con importo, "
                         "giorni di scostamento, giorni di proroga e pagamento certificato"},
        "nota": "l'importo del SAL è cumulativo (a tutto il SAL): i totali si leggono come ordine di "
                "grandezza e si mostra la mediana; gli importi oltre il miliardo e i giorni oltre "
                "dieci anni sono esclusi; le date fuori dal 2000-oggi sono scartate e contate",
        "righe": d["righe"],
        "data_illeggibile": d["data_illeggibile"],
        "cig": len(d["cig"]),
        "sal": {"totale": sal,
                "in_linea": d["flag"]["IN LINEA"],
                "in_ritardo": d["flag"]["IN RITARDO"],
                "in_anticipo": d["flag"]["IN ANTICIPO"],
                "senza_flag": d["flag"]["SENZA FLAG"],
                "quota_ritardo": quota(d["flag"]["IN RITARDO"], sal),
                "quota_anticipo": quota(d["flag"]["IN ANTICIPO"], sal),
                "quota_senza_flag": quota(d["flag"]["SENZA FLAG"], sal)},
        "ritardi": {"con_giorni": len(ritardi),
                    "giorni_mediana": percentile(ritardi, 0.5),
                    "giorni_p90": percentile(ritardi, 0.9),
                    "giorni_massimi": ritardi[-1] if ritardi else None,
                    "oltre": dict(d["ritardi_oltre"]),
                    "oltre_180": d["ritardi_oltre"].get("oltre 180 giorni", 0),
                    "oltre_un_anno": d["ritardi_oltre"].get("oltre un anno", 0),
                    "quota_oltre_un_anno": quota(d["ritardi_oltre"].get("oltre un anno", 0),
                                                 len(ritardi))},
        "certificazione": {"sal_certificati": len(certificati),
                           "quota": quota(len(certificati), sal),
                           "importo_mediano": round(mediana(certificati), 2) if certificati else None,
                           "importo_totale": round(sum(certificati), 2),
                           "attesa_mediana_giorni": percentile(attese, 0.5),
                           "attesa_p90_giorni": percentile(attese, 0.9)},
        "proroghe": {"sal_con_proroga": len(proroghe),
                     "quota": quota(len(proroghe), sal),
                     "giorni_mediana": percentile(proroghe, 0.5),
                     "giorni_massimi": proroghe[-1] if proroghe else None},
        "importo_sal": {"mediana": round(mediana(d["importi"]), 2) if d["importi"] else None,
                        "mediana_ultimo_per_cig": round(mediana([v for _, v in ultimi]), 2)
                        if ultimi else None,
                        "cig_con_importo": len(ultimi)},
        "sal_per_cig": {"uno": quanti.count(1),
                        "due": quanti.count(2),
                        "tre": quanti.count(3),
                        "quattro_o_piu": sum(1 for q in quanti if q >= 4),
                        "mediana": percentile(quanti, 0.5),
                        "massimi": quanti[-1] if quanti else None},
        "per_anno": per_anno,
        "mesi": [{"mese": m, "sal": d["per_mese"][m]["sal"],
                  "in_ritardo": d["per_mese"][m]["in_ritardo"]} for m in mesi],
    }


def bollettino(dati: dict) -> str:
    s, r, c, p = dati["sal"], dati["ritardi"], dati["certificazione"], dati["proroghe"]
    spc = dati["sal_per_cig"]
    righe = [
        "# Avanzamento e ritardi dei lavori — %s" % dati["mese"], "",
        "*Generato il %s dal dataset ANAC «stati di avanzamento» (SAL). Un SAL è uno stato di "
        "avanzamento: dice quanti lavori sono stati eseguiti a quella data, se sono in orario, e "
        "quanto è stato certificato.*" % dati["generato_il"], "",
        "| | |", "|---|---|",
        "| CIG con almeno un SAL | **%s** |" % it(dati["cig"]),
        "| SAL in tutto il file | **%s** |" % it(dati["righe"]),
        "| SAL con data credibile | %s |" % it(s["totale"]),
        "| SAL **in ritardo** | %s (%s%%) |" % (it(s["in_ritardo"]), it(s["quota_ritardo"], 1)),
        "| SAL in anticipo | %s (%s%%) |" % (it(s["in_anticipo"]), it(s["quota_anticipo"], 1)),
        "| SAL con pagamento certificato | %s (%s%%) |"
        % (it(c["sal_certificati"]), it(c["quota"], 1)),
        "",
        "## Il ritardo, quando c'è", "",
        "| | |", "|---|---|",
        "| SAL in ritardo con i giorni dichiarati | **%s** |" % it(r["con_giorni"]),
        "| giorni di ritardo, **mediana** | %s |" % it(r["giorni_mediana"]),
        "| giorni, 9 casi su 10 entro | %s |" % it(r["giorni_p90"]),
        "| ritardo più lungo registrato | %s giorni |" % it(r["giorni_massimi"]),
        "| ritardi oltre i 180 giorni | %s |" % it(r["oltre_180"]),
        "| ritardi oltre un anno | %s (%s%% dei ritardi) |"
        % (it(r["oltre_un_anno"]), it(r["quota_oltre_un_anno"], 1)),
        "",
        "## Certificazione e proroghe", "",
        "| | |", "|---|---|",
        "| importo mediano di un SAL certificato | %s € |" % it(c["importo_mediano"]),
        "| pagato certificato complessivo (ordine di grandezza) | %s |" % milioni(c["importo_totale"]),
        "| giorni fra il SAL e la certificazione del pagamento (mediana) | %s |"
        % it(c["attesa_mediana_giorni"]),
        "| SAL con giorni di proroga | %s (%s%%) |" % (it(p["sal_con_proroga"]), it(p["quota"], 1)),
        "| proroga mediana | %s giorni |" % it(p["giorni_mediana"]),
        "| quanti SAL per CIG (mediana) | %s |" % it(spc["mediana"]),
        "",
        "## Anno per anno (gli ultimi sei)", "",
        "| anno | SAL | in ritardo | quota | importo mediano del SAL | certificati |",
        "|---|---|---|---|---|---|",
    ]
    for x in dati["per_anno"][-6:]:
        righe.append("| %d | %s | %s | %s%% | %s € | %s |" % (
            x["anno"], it(x["sal"]), it(x["in_ritardo"]), it(x["quota_ritardo"], 1),
            it(x["importo_mediano"]), it(x["certificati"])))
    righe += [
        "", "## Come si legge", "",
        "- **Un SAL non è un pagamento**: è lo stato di avanzamento che il soggetto attuatore "
        "emette quando i lavori procedono. Il *pagamento certificato* è un'altra cosa, e c'è solo "
        "per una parte dei SAL.",
        "- **L'importo del SAL è cumulativo** (a tutto il SAL, non a quel SAL): per questo si "
        "mostra la **mediana** e non la somma, che conterebbe più volte gli stessi lavori.",
        "- **«In ritardo»** vuol dire che i giorni di scostamento dalla scadenza sono positivi. La "
        "mediana dei ritardi è di %s giorni: la metà dei ritardi sta lì sotto, l'altra metà sopra. "
        "Un ritardo lungo non è un reato: può essere una proroga, un fermo, una variante."
        % it(r["giorni_mediana"]),
        "- **Le date impossibili sono fuori**: nel file ci sono %s righe con anni che non esistono "
        "(2924, 5025, 9202). Si scartano e si dichiara." % it(dati["data_illeggibile"]),
        "- **Importi**: come altrove, gli importi ANAC hanno righe sbagliate; qui si escludono "
        "quelli sopra il miliardo e si mostra la mediana. Il totale certificato è un ordine di "
        "grandezza.",
        "", "---", "",
        "*Dati: ANAC — Banca Dati Nazionale dei Contratti Pubblici, CC BY 4.0. Questa pagina li "
        "legge e li conta; non formula giudizi su nessuno.*",
    ]
    return "\n".join(righe) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Avanzamento e ritardi dei lavori (SAL ANAC).")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    args = ap.parse_args()

    print("stati di avanzamento…")
    d = leggi_sal()
    if d is None:
        print("manca il file degli stati di avanzamento: lancia prima scarica_tutte.py")
        return 1
    print("   %s righe · %s CIG · %s date scartate"
          % (it(d["righe"]), it(len(d["cig"])), it(d["data_illeggibile"])))

    uscita = costruisci(d, args.mese)
    (ISTANTANEE / args.mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / args.mese / "avanzamento.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-avanzamento.md" % args.mese)
    percorso.write_text(bollettino(uscita), encoding="utf-8")
    print("   SAL %s · in ritardo %s (%s%%) · ritardo mediano %s giorni"
          % (it(uscita["sal"]["totale"]), it(uscita["sal"]["in_ritardo"]),
             it(uscita["sal"]["quota_ritardo"], 1), it(uscita["ritardi"]["giorni_mediana"])))
    print("\nscritti: %s e %s" % (ISTANTANEE / args.mese / "avanzamento.json", percorso))
    return 0


if __name__ == "__main__":
    sys.exit(main())
