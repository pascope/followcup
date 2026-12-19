# -*- coding: utf-8 -*-
"""Il ciclo mensile: sentinelle → istantanea dei numeri → confronto → bollettino.

Tre comandi, che si possono lanciare insieme:

    python ciclo_mensile.py --sentinelle   # che cosa è cambiato nelle fonti dall'ultima volta
    python ciclo_mensile.py --istantanea   # fotografa i numeri chiave delle tre misure
    python ciclo_mensile.py --validatori   # i controlli, senza scrivere il bollettino
    python ciclo_mensile.py --bollettino   # validatori, confronto con il mese prima, bollettino
    python ciclo_mensile.py                # tutto, nell'ordine
    python ciclo_mensile.py --forza        # scrive il bollettino anche con controlli rossi

I numeri vengono sempre dalle fonti (fonti/ e gli indici in indici/), mai scritti a mano.
L'istantanea del mese sta in `istantanee\\AAAAMM\\sintesi.json`; il bollettino in `bollettini\\`.
Il bollettino si scrive solo se i validatori (`validatori.py`) non hanno trovato nulla di rosso.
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
from datetime import date, datetime, timezone
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import requests  # noqa: E402

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
FONTI = CFG.fonti
ISTANTANEE = CFG.istantanee
BOLLETTINI = CFG.bollettini
MANIFEST = CFG.manifest
SENTINELLE = CFG.sentinelle
PERIMETRI = CFG.perimetri

MISURE = ["medie_opere", "rigenerazione_urbana", "pui"]
NOMI = {"medie_opere": "Medie opere (comma 139)", "rigenerazione_urbana": "Rigenerazione urbana",
        "pui": "Piani Urbani Integrati"}
PROGRAMMI = {"01_Medie_opere_comma139": "medie_opere",
             "02_Rigenerazione_urbana": "rigenerazione_urbana",
             "03_PUI": "pui"}
INTESTAZIONI = {
    # ANAC risponde 269 byte (pagina vuota) agli agenti utente corti: serve una stringa da browser
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "*/*",
}


# --------------------------------------------------------------------------- utilità
def mese_corrente() -> str:
    return date.today().strftime("%Y-%m")


def elenco_mesi() -> list:
    if not ISTANTANEE.exists():
        return []
    return sorted(p.name for p in ISTANTANEE.iterdir() if p.is_dir() and re.match(r"\d{4}-\d{2}$", p.name))


def mese_precedente(mese: str):
    mesi = elenco_mesi()
    prima = [m for m in mesi if m < mese]
    return prima[-1] if prima else None


def leggi_json(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8")) if percorso.exists() else None


def scrivi_json(percorso: Path, dati) -> None:
    percorso.parent.mkdir(parents=True, exist_ok=True)
    percorso.write_text(json.dumps(dati, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def it(v, dec=0, unita=""):
    """Numero in formato italiano, con l'unità se serve."""
    if v is None:
        return "n.d."
    s = format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")
    return s + unita


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1, " M€")


# --------------------------------------------------------------------------- sentinelle
def controlla_sentinelle() -> dict:
    """Interroga gli indirizzi di sentinella.json e restituisce ciò che dichiarano."""
    conf = leggi_json(SENTINELLE) or {}
    esito = {}
    sessione = requests.Session()
    sessione.headers.update(INTESTAZIONI)
    for s in conf.get("sentinelle", []):
        voce = {"cosa": s.get("cosa"), "quando": s.get("quando")}
        intestazioni = dict(INTESTAZIONI)
        if s.get("intestazioni") == "anac":
            intestazioni.update({"Referer": "https://dati.anticorruzione.it/opendata/dataset",
                                 "Accept-Language": "it-IT,it;q=0.9"})
        elif s.get("intestazioni") == "json":
            intestazioni["Accept"] = "application/json"
        url = s.get("url")
        testo, misura = "", None
        try:
            if s.get("metodo") == "head":
                r = sessione.head(url, timeout=60, headers=intestazioni)
                misura = r.headers.get("Content-Length")
                testo = ""                      # col metodo HEAD non c'è corpo da leggere
            else:
                r = sessione.get(url, timeout=90, headers=intestazioni)
                testo = r.text
        except Exception as e:  # noqa: BLE001
            voce.setdefault("errori", []).append("%s: %s" % (url, str(e)[:60]))
        if misura:
            voce["byte"] = int(misura)
        if not testo:
            esito[s["chiave"]] = voce
            continue
        # Le regole si provano su due versioni del testo: quella grezza (i nomi dei file stanno
        # negli attributi href) e quella senza tag (certe scritte sono spezzate da <span>).
        grezzo = testo
        pulito = re.sub(r"\s+", " ", re.sub(r"(?is)<[^>]+>", " ", testo))
        for regola in s.get("regole", []):
            trovati = re.findall(regola["regex"], grezzo) or re.findall(regola["regex"], pulito)
            if regola["nome"] == "mesi":
                mesi = sorted({"%s_%s" % (a, m) for a, m in trovati})
                voce["mesi"] = mesi
                voce["ultimo_mese"] = mesi[-1] if mesi else None
            elif regola.get("tutte"):
                voce[regola["nome"]] = trovati
            else:
                # regola «sì o no»: dice se nel testo c'è quella scritta (es. l'avviso di
                # manutenzione del catalogo BDAP), con il pezzo di testo trovato
                voce[regola["nome"]] = bool(trovati)
                if trovati:
                    voce[regola["nome"] + "_testo"] = str(trovati[0])[:120]
        esito[s["chiave"]] = voce
    return esito


# --------------------------------------------------------------------------- perimetri
def numero_it(valore):
    """'1.234,56' -> 1234.56 (i CSV dei decreti usano la virgola decimale)."""
    if valore is None:
        return 0.0
    testo = str(valore).strip().replace(".", "").replace(",", ".")
    try:
        return float(testo) if testo else 0.0
    except ValueError:
        return 0.0


def perimetri() -> dict:
    """I tre perimetri: CUP, regione e importo assegnato per CUP, dai CSV in `perimetri/`.

    I CSV nascono dagli allegati ai decreti (pubblici). L'importo per CUP si pubblica solo dove
    sta nell'allegato stesso (PUI); per le altre due misure l'importo del perimetro sta in
    `perimetri/_totali.json`, con la sua provenienza.
    """
    perim = {}
    for nome in PROGRAMMI:
        percorso = PERIMETRI / ("%s.csv" % nome)
        if not percorso.exists():
            raise SystemExit("manca %s: servono i tre CSV dei perimetri" % percorso)
        cup, regione, assegnato = set(), {}, {}
        with open(percorso, encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                c = (r.get("cup") or "").strip()
                if not c:
                    continue
                cup.add(c)
                if (r.get("regione") or "").strip():
                    regione[c] = r["regione"].strip().upper()
                if (r.get("importo_assegnato") or "").strip():
                    assegnato[c] = numero_it(r["importo_assegnato"])
        perim[nome] = {"cup": cup, "regione": regione, "assegnato": assegnato}
    return perim


def totali_perimetro() -> dict:
    """L'importo del perimetro quando non si ricava dai singoli CUP (con la sua provenienza)."""
    return leggi_json(PERIMETRI / "_totali.json") or {}


# --------------------------------------------------------------------------- numeri
def leggi_pagamenti_pnrr(cup_cercati: set) -> dict:
    """Pagato e finanziamento PNRR per CUP, dal file di Italia Domani in fonti/.

    Restituisce anche la data di estrazione dichiarata DENTRO il file: è quella la data vera
    del dato. La pagina del catalogo può dire altro (il 19/12/2026 dichiarava 13/06/26 mentre
    il file scaricato riportava 16/11/2026).
    """
    percorso = FONTI / "italia_domani" / "PNRR_Pagamenti_di_Progetto.csv.gz"
    pag, fin, tot = {}, {}, {}
    osservato = None
    if not percorso.exists():
        return {"pag": pag, "fin": fin, "tot": tot, "osservato_il": None}
    import csv
    with gzip.open(percorso, "rt", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh, delimiter=";"):
            if osservato is None:
                osservato = (r.get("Data di Estrazione") or "").strip() or None
            c = (r.get("CUP") or "").strip()
            if c not in cup_cercati:
                continue
            pag[c] = pag.get(c, 0.0) + float((r.get("Pagamento PNRR") or "0").replace(",", ".") or 0)
            fin[c] = fin.get(c, 0.0) + float((r.get("Finanziamento PNRR") or "0").replace(",", ".") or 0)
            tot[c] = tot.get(c, 0.0) + float((r.get("Pagamento Totale") or "0").replace(",", ".") or 0)
    return {"pag": pag, "fin": fin, "tot": tot, "osservato_il": osservato}


def leggi_sal(cigs: set) -> dict:
    """Stati di avanzamento ANAC per i CIG del perimetro."""
    percorso = FONTI / "anac" / "stati-avanzamento.zip"
    sal, cig_con_sal, ritardi, certificato = 0, set(), 0, 0.0
    if not percorso.exists():
        return {"sal": 0, "cig_con_sal": 0, "in_ritardo": 0, "certificato": 0.0}
    import csv
    with zipfile.ZipFile(percorso) as z:
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(nome) as fh:
            testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
            for r in csv.DictReader(testo, delimiter=";"):
                if (r.get("cig") or "").strip() not in cigs:
                    continue
                sal += 1
                cig_con_sal.add(r["cig"])
                if (r.get("flag_ritardo") or "").strip().upper() == "IN RITARDO":
                    ritardi += 1
                try:
                    certificato += float((r.get("IMPORTO_CERT_PAGAMENTO") or "0").replace(",", ".") or 0)
                except ValueError:
                    pass
    return {"sal": sal, "cig_con_sal": len(cig_con_sal), "in_ritardo": ritardi,
            "certificato": round(certificato, 2)}


def cig_del_perimetro(cup: set, conn_cup_cig: sqlite3.Connection) -> set:
    """I CIG collegati ai CUP del perimetro (indice CUP -> CIG)."""
    cig = set()
    elenco = sorted(cup)
    for i in range(0, len(elenco), 900):
        blocco = elenco[i:i + 900]
        ph = ",".join("?" * len(blocco))
        for (g,) in conn_cup_cig.execute("select distinct cig from cup_cig where cup in (%s)" % ph, blocco):
            if g:
                cig.add(g)
    return cig


def leggi_aggiudicazioni(cigs: set) -> dict:
    """Importo di aggiudicazione per CIG, dal dataset ANAC «aggiudicazioni» in fonti/.

    È la SOLA fonte dell'importo aggiudicato: l'importo del lotto che sta nell'archivio dei
    bandi (`archivio_gare.sqlite3`) è la base d'asta, non il prezzo di aggiudicazione, e i due
    valori differiscono di parecchi punti percentuali. Se un CIG compare più volte si prende
    l'importo maggiore, come fanno le analisi.
    """
    percorso = FONTI / "anac" / "aggiudicazioni.zip"
    out = {}
    if not percorso.exists():
        return out
    import csv
    with zipfile.ZipFile(percorso) as z:
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(nome) as fh:
            testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
            for r in csv.DictReader(testo, delimiter=";"):
                cig = (r.get("cig") or "").strip()
                if cig not in cigs:
                    continue
                if "AGGIUDICATA" not in (r.get("esito") or "").strip().upper():
                    continue
                try:
                    importo = float((r.get("importo_aggiudicazione") or "0").replace(",", ".") or 0)
                except ValueError:
                    continue
                if importo <= 0:
                    continue
                if cig not in out or importo > out[cig]:
                    out[cig] = importo
    return out


def numeri_misura(cup: set, cig: set, assegnato: dict, conn_gare: sqlite3.Connection,
                  aggiudicazioni: dict) -> dict:
    """I numeri chiave di una misura, dai dati in locale.

    `base_asta_lotti_aggiudicati` è l'importo dei lotti risultati aggiudicati secondo l'archivio
    dei bandi ANAC (cioè la base d'asta di quei lotti); `aggiudicato` è invece il prezzo di
    aggiudicazione del dataset «aggiudicazioni». Sono due grandezze diverse e vanno tenute
    distinte: chiamare «aggiudicato» la prima è l'errore corretto il 4 novembre 2026.
    """
    gare = aggiudicate = 0
    base_asta = 0.0
    elenco_cig = sorted(cig)
    for i in range(0, len(elenco_cig), 900):
        blocco = elenco_cig[i:i + 900]
        ph = ",".join("?" * len(blocco))
        for esito, importo in conn_gare.execute(
                "select esito, importo from gare where cig in (%s)" % ph, blocco):
            gare += 1
            if (esito or "").upper().startswith("AGGIUDICATA"):
                aggiudicate += 1
                base_asta += importo or 0.0
    importo = sum((assegnato.get(c) or 0.0) for c in cup)
    aggiudicato = sum((aggiudicazioni.get(c) or 0.0) for c in cig)
    return {"cup": len(cup), "importo_assegnato": round(importo, 2), "cig": len(cig),
            "gare": gare, "gare_aggiudicate": aggiudicate,
            "base_asta_lotti_aggiudicati": round(base_asta, 2),
            "cig_con_aggiudicazione": sum(1 for c in cig if c in aggiudicazioni),
            "aggiudicato": round(aggiudicato, 2)}


def costruisci_istantanea(mese: str) -> dict:
    print("perimetri delle tre misure…")
    perim = perimetri()
    TOT = totali_perimetro()
    cup_tutte = set()
    for nome in PROGRAMMI:
        cup_tutte |= perim[nome]["cup"]
    print("   " + " · ".join("%s %d CUP" % (NOMI[PROGRAMMI[n]], len(perim[n]["cup"])) for n in PROGRAMMI))

    print("pagamenti PNRR (Italia Domani, da fonti/)…")
    PG = leggi_pagamenti_pnrr(cup_tutte)
    print("   CUP con pagamenti: %d · estrazione del file: %s" % (len(PG["pag"]), PG["osservato_il"]))

    print("CIG collegati ai CUP (indice CUP→CIG)…")
    mancanti = CFG.mancanti()
    if mancanti:
        raise SystemExit("prima di fotografare i numeri manca: " + "; ".join(mancanti))
    conn_cup_cig = sqlite3.connect(f"file:{CFG.cup_cig}?mode=ro", uri=True)
    conn_gare = sqlite3.connect(f"file:{CFG.gare}?mode=ro", uri=True)
    cig_di = {PROGRAMMI[n]: cig_del_perimetro(perim[n]["cup"], conn_cup_cig) for n in PROGRAMMI}
    tutti_cig = set().union(*cig_di.values())
    print("   %d CIG (%s)" % (len(tutti_cig), " · ".join(
        "%s %d" % (NOMI[e], len(v)) for e, v in cig_di.items())))

    print("importi di aggiudicazione (ANAC «aggiudicazioni», da fonti/)…")
    AGG = leggi_aggiudicazioni(tutti_cig)
    print("   CIG con importo di aggiudicazione: %d" % len(AGG))

    print("stati di avanzamento ANAC (da fonti/)…")

    misure = {}
    for nome in PROGRAMMI:
        etichetta = PROGRAMMI[nome]
        cup = perim[nome]["cup"]
        cig = cig_di[etichetta]
        print("numeri: %s…" % NOMI[etichetta])
        d = numeri_misura(cup, cig, perim[nome]["assegnato"], conn_gare, AGG)
        S = leggi_sal(cig)
        d.update({"cig_con_sal": S["cig_con_sal"], "sal": S["sal"], "sal_in_ritardo": S["in_ritardo"],
                  "certificato_pagamento": S["certificato"],
                  "pagato_pnrr": round(sum(PG["pag"].get(c, 0.0) for c in cup), 2),
                  "finanziamento_pnrr": round(sum(PG["fin"].get(c, 0.0) for c in cup), 2),
                  "cup_con_pagamenti": sum(1 for c in cup if PG["tot"].get(c, 0.0) > 0)})
        d["quota_pagata"] = (round(100 * d["pagato_pnrr"] / d["finanziamento_pnrr"], 1)
                             if d["finanziamento_pnrr"] else None)
        # Quando l'importo per CUP non sta nell'allegato (rigenerazione urbana, medie opere) il
        # totale del perimetro si prende da perimetri/_totali.json, dove è scritto da dove viene.
        if not d["importo_assegnato"]:
            d["importo_assegnato"] = round((TOT or {}).get(nome, {}).get("importo_assegnato") or 0.0, 2)
        misure[etichetta] = d
    conn_cup_cig.close()
    conn_gare.close()

    m = leggi_json(MANIFEST) or {}
    idm = next((v for k, v in m.get("file", {}).items() if "pagamenti" in k), {})
    sintesi = {
        "mese": mese,
        "generato_il": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "fonti_usate": {
            "italia_domani_versione": idm.get("versione"),
            "italia_domani_osservazione_pagina": idm.get("osservazione"),
            "italia_domani_osservazione_file": PG.get("osservato_il"),
            "italia_domani_file": idm.get("file"),
            "anac_cig_mesi": sorted(p.name for p in (FONTI / "anac").glob("cig_*.zip"))[-1:],
            "anac_aggiudicazioni_file": "fonti/anac/aggiudicazioni.zip",
        },
        "misure": misure,
    }
    scrivi_json(ISTANTANEE / mese / "sintesi.json", sintesi)
    return sintesi


def importo_perimetro_dagli_atti(nome_programma: str) -> float:
    """Importo del perimetro come risulta dagli atti (lo usano le analisi complete e la baseline)."""
    o = _cartella_analisi() / nome_programma / "_output"
    A = leggi_json(o / "aggregati.json")
    if not A:
        return 0.0
    if nome_programma.startswith("01"):
        return A["ciclo_2023"]["importo_aggiornato"]
    if nome_programma.startswith("02"):
        return A["prima"]["pnrr"]["importo"] + A["prima"]["nazionale"]["importo"]
    return A["prima"]["totale"]["importo"]


def _cartella_analisi() -> Path:
    """Dove stanno gli aggregati delle analisi complete (serve solo a `--baseline`)."""
    if not CFG.analisi:
        raise SystemExit("--baseline serve a chi ha le analisi complete: qui l'istantanea di "
                         "partenza è già in perimetri/ e istantanee/")
    return CFG.analisi


# --------------------------------------------------------------------------- bollettino
SOGLIA_PERC = 0.5        # variazioni sotto questa quota sono rumore
SOGLIA_CUP = 1           # una variazione di questo numero di CUP si segnala comunque
PERCENTUALI = {"quota_pagata"}   # campi in punti percentuali, non in euro


def confronta(prima: dict, dopo: dict) -> list:
    """Elenco delle variazioni fra due istantanee."""
    voci = []
    for etichetta in MISURE:
        a = prima.get("misure", {}).get(etichetta)
        b = dopo.get("misure", {}).get(etichetta)
        if not a or not b:
            continue
        for campo in sorted(set(a) | set(b)):
            va, vb = a.get(campo), b.get(campo)
            if va is None or vb is None or va == vb:
                continue
            delta = vb - va
            if campo in ("cup", "cig", "gare", "gare_aggiudicate", "cig_con_aggiudicazione",
                         "cig_con_sal", "sal", "sal_in_ritardo", "cup_con_pagamenti"):
                if abs(delta) >= SOGLIA_CUP:
                    voci.append({"misura": etichetta, "campo": campo, "prima": va, "dopo": vb,
                                 "delta": delta, "tipo": "numero"})
            elif campo in PERCENTUALI:
                if abs(delta) >= 0.1:
                    voci.append({"misura": etichetta, "campo": campo, "prima": va, "dopo": vb,
                                 "delta": delta, "tipo": "percentuale"})
            else:
                if va and abs(delta) / abs(va) * 100 >= SOGLIA_PERC:
                    voci.append({"misura": etichetta, "campo": campo, "prima": va, "dopo": vb,
                                 "delta": delta, "tipo": "importo",
                                 "perc": round(delta / va * 100, 1)})
    return voci


ETICHETTE_CAMPI = {
    "cup": "CUP del perimetro", "importo_assegnato": "importo assegnato",
    "cig": "CIG collegati", "gare": "gare pubblicate", "gare_aggiudicate": "gare aggiudicate",
    "base_asta_lotti_aggiudicati": "base d'asta dei lotti aggiudicati",
    "cig_con_aggiudicazione": "contratti con aggiudicazione",
    "aggiudicato": "importo aggiudicato (ANAC)", "cig_con_sal": "contratti con SAL",
    "sal": "stati di avanzamento", "sal_in_ritardo": "SAL in ritardo",
    "certificato_pagamento": "importi certificati", "pagato_pnrr": "pagato PNRR",
    "finanziamento_pnrr": "finanziamento PNRR", "cup_con_pagamenti": "CUP con pagamenti",
    "quota_pagata": "quota pagata",
}

CAMPI_BASE_ASTA = {"base_asta_lotti_aggiudicati"}
CAMPI_AGGIUDICATO = {"aggiudicato"}


def testo_bollettino(mese: str) -> str:
    """Il testo del bollettino, senza scriverlo: così i validatori lo possono guardare prima."""
    attuale = leggi_json(ISTANTANEE / mese / "sintesi.json")
    if not attuale:
        raise SystemExit("manca l'istantanea del mese: lancia prima --istantanea")
    precedente_nome = mese_precedente(mese)
    precedente = leggi_json(ISTANTANEE / precedente_nome / "sintesi.json") if precedente_nome else None
    variazioni = confronta(precedente, attuale) if precedente else []

    righe = []
    righe.append("# Bollettino CUP — %s" % mese)
    righe.append("")
    righe.append("*Analisi generata il %s. Confronto con %s.*"
                 % (attuale["generato_il"][:10],
                    precedente_nome if precedente_nome else "nessuna istantanea precedente"))
    righe.append("")
    f = attuale["fonti_usate"]
    righe.append("Fonti usate: Italia Domani — **estrazione del file %s** (la pagina del catalogo dichiara «%s»); "
                 "ANAC CIG fino a `%s`."
                 % (f.get("italia_domani_osservazione_file") or "n.d.",
                    f.get("italia_domani_osservazione_pagina") or "n.d.",
                    (f.get("anac_cig_mesi") or ["n.d."])[0]))
    righe.append("")

    righe.append("## Che cosa dicono i numeri del mese")
    righe.append("")
    righe.append("| misura | CUP | assegnato | base d'asta dei lotti aggiudicati | importo aggiudicato | "
                 "pagato PNRR | quota pagata | SAL |")
    righe.append("|---|---|---|---|---|---|---|---|")
    for etichetta in MISURE:
        d = attuale["misure"].get(etichetta) or {}
        righe.append("| **%s** | %s | %s | %s | %s | %s | %s | %s |" % (
            NOMI[etichetta], it(d.get("cup")), milioni(d.get("importo_assegnato")),
            milioni(d.get("base_asta_lotti_aggiudicati")),
            milioni(d.get("aggiudicato")) if d.get("aggiudicato") else "—",
            milioni(d.get("pagato_pnrr")) if d.get("pagato_pnrr") else "—",
            (it(d.get("quota_pagata"), 1, " %") if d.get("quota_pagata") else "—"),
            it(d.get("sal"))))
    righe.append("")
    righe.append("_La «base d'asta dei lotti aggiudicati» è l'importo dei lotti che l'archivio ANAC dei "
                 "bandi dà per aggiudicati (cioè il prezzo di partenza); l'«importo aggiudicato» è il "
                 "prezzo di aggiudicazione del dataset ANAC «aggiudicazioni». Sono due grandezze "
                 "diverse: il secondo è più basso del primo della misura del ribasso._")
    righe.append("")

    righe.append("## Che cosa è cambiato rispetto al mese prima")
    righe.append("")
    if not precedente:
        righe.append("_Prima istantanea: non c'è ancora un termine di confronto. Dal prossimo mese "
                     "questo blocco dirà che cosa si è mosso._")
    elif not variazioni:
        righe.append("**Nessuna variazione** oltre le soglie dichiarate (0,5 per cento sugli importi, "
                     "un CUP sui conteggi): i dati del mese sono gli stessi del mese precedente.")
    else:
        for misura in MISURE:
            voci = [v for v in variazioni if v["misura"] == misura]
            if not voci:
                continue
            righe.append("### %s" % NOMI[misura])
            righe.append("")
            for v in voci:
                nome = ETICHETTE_CAMPI.get(v["campo"], v["campo"])
                if v["tipo"] == "numero":
                    righe.append("- **%s**: %s → %s (%s%s)" % (
                        nome, it(v["prima"]), it(v["dopo"]),
                        "+" if v["delta"] > 0 else "", it(v["delta"])))
                elif v["tipo"] == "percentuale":
                    righe.append("- **%s**: %s → %s (%s%s punti percentuali)" % (
                        nome, it(v["prima"], 1, " %"), it(v["dopo"], 1, " %"),
                        "+" if v["delta"] > 0 else "", it(v["delta"], 1)))
                else:
                    righe.append("- **%s**: %s → %s (%s%s%%, %s)" % (
                        nome, milioni(v["prima"]), milioni(v["dopo"]),
                        "+" if v["perc"] > 0 else "", it(v["perc"], 1), milioni(v["delta"])))
            righe.append("")

    def valore(v, chiave):
        """Il numero come va scritto: euro in milioni, percentuali in punti, conteggi interi."""
        if v["tipo"] == "importo":
            return milioni(v[chiave])
        if v["tipo"] == "percentuale":
            return it(v[chiave], 1, " %")
        return it(v[chiave])

    def elenco(voci):
        return "; ".join("%s %s → %s" % (ETICHETTE_CAMPI[v["campo"]], valore(v, "prima"), valore(v, "dopo"))
                         for v in voci)

    righe.append("## Le quattro domande")
    righe.append("")
    perimetro = [v for v in variazioni if v["campo"] in ("cup", "importo_assegnato")]
    affidamenti = [v for v in variazioni if v["campo"] in (
        "cig", "gare", "gare_aggiudicate", "base_asta_lotti_aggiudicati",
        "cig_con_aggiudicazione", "aggiudicato")]
    spesa = [v for v in variazioni if v["campo"] in ("pagato_pnrr", "quota_pagata", "sal", "certificato_pagamento")]
    allarmi = [v for v in variazioni if v["campo"] in ("sal_in_ritardo",)]
    righe.append("1. **È cambiato il perimetro?** %s" % ("sì: " + elenco(perimetro) if perimetro else "no."))
    righe.append("2. **Sono cambiati gli affidamenti?** %s" % ("sì: " + elenco(affidamenti) if affidamenti else "no."))
    righe.append("3. **È cambiata la spesa?** %s" % ("sì: " + elenco(spesa) if spesa else "no."))
    righe.append("4. **C'è un allarme?** %s" % ("sì: " + elenco(allarmi) if allarmi else "nessuno."))
    righe.append("")
    righe.append("---")
    righe.append("")
    righe.append("_Numeri calcolati da `ciclo_mensile.py` sulle fonti in `PIPELINE/fonti` e sugli indici "
                 "in indici/. Le variazioni sotto lo 0,5 per cento sugli importi e sotto un CUP sui "
                 "conteggi non vengono segnalate: sono rumore di aggiornamento._")

    return "\n".join(righe) + "\n"


def valida_e_scrivi_bollettino(mese: str, forza: bool = False) -> tuple:
    """Fa i controlli e scrive il bollettino solo se sono verdi.

    Restituisce (percorso_o_None, esiti). Con `forza` il bollettino si scrive lo stesso, ma in
    testa porta il riquadro con i controlli rossi: chi lo legge deve sapere che è uscito rosso.
    """
    import validatori as V

    testo = testo_bollettino(mese)
    esiti = V.controlla_tutto(mese, testo_bollettino=testo)
    r = V.riepilogo(esiti)
    scrivi_json(ISTANTANEE / mese / "validazione.json",
                {"mese": mese, "controllato_il": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                 "riepilogo": r, "esiti": esiti})
    rossi = [e for e in esiti if e["livello"] == V.ROSSO]
    if rossi and not forza:
        return None, esiti
    if rossi:
        avviso = ["::: {.callout-warning}", "**Bollettino forzato.** Questi controlli sono rossi:", ""]
        avviso += ["- `%s` — %s" % (e["nome"], e["dettaglio"]) for e in rossi]
        avviso += [":::", ""]
        righe_testo = testo.splitlines()
        testo = "\n".join(righe_testo[:1] + [""] + avviso + righe_testo[1:])
    uscita = BOLLETTINI / ("%s-bollettino.md" % mese)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(testo, encoding="utf-8")
    return uscita, esiti


def costruisci_baseline(mese: str = "2026-06") -> dict:
    """L'istantanea di partenza (giugno 2026), per avere un termine di confronto.

    Perimetro e importi dagli atti restano quelli di giugno; i **pagamenti** sono quelli del file
    di Italia Domani con osservazione 13/06/2026 (gli aggregati delle analisi complete). Tutto ciò
    che viene dalle fonti ANAC (CIG, gare, aggiudicazioni, SAL) si legge con gli **stessi indici e
    gli stessi file di oggi**: se il termine di confronto venisse da una lettura più vecchia, la
    differenza fra i due mesi sarebbe in parte solo l'aggiornamento dell'indice, non un fatto nuovo.
    """
    XD = _cartella_analisi()
    print("baseline: perimetri e CIG…")
    perim = perimetri()
    conn_cup_cig = sqlite3.connect(f"file:{CFG.cup_cig}?mode=ro", uri=True)
    conn_gare = sqlite3.connect(f"file:{CFG.gare}?mode=ro", uri=True)
    cig_di = {PROGRAMMI[n]: cig_del_perimetro(perim[n]["cup"], conn_cup_cig) for n in PROGRAMMI}
    conn_cup_cig.close()
    tutti_cig = set().union(*cig_di.values())
    print("baseline: importi di aggiudicazione (ANAC «aggiudicazioni»)…")
    AGG = leggi_aggiudicazioni(tutti_cig)
    print("baseline: stati di avanzamento ANAC…")
    misure = {}
    for nome, etichetta in PROGRAMMI.items():
        o = XD / nome / "_output"
        A = json.loads((o / "aggregati.json").read_text(encoding="utf-8"))
        PG = leggi_json(o / "pagamenti.json") or {}
        if nome.startswith("01"):
            perim_imp = A["ciclo_2023"]["importo_aggiornato"]
        elif nome.startswith("02"):
            perim_imp = A["prima"]["pnrr"]["importo"] + A["prima"]["nazionale"]["importo"]
        else:
            perim_imp = A["prima"]["totale"]["importo"]
        cup = perim[nome]["cup"]
        cig = cig_di[etichetta]
        d = numeri_misura(cup, cig, perim[nome]["assegnato"], conn_gare, AGG)
        S = leggi_sal(cig)
        d.update({"cup": len(cup), "importo_assegnato": round(perim_imp, 2),
                  "cig_con_sal": S["cig_con_sal"], "sal": S["sal"], "sal_in_ritardo": S["in_ritardo"],
                  "certificato_pagamento": S["certificato"],
                  # i pagamenti sono quelli di giugno: è l'unico pezzo che non si può rileggere oggi
                  "pagato_pnrr": PG.get("pagato_pnrr", 0.0),
                  "finanziamento_pnrr": PG.get("finanziamento_pnrr", 0.0),
                  "cup_con_pagamenti": PG.get("cup_con_pagamenti", 0),
                  "quota_pagata": PG.get("quota_pnrr")})
        misure[etichetta] = d
    conn_gare.close()
    sintesi = {
        "mese": mese,
        "generato_il": "2026-11-04T00:00:00Z",
        "nota": "istantanea ricostruita: perimetro e importi dagli atti, pagamenti dal file di "
                "Italia Domani con osservazione 13/06/2026 (aggregati delle analisi complete), "
                "tutto ciò che viene da ANAC (CIG, gare, aggiudicazioni, SAL) riletto con gli "
                "indici e i file di oggi",
        "fonti_usate": {"italia_domani_osservazione_file": "13/06/2026",
                        "italia_domani_osservazione_pagina": "13/06/26",
                        "anac_cig_mesi": sorted(p.name for p in (FONTI / "anac").glob("cig_*.zip"))[-1:],
                        "anac_aggiudicazioni_file": "fonti/anac/aggiudicazioni.zip"},
        "misure": misure,
    }
    scrivi_json(ISTANTANEE / mese / "sintesi.json", sintesi)
    return sintesi


def main() -> int:
    ap = argparse.ArgumentParser(description="Ciclo mensile del monitoraggio CUP.")
    ap.add_argument("--sentinelle", action="store_true")
    ap.add_argument("--istantanea", action="store_true")
    ap.add_argument("--bollettino", action="store_true")
    ap.add_argument("--validatori", action="store_true",
                    help="esegue i controlli e li scrive in istantanee/AAAAMM/validazione.json")
    ap.add_argument("--forza", action="store_true",
                    help="scrive il bollettino anche con controlli rossi (con l'avviso in testa)")
    ap.add_argument("--baseline", action="store_true",
                    help="ricostruisce l'istantanea di partenza (giugno 2026) dagli aggregati delle analisi")
    ap.add_argument("--mese", default=mese_corrente())
    args = ap.parse_args()
    tutto = not (args.sentinelle or args.istantanea or args.bollettino or args.baseline
                 or args.validatori)

    if args.baseline:
        b = costruisci_baseline()
        print("BASELINE — istantanea %s ricostruita dagli aggregati delle analisi" % b["mese"])
        for etichetta, d in b["misure"].items():
            print("   %-22s CUP %5d | base d'asta %s | aggiudicato %s | pagato %s"
                  % (NOMI[etichetta], d["cup"], milioni(d.get("base_asta_lotti_aggiudicati")),
                     milioni(d.get("aggiudicato")) if d.get("aggiudicato") else "—",
                     milioni(d["pagato_pnrr"]) if d["pagato_pnrr"] else "—"))
        print()

    if args.sentinelle or tutto:
        print("SENTINELLE — che cosa dichiarano le fonti")
        esito = controlla_sentinelle()
        scrivi_json(ISTANTANEE / args.mese / "sentinelle.json", esito)
        precedente = None
        p = mese_precedente(args.mese)
        if p:
            precedente = leggi_json(ISTANTANEE / p / "sentinelle.json")
        for chiave, v in esito.items():
            print("   %-22s %s" % (chiave, {k: v2 for k, v2 in v.items() if k not in ("cosa", "quando")}))
            if precedente and chiave in precedente:
                prima = {k: v2 for k, v2 in precedente[chiave].items() if k not in ("cosa", "quando")}
                ora = {k: v2 for k, v2 in v.items() if k not in ("cosa", "quando")}
                if prima != ora:
                    print("      ↑ cambiata rispetto all'istantanea di %s" % p)
        print()

    if args.istantanea or tutto:
        print("ISTANTANEA — %s" % args.mese)
        s = costruisci_istantanea(args.mese)
        for etichetta, d in s["misure"].items():
            print("   %-22s CUP %5d | base d'asta %s | aggiudicato %s | pagato %s | SAL %d"
                  % (NOMI[etichetta], d["cup"], milioni(d.get("base_asta_lotti_aggiudicati")),
                     milioni(d.get("aggiudicato")) if d.get("aggiudicato") else "—",
                     milioni(d["pagato_pnrr"]) if d["pagato_pnrr"] else "—", d["sal"]))
        print()

    if args.validatori and not (args.bollettino or tutto):
        import validatori as V
        esiti = V.controlla_tutto(args.mese, impronte=False)
        scrivi_json(ISTANTANEE / args.mese / "validazione.json",
                    {"mese": args.mese,
                     "controllato_il": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
                     "riepilogo": V.riepilogo(esiti), "esiti": esiti})
        print("VALIDATORI — %s" % args.mese)
        V.stampa(esiti)
        print()
        return 1 if V.riepilogo(esiti)["rosso"] else 0

    if args.bollettino or tutto:
        import validatori as V
        uscita, esiti = valida_e_scrivi_bollettino(args.mese, forza=args.forza)
        print("VALIDATORI — %s" % args.mese)
        V.stampa(esiti)
        print()
        if uscita is None:
            rossi = [e for e in esiti if e["livello"] == V.ROSSO]
            print("BOLLETTINO BLOCCATO — i controlli rossi vanno risolti prima di pubblicare:")
            for e in rossi:
                print("   · %s — %s" % (e["nome"], e["dettaglio"]))
            print("   (per scriverlo lo stesso: --forza, con l'avviso in testa al bollettino)")
            return 1
        print("BOLLETTINO — %s" % uscita)
        print()
        print(uscita.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
