# -*- coding: utf-8 -*-
"""Chi paga le opere: la composizione del finanziamento, CIG per CIG.

Fonte ANAC: `fonti-finanziamento.zip` — per ogni CIG le voci con cui l'opera è finanziata:
bilancio dell'ente che appalta, bilancio dell'amministrazione competente, entrate con
destinazione vincolata (comunitarie, dello Stato, della regione, del comune), mutuo, capitali
privati, sfruttamento economico del bene, permuta di immobili, altro.

Le tredici voci si leggono una per una e anche per famiglie (ente, Stato, risorse vincolate,
debito, privati, altro). Attenzione a due cose:

  * gli importi ANAC hanno righe sbagliate: si escludono i valori oltre il miliardo e si
    mostrano le **quote** e la **mediana**; il totale è un ordine di grandezza;
  * **2,9% delle righe non dichiara nessuna fonte** (tutte a zero): si contano e si dichiara;
  * il dataset non ha date: l'anno di un'opera si prende dall'archivio dei bandi (`indici/`,
    che si costruisce con `costruisci_indici.py`), dove c'è il mese del file ANAC del CIG. Senza
    archivio la lettura per anno si salta.

Uso: python fonti_finanziamento.py [--mese 2026-12]
Scrive `istantanee/AAAAMM/finanziamento.json` e `bollettini/AAAAMM-finanziamento.md`.
"""
import argparse
import csv
import io
import json
import sqlite3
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
OPERE_MINIME_ANNO = 1000        # sotto questa soglia un anno è troppo piccolo per dire qualcosa

# le tredici voci del dataset: chiave, nome leggibile, famiglia
VOCI = [
    ("fondi_di_bilancio_della_stazione_appaltante", "bilancio dell'ente che appalta", "ente"),
    ("fondi_di_bilancio_dellamministrazione_competente",
     "bilancio dell'amministrazione competente", "stato"),
    ("entrate_con_dest_vincolata_pubblica_comunitaria", "risorse comunitarie", "vincolate"),
    ("entrate_con_dest_vincolata_pubblica_nazionale_centrale",
     "risorse vincolate dello Stato", "vincolate"),
    ("entrate_con_dest_vincolata_pubblica_nazionale_regionale",
     "risorse vincolate della regione", "vincolate"),
    ("entrate_con_dest_vincolata_pubblica_nazionale_locale",
     "risorse vincolate del comune", "vincolate"),
    ("entrate_con_dest_vincolata_pubblica_nazionale_altri",
     "altre risorse vincolate pubbliche", "vincolate"),
    ("mutuo", "mutuo (debito)", "debito"),
    ("apporto_di_capitali_privati", "capitali privati", "privati"),
    ("entrate_con_dest_vincolata_privati", "risorse vincolate private", "privati"),
    ("sfruttamento_economico_e_funzionale_del_bene",
     "ricavi dalla gestione dell'opera", "privati"),
    ("altro", "altro", "altro"),
    ("trasferimento_di_immobili_ex_art53_c6_dlgs_n163_06_economia_su_stanziamenti_non_vincolati",
     "permuta di immobili (art. 53)", "altro"),
]

FAMIGLIE = [
    ("ente", "l'ente che appalta", "soldi propri del comune o dell'ente che bandisce la gara"),
    ("stato", "lo Stato", "bilancio dell'amministrazione competente"),
    ("vincolate", "risorse vincolate", "fondi comunitari e trasferimenti vincolati, PNRR compreso"),
    ("debito", "mutuo", "l'opera si paga a debito"),
    ("privati", "i privati", "capitali privati, entrate vincolate private, ricavi della gestione"),
    ("altro", "altro", "voce «altro» e permuta di immobili"),
]


def it(v, dec=0):
    if v is None:
        return "n.d."
    return (format(round(float(v), dec), ",." + str(dec) + "f")
            .replace(",", "§").replace(".", ",").replace("§", "."))


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def miliardi(v):
    return "n.d." if v is None else it(v / 1e9, 1) + " mld €"


def quota(parte, totale, dec=1):
    return round(100 * parte / totale, dec) if totale else None


def mediana(valori):
    v = sorted(valori)
    if not v:
        return None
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


def anni_dell_archivio() -> dict:
    """CIG -> anno di pubblicazione della gara, letto dall'archivio dei bandi (campo
    `anno_pubblicazione` del record). Non si usa il mese del file: un CIG ripubblicato in un
    file più recente porta il mese nuovo, e l'anno risulterebbe sbagliato."""
    percorso = CFG.gare
    if not percorso.exists():
        return {}
    anni = {}
    try:
        con = sqlite3.connect("file:%s?mode=ro" % percorso.as_posix(), uri=True)
        for cig, record in con.execute("SELECT cig, record FROM gare"):
            if not cig or not record:
                continue
            try:
                dati = json.loads(record)
            except ValueError:
                continue
            anno = str(dati.get("anno_pubblicazione") or "").strip()
            if not anno:
                anno = str(dati.get("data_pubblicazione") or "")[:4]
            if anno.isdigit() and int(anno) >= 2000:
                anni[cig] = int(anno)
        con.close()
    except (sqlite3.Error, ValueError):
        return {}
    return anni


def leggi() -> dict:
    percorso = FONTI / "anac" / "fonti-finanziamento.zip"
    if not percorso.exists():
        return None
    anni = anni_dell_archivio()
    print("   archivio dei bandi: %s CIG con l'anno" % it(len(anni)) if anni else
          "   archivio dei bandi assente: la lettura per anno si salta")

    d = {
        "righe": 0, "senza_fonte": 0, "oltre_cap": 0, "cig": set(),
        "importi": defaultdict(lambda: {"importo": 0.0, "righe": 0, "valori": []}),
        "famiglie": defaultdict(lambda: {"importo": 0.0, "righe": 0}),
        "numero_fonti": Counter(), "totale_opere": [],
        "per_anno": defaultdict(lambda: {"opere": 0, "totale": 0.0,
                                        "famiglie": defaultdict(float)}),
        "privati": {"righe": 0, "importo": 0.0},
        "senza_anno": 0,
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
            valori = {}
            for chiave, _nome, famiglia in VOCI:
                v = numero(r.get(chiave))
                if v > IMPORTO_MASSIMO:
                    d["oltre_cap"] += 1
                    continue
                if v > 0:
                    valori[chiave] = v
                    d["famiglie"][famiglia]["importo"] += v
                    d["famiglie"][famiglia]["righe"] += 1
            if not valori:
                d["senza_fonte"] += 1
                continue
            d["numero_fonti"][min(len(valori), 5)] += 1
            totale = sum(valori.values())
            d["totale_opere"].append(totale)
            privato = 0.0
            for chiave, v in valori.items():
                voce = d["importi"][chiave]
                voce["importo"] += v
                voce["righe"] += 1
                voce["valori"].append(v)
                if chiave in ("apporto_di_capitali_privati", "entrate_con_dest_vincolata_privati",
                              "sfruttamento_economico_e_funzionale_del_bene"):
                    privato += v
            if privato > 0:
                d["privati"]["righe"] += 1
                d["privati"]["importo"] += privato
            if anni:
                anno = anni.get(cig)
                if anno:
                    voce_anno = d["per_anno"][anno]
                    voce_anno["opere"] += 1
                    voce_anno["totale"] += totale
                    for chiave, v in valori.items():
                        famiglia = next(f for c, _n, f in VOCI if c == chiave)
                        voce_anno["famiglie"][famiglia] += v
                else:
                    d["senza_anno"] += 1
    z.close()
    return d


def costruisci(d: dict, mese: str) -> dict:
    totale = sum(v["importo"] for v in d["importi"].values())
    righe_con_fonte = d["righe"] - d["senza_fonte"]

    composizione = []
    for chiave, nome, famiglia in VOCI:
        voce = d["importi"].get(chiave)
        if not voce:
            continue
        composizione.append({
            "chiave": chiave, "nome": nome, "famiglia": famiglia,
            "importo": round(voce["importo"], 2),
            "quota": quota(voce["importo"], totale),
            "righe": voce["righe"],
            "quota_righe": quota(voce["righe"], righe_con_fonte),
            "mediana": round(mediana(voce["valori"]), 2) if voce["valori"] else None,
        })
    composizione.sort(key=lambda x: -x["importo"])

    famiglie = []
    for chiave, nome, nota in FAMIGLIE:
        voce = d["famiglie"].get(chiave)
        if not voce:
            continue
        famiglie.append({"chiave": chiave, "nome": nome, "nota": nota,
                         "importo": round(voce["importo"], 2),
                         "quota": quota(voce["importo"], totale),
                         "righe": voce["righe"],
                         "quota_righe": quota(voce["righe"], righe_con_fonte)})
    famiglie.sort(key=lambda x: -x["importo"])

    nf = d["numero_fonti"]
    con_fonte = sum(nf.values())
    una = nf.get(1, 0)
    per_anno, anni_scartati = [], []
    for anno in sorted(d["per_anno"]):
        v = d["per_anno"][anno]
        if v["opere"] < OPERE_MINIME_ANNO:      # anni con quattro opere non dicono niente
            anni_scartati.append(anno)
            continue
        per_anno.append({
            "anno": anno, "opere": v["opere"], "totale": round(v["totale"], 2),
            "quote": {k: quota(v["famiglie"].get(k, 0.0), v["totale"])
                      for k, _n, _d in FAMIGLIE if v["famiglie"].get(k)},
        })
    opere_con_anno = sum(v["opere"] for v in d["per_anno"].values())
    return {
        "mese": mese,
        "generato_il": date.today().isoformat(),
        "fonti": {"finanziamento": "ANAC — Banca Dati Nazionale dei Contratti Pubblici, dataset "
                                  "«fonti di finanziamento»: per CIG le voci con cui l'opera è "
                                  "coperta (tredici voci, dal bilancio dell'ente ai capitali "
                                  "privati)"},
        "nota": "gli importi oltre il miliardo sono esclusi e si mostrano quote e mediane: i totali "
                "sono ordini di grandezza; le righe che non dichiarano nessuna fonte si contano a "
                "parte; l'anno viene dall'archivio dei bandi (mese del file ANAC del CIG), non da "
                "questo dataset che non ha date",
        "righe": d["righe"],
        "cig": len(d["cig"]),
        "senza_fonte": d["senza_fonte"],
        "quota_senza_fonte": quota(d["senza_fonte"], d["righe"]),
        "valori_oltre_il_miliardo": d["oltre_cap"],
        "righe_con_fonte": righe_con_fonte,
        "totale": round(totale, 2),
        "mediana_opera": round(mediana(d["totale_opere"]), 2) if d["totale_opere"] else None,
        "numero_fonti": {"una": una,
                         "due": nf.get(2, 0),
                         "tre": nf.get(3, 0),
                         "quattro_o_piu": nf.get(4, 0) + nf.get(5, 0),
                         "quota_una": quota(una, con_fonte),
                         "media": round(sum(k * v for k, v in nf.items()) / con_fonte, 2)
                         if con_fonte else None},
        "famiglie": famiglie,
        "composizione": composizione,
        "privati": {"righe": d["privati"]["righe"],
                    "quota_righe": quota(d["privati"]["righe"], righe_con_fonte),
                    "importo": round(d["privati"]["importo"], 2),
                    "quota": quota(d["privati"]["importo"], totale)},
        "per_anno": per_anno,
        "anni_scartati": anni_scartati,
        "copertura_anni": {"opere_con_anno": opere_con_anno,
                           "opere_senza_anno": d["senza_anno"],
                           "quota_con_anno": quota(opere_con_anno,
                                                   opere_con_anno + d["senza_anno"])},
    }


def bollettino(dati: dict) -> str:
    nf, pr = dati["numero_fonti"], dati["privati"]
    righe = [
        "# Chi paga le opere — %s" % dati["mese"], "",
        "*Generato il %s dal dataset ANAC «fonti di finanziamento»: per ogni CIG le voci con cui "
        "l'opera è coperta. Tredici voci, lette una per una e per famiglie.*" % dati["generato_il"],
        "",
        "| | |", "|---|---|",
        "| CIG nel dataset | **%s** |" % it(dati["cig"]),
        "| righe (una dichiarazione di finanziamento) | %s |" % it(dati["righe"]),
        "| righe senza nessuna fonte dichiarata | %s (%s%%) |"
        % (it(dati["senza_fonte"]), it(dati["quota_senza_fonte"], 1)),
        "| opere con **una sola** fonte | %s (%s%% delle opere con fonte) |"
        % (it(nf["una"]), it(nf["quota_una"], 1)),
        "| fonti per opera, in media | %s |" % it(nf["media"], 2),
        "| importo mediano di un'opera finanziata | %s € |" % it(dati["mediana_opera"]),
        "| totale dichiarato (ordine di grandezza) | **%s** |" % miliardi(dati["totale"]),
        "",
        "## Le sei famiglie", "",
        "| chi paga | importo | quota | opere | quota opere |", "|---|---|---|---|---|",
    ]
    for f in dati["famiglie"]:
        righe.append("| **%s** | %s | **%s%%** | %s | %s%% |" % (
            f["nome"], miliardi(f["importo"]), it(f["quota"], 1), it(f["righe"]),
            it(f["quota_righe"], 1)))
    righe += ["", "## Le tredici voci, in ordine di importo", "",
              "| voce | importo | quota | opere | mediana |", "|---|---|---|---|---|"]
    for v in dati["composizione"]:
        righe.append("| %s | %s | %s%% | %s | %s € |" % (
            v["nome"], miliardi(v["importo"]), it(v["quota"], 1), it(v["righe"]),
            it(v["mediana"])))
    if dati["per_anno"]:
        righe += ["", "## Come cambia nel tempo (le opere dell'archivio dei bandi)", "",
                  "| anno | opere | totale | ente | Stato | vincolate | privati |", "|---|---|---|---|---|---|---|"]
        for a in dati["per_anno"][-8:]:
            q = a["quote"]
            righe.append("| %d | %s | %s | %s%% | %s%% | %s%% | %s%% |" % (
                a["anno"], it(a["opere"]), miliardi(a["totale"]),
                it(q.get("ente"), 1), it(q.get("stato"), 1), it(q.get("vincolate"), 1),
                it(q.get("privati"), 1)))
    righe += [
        "", "## Come si legge", "",
        "- **I privati** entrano in %s opere su %s con fonte (%s%%): %s, pari al %s%% del totale "
        "dichiarato. Sono capitali privati, entrate vincolate private e ricavi della gestione "
        "dell'opera." % (it(pr["righe"]), it(dati["righe_con_fonte"]), it(pr["quota_righe"], 1),
                         miliardi(pr["importo"]), it(pr["quota"], 1)),
        "- **Le risorse vincolate** (comunitarie e trasferimenti vincolati) sono la voce da cui "
        "passano i fondi europei e il PNRR: si vede dalla famiglia, non da una colonna dedicata "
        "perché il dataset non la ha.",
        "- **Gli importi ANAC non sono affidabili**: si escludono i valori sopra il miliardo e si "
        "mostrano quote e mediane. Il totale è un ordine di grandezza.",
        "- **%s righe non dichiarano nessuna fonte** (tutte le tredici voci a zero): restano "
        "fuori dalle quote e sono dichiarate qui." % it(dati["senza_fonte"]),
        "- **Una sola fonte** nella grande maggioranza dei casi: il finanziamento misto è raro.",
        "- **La lettura per anno copre solo le opere che stanno anche nell'archivio dei bandi** "
        "(%s su %s con fonte, %s%%): l'anno è quello di pubblicazione della gara. Gli anni con "
        "meno di %s opere si lasciano fuori." % (
            it(dati["copertura_anni"]["opere_con_anno"]),
            it(dati["righe_con_fonte"]), it(dati["copertura_anni"]["quota_con_anno"], 1),
            it(OPERE_MINIME_ANNO)),
        "", "---", "",
        "*Dati: ANAC — Banca Dati Nazionale dei Contratti Pubblici, CC BY 4.0. Questa pagina li "
        "legge e li conta; non formula giudizi su nessuno.*",
    ]
    return "\n".join(righe) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Chi paga le opere: fonti di finanziamento per CIG.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    args = ap.parse_args()

    print("fonti di finanziamento…")
    d = leggi()
    if d is None:
        print("manca il file delle fonti di finanziamento: lancia prima scarica_tutte.py")
        return 1
    print("   %s righe · %s CIG · %s senza fonte"
          % (it(d["righe"]), it(len(d["cig"])), it(d["senza_fonte"])))

    uscita = costruisci(d, args.mese)
    (ISTANTANEE / args.mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / args.mese / "finanziamento.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-finanziamento.md" % args.mese)
    percorso.write_text(bollettino(uscita), encoding="utf-8")
    print("   totale %s · privati %s%% delle opere · una sola fonte %s%%"
          % (miliardi(uscita["totale"]), it(uscita["privati"]["quota_righe"], 1),
             it(uscita["numero_fonti"]["quota_una"], 1)))
    print("\nscritti: %s e %s" % (ISTANTANEE / args.mese / "finanziamento.json", percorso))
    return 0


if __name__ == "__main__":
    sys.exit(main())
