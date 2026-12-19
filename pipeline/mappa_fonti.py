# -*- coding: utf-8 -*-
"""La mappa delle fonti: che cosa abbiamo, da dove viene, e a che domanda risponde.

Non è un documento scritto a mano: nasce da `manifest.json` (i file, gli indirizzi, le impronte,
le licenze) e dall'ultima istantanea delle sentinelle (quanto sono freschi). Le descrizioni delle
famiglie di fonti — «che cosa ci si prende» e «che domanda risponde» — sono l'unica parte scritta
a mano, ed è quella che vale la pena leggere.

Uso: python mappa_fonti.py [--mese 2026-12]
Scrive `MAPPA_FONTI.md` accanto agli script (e `_pubblica_pipeline.py` lo porta in pubblico).
"""
import argparse
import json
import re
import sys
from collections import defaultdict
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
USCITA = PIPE / "MAPPA_FONTI.md"

# famiglia -> (fonte, che cosa ci si prende, che domanda risponde)
FAMIGLIE = {
    "anac_cig_*": (
        "ANAC — Banca Dati Nazionale dei Contratti Pubblici",
        "i contratti pubblicati mese per mese dal 2019: CIG, stazione appaltante, importo, esito, "
        "date, CPV. Dal 2026 il dataset è un **delta** mensile",
        "che cosa è stato bandito, e quando"),
    "anac_cup": (
        "ANAC — dataset «cup»",
        "il ponte CUP→CIG: per ogni CUP i CIG delle sue gare",
        "quali gare stanno sotto un CUP finanziato"),
    "anac_aggiudicazioni": (
        "ANAC — dataset «aggiudicazioni»",
        "l'esito dell'aggiudicazione per CIG: importo aggiudicato, ribasso, offerte ammesse, "
        "criterio. È **la sola fonte** dell'importo aggiudicato",
        "quanto è stato aggiudicato, e con che sconto sulla base d'asta"),
    "anac_stati_avanzamento": (
        "ANAC — dataset «stati di avanzamento»",
        "i SAL per CIG: importi certificati, date di emissione, flag di ritardo",
        "come avanzano i lavori, secondo gli stati di avanzamento"),
    "anac_subappalti": (
        "ANAC — dataset «subappalti»",
        "i subappalti comunicati per CIG",
        "quanto di un contratto finisce in subappalto"),
    "anac_aggiudicatari": (
        "ANAC — dataset «aggiudicatari»",
        "chi ha vinto le gare, per CIG",
        "chi sono gli aggiudicatari"),
    "anac_lavorazioni": (
        "ANAC — dataset «lavorazioni»",
        "le lavorazioni dei contratti nei dati ANAC",
        "che cosa è stato eseguito, nella banca dati ANAC"),
    "anac_fonti_finanziamento": (
        "ANAC — dataset «fonti di finanziamento»",
        "le fonti di finanziamento dichiarate per CIG",
        "con quali soldi è finanziato un contratto"),
    "italia_domani_pnrr_pagamenti_di_progetto": (
        "Presidenza del Consiglio — Italia Domani / ReGiS",
        "pagamenti e finanziamenti PNRR per CUP, con la **data di estrazione dentro il file** "
        "(colonna «Data di Estrazione»)",
        "quanto è stato pagato, e a che punto è la spesa"),
    "italia_domani_pnrr_progetti": (
        "Presidenza del Consiglio — Italia Domani / ReGiS",
        "l'anagrafica dei progetti PNRR: CUP, misura, stato, risorse",
        "che cosa finanzia il PNRR, e in che stato sta"),
    "istat_limiti_istat": (
        "ISTAT",
        "i confini amministrativi generalizzati dei comuni",
        "per collocare i progetti su una mappa"),
    "istat_posas_2024_it_comuni": (
        "ISTAT",
        "popolazione residente per comune (POSAS 2024)",
        "per leggere i numeri pro capite"),
    "istat_posas_2024_it_regioni": (
        "ISTAT",
        "popolazione residente per regione (POSAS 2024)",
        "per leggere i numeri pro capite"),
}

# i file che non sono fonti ma roba nostra: come nascono
DERIVATI = [
    ("perimetri/*.csv", "i CUP dei tre perimetri (medie opere, rigenerazione urbana, PUI), con "
                        "regione e importo dove sta nell'allegato", "gli allegati ai decreti del "
                        "Ministero dell'interno", "che cosa finanziano le tre misure"),
    ("perimetri/_totali.json", "l'importo del perimetro quando non si ricava dai singoli CUP, con "
                               "la provenienza", "decreti e atti", "quanto vale una misura"),
    ("cup_generati_nazionali.json", "quanti CUP nascono ogni mese in tutta Italia (286 mesi)",
     "archivio OpenCUP completo, campo DATA_GENERAZIONE_CUP", "quanto è grande il flusso dei CUP"),
    ("cup_generati_perimetri.csv.gz", "i CUP di un perimetro con la loro data di generazione",
     "estratto OpenCUP dei perimetri", "quanti CUP nuovi nascono in un perimetro"),
    ("indici/anac_cup/cup_cig.sqlite3", "l'indice CUP→CIG (5,4 milioni di coppie)",
     "fonti/anac/cup.zip, con `costruisci_indici.py`", "—"),
    ("indici/anac_bando_cig/archivio_gare.sqlite3", "le gare dei CIG collegati a un CUP, con esito e "
     "importo del lotto", "i file mensili ANAC dei CIG, con `costruisci_indici.py`", "—"),
]

LIMITI = [
    "**La data del dato si legge nel file, non nella pagina.** Il 19/12/2026 il catalogo di Italia "
    "Domani dichiarava `DATA DI OSSERVAZIONE 13/06/26` mentre il file scaricato riportava "
    "`Data di Estrazione 16/11/2026`. La data che conta è quella dentro il file.",
    "**Il percorso generico di Italia Domani è quello aggiornato**, la cartella datata "
    "(`opendata_giugno26/…`) è l'archivio di quel rilascio: per i Pagamenti dava il file di giugno "
    "contro quello di novembre. Lo scaricatore prende il generico e, se il file che arriva ha una "
    "data di estrazione più vecchia di quella che abbiamo, lo scarta.",
    "**Il dataset ANAC «aggiudicazioni» è in ritardo sul 2026**: 16.666 record datati 2026 contro "
    "1,2 milioni nel 2025. I mesi recenti si riempiono quando ANAC lo aggiorna.",
    "**La base d'asta non è l'aggiudicato.** L'importo del lotto che sta nell'archivio dei bandi è "
    "il prezzo di partenza; l'importo aggiudicato sta solo nel dataset «aggiudicazioni». Sono due "
    "campi distinti (`base_asta_lotti_aggiudicati` e `aggiudicato`) e vanno confrontati, non confusi.",
    "**ANAC risponde vuoto agli agenti utente corti** (269 byte di pagina): serve una stringa da "
    "browser, altrimenti si scarica un file vuoto senza nessun errore.",
    "**ANAC e Italia Domani non rispondono ai server in cloud**: il 19/12/2026, provando a far girare "
    "il rinnovo su GitHub Actions, ANAC ha risposto 403 e il sito di Italia Domani non ha risposto. "
    "Su 105 file del catalogo, da lì 102 erano irraggiungibili; scaricava solo ISTAT. Il rinnovo "
    "perciò si fa da una rete normale, non da un datacenter.",
    "**OpenBDAP non è raggiungibile** (19/12/2026): ogni indirizzo — CKAN compreso — restituisce la "
    "pagina del portale con l'avviso di manutenzione straordinaria. La fonte che funziona, quando "
    "c'è, è l'OData proxy.",
    "**L'archivio OpenCUP completo (3,4 GB) non si tiene**: si tengono i conteggi nazionali dei CUP "
    "nati per mese (6 KB) e, dove servono, gli estratti. È una fonte «a richiesta».",
]


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def carica(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8")) if percorso.exists() else None


def famiglia_di(chiave: str) -> str:
    return "anac_cig_*" if chiave.startswith("anac_cig_") else chiave


def mese_piu_recente() -> str:
    mesi = sorted(p.name for p in CFG.istantanee.iterdir()
                  if p.is_dir() and re.match(r"\d{4}-\d{2}$", p.name)) if CFG.istantanee.exists() else []
    return mesi[-1] if mesi else date.today().strftime("%Y-%m")


def freschezza(sent: dict, famiglia: str, sintesi: dict) -> str:
    """Che cosa dice la sentinella sull'aggiornamento della fonte, se la sorvegliamo."""
    if famiglia == "anac_cig_*":
        return "ultimo mese presente: **%s**" % (sent.get("anac_cig", {}).get("ultimo_mese") or "n.d.")
    if famiglia == "anac_aggiudicazioni":
        versioni = sent.get("anac_aggiudicazioni", {}).get("versioni") or []
        return "ultima versione pubblicata: **%s**" % (versioni[-1] if versioni else "n.d.")
    if famiglia.startswith("italia_domani"):
        usate = (sintesi or {}).get("fonti_usate", {})
        file_data = usate.get("italia_domani_osservazione_file")
        pagina = usate.get("italia_domani_osservazione_pagina")
        if file_data:
            return "estrazione del file: **%s**%s" % (
                file_data, " (la pagina dichiara %s)" % pagina if pagina and str(pagina) != str(file_data) else "")
        osservazioni = sent.get("italia_domani_pagamenti", {}).get("osservazioni") or []
        return "osservazione dichiarata: **%s**" % (osservazioni[0] if osservazioni else "n.d.")
    return "—"


PERCHE_NON_SI_TIENE = {
    "opencup_complessivo": ("archivio OpenCUP completo: 12,2 milioni di CUP × 91 colonne",
                            "3,4 GB — in locale restano i conteggi nazionali dei CUP nati per mese (6 KB)"),
    "ispra_pai": ("mosaicatura ISPRA della pericolosità da frana (PAI)",
                  "0,75 GB — serve solo per il controllo geometrico delle frane"),
}


def main() -> int:
    ap = argparse.ArgumentParser(description="Genera la mappa delle fonti dal catalogo.")
    ap.add_argument("--mese", default=mese_piu_recente())
    ap.add_argument("--senza-perimetri", action="store_true",
                    help="non cita i file dei perimetri (per la copia pubblica)")
    ap.add_argument("--uscita", default=str(USCITA))
    args = ap.parse_args()

    manifest = carica(CFG.manifest) or {}
    file_catalogo = manifest.get("file", {})
    sent = carica(CFG.istantanee / args.mese / "sentinelle.json") or {}
    sintesi = carica(CFG.istantanee / args.mese / "sintesi.json") or {}

    gruppi = defaultdict(list)
    for chiave, voce in file_catalogo.items():
        gruppi[famiglia_di(chiave)].append((chiave, voce))

    righe = []
    righe.append("# Mappa delle fonti")
    righe.append("")
    righe.append("*Pagina generata il %s da `manifest.json` con `mappa_fonti.py`: i numeri, gli "
                 "indirizzi, le date e le impronte vengono dal catalogo, non si scrivono a mano.*"
                 % date.today().strftime("%d/%m/%Y"))
    righe.append("")
    righe.append("Che cosa usa il monitoraggio CUP, da dove viene, a che domanda risponde e quanto è "
                 "fresco. Le fonti sono tutte pubbliche; per ognuna c'è la licenza. Il catalogo "
                 "completo — con impronta sha256 di ogni file — è `manifest.json`, e si verifica con "
                 "`python scarica_tutte.py --verifica`.")
    righe.append("")
    righe.append("## Le fonti in locale (%d file, %.1f GB)"
                 % (len(file_catalogo), sum(v.get("byte", 0) for v in file_catalogo.values()) / 1e9))
    righe.append("")
    righe.append("| fonte | che cosa ci si prende | a che domanda risponde | file | peso | licenza | cadenza | scaricati il | freschezza |")
    righe.append("|---|---|---|---|---|---|---|---|---|")

    def ordine(chiave):
        return (0 if chiave.startswith("anac_cig_") else 1, chiave)

    for famiglia in sorted(gruppi, key=ordine):
        voci = gruppi[famiglia]
        nome, che_cosa, domanda = FAMIGLIE.get(famiglia, (famiglia, "—", "—"))
        byte = sum(v.get("byte", 0) for _, v in voci)
        licenze = sorted({v.get("licenza", "—") for _, v in voci})
        cadenze = sorted({v.get("cadenza", "—") for _, v in voci})
        date_dl = sorted({v.get("scaricato_il", "—") for _, v in voci})
        quando = date_dl[0] if len(date_dl) == 1 else "%s → %s" % (date_dl[0], date_dl[-1])
        righe.append("| **%s** | %s | %s | %d | %s MB | %s | %s | %s | %s |"
                     % (nome, che_cosa, domanda, len(voci), it(byte / 1e6, 1),
                        ", ".join(licenze), ", ".join(cadenze), quando,
                        freschezza(sent, famiglia, sintesi)))
    righe.append("")

    a_richiesta = manifest.get("a_richiesta") or {}
    if a_richiesta:
        righe.append("## Fonti a richiesta: non si tengono in locale")
        righe.append("")
        righe.append("| fonte | che cos'è | perché non si tiene | peso | licenza |")
        righe.append("|---|---|---|---|---|")
        for chiave, v in a_richiesta.items():
            byte = v.get("byte") or 0
            descrizione, perche = PERCHE_NON_SI_TIENE.get(chiave, ((v.get("nota") or "—"), "si riscarica quando serve"))
            righe.append("| **%s** | %s | %s | %s GB | %s |"
                         % (chiave, descrizione, perche, it(byte / 1e9, 2), v.get("licenza", "—")))
        righe.append("")
        righe.append("Si riscaricano quando servono: l'indirizzo e l'impronta stanno nel catalogo. "
                     "La sentinella controlla se sono cambiate senza scaricarle.")
        righe.append("")

    righe.append("## Roba nostra: i file derivati")
    righe.append("")
    righe.append("| file | che cos'è | come nasce | a che domanda risponde |")
    righe.append("|---|---|---|---|")
    for nome, che_cosa, come, domanda in DERIVATI:
        # i file dei perimetri si citano solo se ci sono (in un repository senza perimetri no)
        if nome.startswith(("perimetri/", "cup_generati_perimetri")) and (args.senza_perimetri
                                              or not (CFG.perimetri.exists() and list(CFG.perimetri.glob("*.csv")))):
            continue
        righe.append("| `%s` | %s | %s | %s |" % (nome, che_cosa, come, domanda))
    righe.append("")

    righe.append("## Limiti noti e trappole")
    righe.append("")
    for riga in LIMITI:
        righe.append("- %s" % riga)
    righe.append("")
    righe.append("---")
    righe.append("")
    righe.append("*Le licenze sono quelle dichiarate dai titolari: ANAC CC BY 4.0; Italia Domani "
                 "CC BY 4.0; ISTAT CC BY 3.0 IT; OpenCUP CC BY. I dati restano dei titolari; qui "
                 "si tiene solo quello che serve a rifare i conti.*")

    uscita = Path(args.uscita)
    uscita.write_text("\n".join(righe) + "\n", encoding="utf-8")
    print("mappa delle fonti: %s (%d famiglie, %d file)"
          % (uscita, len(gruppi), len(file_catalogo)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
