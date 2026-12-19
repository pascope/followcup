#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""Validatore semantico dei dati demo di FollowCUP.

Non controlla solo che i JSON siano leggibili: controlla che dicano cose coerenti.
Nasce da una revisione esterna (dicembre 2026) che aveva trovato, in un caso demo,
il segnale «nessun pagamento registrato finora» accanto a 21 milioni di pagamenti.

Controlli, per ogni caso in `demo-data/`:
  A. il CUP ha il formato giusto (15 caratteri);
  B. il verdetto è coerente con i livelli dei suoi segnali;
  C. nessun segnale contraddice il dato che cita (pagamenti, presenze, importi);
  D. ogni fonte presente porta la sua attribuzione (titolare, dataset, licenza);
  E. dove il comune c'è, IdroGEO non dice «nessun comune»;
  F. i numeri nei testi sono in formato italiano (niente 1,234,567);
  G. il dossier .txt contiene lo stesso verdetto e gli stessi segnali del JSON.

Uso: python valida_demo.py [cartella_demo]
"""
import json
import re
import sys
from pathlib import Path

RADICE = Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).parent / "demo-data"
CUP_RX = re.compile(r"^[A-Z][0-9]{2}[A-Z][0-9A-Z]{11}$")
NUMERO_INGLESE = re.compile(r"\d{1,3}(,\d{3})+")

errori: list[str] = []
avvisi: list[str] = []


def errore(dove: str, msg: str) -> None:
    errori.append(f"{dove}: {msg}")


def leggi_json(percorso: Path):
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except Exception as e:  # noqa: BLE001
        errore(percorso.name, f"JSON non leggibile ({e})")
        return None


def controlla_caso(cartella: Path) -> None:
    cup = cartella.name
    if not CUP_RX.match(cup):
        errore(cup, "il nome della cartella non è un CUP valido (15 caratteri)")
    for nome in ("watchdog.json", "dossier.txt", "dossier.pdf", "dossier.docx"):
        if not (cartella / nome).is_file():
            errore(cup, f"manca {nome}")
    if errori:
        return

    d = leggi_json(cartella / "watchdog.json")
    if d is None:
        return
    fonti = d.get("fonti") or {}
    segnali = d.get("segnali") or []
    verdetto = d.get("verdetto") or {}
    livelli = [s.get("livello") for s in segnali]

    # B. verdetto coerente con i segnali
    livello = verdetto.get("livello")
    if livello == "ok" and not (segnali and all(l == "ok" for l in livelli)):
        errore(cup, f"verdetto «ok» ma segnali {livelli}")
    if livello == "attenzione" and "attenzione" not in livelli and "verifica" not in livelli:
        errore(cup, "verdetto «attenzione» senza alcun segnale di attenzione")
    if livello == "parziale" and segnali:
        errore(cup, f"verdetto «parziale» con {len(segnali)} segnali")
    if verdetto.get("segnali") != len(segnali):
        errore(cup, f"verdetto.segnali={verdetto.get('segnali')} ma i segnali sono {len(segnali)}")

    # C. nessun segnale contraddice i dati
    oc = fonti.get("opencoesione") or {}
    pagamenti = oc.get("pagamenti_euro") or 0
    for s in segnali:
        testo = (s.get("label") or "").lower()
        if "nessun pagamento registrato" in testo and pagamenti > 0:
            errore(cup, f"segnale «nessun pagamento» ma OpenCoesione riporta {pagamenti} € pagati")
        if "pagamenti effettivi" in testo and oc.get("stato") == "ok" and pagamenti <= 0:
            errore(cup, "segnale di pagamenti effettivi ma pagamenti_euro è vuoto")
        if "monitorato_mop" == s.get("codice") and (fonti.get("mop") or {}).get("stato") != "ok":
            errore(cup, "segnale «monitorato MOP» ma la fonte MOP non è disponibile")
        if s.get("codice") == "monitorato_silos" and (fonti.get("silos") or {}).get("stato") != "ok":
            errore(cup, "segnale SILOS ma la fonte SILOS non è disponibile")

    # C-bis. «concordano» non può convivere con uno scarto oltre il 20%
    for s in segnali:
        if s.get("codice") == "importi_coerenti_fonti":
            importi = [float(x) for x in re.findall(r"([\d.]+) €", s.get("label") or "")
                       for x in [x.replace(".", "")]]
            if len(importi) >= 2 and min(importi) > 0 and max(importi) / min(importi) > 1.20:
                errore(cup, "segnale di importi concordanti con scarto oltre il 20%")

    # D. attribuzione delle fonti presenti
    for nome, f in fonti.items():
        if not isinstance(f, dict) or f.get("stato") != "ok":
            continue
        if nome in ("localizzazione", "idrogeo", "opencup"):
            continue    # portano una o più fonti annidate, controllate sotto
        attrib = f.get("fonte") or {}
        if not attrib.get("titolare"):
            errore(cup, f"fonte {nome} senza titolare")
        if not (attrib.get("dataset") or attrib.get("endpoint") or attrib.get("url")):
            errore(cup, f"fonte {nome} senza dataset né url")
    for nome in ("localizzazione", "idrogeo", "opencup"):
        f = fonti.get(nome) or {}
        if f.get("stato") != "ok":
            continue
        attrib = f.get("fonte") or f.get("fonte_pir") or {}
        if not attrib.get("titolare"):
            errore(cup, f"fonte {nome} senza titolare")

    # E. IdroGEO non può dire «nessun comune» se la localizzazione ne ha uno
    idro = fonti.get("idrogeo") or {}
    loc = fonti.get("localizzazione") or {}
    if idro.get("stato") == "non_disponibile":
        nota = (idro.get("nota") or "").lower()
        if "nessun comune" in nota and loc.get("stato") == "ok" and loc.get("comune"):
            errore(cup, f"IdroGEO dice «nessun comune» ma la localizzazione dà {loc['comune']}")

    # F. formato dei numeri nei testi
    for s in segnali:
        if NUMERO_INGLESE.search(s.get("label") or ""):
            errore(cup, f"numero in formato inglese nel segnale: {s.get('label')[:60]}")

    # date
    if not d.get("analisi_generata_il"):
        avvisi.append(f"{cup}: manca analisi_generata_il")

    # G. il dossier .txt dice le stesse cose del JSON
    txt = (cartella / "dossier.txt").read_text(encoding="utf-8", errors="ignore")
    if verdetto.get("label") and verdetto["label"] not in txt:
        errore(cup, "il dossier .txt non riporta l'etichetta del verdetto")
    for s in segnali:
        etichetta = (s.get("label") or "")[:60]
        if etichetta and etichetta not in txt.replace("€", "€"):
            errore(cup, f"segnale assente nel dossier .txt: {etichetta[:50]}")


def main() -> int:
    if not RADICE.is_dir():
        print(f"cartella demo non trovata: {RADICE}")
        return 2
    indice = leggi_json(RADICE / "indice.json") or []
    casi = sorted(p for p in RADICE.iterdir() if p.is_dir())
    for c in casi:
        controlla_caso(c)
    elencati = {v.get("cup") for v in indice if isinstance(v, dict)}
    for c in casi:
        if c.name not in elencati:
            errore("indice.json", f"{c.name} ha una cartella ma non è nell'indice")
    for cup in elencati:
        if not (RADICE / str(cup)).is_dir():
            errore("indice.json", f"{cup} è nell'indice ma non ha la cartella")

    print(f"Casi controllati: {len(casi)}")
    for a in avvisi:
        print("  avviso:", a)
    if errori:
        print(f"\n{len(errori)} errori:")
        for e in errori:
            print("  -", e)
        return 1
    print("Validazione semantica superata: nessuna contraddizione fra segnali, dati e dossier.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
