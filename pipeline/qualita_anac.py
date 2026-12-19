# -*- coding: utf-8 -*-
"""Quanto è pulito il dato: le misure sulla banca dati ANAC, mese per mese.

Non dice che cosa succede nel mondo: dice **quanto ci si può fidare** delle fonti che leggiamo.
Guarda i file mensili dei CIG e il dataset «aggiudicazioni» e conta le cose che rendono difficile
un incrocio:

  * le righe che non sono CIG distinti (duplicati e rettifiche, dentro lo stesso file);
  * i CIG senza CUP, senza luogo, senza importo, senza esito;
  * i CIG che ricompaiono in un altro mese (rettifiche nel tempo);
  * le date di aggiudicazione che non si riescono a leggere.

Sono numeri utili anche fuori di qui: chiunque incroci dati ANAC si scontra con le stesse cose.

Uso: python qualita_anac.py [--mese 2026-12] [--mesi 6]
Scrive `istantanee/AAAAMM/qualita_anac.json` e `bollettini/AAAAMM-qualita-anac.md`.
"""
import argparse
import csv
import io
import json
import re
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

RX_CIG = re.compile(r"^[A-Z0-9]{10}$")
RX_DATA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def quota(parte, totale):
    return round(100 * parte / totale, 1) if totale else None


def leggi_mensile(percorso: Path, visti_prima: set) -> tuple:
    """Misure su un file mensile dei CIG.

    Le quote si contano **per CIG distinto**, non per riga: un CIG può comparire più volte nello
    stesso file (rettifiche) e per ciascuno vale la prima riga che si incontra.
    """
    righe_lette = rigiduplicate = prevalenti = 0
    cig_visti = set()
    senza_luogo, senza_importo, data_illeggibile, con_esito = set(), set(), set(), set()
    ha_colonna_cup = None
    z = zipfile.ZipFile(percorso)
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        for r in csv.DictReader(testo, delimiter=";"):
            righe_lette += 1
            cig = (r.get("cig") or "").strip().upper()
            if not cig:
                continue
            if (r.get("flag_prevalente") or "").strip() == "1":
                prevalenti += 1
            if cig in cig_visti:
                rigiduplicate += 1
                continue                      # per le quote conta la prima riga di ogni CIG
            cig_visti.add(cig)
            if ha_colonna_cup is None:
                ha_colonna_cup = "CUP" in r or "cup" in r     # nei file mensili il CUP non c'è
            if not (r.get("luogo_istat") or "").strip():
                senza_luogo.add(cig)
            importo = (r.get("importo_complessivo_gara") or "").strip() or (r.get("importo_lotto") or "").strip()
            if not importo or importo in ("0", "0.0", "0,0"):
                senza_importo.add(cig)
            if not RX_DATA.match((r.get("data_pubblicazione") or "").strip()):
                data_illeggibile.add(cig)
            if (r.get("ESITO") or "").strip():
                con_esito.add(cig)
    z.close()
    misure = {
        "righe": righe_lette,
        "righe_ripetute": rigiduplicate,
        "prevalenti": prevalenti,
        "cig_distinti": len(cig_visti),
        "ha_colonna_cup": bool(ha_colonna_cup),
        "senza_luogo": len(senza_luogo),
        "senza_importo": len(senza_importo),
        "data_illeggibile": len(data_illeggibile),
        "con_esito": len(con_esito),
        "gia_visti_altrove": len(cig_visti & visti_prima),
    }
    return misure, cig_visti


def leggi_aggiudicazioni() -> dict:
    """Misure sul dataset delle aggiudicazioni (nazionale, tutte le righe)."""
    percorso = FONTI / "anac" / "aggiudicazioni.zip"
    m = defaultdict(int)
    if not percorso.exists():
        return {}
    z = zipfile.ZipFile(percorso)
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        for r in csv.DictReader(testo, delimiter=";"):
            m["righe"] += 1
            esito = (r.get("esito") or "").strip().upper()
            if "AGGIUDICATA" in esito:
                m["aggiudicate"] += 1
                try:
                    importo = float((r.get("importo_aggiudicazione") or "0").replace(",", ".") or 0)
                except ValueError:
                    importo = 0.0
                if importo <= 0:
                    m["senza_importo"] += 1
            if not RX_DATA.match((r.get("data_aggiudicazione_definitiva") or "").strip()):
                m["data_illeggibile"] += 1
            if not (r.get("cig") or "").strip():
                m["senza_cig"] += 1
    z.close()
    return dict(m)


def main() -> int:
    ap = argparse.ArgumentParser(description="Quanto è pulito il dato ANAC, mese per mese.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    ap.add_argument("--mesi", type=int, default=6, help="quanti file mensili guardare (ultimi)")
    args = ap.parse_args()

    file_mensili = sorted(FONTI.glob("anac/cig_*.zip"))[-args.mesi:]
    if not file_mensili:
        print("nessun file mensile dei CIG in %s: lancia prima scarica_tutte.py" % (FONTI / "anac"))
        return 1

    print("file mensili: %s … %s (%d)" % (file_mensili[0].name, file_mensili[-1].name, len(file_mensili)))
    mesi = []
    visti = set()
    for percorso in file_mensili:
        etichetta = percorso.stem.replace("cig_", "")
        misure, cig = leggi_mensile(percorso, visti)
        misure["mese"] = etichetta
        mesi.append(misure)
        print("   %s: %s righe · %s CIG distinti · senza luogo %s%% · senza importo %s%%"
              % (etichetta, it(misure.get("righe", 0)), it(misure.get("cig_distinti", 0)),
                 it(quota(misure.get("senza_luogo", 0), misure.get("cig_distinti", 0)), 1),
                 it(quota(misure.get("senza_importo", 0), misure.get("cig_distinti", 0)), 1)))
        visti |= cig

    print("aggiudicazioni (dataset nazionale)…")
    agg = leggi_aggiudicazioni()
    if agg:
        print("   %s righe · %s aggiudicate · date illeggibili %s%%"
              % (it(agg.get("righe", 0)), it(agg.get("aggiudicate", 0)),
                 it(quota(agg.get("data_illeggibile", 0), agg.get("righe", 0)), 1)))

    uscita = {"mese": args.mese, "generato_il": date.today().isoformat(),
              "finestra": [m["mese"] for m in mesi],
              "fonti": {"cig": "ANAC — file mensili del dataset CIG",
                        "aggiudicazioni": "ANAC — dataset «aggiudicazioni»"},
              "mesi": mesi, "aggiudicazioni": agg}
    (ISTANTANEE / args.mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / args.mese / "qualita_anac.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-qualita-anac.md" % args.mese)
    percorso.write_text(bollettino(uscita), encoding="utf-8")
    print("\nscritti: %s e %s" % (ISTANTANEE / args.mese / "qualita_anac.json", percorso))
    return 0


def bollettino(dati: dict) -> str:
    righe = ["# Quanto è pulito il dato ANAC — %s" % dati["mese"], "",
             "*Generato il %s da `qualita_anac.py`. Non dice che cosa succede nel mondo: dice "
             "quanto ci si può fidare delle fonti che leggiamo. La finestra sono gli ultimi %d "
             "file mensili dei CIG.*" % (dati["generato_il"], len(dati["mesi"])), "",
             "| mese del file | righe | CIG distinti | righe ripetute | senza luogo | senza importo | data illeggibile | con esito | già visti in un altro mese |",
             "|---|---|---|---|---|---|---|---|---|"]
    for m in dati["mesi"]:
        distinti = m.get("cig_distinti", 0)
        righe.append("| %s | %s | %s | %s%% | %s%% | %s%% | %s%% | %s%% | %s%% |" % (
            m["mese"], it(m.get("righe", 0)), it(distinti),
            it(quota(m.get("righe_ripetute", 0), m.get("righe", 0)), 1),
            it(quota(m.get("senza_luogo", 0), distinti), 1),
            it(quota(m.get("senza_importo", 0), distinti), 1),
            it(quota(m.get("data_illeggibile", 0), distinti), 1),
            it(quota(m.get("con_esito", 0), distinti), 1),
            it(quota(m.get("gia_visti_altrove", 0), distinti), 1)))
    righe.append("")

    agg = dati.get("aggiudicazioni") or {}
    if agg:
        righe += ["## Il dataset «aggiudicazioni»", "",
                  "| | |", "|---|---|",
                  "| righe | %s |" % it(agg.get("righe", 0)),
                  "| aggiudicate | %s (%s%%) |" % (it(agg.get("aggiudicate", 0)),
                                                  it(quota(agg.get("aggiudicate", 0), agg.get("righe", 0)), 1)),
                  "| aggiudicate senza importo | %s (%s%% delle aggiudicate) |"
                  % (it(agg.get("senza_importo", 0)),
                     it(quota(agg.get("senza_importo", 0), agg.get("aggiudicate", 0)), 1)),
                  "| date di aggiudicazione illeggibili | **%s%%** |"
                  % it(quota(agg.get("data_illeggibile", 0), agg.get("righe", 0)), 1),
                  "| righe senza CIG | %s |" % it(agg.get("senza_cig", 0)),
                  ""]

    righe += ["## Come si legge", "",
              "- **righe ripetute**: lo stesso CIG più volte nello stesso file mensile. ANAC pubblica "
              "solo l'ultima versione buona di un bando e segna le altre con `flag_prevalente`: "
              "chi conta le righe invece dei CIG distinti gonfia i numeri.",
              "- **già visti in un altro mese**: dal 2026 i file sono **delta** e contengono anche "
              "bandi pubblicati prima. Contare i CIG per mese senza togliere i doppioni gonfia i flussi.",
              "- **il CUP non c'è**: i file mensili dei CIG non hanno la colonna del progetto. È il "
              "motivo per cui il legame CUP → CIG si costruisce dal dataset «cup» di ANAC, che è un "
              "altro file.",
              "- **senza luogo**: manca il codice ISTAT del comune. Dove c'è, si può dire dove si spende.",
              "- **data illeggibile**: la data non è nella forma `AAAA-MM-GG` (nel dataset delle "
              "aggiudicazioni è un problema serio: quelle date si usano poco proprio per questo).",
              "", "---", "",
              "*Nessuno di questi numeri è un'accusa ad ANAC: una banca dati grande raccoglie anche "
              "quello che le stazioni appaltanti le mandano. Sono i numeri che servono a sapere "
              "quanto pesare un dato quando lo si usa.*"]
    return "\n".join(righe) + "\n"


if __name__ == "__main__":
    sys.exit(main())
