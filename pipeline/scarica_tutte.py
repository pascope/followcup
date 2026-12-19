# -*- coding: utf-8 -*-
"""Scarica le fonti grezze in `PIPELINE\\fonti\\` e ne tiene il catalogo (`manifest.json`).

Regole:
  * le fonti stanno in una cartella STABILE, non in %TEMP% (che il sistema svuota);
  * si scarica solo ciò che manca o è cambiato: il manifest conserva impronta (sha256) e byte;
  * i CSV grandi si conservano compressi in `.gz` (Italia Domani: 357 MB -> ~60 MB);
  * ciò che si può riscaricare in pochi minuti e non serve in continuazione (archivio OpenCUP
    completo, PAI ISPRA, IFFI) NON si tiene: resta nel manifest come «a richiesta».

Uso:
  python scarica_tutte.py                 # tutto l'essenziale
  python scarica_tutte.py --set istat     # una famiglia sola (anac | italia_domani | istat | alla_richiesta)
  python scarica_tutte.py --forza         # riscarica anche ciò che c'è già
  python scarica_tutte.py --verifica      # non scarica: controlla le impronte e stampa il catalogo
"""
import argparse
import gzip
import hashlib
import json
import re
import shutil
import sys
import time
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")

import requests

PIPE = Path(__file__).resolve().parent
sys.path.insert(0, str(PIPE))

from configura import CFG  # noqa: E402

FONTI = CFG.fonti
MANIFEST = CFG.manifest

INTESTAZIONI_ANAC = {
    "User-Agent": ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) "
                   "Chrome/131.0.0.0 Safari/537.36"),
    "Accept": "*/*", "Accept-Language": "it-IT,it;q=0.9",
    "Referer": "https://dati.anticorruzione.it/opendata/dataset",
}
INTESTAZIONI = {"User-Agent": INTESTAZIONI_ANAC["User-Agent"], "Accept": "*/*"}

ANAC_BASE = "https://dati.anticorruzione.it/opendata/download/dataset"
ANAC_SERVIZIO = {          # dataset del servizio contratti: file unico per dataset
    "subappalti": "subappalti_csv.zip",
    "aggiudicatari": "aggiudicatari_csv.zip",
    "fonti-finanziamento": "fonti-finanziamento_csv.zip",
    "cup": "cup_csv.zip",
    "lavorazioni": "lavorazioni_csv.zip",
    "stati-avanzamento": "stati-avanzamento_csv.zip",
    "aggiudicazioni": "aggiudicazioni_csv.zip",
}
ANNI_CIG = [2019, 2020, 2021, 2022, 2023, 2024, 2025, 2026]
ITALIA_DOMANI = {
    "PNRR_Progetti.csv": "https://www.italiadomani.gov.it/content/dam/sogei-ng/opendata/PNRR_Progetti.csv",
    "PNRR_Pagamenti_di_Progetto.csv":
        "https://www.italiadomani.gov.it/content/dam/sogei-ng/opendata/PNRR_Pagamenti_di_Progetto.csv",
}
ITALIA_DOMANI_PAGINA = ("https://www.italiadomani.gov.it/content/sogei-ng/it/it/catalogo-open-data/"
                        "pagamenti-dei-progetti-del-pnrr.html")
ISTAT = {
    "limiti_istat.zip": "https://www.istat.it/storage/cartografia/confini_amministrativi/generalizzati/2026/Limiti01012026_g.zip",
    "POSAS_2024_it_Comuni.zip": "https://demo.istat.it/data/posas/POSAS_2024_it_Comuni.zip",
    "POSAS_2024_it_Regioni.zip": "https://demo.istat.it/data/posas/POSAS_2024_it_Regioni.zip",
}
# Fonti che NON si tengono in locale: si riscaricano quando servono (vedi manifest «a_richiesta»)
ALLA_RICHIESTA = {
    "opencup_complessivo": {
        "url": "https://www.opencup.gov.it/portale/documents/21195/299152/OpendataComplessivo.zip",
        "byte": 3253000000, "titolare": "OpenCUP (DIPE)", "licenza": "CC BY",
        "nota": "archivio completo (91 colonne, 12,1 M CUP). In locale si tiene l'estratto dei "
                "perimetri (`fonti/opencup/perimetri_opencup.csv.gz`).",
    },
    "ispra_pai": {
        "url": "https://www.isprambiente.gov.it/files2022/pubblicazioni/rapporti/Mosaicatura_ISPRA_2024_pericolosita_frana_PAI.zip",
        "byte": 753000000, "titolare": "ISPRA", "licenza": "CC BY",
        "nota": "mosaicatura PAI: serve solo per il controllo geometrico delle frane.",
    },
}


def sha256(percorso: Path) -> str:
    h = hashlib.sha256()
    with open(percorso, "rb") as fh:
        for blocco in iter(lambda: fh.read(1 << 22), b""):
            h.update(blocco)
    return h.hexdigest()


def carica_manifest() -> dict:
    if MANIFEST.exists():
        return json.loads(MANIFEST.read_text(encoding="utf-8"))
    return {"_nota": "Catalogo delle fonti grezze: da dove viene ogni file, con impronta e data.",
            "file": {}, "a_richiesta": ALLA_RICHIESTA}


def salva_manifest(m: dict) -> None:
    MANIFEST.write_text(json.dumps(m, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")


def scarica(url: str, destinazione: Path, session: requests.Session, minimo: int = 100_000) -> bool:
    """Scarica in un file temporaneo e rinomina: un download interrotto non lascia file rotti."""
    if destinazione.exists() and destinazione.stat().st_size > minimo:
        print("      già presente (%.1f MB)" % (destinazione.stat().st_size / 1e6))
        return True
    temporaneo = destinazione.with_suffix(destinazione.suffix + ".parziale")
    for tentativo in range(3):
        try:
            with session.get(url, stream=True, timeout=1800) as r:
                if r.status_code != 200:
                    print("      HTTP %s" % r.status_code)
                    return False
                with open(temporaneo, "wb") as out:
                    for blocco in r.iter_content(1 << 20):
                        out.write(blocco)
            if temporaneo.stat().st_size < minimo:
                print("      file troppo piccolo (%d byte): lo scarto" % temporaneo.stat().st_size)
                temporaneo.unlink(missing_ok=True)
                return False
            temporaneo.replace(destinazione)
            print("      scaricato: %.1f MB" % (destinazione.stat().st_size / 1e6))
            return True
        except Exception as e:  # noqa: BLE001
            print("      tentativo %d fallito: %s" % (tentativo + 1, str(e)[:80]))
            time.sleep(5)
    temporaneo.unlink(missing_ok=True)
    return False


def registra(m: dict, chiave: str, percorso: Path, url: str, titolare: str, licenza: str,
             cadenza: str, extra: dict = None, byte_sorgente: int = None) -> None:
    voce = {
        "file": str(percorso.relative_to(PIPE)).replace("\\", "/"),
        "url": url, "byte": percorso.stat().st_size, "sha256": sha256(percorso),
        "scaricato_il": date.today().isoformat(),
        "titolare": titolare, "licenza": licenza, "cadenza": cadenza,
    }
    # `byte` è il file che teniamo (per Italia Domani è il .gz, più piccolo): `byte_sorgente` è
    # quello che dichiara il server, ed è quello che serve per capire se è cambiato.
    voce["byte_sorgente"] = byte_sorgente if byte_sorgente else percorso.stat().st_size
    # la firma del server (byte trasferiti e data) si conserva fra un giro e l'altro: è il termine
    # di confronto che dice se il file è cambiato. Chi riscarica la rinfresca dopo (aggiorna_firme).
    firma_prima = ((m.get("file") or {}).get(chiave) or {}).get("firma")
    if firma_prima:
        voce["firma"] = firma_prima
    if extra:
        voce.update(extra)
    m["file"][chiave] = voce


def testa(session: requests.Session, url: str, tentativi: int = 2):
    """Che cosa dichiara il server su un file: (byte, ultima modifica). None se non risponde."""
    for tentativo in range(tentativi):
        try:
            r = session.head(url, timeout=90, allow_redirects=True)
            if r.status_code != 200:
                return None
            lunghezza = r.headers.get("Content-Length")
            return (int(lunghezza) if lunghezza and lunghezza.isdigit() else None,
                    r.headers.get("Last-Modified"))
        except Exception:  # noqa: BLE001
            if tentativo == tentativi - 1:
                return None
    return None


def firma(session: requests.Session, url: str):
    """La firma che il server dà di un file: (byte trasferiti, ultima modifica). None se non risponde.

    I byte sono quelli che il server dichiara in HEAD: per i file che viaggiano compressi (Italia
    Domani) sono i byte compressi, non quelli del CSV — per questo si confronta la firma con
    un'altra firma, mai con la dimensione del file locale.
    """
    info = testa(session, url)
    if info is None:
        return None
    return {"byte": info[0], "ultima_modifica": info[1]}


def _uguali(a: dict, b: dict) -> bool:
    if not a or not b:
        return False
    if a.get("ultima_modifica") and b.get("ultima_modifica"):
        return (a.get("ultima_modifica") == b.get("ultima_modifica")
                and a.get("byte") == b.get("byte"))
    return a.get("byte") is not None and a.get("byte") == b.get("byte")


def rinnovo(m: dict, forza: bool = False) -> dict:
    """Guarda se le fonti sono cambiate e riscarica solo quelle.

    Per ogni voce del catalogo si chiede al server la sua firma (byte trasferiti e ultima
    modifica) e la si confronta con quella registrata quando il file è stato scaricato: se è la
    stessa non si tocca niente, se è diversa il file locale si cancella e lo scaricatore lo
    riprende. È il modo per far girare il ciclo ogni mese senza riprendere 1 GB di dati che non si
    sono mossi — e senza accorgersi tardi che invece si erano mossi.
    """
    S = requests.Session()
    S.headers.update(INTESTAZIONI_ANAC)     # il WAF di ANAC vuole un agente utente da browser
    uguali, cambiate, sparite, senza_firma = [], [], [], []
    for chiave, voce in sorted(m.get("file", {}).items()):
        percorso = PIPE / voce["file"]
        adesso = firma(S, voce["url"])
        if adesso is None:
            if percorso.exists():
                sparite.append(chiave)       # il file c'è, il server non risponde: si tiene
                print("   %-34s il server non risponde: tengo il file che c'è" % chiave)
            else:
                sparite.append(chiave)
                print("   %-34s il server non risponde e il file non c'è" % chiave)
            continue
        prima = voce.get("firma")
        if not prima:
            senza_firma.append(chiave)       # primo giro: si registra la firma e non si scarica
            voce["firma"] = adesso
            continue
        if _uguali(prima, adesso) and percorso.exists() and not forza:
            uguali.append(chiave)
            continue
        cambiate.append({"chiave": chiave, "prima": prima, "dopo": adesso, "file": voce["file"]})
        print("   %-34s %s  byte %s -> %s  ultima modifica %s -> %s"
              % (chiave, "NUOVA" if not percorso.exists() else "CAMBIATA",
                 format(prima.get("byte") or 0, ","), format(adesso.get("byte") or 0, ","),
                 (prima.get("ultima_modifica") or "-")[:16], (adesso.get("ultima_modifica") or "-")[:16]))
        for da_cancellare in (percorso, percorso.with_suffix(percorso.suffix + ".gz")):
            if da_cancellare.exists():
                da_cancellare.unlink()

    # le fonti «a richiesta» non si scaricano: si guarda solo se sono cambiate (OpenCUP è a 3,4 GB)
    a_richiesta = {}
    for chiave, v in ALLA_RICHIESTA.items():
        adesso = firma(S, v["url"])
        if adesso and adesso.get("byte"):
            a_richiesta[chiave] = {"url": v["url"], "firma": adesso,
                                   "byte_dichiarati": v.get("byte")}
            if v.get("byte") and adesso["byte"] != v["byte"]:
                print("   %-34s a richiesta, CAMBIATA: %s -> %s byte"
                      % (chiave, format(v["byte"], ","), format(adesso["byte"], ",")))
    return {"controllate_il": date.today().isoformat(), "uguali": uguali,
            "cambiate": cambiate, "senza_firma": senza_firma,
            "non_raggiungibili": sparite, "a_richiesta": a_richiesta}


def comprimi_gz(percorso: Path) -> Path:
    """Comprime un CSV in .gz e cancella l'originale."""
    uscita = percorso.with_suffix(percorso.suffix + ".gz")
    if uscita.exists() and not percorso.exists():
        return uscita
    with open(percorso, "rb") as dentro, gzip.open(uscita, "wb", compresslevel=9) as fuori:
        shutil.copyfileobj(dentro, fuori, length=1 << 22)
    originale = percorso.stat().st_size
    percorso.unlink()
    print("      compresso: %.0f MB -> %.0f MB" % (originale / 1e6, uscita.stat().st_size / 1e6))
    return uscita


def versione_italia_domani(session: requests.Session) -> dict:
    """Versione e data di osservazione del dataset.

    La pagina elenca anche le versioni storiche (dalla 1.0 alla 13.0): si prendono tutte le
    coppie «VERSIONE … DATA DI OSSERVAZIONE …» e si sceglie quella con la data più recente.
    (Prendere la prima che compare dava 6.0 invece di 13.0.)
    """
    try:
        html = session.get(ITALIA_DOMANI_PAGINA, timeout=60).text
        testo = re.sub(r"\s+", " ", re.sub(r"(?is)<[^>]+>", " ", html))
        # La pagina elenca le versioni storiche e in quest'ordine i due elenchi non sono
        # accoppiati riga per riga: si prende la versione più alta e la data più recente.
        versioni = re.findall(r"(?i)VERSIONE\s*([0-9]+(?:\.[0-9]+)?)", testo)
        date_trovate = re.findall(r"(?i)DATA\s+DI\s+OSSERVAZIONE\s*([0-9]{1,2}/[0-9]{1,2}/[0-9]{2,4})", testo)
        if not versioni and not date_trovate:
            return {"versione": None, "osservazione": None}

        def quando(d):
            g, m, a = d.split("/")
            return (2000 + int(a) if len(a) == 2 else int(a), int(m), int(g))

        versione = max(versioni, key=lambda v: tuple(int(x) for x in v.split("."))) if versioni else None
        osservazione = max(date_trovate, key=quando) if date_trovate else None
        return {"versione": versione, "osservazione": osservazione,
                "cartella": cartella_da_data(osservazione) if osservazione else "",
                "versioni_in_pagina": len(versioni)}
    except Exception as e:  # noqa: BLE001
        return {"errore": str(e)[:120]}


MESI_IT = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
           "settembre", "ottobre", "novembre", "dicembre"]


def cartella_da_data(data_it: str) -> str:
    """13/06/26 -> 'opendata_giugno26' (come sono nominate le cartelle di Italia Domani)."""
    try:
        giorno, mese, anno = data_it.split("/")
        if len(anno) == 4:
            anno = anno[2:]
        return "opendata_%s%s" % (MESI_IT[int(mese) - 1], anno)
    except Exception:  # noqa: BLE001
        return ""


def set_anac(m: dict, forza: bool) -> None:
    print("ANAC — dataset del servizio contratti")
    S = requests.Session()
    S.headers.update(INTESTAZIONI_ANAC)
    cartella = FONTI / "anac"
    cartella.mkdir(parents=True, exist_ok=True)
    for dataset, nome_file in ANAC_SERVIZIO.items():
        destinazione = cartella / ("%s.zip" % dataset)
        print("   %s" % dataset)
        url = "%s/%s/filesystem/%s" % (ANAC_BASE, dataset, nome_file)
        if forza and destinazione.exists():
            destinazione.unlink()
        if scarica(url, destinazione, S):
            registra(m, "anac_%s" % dataset.replace("-", "_"), destinazione, url,
                     "ANAC — Banca Dati Nazionale Contratti Pubblici", "CC BY 4.0", "mensile")

    print("ANAC — file mensili del dataset CIG")
    for anno in ANNI_CIG:
        try:
            pagina = S.get("https://dati.anticorruzione.it/opendata/dataset/cig-%d" % anno, timeout=120).text
        except Exception as e:  # noqa: BLE001
            pagina = ""
            print("   cig-%d: pagina non raggiungibile (%s)" % (anno, str(e)[:60]))
        mesi = sorted(set(re.findall(r"cig_csv_%d_(\d{2})\.zip" % anno, pagina)))
        dataset = "cig-%d" % anno
        if not mesi:
            # Per gli anni più recenti il dataset non è più «cig-AAAA» ma il delta «cig», con
            # file datati `AAAAMM01-cig_csv.zip`.
            try:
                delta = S.get("https://dati.anticorruzione.it/opendata/dataset/cig", timeout=120).text
            except Exception:  # noqa: BLE001
                delta = ""
            mesi = sorted(set(m for y, m in re.findall(r"(\d{4})(\d{2})01-cig_csv\.zip", delta)
                              if int(y) == anno))
            dataset = "cig"
            if mesi:
                print("   cig-%d: %d mesi (dataset delta «cig»)" % (anno, len(mesi)))
        if not mesi:
            print("   cig-%d: nessun mese trovato" % anno)
            continue
        if dataset.startswith("cig-"):
            print("   cig-%d: %d mesi" % (anno, len(mesi)))
        for mese in mesi:
            if dataset == "cig":
                nome = "%d%s01-cig_csv.zip" % (anno, mese)
            else:
                nome = "cig_csv_%d_%s.zip" % (anno, mese)
            destinazione = cartella / ("cig_%d_%s.zip" % (anno, mese))
            url = "%s/%s/filesystem/%s" % (ANAC_BASE, dataset, nome)
            if forza and destinazione.exists():
                destinazione.unlink()
            if scarica(url, destinazione, S, minimo=300_000):
                registra(m, "anac_cig_%d_%s" % (anno, mese), destinazione, url,
                         "ANAC — Banca Dati Nazionale Contratti Pubblici", "CC BY 4.0", "mensile")
    salva_manifest(m)


def data_estrazione(percorso: Path):
    """La data di estrazione scritta DENTRO il file di Italia Domani (colonna «Data di Estrazione»).

    È l'unica data che conta: la pagina del catalogo e l'ultima modifica del server dicono altro.
    Restituisce (data, righe_lette) — la data è 'gg/mm/aaaa' o None.
    """
    import csv as _csv
    apertura = gzip.open if percorso.suffix == ".gz" else open
    try:
        with apertura(percorso, "rt", encoding="utf-8-sig", newline="") as fh:
            lettore = _csv.DictReader(fh, delimiter=";")
            for riga in lettore:
                valore = (riga.get("Data di Estrazione") or "").strip()
                if valore:
                    return valore
    except Exception:  # noqa: BLE001
        return None
    return None


def _quando(data_it: str):
    """'16/11/2026' -> (2026, 11, 16): per confrontare due date, non due stringhe."""
    try:
        g, m, a = (int(x) for x in data_it.split("/"))
        return (a, m, g)
    except Exception:  # noqa: BLE001
        return None


def set_cup(m: dict, forza: bool) -> None:
    """Solo il dataset «cup» di ANAC: il ponte CUP→CIG (84 MB). Serve all'indice pubblico."""
    print("ANAC — dataset «cup» (il ponte CUP → CIG)")
    S = requests.Session()
    S.headers.update(INTESTAZIONI_ANAC)
    cartella = FONTI / "anac"
    cartella.mkdir(parents=True, exist_ok=True)
    destinazione = cartella / "cup.zip"
    url = "%s/cup/filesystem/%s" % (ANAC_BASE, ANAC_SERVIZIO["cup"])
    if forza and destinazione.exists():
        destinazione.unlink()
    if scarica(url, destinazione, S):
        registra(m, "anac_cup", destinazione, url,
                 "ANAC — Banca Dati Nazionale Contratti Pubblici", "CC BY 4.0", "mensile")
    salva_manifest(m)


def set_italia_domani(m: dict, forza: bool) -> None:
    print("ITALIA DOMANI — progetti e pagamenti del PNRR")
    S = requests.Session()
    S.headers.update(INTESTAZIONI)
    info = versione_italia_domani(S)
    print("   versione pubblicata: %s (osservazione %s, cartella %s)"
          % (info.get("versione"), info.get("osservazione"), info.get("cartella")))
    cartella = FONTI / "italia_domani"
    cartella.mkdir(parents=True, exist_ok=True)
    # ATTENZIONE: il percorso generico (`opendata/…`) è quello aggiornato; la cartella datata
    # (`opendata_giugno26/…`) è l'archivio di quel rilascio e può essere più vecchia. Il 19/12/2026
    # il generico dava un file estratto il 16/11/2026 e la cartella di giugno uno del 13/06/2026.
    # Quindi: prima il generico, la cartella datata solo come ripiego (per i Progetti il generico
    # risponde 404). E alla fine vince il file con la data di estrazione più recente.
    for nome, url_generico in ITALIA_DOMANI.items():
        candidati = [url_generico]
        if info.get("cartella"):
            candidati.append("https://www.italiadomani.gov.it/content/dam/sogei-ng/%s/%s"
                             % (info["cartella"], nome))
        url = None
        for candidato in candidati:
            try:
                if S.head(candidato, timeout=60).status_code == 200:
                    url = candidato
                    break
            except Exception:  # noqa: BLE001
                continue
        if not url:
            print("   %s: nessun indirizzo risponde" % nome)
            continue
        grezzo = cartella / nome
        gz = cartella / (nome + ".gz")
        print("   %s\n      %s" % (nome, url.split("/content/dam/")[-1]))
        if forza:
            grezzo.unlink(missing_ok=True)
            gz.unlink(missing_ok=True)
        if gz.exists():
            print("      già presente compresso (%.0f MB)" % (gz.stat().st_size / 1e6))
            chiave = "italia_domani_%s" % nome.replace(".csv", "").lower()
            sorgente = (m.get("file", {}).get(chiave) or {}).get("byte_sorgente")
            registra(m, chiave, gz, url,
                     "Presidenza del Consiglio — Italia Domani / ReGiS", "CC BY 4.0", "a rilascio",
                     extra=info, byte_sorgente=sorgente)
            continue

        # si scarica su un file di prova: se porta una data di estrazione più vecchia di quella
        # che abbiamo già, si tiene quella che abbiamo
        prova = cartella / (nome + ".prova")
        prova.unlink(missing_ok=True)
        if not scarica(url, prova, S, minimo=1_000_000):
            prova.unlink(missing_ok=True)
            continue
        nuova = data_estrazione(prova)
        esistente = (cartella / (nome + ".csv.gz"))
        vecchia = data_estrazione(esistente) if esistente.exists() else None
        if nuova and vecchia and _quando(nuova) and _quando(vecchia) and _quando(nuova) < _quando(vecchia):
            print("      il file del server è più vecchio (estrazione %s) di quello che abbiamo "
                  "(%s): lo scarto" % (nuova, vecchia))
            prova.unlink(missing_ok=True)
            continue
        sorgente = prova.stat().st_size            # quanto pesa il CSV che il server ci ha dato
        prova.replace(grezzo)
        gz = comprimi_gz(grezzo)
        print("      data di estrazione del file: %s" % (nuova or "non dichiarata"))
        registra(m, "italia_domani_%s" % nome.replace(".csv", "").lower(), gz, url,
                 "Presidenza del Consiglio — Italia Domani / ReGiS", "CC BY 4.0", "a rilascio",
                 extra=dict(info, estrazione_file=nuova), byte_sorgente=sorgente)
    salva_manifest(m)


def set_istat(m: dict, forza: bool) -> None:
    print("ISTAT — confini amministrativi e popolazione")
    S = requests.Session()
    S.headers.update(INTESTAZIONI)
    cartella = FONTI / "istat"
    cartella.mkdir(parents=True, exist_ok=True)
    for nome, url in ISTAT.items():
        destinazione = cartella / nome
        print("   %s" % nome)
        if forza and destinazione.exists():
            destinazione.unlink()
        if scarica(url, destinazione, S, minimo=50_000):
            registra(m, "istat_%s" % nome.replace(".zip", "").lower(), destinazione, url,
                     "ISTAT", "CC BY 3.0 IT", "annuale")
    salva_manifest(m)


def aggiorna_firme(m: dict) -> int:
    """Rimette nel catalogo la firma dei file scaricati oggi o mai firmati.

    Senza questo passo un file riscaricato oggi verrebbe considerato «cambiato» anche il mese
    prossimo, e si riscaricherebbe ogni volta.
    """
    S = requests.Session()
    S.headers.update(INTESTAZIONI_ANAC)
    oggi = date.today().isoformat()
    fatte = 0
    for chiave, voce in sorted(m.get("file", {}).items()):
        percorso = PIPE / voce["file"]
        # conta il file scritto oggi (cioè davvero riscaricato), non la data del catalogo: il
        # catalogo si aggiorna anche per i file che c'erano già
        scritto_oggi = (percorso.exists()
                        and date.fromtimestamp(percorso.stat().st_mtime).isoformat() == oggi)
        if voce.get("firma") and not scritto_oggi:
            continue
        adesso = firma(S, voce["url"])
        if adesso:
            voce["firma"] = adesso
            fatte += 1
    return fatte


def main() -> int:
    ap = argparse.ArgumentParser(description="Scarica e cataloga le fonti grezze della pipeline.")
    ap.add_argument("--set", default="essenziali",
                    choices=["essenziali", "anac", "cup", "italia_domani", "istat", "alla_richiesta"])
    ap.add_argument("--forza", action="store_true", help="riscarica anche ciò che c'è già")
    ap.add_argument("--verifica", action="store_true", help="non scarica: controlla impronte e stampa")
    ap.add_argument("--rinnovo", action="store_true",
                    help="chiede al server se le fonti sono cambiate e riscarica solo quelle")
    args = ap.parse_args()

    m = carica_manifest()
    FONTI.mkdir(parents=True, exist_ok=True)

    if args.rinnovo:
        print("RINNOVO — che cosa è cambiato nelle fonti (domanda al server, file per file)")
        novita = rinnovo(m, forza=args.forza)
        salva_manifest(m)
        uscita = FONTI / "novita.json"
        uscita.write_text(json.dumps(novita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
        print("   uguali: %d · cambiate: %d · non raggiungibili: %d"
              % (len(novita["uguali"]), len(novita["cambiate"]), len(novita["non_raggiungibili"])))
        if novita["non_raggiungibili"]:
            print("   non raggiungibili: %s" % ", ".join(novita["non_raggiungibili"]))
        print("   esito in %s\n" % uscita)
        # le fonti cambiate sono state cancellate: lo scaricatore qui sotto le riprende, e insieme
        # a loro i mesi nuovi che nel frattempo sono comparsi negli elenchi dei dataset
        args.set = "essenziali"

    if args.verifica:
        print("%-34s %10s  %s" % ("fonte", "MB", "sha256 (primi 16)"))
        for chiave, voce in sorted(m["file"].items()):
            percorso = PIPE / voce["file"]
            stato = "ok" if percorso.exists() and sha256(percorso) == voce["sha256"] else "DIVERSA/MANCANTE"
            print("%-34s %10.1f  %s  %s" % (chiave, voce["byte"] / 1e6, voce["sha256"][:16], stato))
        tot = sum(v["byte"] for v in m["file"].values() if (PIPE / v["file"]).exists())
        print("\ntotale in locale: %.2f GB" % (tot / 1e9))
        print("a richiesta (non tenute): %s" % ", ".join(m["a_richiesta"].keys()))
        return 0

    if args.set in ("essenziali", "italia_domani"):
        set_italia_domani(m, args.forza)
    if args.set in ("essenziali", "istat"):
        set_istat(m, args.forza)
    if args.set in ("essenziali", "anac"):
        set_anac(m, args.forza)
    if args.set == "cup":
        set_cup(m, args.forza)
    if args.set == "alla_richiesta":
        print("Fonti «a richiesta» (si scaricano solo quando servono):")
        for chiave, v in ALLA_RICHIESTA.items():
            print("   %-22s %s  (%.0f MB)" % (chiave, v["url"], v["byte"] / 1e6))
        print("\nPer scaricarne una: aprire l'URL col browser o aggiungerla come voce in fonti/.")

    if args.rinnovo:
        print("FIRME — registro la firma dei file appena scaricati (termine di confronto del mese prossimo)")
        print("   firme registrate: %d" % aggiorna_firme(m))
    salva_manifest(m)
    tot = sum(v["byte"] for v in m["file"].values() if (PIPE / v["file"]).exists())
    print("\n[OK] fonti in locale: %.2f GB · voci nel manifest: %d" % (tot / 1e9, len(m["file"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
