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
             cadenza: str, extra: dict = None) -> None:
    voce = {
        "file": str(percorso.relative_to(PIPE)).replace("\\", "/"),
        "url": url, "byte": percorso.stat().st_size, "sha256": sha256(percorso),
        "scaricato_il": date.today().isoformat(),
        "titolare": titolare, "licenza": licenza, "cadenza": cadenza,
    }
    if extra:
        voce.update(extra)
    m["file"][chiave] = voce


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


def set_italia_domani(m: dict, forza: bool) -> None:
    print("ITALIA DOMANI — progetti e pagamenti del PNRR")
    S = requests.Session()
    S.headers.update(INTESTAZIONI)
    info = versione_italia_domani(S)
    print("   versione pubblicata: %s (osservazione %s, cartella %s)"
          % (info.get("versione"), info.get("osservazione"), info.get("cartella")))
    cartella = FONTI / "italia_domani"
    cartella.mkdir(parents=True, exist_ok=True)
    # I file stanno in una cartella datata (es. opendata_giugno26): se c'è si prende quella,
    # altrimenti si ripiega sul percorso generico.
    for nome, url_generico in ITALIA_DOMANI.items():
        url = url_generico
        if info.get("cartella"):
            candidato = ("https://www.italiadomani.gov.it/content/dam/sogei-ng/%s/%s"
                         % (info["cartella"], nome))
            try:
                if S.head(candidato, timeout=60).status_code == 200:
                    url = candidato
            except Exception:  # noqa: BLE001
                pass
        grezzo = cartella / nome
        gz = cartella / (nome + ".gz")
        print("   %s\n      %s" % (nome, url.split("/content/dam/")[-1]))
        if forza:
            grezzo.unlink(missing_ok=True)
            gz.unlink(missing_ok=True)
        if gz.exists():
            print("      già presente compresso (%.0f MB)" % (gz.stat().st_size / 1e6))
            registra(m, "italia_domani_%s" % nome.replace(".csv", "").lower(), gz, url,
                     "Presidenza del Consiglio — Italia Domani / ReGiS", "CC BY 4.0", "a rilascio",
                     extra=info)
            continue
        if scarica(url, grezzo, S, minimo=1_000_000):
            gz = comprimi_gz(grezzo)
            registra(m, "italia_domani_%s" % nome.replace(".csv", "").lower(), gz, url,
                     "Presidenza del Consiglio — Italia Domani / ReGiS", "CC BY 4.0", "a rilascio",
                     extra=info)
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


def main() -> int:
    ap = argparse.ArgumentParser(description="Scarica e cataloga le fonti grezze della pipeline.")
    ap.add_argument("--set", default="essenziali",
                    choices=["essenziali", "anac", "italia_domani", "istat", "alla_richiesta"])
    ap.add_argument("--forza", action="store_true", help="riscarica anche ciò che c'è già")
    ap.add_argument("--verifica", action="store_true", help="non scarica: controlla impronte e stampa")
    args = ap.parse_args()

    m = carica_manifest()
    FONTI.mkdir(parents=True, exist_ok=True)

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
    if args.set == "alla_richiesta":
        print("Fonti «a richiesta» (si scaricano solo quando servono):")
        for chiave, v in ALLA_RICHIESTA.items():
            print("   %-22s %s  (%.0f MB)" % (chiave, v["url"], v["byte"] / 1e6))
        print("\nPer scaricarne una: aprire l'URL col browser o aggiungerla come voce in fonti/.")

    salva_manifest(m)
    tot = sum(v["byte"] for v in m["file"].values() if (PIPE / v["file"]).exists())
    print("\n[OK] fonti in locale: %.2f GB · voci nel manifest: %d" % (tot / 1e9, len(m["file"])))
    return 0


if __name__ == "__main__":
    sys.exit(main())
