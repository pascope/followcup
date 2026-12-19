# -*- coding: utf-8 -*-
"""Lo stato delle fonti: a che punto sono i dati, e chi non risponde.

È la pagina dei limiti dichiarati prima che li trovi qualcuno: dice per ogni fonte che cosa
contiene oggi, quanto è fresca, e — quando succede — che non risponde. Nasce dalle sentinelle
(`istantanee/AAAAMM/sentinelle.json`), dai file del mese e dal catalogo.

Uso: python stato_fonti.py [--mese 2026-12]
Scrive `STATO_FONTI.md` accanto agli script (e il rinnovo lo copia in pubblico).
"""
import argparse
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
USCITA = PIPE / "STATO_FONTI.md"


def carica(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8")) if percorso.exists() else None


def mese_piu_recente() -> str:
    mesi = sorted(p.name for p in CFG.istantanee.iterdir()
                  if p.is_dir() and re.match(r"\d{4}-\d{2}$", p.name)) if CFG.istantanee.exists() else []
    return mesi[-1] if mesi else date.today().strftime("%Y-%m")


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def estrazione_di(percorso: Path):
    """La data di estrazione scritta dentro un file di Italia Domani (colonna dedicata)."""
    import csv
    import gzip as _gzip
    if not percorso.exists():
        return None
    apertura = _gzip.open if percorso.suffix == ".gz" else open
    try:
        with apertura(percorso, "rt", encoding="utf-8-sig", newline="") as fh:
            for riga in csv.DictReader(fh, delimiter=";"):
                valore = (riga.get("Data di Estrazione") or "").strip()
                if valore:
                    return valore
    except Exception:  # noqa: BLE001
        return None
    return None


def data_in_parole(iso: str) -> str:
    try:
        a, m, g = str(iso)[:10].split("-")
        return "%s/%s/%s" % (g, m, a)
    except Exception:  # noqa: BLE001
        return str(iso or "n.d.")


def righe_fonti(sent: dict, sintesi: dict, conteggi: dict, manifest: dict) -> list:
    """Una riga per fonte: che cosa contiene oggi, quanto è fresca, come sta."""
    usate = (sintesi or {}).get("fonti_usate", {})
    righe = []

    cig = sent.get("anac_cig", {})
    righe.append(["**ANAC — CIG mensili**",
                  "ultimo mese presente: **%s**" % (cig.get("ultimo_mese") or "n.d."),
                  "%d mesi in elenco" % len(cig.get("mesi") or []),
                  "ok" if cig.get("ultimo_mese") else "da controllare"])

    agg = sent.get("anac_aggiudicazioni", {})
    versioni = agg.get("versioni") or []
    righe.append(["**ANAC — aggiudicazioni**",
                  "ultima versione pubblicata: **%s**" % (versioni[-1] if versioni else "n.d."),
                  "%d versioni in elenco" % len(versioni),
                  "in ritardo sul 2026: il dataset si riempie dopo"])

    idm = sent.get("italia_domani_pagamenti", {})
    osservazioni = idm.get("osservazioni") or []
    file_data = usate.get("italia_domani_osservazione_file")
    pagina_data = usate.get("italia_domani_osservazione_pagina")
    stato = "ok"
    if file_data and pagina_data and str(pagina_data) != str(file_data):
        stato = "la pagina dichiara %s, il file è del %s" % (pagina_data, file_data)
    righe.append(["**Italia Domani — pagamenti PNRR**",
                  "estrazione del file: **%s**" % (file_data or (osservazioni[0] if osservazioni else "n.d.")),
                  "versione del catalogo: %s" % (idm.get("versioni", ["n.d."])[0] if idm.get("versioni") else "n.d."),
                  stato])

    progetti = estrazione_di(CFG.fonti / "italia_domani" / "PNRR_Progetti.csv.gz")
    righe.append(["**Italia Domani — progetti PNRR**",
                  "estrazione del file: **%s**" % (progetti or "n.d."),
                  "anagrafica, stato e finanziamenti dei progetti",
                  "ok"])

    opencup = sent.get("opencup_complessivo", {})
    byte = opencup.get("byte")
    righe.append(["**OpenCUP — archivio completo**",
                  "%s GB dichiarati" % it(byte / 1e9, 2) if byte else "non controllato",
                  "conteggi nazionali: %d mesi, %s CUP" % (len(conteggi.get("mesi") or {}),
                                                           it(conteggi.get("cup_distinti") or 0)),
                  "a richiesta: si scarica quando serve"])

    righe.append(["**ISTAT — confini e popolazione**",
                  "POSAS 2024 (popolazione), limiti generalizzati",
                  "cadenza annuale",
                  "ok"])

    bdap = sent.get("bdap_mop", {})
    if bdap.get("manutenzione"):
        stato_bdap = "**in manutenzione straordinaria**"
        dettaglio = "ogni indirizzo risponde con la pagina del portale"
    elif bdap.get("json"):
        stato_bdap = "ok"
        dettaglio = "l'OData proxy risponde"
    else:
        stato_bdap = "da controllare"
        dettaglio = "nessuna risposta letta"
    righe.append(["**OpenBDAP — pagamenti opere pubbliche**", dettaglio,
                  "dataset «Progetti Opere Pubbliche MOP» via OData", stato_bdap])

    dait = sent.get("decreti_dait", {})
    decreti = dait.get("decreti") or []
    righe.append(["**Ministero dell'interno — decreti DAIT**",
                  "ultimo visto: **%s**" % (decreti[0] if decreti else "n.d."),
                  "%d decreti in pagina" % len(decreti),
                  "si leggono a mano: è l'evento che cambia un perimetro"])
    return righe


def pagina(mese: str) -> str:
    sent = carica(CFG.istantanee / mese / "sentinelle.json") or {}
    sintesi = carica(CFG.istantanee / mese / "sintesi.json") or {}
    manifest = carica(CFG.manifest) or {}
    conteggi = carica(CFG.fonti / "opencup" / "cup_generati_nazionali.json") or \
        carica(PIPE / "cup_generati_nazionali.json") or {}
    novita = carica(CFG.fonti / "novita.json") or {}

    righe = ["# Stato delle fonti",
             "",
             "*Pagina generata il %s da `stato_fonti.py` sulle sentinelle del %s: non si scrive a "
             "mano.*" % (date.today().strftime("%d/%m/%Y"), mese),
             ""]

    if not sent:
        righe += ["_Nessun esito di sentinella per questo mese: lancia prima "
                  "`python ciclo_mensile.py --sentinelle`._", ""]
        return "\n".join(righe) + "\n"

    righe += ["## A che punto sono i dati",
              "",
              "| fonte | che cosa contiene oggi | nota | stato |",
              "|---|---|---|---|"]
    for nome, contiene, nota, stato in righe_fonti(sent, sintesi, conteggi, manifest):
        righe.append("| %s | %s | %s | %s |" % (nome, contiene, nota, stato))
    righe.append("")

    righe += ["## Che cosa non risponde, e perché conta",
              ""]
    problemi = []
    if sent.get("bdap_mop", {}).get("manutenzione"):
        problemi.append("**OpenBDAP è in manutenzione straordinaria**: il catalogo risponde a ogni "
                        "indirizzo — CKAN compreso — con la pagina del portale che lo dice. La fonte "
                        "che funziona, quando torna, è l'OData proxy "
                        "(`/ODataProxy/MdData('<dataset>@rgs')/DataRows`). Finché dura, i pagamenti "
                        "delle opere pubbliche non si possono leggere dal vivo.")
    errori = [k for k, v in sent.items() if v.get("errori")]
    if errori:
        problemi.append("**Sentinelle che non hanno risposto**: %s." % ", ".join(errori))
    problemi.append("**Le banche dati italiane non si lasciano scaricare da un datacenter**: il "
                    "19/12/2026, provando a far girare il rinnovo su GitHub Actions, ANAC ha "
                    "risposto `403` e il sito di Italia Domani non ha risposto (102 file su 105 "
                    "irraggiungibili da lì). Per questo il rinnovo si fa da una rete normale.")
    for p in problemi:
        righe.append("- %s" % p)
    righe.append("")

    cambiate = novita.get("cambiate") or []
    if cambiate:
        righe += ["## Che cosa è cambiato all'ultimo controllo",
                  "",
                  "| voce | prima | dopo |",
                  "|---|---|---|"]
        for c in cambiate:
            prima = (c.get("prima") or {}).get("byte")
            dopo = (c.get("dopo") or {}).get("byte")
            righe.append("| `%s` | %s byte | %s byte |"
                         % (c.get("chiave"), it(prima or 0), it(dopo or 0)))
        righe.append("")
        righe.append("Controllate il %s. L'elenco completo — comprese le fonti risultate identiche — "
                     "è in `fonti/novita.json`." % (novita.get("controllate_il") or "n.d."))
        righe.append("")

    righe += ["---",
              "",
              "*Le date che contano sono quelle scritte dentro i file: la pagina del catalogo di "
              "Italia Domani può dichiarare una data diversa da quella dell'estrazione, e vale la "
              "seconda. Il catalogo completo delle fonti, con indirizzi e impronte, è "
              "`manifest.json`; la descrizione di ognuna è in `MAPPA_FONTI.md`.*"]
    return "\n".join(righe) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Genera la pagina dello stato delle fonti.")
    ap.add_argument("--mese", default=mese_piu_recente())
    ap.add_argument("--uscita", default=str(USCITA))
    args = ap.parse_args()
    uscita = Path(args.uscita)
    uscita.write_text(pagina(args.mese), encoding="utf-8")
    print("stato delle fonti: %s (mese %s)" % (uscita, args.mese))
    return 0


if __name__ == "__main__":
    sys.exit(main())
