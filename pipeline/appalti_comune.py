# -*- coding: utf-8 -*-
"""Gli appalti pubblici, comune per comune: quanti bandi, per quanto, e come sono affidati.

Dai file mensili ANAC dei CIG (che hanno il codice ISTAT del luogo, il tipo di procedura e
l'importo del lotto) e dall'elenco dei comuni ISTAT (codice, nome, popolazione).

Che cosa esce:
  * la serie nazionale mese per mese: CIG pubblicati, importo, **quota di affidamenti diretti**;
  * la classifica dei comuni per importo pubblicato nell'ultimo mese, con importo per abitante e
    quota di affidamenti diretti;
  * la ripartizione per tipo di procedura.

Uso: python appalti_comune.py [--mese 2026-12] [--mesi 6] [--quanti 30]
Scrive `istantanee/AAAAMM/appalti.json` e `bollettini/AAAAMM-appalti.md`.
"""
import argparse
import calendar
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

AFFIDAMENTO_DIRETTO = "affidamento diretto"
# I file ANAC contengono importi assurdi (lotti da 7 miliardi di euro, valori ripetuti a milioni):
# sommarli così come sono dà totali senza senso. Sopra questa soglia l'importo non entra nelle somme
# e viene contato a parte: si dichiara, non si nasconde.
IMPORTO_MASSIMO = 1_000_000_000
SOGLIA_GRANDE = 50_000_000            # oltre: pochi bandi, molti soldi
CLASSI = [("fino a 40 mila", 0, 40_000),
          ("40-150 mila", 40_000, 150_000),
          ("150-500 mila", 150_000, 500_000),
          ("0,5-1 milione", 500_000, 1_000_000),
          ("1-5 milioni", 1_000_000, 5_000_000),
          ("5-50 milioni", 5_000_000, 50_000_000),
          ("oltre 50 milioni", 50_000_000, float("inf"))]


def classe_di(importo):
    for nome, minimo, massimo in CLASSI:
        if minimo <= importo < massimo:
            return nome
    return CLASSI[-1][0]


def mediana(valori):
    v = sorted(valori)
    if not v:
        return 0.0
    n = len(v)
    return v[n // 2] if n % 2 else (v[n // 2 - 1] + v[n // 2]) / 2


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def quota(parte, totale):
    return round(100 * parte / totale, 1) if totale else None


def numero(v):
    """Numero, in tutti e due i formati: ANAC scrive 1215000.0, Italia Domani 8026,14."""
    testo = str(v or "0").strip()
    if not testo:
        return 0.0
    if "," in testo:
        testo = testo.replace(".", "").replace(",", ".")
    try:
        return float(testo)
    except ValueError:
        return 0.0


def oggi_anno_mese():
    oggi = date.today()
    return oggi.year, oggi.month


def comuni_istat() -> dict:
    """Codice ISTAT → (nome, popolazione), dal file POSAS dell'ISTAT."""
    percorso = FONTI / "istat" / "POSAS_2024_it_Comuni.zip"
    fuori = {}
    if not percorso.exists():
        return fuori
    z = zipfile.ZipFile(percorso)
    nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
    with z.open(nome) as fh:
        testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
        lettore = csv.reader(testo, delimiter=";")
        next(lettore)                        # titolo del file
        intest = next(lettore)
        i_cod, i_nome = intest.index("Codice comune"), intest.index("Comune")
        i_tot = intest.index("Totale")       # una riga per anno di età, con il totale in colonna
        for r in lettore:
            if len(r) <= max(i_cod, i_nome, i_tot):
                continue
            codice, nome_comune = r[i_cod].strip(), r[i_nome].strip()
            if not codice:
                continue
            voce = fuori.setdefault(codice, {"nome": nome_comune, "popolazione": 0})
            try:
                voce["popolazione"] += int(float((r[i_tot] or "0").replace(",", ".")))
            except ValueError:
                pass
    z.close()
    return fuori


def leggi_cig(finestra_mesi: int) -> dict:
    """Per CIG (deduplicato): luogo, importo, tipo di procedura, mese di pubblicazione."""
    file_mensili = sorted(FONTI.glob("anac/cig_*.zip"))[-finestra_mesi:]
    fuori = {}
    for percorso in file_mensili:
        z = zipfile.ZipFile(percorso)
        nome = next(n for n in z.namelist() if n.lower().endswith(".csv"))
        with z.open(nome) as fh:
            testo = io.TextIOWrapper(fh, encoding="utf-8-sig", errors="ignore")
            for r in csv.DictReader(testo, delimiter=";"):
                cig = (r.get("cig") or "").strip().upper()
                if not cig or cig in fuori:
                    continue
                importo = numero((r.get("importo_complessivo_gara") or "").strip()
                                 or (r.get("importo_lotto") or "").strip())
                fuori[cig] = {
                    "luogo": (r.get("luogo_istat") or "").strip(),
                    "importo": importo,
                    "plausibile": 0 < importo <= IMPORTO_MASSIMO,
                    "tipo": (r.get("tipo_scelta_contraente") or "").strip(),
                    "mese": (r.get("data_pubblicazione") or "").strip()[:7],
                    "giorno": (r.get("data_pubblicazione") or "").strip()[:10],
                }
        z.close()
    return fuori, [p.stem.replace("cig_", "") for p in file_mensili]


def main() -> int:
    ap = argparse.ArgumentParser(description="Gli appalti pubblici, comune per comune.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    ap.add_argument("--mesi", type=int, default=6, help="quanti file mensili leggere")
    ap.add_argument("--quanti", type=int, default=30, help="quanti comuni in classifica")
    args = ap.parse_args()

    print("comuni ISTAT…")
    comuni = comuni_istat()
    print("   %s comuni con nome e popolazione" % it(len(comuni)))

    print("CIG (ultimi %d file mensili)…" % args.mesi)
    cig, files = leggi_cig(args.mesi)
    print("   %s CIG distinti da %d file" % (it(len(cig)), len(files)))

    per_mese = defaultdict(lambda: {"cig": 0, "importo": 0.0, "diretti": 0, "diretti_importo": 0.0,
                                    "aperti": 0, "senza_luogo": 0, "fuori_misura": 0,
                                    "importi": [], "grandi": 0, "classi": defaultdict(int),
                                    "giorni": set(), "ultimo_giorno": ""})
    per_procedura = defaultdict(lambda: {"cig": 0, "importo": 0.0})
    per_comune = defaultdict(lambda: defaultdict(lambda: {"cig": 0, "importi": [], "diretti": 0}))

    for voce in cig.values():
        mese = voce["mese"] or "n.d."
        m = per_mese[mese]
        m["cig"] += 1
        if voce["giorno"]:
            m["giorni"].add(voce["giorno"])
            if voce["giorno"] > m["ultimo_giorno"]:
                m["ultimo_giorno"] = voce["giorno"]
        if voce["plausibile"]:
            m["importo"] += voce["importo"]
            m["importi"].append(voce["importo"])
            m["classi"][classe_di(voce["importo"])] += 1
            if voce["importo"] > SOGLIA_GRANDE:
                m["grandi"] += 1
        elif voce["importo"] > 0:
            m["fuori_misura"] += 1
        tipo = voce["tipo"].lower()
        if AFFIDAMENTO_DIRETTO in tipo:
            m["diretti"] += 1
            if voce["plausibile"]:
                m["diretti_importo"] += voce["importo"]
        if "aperta" in tipo:
            m["aperti"] += 1
        if not voce["luogo"]:
            m["senza_luogo"] += 1
        p = per_procedura[voce["tipo"] or "non indicato"]
        p["cig"] += 1
        p["importo"] += voce["importo"]
        c = per_comune[mese][voce["luogo"]]
        c["cig"] += 1
        if voce["plausibile"]:
            c["importi"].append(voce["importo"])
        if AFFIDAMENTO_DIRETTO in tipo:
            c["diretti"] += 1

    # i file delta contengono anche bandi vecchissimi (2007): la serie si limita agli ultimi 18 mesi
    a, m0 = oggi_anno_mese()
    mesi_indietro = 18
    while mesi_indietro:
        m0 -= 1
        if m0 == 0:
            m0, a = 12, a - 1
        mesi_indietro -= 1
    soglia = "%04d-%02d" % (a, m0)
    def giorni_del_mese(etichetta: str) -> int:
        try:
            a, m = (int(x) for x in etichetta.split("-"))
            return calendar.monthrange(a, m)[1]
        except Exception:  # noqa: BLE001
            return 30

    serie = []
    for mese in sorted(k for k in per_mese if k != "n.d." and k >= soglia):
        m = per_mese[mese]
        copertura = m["ultimo_giorno"] or None
        in_corso = bool(copertura) and int(copertura[8:10]) < giorni_del_mese(mese)
        serie.append({"mese": mese, "cig": m["cig"], "importo": round(m["importo"], 2),
                      "copertura": copertura, "giorni_con_dati": len(m["giorni"]),
                      "in_corso": in_corso,
                      "importo_mediano": round(mediana(m["importi"]), 2),
                      "importi_fuori_misura": m["fuori_misura"],
                      "bandi_oltre_50_milioni": m["grandi"],
                      "quota_oltre_50_milioni": quota(m["grandi"], m["cig"]),
                      "per_classe": {k: m["classi"].get(k, 0) for k, _, _ in CLASSI},
                      "affidamenti_diretti": m["diretti"],
                      "quota_affidamenti_diretti": quota(m["diretti"], m["cig"]),
                      "gare_aperte": m["aperti"],
                      "quota_gare_aperte": quota(m["aperti"], m["cig"]),
                      "senza_luogo": m["senza_luogo"],
                      "quota_senza_luogo": quota(m["senza_luogo"], m["cig"])})

    # il mese di riferimento dei titoli è l'ultimo **chiuso**: l'ultimo file ANAC arriva al 1° del
    # mese dopo, quindi il mese in corso ha uno o due giorni di dati e non è confrontabile
    pieni = [x["mese"] for x in serie if not x["in_corso"]]
    mese_pieno = pieni[-1] if pieni else (serie[-1]["mese"] if serie else args.mese)
    parziale = next((x for x in serie if x["mese"] == args.mese and x["in_corso"]), None)

    # la classifica si fa sul mese **chiuso**: il mese in corso è incompleto e i salti li fa un
    # singolo bando grande (a dicembre bastavano 17 bandi a Cremona per andare in testa)
    mesi_serie = [x["mese"] for x in serie]
    mese_classifica = mese_pieno if mese_pieno in mesi_serie else (mesi_serie[-1] if mesi_serie else args.mese)
    classifica, sconosciuti = [], 0
    for codice, c in per_comune.get(mese_classifica, {}).items():
        info = comuni.get(codice)
        if not info:
            sconosciuti += c["cig"]
            continue
        popolazione = info.get("popolazione") or 0
        classifica.append({
            "codice": codice, "comune": info["nome"], "popolazione": popolazione,
            "cig": c["cig"],
            "cig_per_10mila_abitanti": round(10000 * c["cig"] / popolazione, 2) if popolazione else None,
            "importo_mediano": round(mediana(c["importi"]), 2),
            "affidamenti_diretti": c["diretti"],
            "quota_affidamenti_diretti": quota(c["diretti"], c["cig"]),
        })
    classifica.sort(key=lambda x: (-x["cig"], x["comune"]))

    uscita = {
        "mese": args.mese,
        "mese_pieno": mese_pieno,
        "mese_in_corso": ({"mese": parziale["mese"], "copertura": parziale["copertura"],
                           "cig": parziale["cig"]} if parziale else None),
        "generato_il": date.today().isoformat(),
        "fonti": {"bandi": "ANAC — file mensili dei CIG (luogo_istat, tipo_scelta_contraente, importo)",
                  "comuni": "ISTAT — POSAS 2024 (codice, nome, popolazione)",
                  "file_letti": files},
        "serie_dal": soglia,
        "nota": "un CIG per volta (il primo incontrato nella finestra); il mese è quello di "
                "pubblicazione del bando; l'importo è quello complessivo della gara, o del lotto se "
                "manca; la popolazione è il conteggio delle righe POSAS per comune",
        "serie_nazionale": serie,
        "per_procedura": [{"tipo": k, "cig": v["cig"], "importo": round(v["importo"], 2),
                           "quota": None} for k, v in
                          sorted(per_procedura.items(), key=lambda x: -x[1]["cig"])],
        "mese_classifica": mese_classifica,
        "comuni": classifica[: args.quanti],
        "comuni_con_bandi": len(classifica),
        "comuni_oltre_la_soglia": sum(1 for c in classifica if c["cig"] >= 5),
        "cig_senza_comune_riconosciuto": sconosciuti,
    }
    totale_cig = sum(x["cig"] for x in uscita["per_procedura"]) or 1
    for voce in uscita["per_procedura"]:
        voce["quota"] = quota(voce["cig"], totale_cig)

    (ISTANTANEE / args.mese).mkdir(parents=True, exist_ok=True)
    (ISTANTANEE / args.mese / "appalti.json").write_text(
        json.dumps(uscita, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    BOLLETTINI.mkdir(parents=True, exist_ok=True)
    percorso = BOLLETTINI / ("%s-appalti.md" % args.mese)
    percorso.write_text(bollettino(uscita), encoding="utf-8")
    print("\nscritti: %s e %s" % (ISTANTANEE / args.mese / "appalti.json", percorso))
    return 0


def bollettino(dati: dict) -> str:
    righe = ["# Gli appalti pubblici, mese per mese — %s" % dati["mese"], "",
             "*Generato il %s sui file mensili ANAC dei CIG (finestra: %s → %s). Un CIG conta una "
             "volta sola, nel mese in cui è stato pubblicato.*"
             % (dati["generato_il"], dati["fonti"]["file_letti"][0], dati["fonti"]["file_letti"][-1]), "",
             "## Il mese, in quattro numeri", ""]
    mese_voce = next((x for x in dati["serie_nazionale"] if x["mese"] == dati.get("mese_pieno")), None)
    if mese_voce:
        righe += ["_Mese di riferimento: **%s** (l'ultimo chiuso). I file ANAC sono delta pubblicati "
                  "il 1° del mese dopo, quindi il mese in corso ha uno o due giorni di dati._" % dati["mese_pieno"], ""]
        righe += ["| | |", "|---|---|",
                  "| CIG pubblicati nel mese | **%s** |" % it(mese_voce["cig"]),
                  "| **importo mediano** di un bando | **%s €** |" % it(mese_voce["importo_mediano"]),
                  "| quota di **affidamenti diretti** | **%s%%** (%s su %s) |" % (
                      it(mese_voce["quota_affidamenti_diretti"], 1),
                      it(mese_voce["affidamenti_diretti"]), it(mese_voce["cig"])),
                  "| gare con procedura aperta | %s%% |" % it(mese_voce["quota_gare_aperte"], 1),
                  "| bandi oltre i 50 milioni | %s (%s%%) |" % (
                      it(mese_voce["bandi_oltre_50_milioni"]), it(mese_voce["quota_oltre_50_milioni"], 1)),
                  "",
                  "## Come sono fatti i bandi del mese", "",
                  "| classe di importo | CIG | quota |", "|---|---|---|"]
    if mese_voce:
        for classe, _, _ in CLASSI:
            quanti = (mese_voce.get("per_classe") or {}).get(classe, 0)
            righe.append("| %s | %s | %s%% |" % (classe, it(quanti), it(quota(quanti, mese_voce["cig"]), 1)))
    righe += [""]
    righe += ["## Mese per mese", "",
              "| mese (dal %s) | CIG | importo mediano | oltre 50 M€ | affidamenti diretti | gare aperte | senza luogo |" % dati.get("serie_dal"),
              "|---|---|---|---|---|---|---|"]
    for x in dati["serie_nazionale"]:
        righe.append("| %s | %s | %s € | %s | %s%% | %s%% | %s%% |" % (
            x["mese"], it(x["cig"]), it(x["importo_mediano"]), it(x["bandi_oltre_50_milioni"]),
            it(x["quota_affidamenti_diretti"], 1), it(x["quota_gare_aperte"], 1),
            it(x["quota_senza_luogo"], 1)))
    righe += ["", "## I comuni: quanti bandi nel mese chiuso (%s)" % dati.get("mese_classifica"), "",
              "| comune | abitanti | CIG | CIG ogni 10.000 abitanti | importo mediano | quota affidamenti diretti |",
              "|---|---|---|---|---|---|"]
    for c in dati["comuni"][:15]:
        righe.append("| %s | %s | %s | %s | %s € | %s%% |" % (
            c["comune"], it(c["popolazione"]), it(c["cig"]),
            (it(c["cig_per_10mila_abitanti"], 1) if c["cig_per_10mila_abitanti"] else "n.d."),
            it(c["importo_mediano"]), it(c["quota_affidamenti_diretti"], 1)))
    righe += ["", "_Comuni con almeno un bando pubblicato nel mese chiuso: **%s** (con almeno cinque "
              "bandi: %s). In classifica si va per **numero di bandi**, non per importo: gli importi "
              "ANAC hanno troppe righe sbagliate perché una somma per comune stia in piedi. Il mese "
              "in corso non entra in classifica: è incompleto. Bandi con un codice luogo non "
              "riconosciuto (comuni soppressi o codici anomali): %s._"
              % (it(dati["comuni_con_bandi"]), it(dati["comuni_oltre_la_soglia"]),
                 it(dati.get("cig_senza_comune_riconosciuto", 0))), "",
              "## Come vengono affidati i contratti", "",
              "| tipo di procedura | CIG | quota | importo |", "|---|---|---|---|"]
    for v in dati["per_procedura"][:8]:
        righe.append("| %s | %s | %s%% | %s |" % (
            v["tipo"].lower().capitalize() or "non indicato", it(v["cig"]), it(v["quota"], 1),
            milioni(v["importo"])))
    righe += ["", "## Come si legge", "",
              "- **un CIG, una volta sola**: i file mensili ANAC dal 2026 sono **delta** e "
              "contengono anche bandi pubblicati prima; qui ognuno conta nel mese della sua data di "
              "pubblicazione.",
              "- **affidamento diretto** vuol dire che non c'è una gara: è la procedura che la legge "
              "consente sotto soglia. La quota di affidamenti diretti non è uno scandalo: è il modo "
              "in cui si affidano i lavori piccoli. Diventa interessante confrontarla fra comuni e "
              "nel tempo.",
              "- **importo**: è l'importo complessivo della gara; se manca, quello del lotto. Non è "
              "quanto è stato pagato.",
              "- **perché la mediana e non il totale**: nella banca dati ANAC ci sono importi "
              "impossibili — in un solo mese 833 bandi sopra il miliardo di euro, valori ripetuti a "
              "milioni. Le somme vengono gonfiate da quelle righe (i totali sono nel file "
              "`istantanee/AAAA-MM/appalti.json`, con gli importi oltre il miliardo esclusi e "
              "contati a parte), mentre la **mediana** dice dove sta il bando tipico e non si muove. "
              "Il «valore degli appalti di un mese» non è un numero su cui si possa giurare: i "
              "conteggi e le quote, sì.",
              "- **senza luogo**: una piccola parte dei bandi non dichiara il comune: resta fuori "
              "dalla classifica (la quota è scritta nella tabella).",
              "- **il mese in corso è parziale**: i CIG vengono pubblicati giorno per giorno, quindi "
              "l'ultimo mese della serie è sempre incompleto; si guarda a mese chiuso.",
              "- **la serie parte dal %s**: i file ANAC sono delta e contengono anche bandi "
              "pubblicati molti anni fa (si vedono date del 2007): quelli non dicono nulla di oggi."
              % dati.get("serie_dal"),
              "- **popolazione**: la somma della colonna «Totale» del file POSAS per comune (una "
              "riga per anno di età), al 1° gennaio 2024.",
              "", "---", "",
              "*Dati dei titolari: ANAC — Banca Dati Nazionale dei Contratti Pubblici (CC BY 4.0); "
              "ISTAT — POSAS (CC BY 3.0 IT). Questa pagina li legge e li somma.*"]
    return "\n".join(righe) + "\n"


if __name__ == "__main__":
    sys.exit(main())
