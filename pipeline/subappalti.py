# -*- coding: utf-8 -*-
"""Il subappalto: quante autorizzazioni, in quali categorie, fra chi.

Due dataset ANAC:

  * `subappalti.zip` — per ogni autorizzazione di subappalto: il CIG della gara, chi subappalta
    (`cf_subappaltante`), chi riceve il lavoro (codice fiscale e denominazione), la categoria
    SOA e il CPV, la data di autorizzazione;
  * `lavorazioni.zip` — il tipo di lavorazione di ogni CIG (manutenzione straordinaria,
    costruzione, ristrutturazione…): serve a dire **che lavori** sono quelli subappaltati.

Tre cose da sapere, che stanno scritte nella pagina:

  * il dataset **non ha importi**: conta autorizzazioni, non soldi. Si contano i subappalti
    distinti (`id_subappalto`) e i CIG, mai le righe come se fossero euro;
  * la categoria è scritta in due modi («OG 1» e «OG1»): si normalizza il codice togliendo gli
    spazi, altrimenti la stessa categoria si sdoppia in classifica;
  * nel file ci sono **date impossibili** (anni 0307, 2032, 2806): si accettano solo dal 2000 a
    oggi e si dichiara quante ne restano fuori.

Uso: python subappalti.py [--mese 2026-12]
Scrive `istantanee/AAAAMM/subappalti.json` e `bollettini/AAAAMM-subappalti.md`.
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
ANNO_MINIMO = 2000
CATEGORIE_IN_PAGINA = 8
TIPI_IN_PAGINA = 8
PRIME_QUANTE = 10


def it(v, dec=0):
    if v is None:
        return "n.d."
    return (format(round(float(v), dec), ",." + str(dec) + "f")
            .replace(",", "§").replace(".", ",").replace("§", "."))


def quota(parte, totale, dec=1):
    return round(100 * parte / totale, dec) if totale else None


def percentile(valori_crescenti, frazione):
    if not valori_crescenti:
        return None
    return valori_crescenti[min(len(valori_crescenti) - 1, int(len(valori_crescenti) * frazione))]


def codice_categoria(testo: str) -> str:
    """«OG 1» e «OG1» sono la stessa categoria: si tolgono gli spazi."""
    return "".join((testo or "").upper().split())


def leggi_subappalti() -> dict:
    percorso = FONTI / "anac" / "subappalti.zip"
    if not percorso.exists():
        return None
    d = {"righe": 0, "cig": set(), "subappalti": set(), "senza_data": 0,
         "data_impossibile": 0,
         "subappaltanti": set(), "subappaltatrici": set(), "stesso_soggetto": 0,
         "per_cig": Counter(), "per_subappaltatore": Counter(),
         "anni": defaultdict(lambda: {"subappalti": set(), "cig": set()}),
         "categorie": Counter(), "descrizioni": {},
         "cpv": Counter()}
    z = zipfile.ZipFile(percorso)
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        for r in csv.DictReader(testo, delimiter=";"):
            d["righe"] += 1
            cig = (r.get("cig") or "").strip()
            identificativo = (r.get("id_subappalto") or "").strip() or cig
            if cig:
                d["cig"].add(cig)
            d["subappalti"].add(identificativo)
            subappaltante = (r.get("cf_subappaltante") or "").strip().upper()
            subappaltatore = (r.get("codice_fiscale") or "").strip().upper()
            if subappaltante:
                d["subappaltanti"].add(subappaltante)
            if subappaltatore:
                d["subappaltatrici"].add(subappaltatore)
                d["per_subappaltatore"][subappaltatore] += 1
            if subappaltante and subappaltatore and subappaltante == subappaltatore:
                d["stesso_soggetto"] += 1
            if cig:
                d["per_cig"][cig] += 1
            codice = codice_categoria(r.get("cod_categoria"))
            if codice:
                d["categorie"][codice] += 1
                descrizione = (r.get("descrizione_categoria") or "").strip()
                if descrizione and codice not in d["descrizioni"]:
                    d["descrizioni"][codice] = descrizione[:70]
            cpv = (r.get("cod_cpv") or "").strip()
            if cpv:
                d["cpv"][cpv[:2]] += 1
            data = (r.get("data_autorizzazione") or "").strip()
            anno = data[:4]
            if not data:
                d["senza_data"] += 1
            elif anno.isdigit() and ANNO_MINIMO <= int(anno) <= date.today().year:
                voce = d["anni"][int(anno)]
                voce["subappalti"].add(identificativo)
                if cig:
                    voce["cig"].add(cig)
            else:
                d["data_impossibile"] += 1
    z.close()
    return d


def leggi_lavorazioni(cig_cercati: set) -> dict:
    """CIG -> tipo di lavorazione, solo per i CIG che hanno un subappalto."""
    percorso = FONTI / "anac" / "lavorazioni.zip"
    if not percorso.exists():
        return {}
    trovati = {}
    z = zipfile.ZipFile(percorso)
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        for r in csv.DictReader(testo, delimiter=";"):
            cig = (r.get("cig") or "").strip()
            if cig and cig in cig_cercati and cig not in trovati:
                trovati[cig] = (r.get("tipo_lavorazione") or "non indicato").strip().upper()
    z.close()
    return trovati


def costruisci(d: dict, lavorazioni: dict, mese: str) -> dict:
    subappalti = len(d["subappalti"])
    per_cig = sorted(d["per_cig"].values())
    per_sub = sorted(d["per_subappaltatore"].values(), reverse=True)
    categorie = [{"codice": codice, "descrizione": d["descrizioni"].get(codice, ""),
                  "subappalti": quanti, "quota": quota(quanti, d["righe"])}
                 for codice, quanti in d["categorie"].most_common()]
    anni = [{"anno": anno,
             "subappalti": len(d["anni"][anno]["subappalti"]),
             "cig": len(d["anni"][anno]["cig"])}
            for anno in sorted(d["anni"])]
    tipi = Counter(lavorazioni.values())
    coperti = len(lavorazioni)
    return {
        "mese": mese,
        "generato_il": date.today().isoformat(),
        "fonti": {"subappalti": "ANAC — Banca Dati Nazionale dei Contratti Pubblici, dataset "
                                "«subappalti»: per CIG le autorizzazioni di subappalto (chi "
                                "subappalta, chi riceve il lavoro, categoria SOA, data)",
                  "lavorazioni": "ANAC — dataset «lavorazioni»: il tipo di lavorazione di ogni CIG"},
        "nota": "il dataset non ha importi: si contano autorizzazioni e CIG, non soldi; "
                "le date mancanti (%s righe) o impossibili (%s) restano fuori dalla lettura per "
                "anno; la categoria è normalizzata togliendo gli spazi («OG 1» e «OG1» sono la "
                "stessa)" % (it(d["senza_data"]), it(d["data_impossibile"])),
        "righe": d["righe"],
        "subappalti": subappalti,
        "cig": len(d["cig"]),
        "senza_data": d["senza_data"],
        "data_impossibile": d["data_impossibile"],
        "subappaltanti": len(d["subappaltanti"]),
        "subappaltatrici": len(d["subappaltatrici"]),
        "stesso_soggetto": d["stesso_soggetto"],
        "per_cig": {"uno": sum(1 for x in per_cig if x == 1),
                    "due": sum(1 for x in per_cig if x == 2),
                    "tre": sum(1 for x in per_cig if x == 3),
                    "da_quattro_a_dieci": sum(1 for x in per_cig if 4 <= x <= 10),
                    "oltre_dieci": sum(1 for x in per_cig if x > 10),
                    "mediana": percentile(per_cig, 0.5),
                    "massimo": per_cig[-1] if per_cig else None},
        "concentrazione": {
            "prime_10": {"subappalti": sum(per_sub[:PRIME_QUANTE]),
                         "quota": quota(sum(per_sub[:PRIME_QUANTE]), d["righe"])},
            "con_un_solo": sum(1 for x in per_sub if x == 1),
            "quota_con_un_solo": quota(sum(1 for x in per_sub if x == 1), len(per_sub)),
        },
        "categorie": categorie[:CATEGORIE_IN_PAGINA],
        "categorie_totali": len(categorie),
        "cpv": [{"codice": k, "subappalti": v, "quota": quota(v, d["righe"])}
                for k, v in d["cpv"].most_common(6)],
        "anni": anni,
        "lavorazioni": {"cig_con_tipo": coperti,
                        "quota": quota(coperti, len(d["cig"])),
                        "tipi": [{"tipo": tipo, "cig": quanti, "quota": quota(quanti, coperti)}
                                 for tipo, quanti in tipi.most_common(TIPI_IN_PAGINA)]},
    }


def bollettino(dati: dict) -> str:
    lav = dati["lavorazioni"]
    pcg = dati["per_cig"]
    conc = dati["concentrazione"]
    righe = [
        "# Il subappalto — %s" % dati["mese"], "",
        "*Generato il %s dai dataset ANAC «subappalti» (chi subappalta a chi, categoria, data) e "
        "«lavorazioni» (che tipo di lavoro è).*" % dati["generato_il"], "",
        "| | |", "|---|---|",
        "| autorizzazioni di subappalto | **%s** |" % it(dati["subappalti"]),
        "| gare (CIG) con almeno un subappalto | **%s** |" % it(dati["cig"]),
        "| imprese che subappaltano | %s |" % it(dati["subappaltanti"]),
        "| imprese subappaltatrici | **%s** |" % it(dati["subappaltatrici"]),
        "| con un solo subappalto | %s (%s%% delle subappaltatrici) |"
        % (it(conc["con_un_solo"]), it(conc["quota_con_un_solo"], 1)),
        "| subappalti per gara: mediana | %s (il massimo: %s) |"
        % (it(pcg["mediana"]), it(pcg["massimo"])),
        "| gare con più di dieci subappalti | %s |" % it(pcg["oltre_dieci"]),
        "",
        "## In quali categorie (SOA)", "",
        "| categoria | subappalti | quota |", "|---|---|---|",
    ]
    for c in dati["categorie"]:
        righe.append("| **%s** %s | %s | %s%% |" % (
            c["codice"], (c["descrizione"] or "")[:52], it(c["subappalti"]), it(c["quota"], 1)))
    righe += ["", "## Che lavori sono quelli subappaltati", "",
              "*Il tipo di lavorazione si legge per %s gare su %s con subappalto (%s%%).*"
              % (it(lav["cig_con_tipo"]), it(dati["cig"]), it(lav["quota"], 1)), "",
              "| tipo di lavorazione | gare con subappalto | quota |", "|---|---|---|"]
    for t in lav["tipi"]:
        righe.append("| %s | %s | %s%% |" % (t["tipo"], it(t["cig"]), it(t["quota"], 1)))
    righe += ["", "## Anno per anno", "", "| anno | subappalti | gare |", "|---|---|---|"]
    for a in dati["anni"][-8:]:
        righe.append("| %d | %s | %s |" % (a["anno"], it(a["subappalti"]), it(a["cig"])))
    righe += [
        "", "## Come si legge", "",
        "- **Questo dataset non ha importi**: dice *quante* autorizzazioni di subappalto sono state "
        "date e *fra chi*, non quanti soldi. Nessuna somma di euro, quindi.",
        "- **Subappaltare è legale e regolato**: l'autorizzazione è un passaggio previsto dal codice "
        "dei contratti. Qui si contano le autorizzazioni registrate nell'anagrafe ANAC.",
        "- **La categoria SOA** dice che lavori sono: OG 1 sono gli edifici civili, OG 3 le strade, "
        "OS 30 gli impianti elettrici. Nel file la stessa categoria è scritta in due modi "
        "(«OG 1» e «OG1»): qui si unisce.",
        "- **Le date**: %s righe non hanno la data di autorizzazione e %s hanno un anno che non "
        "esiste. Restano fuori dalla lettura per anno, e si dichiara." % (
            it(dati["senza_data"]), it(dati["data_impossibile"])),
        "- **In %s righe chi subappalta e chi riceve il lavoro hanno lo stesso codice fiscale**: "
        "succede nelle forme consortili. Sono contate e dichiarate, non nascoste." % it(dati["stesso_soggetto"]),
        "", "---", "",
        "*Dati: ANAC — Banca Dati Nazionale dei Contratti Pubblici, CC BY 4.0. Questa pagina li "
        "legge e li conta; non formula giudizi su nessuno.*",
    ]
    return "\n".join(righe) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Il subappalto: autorizzazioni, categorie, catene.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    args = ap.parse_args()

    print("subappalti…")
    d = leggi_subappalti()
    if d is None:
        print("manca il file dei subappalti: lancia prima scarica_tutte.py")
        return 1
    print("   %s righe · %s autorizzazioni · %s CIG · %s subappaltatrici"
          % (it(d["righe"]), it(len(d["subappalti"])), it(len(d["cig"])),
             it(len(d["subappaltatrici"]))))
    print("lavorazioni dei CIG subappaltati…")
    lavorazioni = leggi_lavorazioni(d["cig"])
    print("   tipo di lavorazione trovato per %s CIG" % it(len(lavorazioni)))

    uscita = costruisci(d, lavorazioni, args.mese)
    (ISTANTANEE / args.mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / args.mese / "subappalti.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-subappalti.md" % args.mese)
    percorso.write_text(bollettino(uscita), encoding="utf-8")
    print("   %s subappalti su %s gare · prima categoria %s (%s%%) · manutenzione straordinaria %s%%"
          % (it(uscita["subappalti"]), it(uscita["cig"]), uscita["categorie"][0]["codice"],
             it(uscita["categorie"][0]["quota"], 1),
             it(uscita["lavorazioni"]["tipi"][0]["quota"], 1)
             if uscita["lavorazioni"]["tipi"] else "n.d."))
    print("\nscritti: %s e %s" % (ISTANTANEE / args.mese / "subappalti.json", percorso))
    return 0


if __name__ == "__main__":
    sys.exit(main())
