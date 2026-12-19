# -*- coding: utf-8 -*-
"""I flussi del mese: quanti CUP nuovi, quanti CIG nuovi, quante gare, quanti SAL.

Risponde alla domanda «da mese X a mese Y che cosa è entrato nel sistema», che è diversa da
«a che punto sono le tre misure»: qui si contano le cose NUOVE mese per mese.

Fonti (tutte in locale):
  * CUP generati   — OpenCUP, campo DATA_GENERAZIONE_CUP (estratto dei nostri perimetri);
  * CIG e gare     — archivio ANAC dei contratti (data di pubblicazione);
  * aggiudicazioni — archivio ANAC (esito AGGIUDICATA e importo del lotto);
  * SAL            — ANAC stati di avanzamento (data di emissione del SAL).

Uso: python flussi.py [--mesi 18] [--mese 2026-12]
Scrive `istantanee/<mese>/flussi.json` e `bollettini/<mese>-flussi.md`.
"""
import argparse
import csv
import gzip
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
FONTI = CFG.fonti
ISTANTANEE = CFG.istantanee
BOLLETTINI = CFG.bollettini
GARE = CFG.gare

MESI = {"JAN": 1, "FEB": 2, "MAR": 3, "APR": 4, "MAY": 5, "JUN": 6, "JUL": 7, "AUG": 8,
        "SEP": 9, "OCT": 10, "NOV": 11, "DEC": 12}
NOMI_MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
             "settembre", "ottobre", "novembre", "dicembre"]


def it(v, dec=0):
    return format(round(float(v or 0), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def mese_da_data_generazione(valore: str):
    """'14-DEC-2022' -> '2022-12'. Vuoto se non è una data vera."""
    if not valore:
        return None
    parti = valore.strip().upper().split("-")
    if len(parti) != 3 or parti[1] not in MESI:
        return None
    try:
        return "%s-%02d" % (parti[2], MESI[parti[1]])
    except ValueError:
        return None


def ultimi_mesi(quanti: int):
    oggi = date.today()
    anno, mese = oggi.year, oggi.month
    elenco = []
    for _ in range(quanti):
        elenco.append("%04d-%02d" % (anno, mese))
        mese -= 1
        if mese == 0:
            mese, anno = 12, anno - 1
    return list(reversed(elenco))


def cup_generati_nazionali(finestra: list):
    """CUP generati per mese in tutta Italia (conteggio per CUP distinti).

    Il conteggio viene da `fonti/opencup/cup_generati_nazionali.json`, prodotto a parte
    dall'archivio OpenCUP completo (campo DATA_GENERAZIONE_CUP): l'archivio pesa 3,4 GB e non
    si tiene in locale, il conteggio sì (pochi KB). Se quel file non c'è — per esempio dove le
    fonti non sono state scaricate — si usa la copia che sta accanto agli script.
    """
    percorsi = [FONTI / "opencup" / "cup_generati_nazionali.json",
                PIPE / "cup_generati_nazionali.json"]
    percorso = next((p for p in percorsi if p.exists()), None)
    fonte = json.loads(percorso.read_text(encoding="utf-8")) if percorso else {}
    mesi = fonte.get("mesi", {})
    return {m: mesi.get(m, 0) for m in finestra}, fonte.get("scaricato_il")


def cup_generati(finestra: list):
    """CUP generati per mese nei nostri perimetri (CUP distinti, dalla data di generazione).

    Si legge l'estratto OpenCUP dei perimetri; se non c'è (fonti non scaricate) si usa la copia
    ridotta che sta accanto agli script: CUP e data di generazione, niente altro.
    """
    percorsi = [FONTI / "opencup" / "perimetri_opencup.csv.gz",
                PIPE / "cup_generati_perimetri.csv.gz"]
    percorso = next((p for p in percorsi if p.exists()), None)
    per_mese = defaultdict(set)
    if percorso:
        with gzip.open(percorso, "rt", encoding="utf-8-sig", newline="") as fh:
            for r in csv.DictReader(fh, delimiter=";"):
                cup = (r.get("CUP") or "").strip()
                m = mese_da_data_generazione(r.get("DATA_GENERAZIONE_CUP"))
                if cup and m in finestra:
                    per_mese[m].add(cup)
    return {m: len(per_mese.get(m, ())) for m in finestra}


def cig_per_pubblicazione(finestra: list):
    """CIG pubblicati per mese, contando una volta sola ogni CIG.

    I file ANAC dal 2026 sono delta (contengono anche CIG pubblicati in mesi precedenti): si
    legge la data di pubblicazione di ogni CIG e lo si conta una volta sola. Il risultato viene
    messo in cache in `fonti/anac/_cig_per_mese.json` insieme all'elenco dei file letti, così
    nei mesi successivi si rileggono solo i file nuovi.
    """
    cache = FONTI / "anac" / "_cig_per_mese.json"
    stato = json.loads(cache.read_text(encoding="utf-8")) if cache.exists() else {"file": [], "mesi": {}}
    ultimi = dict(stato.get("ultimi", {}))        # per mese: l'ultimo giorno con dati
    gia_letti = set(stato.get("file", []))
    elenco = sorted(FONTI.glob("anac/cig_*.zip"))
    nuovi = [p for p in elenco if p.name not in gia_letti]
    if "ultimi" not in stato:                     # cache vecchia: si rilegge, per avere le date
        nuovi = elenco
        stato["mesi"] = {}
    conta = defaultdict(int, stato.get("mesi", {}))

    if nuovi:
        print("   da leggere: %d file ANAC nuovi" % len(nuovi))
        visti = set()
        for i, percorso in enumerate(nuovi, 1):
            try:
                with zipfile.ZipFile(percorso) as z:
                    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
                    with z.open(nome) as fh:
                        testo = io.TextIOWrapper(fh, encoding="latin-1", errors="ignore")
                        rd = csv.reader(testo, delimiter=";")
                        intest = next(rd)
                        i_cig, i_pub = intest.index("cig"), intest.index("data_pubblicazione")
                        letti = 0
                        for r in rd:
                            if len(r) <= max(i_cig, i_pub):
                                continue
                            cig = r[i_cig].strip()
                            if not cig or cig in visti:
                                continue
                            visti.add(cig)
                            m = (r[i_pub] or "")[:7]
                            if m:
                                conta[m] += 1
                                giorno = (r[i_pub] or "")[:10]
                                if giorno > ultimi.get(m, ""):
                                    ultimi[m] = giorno
                            letti += 1
                    print("      %2d/%2d %s: %d CIG nuovi" % (i, len(nuovi), percorso.name, letti), flush=True)
            except Exception as e:  # noqa: BLE001
                print("      %s: salto (%s)" % (percorso.name, str(e)[:60]))
                continue
            stato.setdefault("file", []).append(percorso.name)
        cache.write_text(json.dumps({"file": sorted(set(stato.get("file", []))),
                                     "mesi": dict(sorted(conta.items())),
                                     "ultimi": dict(sorted(ultimi.items()))},
                                    ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    else:
        print("   nessun file ANAC nuovo (cache del %s)" % ", ".join(stato.get("file", [])[-1:]))
    return {m: conta.get(m, 0) for m in finestra}


def aggiudicazioni_per_mese(finestra: list):
    """Aggiudicazioni e importi per mese dal dataset ANAC «aggiudicazioni» (nazionale)."""
    cache = FONTI / "anac" / "_aggiudicazioni_per_mese.json"
    percorso = FONTI / "anac" / "aggiudicazioni.zip"
    if cache.exists():
        stato = json.loads(cache.read_text(encoding="utf-8"))
        return ({m: stato["conteggi"].get(m, 0) for m in finestra},
                {m: stato["importi"].get(m, 0.0) for m in finestra})
    conteggi, importi = defaultdict(int), defaultdict(float)
    if percorso.exists():
        with zipfile.ZipFile(percorso) as z:
            nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
            with z.open(nome) as fh:
                testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
                for r in csv.DictReader(testo, delimiter=";"):
                    esito = (r.get("esito") or "").upper()
                    if "AGGIUDICATA" not in esito:
                        continue
                    m = (r.get("data_aggiudicazione_definitiva") or "")[:7]
                    if not m:
                        continue
                    try:
                        importo = float((r.get("importo_aggiudicazione") or "0").replace(",", ".") or 0)
                    except ValueError:
                        importo = 0.0
                    if importo <= 0:
                        continue
                    conteggi[m] += 1
                    importi[m] += importo
    cache.write_text(json.dumps({"conteggi": dict(sorted(conteggi.items())),
                                 "importi": {k: round(v, 2) for k, v in sorted(importi.items())}},
                                ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    return ({m: conteggi.get(m, 0) for m in finestra},
            {m: importi.get(m, 0.0) for m in finestra})


def cig_e_gare(finestra: list):
    """CIG pubblicati, gare, aggiudicazioni e importi per mese dall'archivio ANAC."""
    percorso = GARE
    con = sqlite3.connect(f"file:{percorso}?mode=ro", uri=True)
    cig = defaultdict(int)
    aggiudicate = defaultdict(int)
    importo = defaultdict(float)
    for mese_pub, esito, imp in con.execute("""
            select substr(json_extract(record, '$.data_pubblicazione'), 1, 7) as m,
                   esito, importo
            from gare
            where m is not null and length(m) = 7
    """):
        if mese_pub not in finestra:
            continue
        cig[mese_pub] += 1
        if (esito or "").upper().startswith("AGGIUDICATA"):
            aggiudicate[mese_pub] += 1
            importo[mese_pub] += imp or 0.0
    con.close()
    return {"cig": dict(cig), "gare_aggiudicate": dict(aggiudicate), "importo_aggiudicato": dict(importo)}


def sal_per_mese(finestra: list):
    """SAL emessi e importi certificati per mese (ANAC stati di avanzamento, nazionale)."""
    percorso = FONTI / "anac" / "stati-avanzamento.zip"
    sal = defaultdict(int)
    certificato = defaultdict(float)
    if not percorso.exists():
        return {"sal": {}, "certificato": {}}
    with zipfile.ZipFile(percorso) as z:
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(nome) as fh:
            testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
            for r in csv.DictReader(testo, delimiter=";"):
                m = (r.get("data_emissione_sal") or "")[:7]
                if m in finestra:
                    sal[m] += 1
                mc = (r.get("DATA_CERT_PAGAMENTO") or "")[:7]
                if mc in finestra:
                    try:
                        certificato[mc] += float((r.get("IMPORTO_CERT_PAGAMENTO") or "0").replace(",", ".") or 0)
                    except ValueError:
                        pass
    return {"sal": dict(sal), "certificato": dict(certificato)}


def bollettino(mese: str, flussi: dict, finestra: list, copertura: dict = None) -> Path:
    righe = []
    righe.append("# Flussi CUP — mesi %s → %s" % (finestra[0], finestra[-1]))
    righe.append("")
    righe.append("*Generato il %s. Conta le cose NUOVE mese per mese.*" % date.today().isoformat())
    righe.append("")
    # la colonna dei perimetri c'è solo se i perimetri ci sono (in un repository senza perimetri
    # il bollettino dei flussi racconta i numeri nazionali e basta)
    con_perimetri = bool(flussi.get("cup_generati_perimetri"))
    testa = "| mese | CUP generati (Italia) |"
    if con_perimetri:
        testa += " di cui nei nostri perimetri |"
    testa += " CIG pubblicati | aggiudicazioni | importo aggiudicato | SAL emessi |"
    righe.append(testa)
    righe.append("|---" * testa.count("|", 1, len(testa) - 1) + "|")
    for m in finestra:
        riga = "| **%s** | %s |" % (m, it(flussi["cup_generati"].get(m, 0)))
        if con_perimetri:
            riga += " %s |" % it(flussi["cup_generati_perimetri"].get(m, 0))
        riga += " %s | %s | %s M€ | %s |" % (
            it(flussi["cig"].get(m, 0)), it(flussi["gare_aggiudicate"].get(m, 0)),
            it((flussi["importo_aggiudicato"].get(m, 0) or 0) / 1e6, 1),
            it(flussi["sal"].get(m, 0)))
        righe.append(riga)
    totale = "| **totale** | **%s** |" % it(sum(flussi["cup_generati"].values()))
    if con_perimetri:
        totale += " **%s** |" % it(sum(flussi["cup_generati_perimetri"].values()))
    totale += " **%s** | **%s** | **%s M€** | **%s** |" % (
        it(sum(flussi["cig"].values())), it(sum(flussi["gare_aggiudicate"].values())),
        it(sum(flussi["importo_aggiudicato"].values()) / 1e6, 1), it(sum(flussi["sal"].values())))
    righe.append(totale)
    righe.append("")
    ultimo = finestra[-1]
    righe.append("## L'ultimo mese (%s)" % ultimo)
    righe.append("")
    copertura = copertura or {}
    if copertura.get(ultimo):
        righe.append("_I dati di questo mese arrivano al **%s**: i file ANAC sono delta pubblicati "
                     "il 1° del mese dopo, quindi il mese in corso ha pochi giorni. Il primo mese "
                     "pieno è il precedente._" % copertura[ultimo])
        righe.append("")
    if con_perimetri:
        righe.append("- **CUP generati**: %s in Italia, di cui %s nei nostri tre perimetri" % (
            it(flussi["cup_generati"].get(ultimo, 0)), it(flussi["cup_generati_perimetri"].get(ultimo, 0))))
    else:
        righe.append("- **CUP generati**: %s in Italia" % it(flussi["cup_generati"].get(ultimo, 0)))
    righe.append("- **CIG pubblicati**: %s" % it(flussi["cig"].get(ultimo, 0)))
    righe.append("- **gare aggiudicate**: %s, per %s M€" % (
        it(flussi["gare_aggiudicate"].get(ultimo, 0)),
        it((flussi["importo_aggiudicato"].get(ultimo, 0) or 0) / 1e6, 1)))
    righe.append("- **SAL emessi**: %s, per %s M€ certificati" % (
        it(flussi["sal"].get(ultimo, 0)), it((flussi["certificato"].get(ultimo, 0) or 0) / 1e6, 1)))
    righe.append("")
    righe.append("_CUP generati: OpenCUP, campo DATA_GENERAZIONE_CUP, CUP distinti per mese (archivio completo, conteggio tenuto in fonti/opencup/cup_generati_nazionali.json). CIG pubblicati: file mensili ANAC, per data di pubblicazione. Aggiudicazioni: dataset ANAC «aggiudicazioni», **in ritardo sul 2026** (16.666 datate 2026 contro 1,2 milioni nel 2025: i mesi recenti si riempiranno quando ANAC aggiornerà il dataset). SAL: ANAC stati di avanzamento._")
    uscita = BOLLETTINI / ("%s-flussi.md" % mese)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text("\n".join(righe) + "\n", encoding="utf-8")
    return uscita


def main() -> int:
    ap = argparse.ArgumentParser(description="Flussi mensili: CUP, CIG, gare, SAL nuovi.")
    ap.add_argument("--mesi", type=int, default=18)
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    args = ap.parse_args()

    finestra = ultimi_mesi(args.mesi)
    print("finestra: %s → %s (%d mesi)" % (finestra[0], finestra[-1], len(finestra)))

    print("CUP generati per mese (Italia, conteggio dell'archivio OpenCUP)…")
    nazionali, scaricato_il = cup_generati_nazionali(set(finestra))
    print("   CUP generati nei nostri perimetri (estratto)…")
    flussi = {"cup_generati": nazionali, "cup_generati_perimetri": cup_generati(set(finestra))}
    print("CIG pubblicati per mese (file ANAC in fonti/anac)…")
    flussi["cig"] = cig_per_pubblicazione(set(finestra))
    # fino a che giorno arrivano davvero i dati dell'ultimo mese: i file ANAC sono delta
    # pubblicati il 1° del mese dopo, quindi il mese in corso ha uno o due giorni di dati
    cache_cig = FONTI / "anac" / "_cig_per_mese.json"
    copertura = {}
    if cache_cig.exists():
        ultimi = json.loads(cache_cig.read_text(encoding="utf-8")).get("ultimi", {})
        copertura = {m: ultimi.get(m) for m in finestra if ultimi.get(m)}
    print("aggiudicazioni per mese (dataset ANAC «aggiudicazioni»)…")
    conta_agg, importi_agg = aggiudicazioni_per_mese(set(finestra))
    flussi["gare_aggiudicate"] = conta_agg
    flussi["importo_aggiudicato"] = importi_agg
    print("SAL (ANAC stati di avanzamento)…")
    flussi.update(sal_per_mese(set(finestra)))

    for chiave in ("cig", "gare_aggiudicate", "importo_aggiudicato", "sal", "certificato"):
        flussi[chiave] = {m: flussi[chiave].get(m, 0) for m in finestra}

    istantanea = ISTANTANEE / args.mese / "flussi.json"
    istantanea.parent.mkdir(parents=True, exist_ok=True)
    istantanea.write_text(json.dumps({"mese": args.mese, "finestra": finestra, "flussi": flussi,
                                      "copertura_cig": copertura},
                                     ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print("istantanea scritta:", istantanea)

    uscita = bollettino(args.mese, flussi, finestra, copertura)
    print("\n" + uscita.read_text(encoding="utf-8"))
    return 0


if __name__ == "__main__":
    sys.exit(main())
