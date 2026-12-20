# -*- coding: utf-8 -*-
"""I controlli che il ciclo mensile fa sui propri numeri prima di pubblicare il bollettino.

Ogni controllo risponde a una domanda sola e restituisce uno dei tre livelli:

    ok          il numero tiene
    attenzione  c'è qualcosa da guardare, ma il dato si può pubblicare
    rosso       il dato non si pubblica: il bollettino si ferma

I controlli nascono dagli errori veri di questi mesi: l'importo dei lotti aggiudicati che in
realtà era la base d'asta, la quota pagata stampata in milioni, i mesi ANAC mancanti, il file
di Italia Domani più fresco della pagina che lo descrive. Se un controllo non serve più, si
toglie; se ne manca uno, si aggiunge qui e non altrove.

Uso da riga di comando (per una verifica a mano):

    python validatori.py --mese 2026-12
    python validatori.py --impronte      # verifica anche gli sha256 del manifest (lento)
"""
import argparse
import hashlib
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
FONTI = CFG.fonti
ISTANTANEE = CFG.istantanee
BOLLETTINI = CFG.bollettini
MANIFEST = CFG.manifest
SENTINELLE = CFG.sentinelle

MISURE = ["medie_opere", "rigenerazione_urbana", "pui"]
NOMI = {"medie_opere": "Medie opere (comma 139)", "rigenerazione_urbana": "Rigenerazione urbana",
        "pui": "Piani Urbani Integrati"}
CAMPI_ATTESI = ["cup", "importo_assegnato", "cig", "gare", "gare_aggiudicate",
                "base_asta_lotti_aggiudicati", "cig_con_aggiudicazione", "aggiudicato",
                "cig_con_sal", "sal", "sal_in_ritardo", "certificato_pagamento",
                "pagato_pnrr", "finanziamento_pnrr", "cup_con_pagamenti"]
CAMPI_CONTA = ["cup", "cig", "gare", "gare_aggiudicate", "cig_con_aggiudicazione",
               "cig_con_sal", "sal", "sal_in_ritardo", "cup_con_pagamenti"]

OK, ATTENZIONE, ROSSO = "ok", "attenzione", "rosso"


def voce(nome: str, livello: str, dettaglio: str) -> dict:
    return {"nome": nome, "livello": livello, "dettaglio": dettaglio}


def leggi_json(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8")) if percorso.exists() else None


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def migliore(livelli):
    """Il livello complessivo di un gruppo di controlli: vince il peggiore."""
    if ROSSO in livelli:
        return ROSSO
    if ATTENZIONE in livelli:
        return ATTENZIONE
    return OK


# --------------------------------------------------------------------------- fonti
def controlla_fonti(mese: str, impronte: bool = False) -> list:
    esiti = []

    manifest = leggi_json(MANIFEST) or {}
    voci = manifest.get("file", {})
    mancanti, byte_sbagliati, impronte_sbagliate = [], [], []
    for chiave, v in voci.items():
        percorso = PIPE / (v.get("file") or "")
        if not v.get("file") or not percorso.exists():
            mancanti.append(chiave)
            continue
        if v.get("byte") and percorso.stat().st_size != int(v["byte"]):
            byte_sbagliati.append(chiave)
            continue                       # se la dimensione non torna, l'impronta non serve
        if impronte and v.get("sha256"):
            h = hashlib.sha256()
            with open(percorso, "rb") as fh:
                for blocco in iter(lambda: fh.read(4 << 20), b""):
                    h.update(blocco)
            if h.hexdigest() != v["sha256"]:
                impronte_sbagliate.append(chiave)

    esiti.append(voce("manifest_file_presenti",
                      ROSSO if mancanti else OK,
                      ("mancano %d file del catalogo: %s" % (len(mancanti), ", ".join(mancanti[:4])))
                      if mancanti else "%d file del catalogo presenti" % len(voci)))
    esiti.append(voce("manifest_dimensioni",
                      ROSSO if byte_sbagliati else OK,
                      ("dimensione diversa da quella dichiarata: %s" % ", ".join(byte_sbagliati[:4]))
                      if byte_sbagliati else "le dimensioni dichiarate tornano"))
    if impronte:
        esiti.append(voce("manifest_impronte",
                          ROSSO if impronte_sbagliate else OK,
                          ("sha256 diverso: %s" % ", ".join(impronte_sbagliate[:4]))
                          if impronte_sbagliate else "gli sha256 del catalogo tornano"))

    sent = leggi_json(ISTANTANEE / mese / "sentinelle.json")
    if not sent:
        esiti.append(voce("sentinelle_esito", ATTENZIONE,
                          "nessun esito di sentinella per %s: lancia --sentinelle" % mese))
    else:
        con_errori = [k for k, v in sent.items() if v.get("errori")]
        in_manutenzione = [k for k, v in sent.items() if v.get("manutenzione")]
        if con_errori:
            esiti.append(voce("sentinelle_esito", ATTENZIONE,
                              "%d sentinelle non hanno risposto: %s"
                              % (len(con_errori), ", ".join(con_errori[:4]))))
        elif in_manutenzione:
            esiti.append(voce("sentinelle_esito", ATTENZIONE,
                              "%d sentinelle hanno risposto (%s in manutenzione: %s)"
                              % (len(sent), len(in_manutenzione), ", ".join(in_manutenzione[:3]))))
        else:
            esiti.append(voce("sentinelle_esito", OK,
                              "%d sentinelle hanno risposto" % len(sent)))

        # freschezza dei file ANAC dei CIG: sono la fonte dei conteggi mensili
        ultimo = sent.get("anac_cig", {}).get("ultimo_mese")
        if ultimo:
            aa, mm = (int(x) for x in ultimo.split("_"))
            am, amm = (int(x) for x in mese.split("-"))
            distanza = (am - aa) * 12 + (amm - mm)
            livello = OK if distanza <= 2 else (ATTENZIONE if distanza <= 4 else ROSSO)
            esiti.append(voce("anac_cig_freschezza", livello,
                              "ultimo file ANAC dei CIG: %s (%d mesi prima di %s)"
                              % (ultimo, distanza, mese)))

    return esiti


def controlla_date_osservazione(mese: str) -> list:
    """La data dei pagamenti: quella scritta dentro il file, e quella che dichiara la pagina."""
    sintesi = leggi_json(ISTANTANEE / mese / "sintesi.json")
    if not sintesi:
        return []
    f = sintesi.get("fonti_usate", {})
    file_data, pagina_data = f.get("italia_domani_osservazione_file"), f.get("italia_domani_osservazione_pagina")
    problema, livello = "", OK
    if not file_data:
        problema, livello = "il file dei pagamenti non dichiara la data di estrazione", ROSSO
    else:
        try:
            g, m, a = (int(x) for x in str(file_data).split("/"))
            am, amm = (int(x) for x in mese.split("-"))
            mesi_eta = (am - a) * 12 + (amm - m)
            if mesi_eta > 12:
                problema = "pagamenti fermi a %s: %d mesi prima di %s" % (file_data, mesi_eta, mese)
                livello = ATTENZIONE
        except (ValueError, TypeError):
            problema, livello = "data di estrazione illeggibile: %r" % file_data, ATTENZIONE
    if pagina_data and file_data and str(pagina_data).replace("/", " ").split()[0] != str(file_data):
        nota = "la pagina del catalogo dichiara %s, il file scaricato dichiara %s" % (pagina_data, file_data)
        problema = (problema + "; " if problema else "") + nota
        livello = ATTENZIONE if livello == OK else livello
    return [voce("pagamenti_data_osservazione", livello,
                 problema or "pagamenti con estrazione %s" % file_data)]


# --------------------------------------------------------------------------- istantanea
def controlla_istantanea(mese: str) -> list:
    esiti = []
    sintesi = leggi_json(ISTANTANEE / mese / "sintesi.json")
    if not sintesi:
        return [voce("istantanea_presente", ROSSO, "manca istantanee/%s/sintesi.json" % mese)]
    misure = sintesi.get("misure", {})

    # 1. tutti i campi ci sono e nessuno è vuoto
    buchi = []
    for etichetta in MISURE:
        d = misure.get(etichetta)
        if not d:
            buchi.append("%s assente" % etichetta)
            continue
        for campo in CAMPI_ATTESI:
            if d.get(campo) is None:
                buchi.append("%s.%s" % (etichetta, campo))
    esiti.append(voce("istantanea_completa",
                      ROSSO if buchi else OK,
                      ("campi mancanti: %s" % ", ".join(buchi[:6])) if buchi
                      else "tutte e tre le misure con %d campi" % len(CAMPI_ATTESI)))

    # 2. la quota pagata deve tornare dal rapporto fra pagato e finanziamento
    scarti = []
    for etichetta in MISURE:
        d = misure.get(etichetta) or {}
        fin, pag, quota = d.get("finanziamento_pnrr"), d.get("pagato_pnrr"), d.get("quota_pagata")
        if fin and pag is not None:
            atteso = round(100 * pag / fin, 1)
            if quota is None or abs(atteso - quota) > 0.2:
                scarti.append("%s: dichiarata %s, ricalcolata %s" % (NOMI[etichetta], quota, atteso))
        elif quota:
            scarti.append("%s: quota %s senza finanziamento" % (NOMI[etichetta], quota))
    esiti.append(voce("quota_pagata_ricalcolata",
                      ROSSO if scarti else OK,
                      "; ".join(scarti) if scarti else "le quote tornano da pagato/finanziamento"))

    # 3. gerarchie fra i conteggi
    rotte = []
    for etichetta in MISURE:
        d = misure.get(etichetta) or {}

        def n(campo):
            return d.get(campo) or 0      # un campo vuoto non deve far saltare il controllo

        if n("gare_aggiudicate") > n("gare"):
            rotte.append("%s: gare aggiudicate %s > gare %s" % (NOMI[etichetta], it(n("gare_aggiudicate")), it(n("gare"))))
        if n("gare") > n("cig"):
            rotte.append("%s: gare %s > CIG %s" % (NOMI[etichetta], it(n("gare")), it(n("cig"))))
        if n("cig_con_aggiudicazione") > n("cig"):
            rotte.append("%s: CIG con aggiudicazione %s > CIG %s" % (NOMI[etichetta], it(n("cig_con_aggiudicazione")), it(n("cig"))))
        if n("cig_con_sal") > n("cig"):
            rotte.append("%s: CIG con SAL %s > CIG %s" % (NOMI[etichetta], it(n("cig_con_sal")), it(n("cig"))))
        if n("sal") < n("cig_con_sal"):
            rotte.append("%s: SAL %s < contratti con SAL %s" % (NOMI[etichetta], it(n("sal")), it(n("cig_con_sal"))))
        if n("sal_in_ritardo") > n("sal"):
            rotte.append("%s: SAL in ritardo %s > SAL %s" % (NOMI[etichetta], it(n("sal_in_ritardo")), it(n("sal"))))
        if n("cup_con_pagamenti") > n("cup"):
            rotte.append("%s: CUP con pagamenti %s > CUP %s" % (NOMI[etichetta], it(n("cup_con_pagamenti")), it(n("cup"))))
    esiti.append(voce("conteggi_coerenti", ROSSO if rotte else OK,
                      "; ".join(rotte[:5]) if rotte else "le gerarchie fra i conteggi tengono"))

    # 4. gli importi: la base d'asta dei lotti aggiudicati e l'importo aggiudicato sono due cose
    #    diverse (li separa il ribasso). Se coincidono, stiamo leggendo due volte la stessa fonte:
    #    è l'errore corretto il 4 novembre 2026.
    sospetti, note = [], []
    for etichetta in MISURE:
        d = misure.get(etichetta) or {}
        base, agg = d.get("base_asta_lotti_aggiudicati") or 0.0, d.get("aggiudicato") or 0.0
        assegnato = d.get("importo_assegnato") or 0.0
        if base <= 0 and agg <= 0:
            continue
        if agg <= 0:
            note.append("%s: nessun importo di aggiudicazione" % NOMI[etichetta])
            continue
        if abs(agg - base) < 1.0:
            sospetti.append("%s: base d'asta e aggiudicato coincidono (%s)" % (NOMI[etichetta], milioni(agg)))
        elif agg > base * 1.05:
            sospetti.append("%s: aggiudicato %s sopra la base d'asta %s" % (NOMI[etichetta], milioni(agg), milioni(base)))
        if assegnato and base > assegnato * 1.5:
            note.append("%s: base d'asta dei lotti (%s) oltre una volta e mezzo l'assegnato (%s)"
                        % (NOMI[etichetta], milioni(base), milioni(assegnato)))
    esiti.append(voce("importi_plausibili",
                      ROSSO if sospetti else (ATTENZIONE if note else OK),
                      "; ".join(sospetti + note) if (sospetti or note)
                      else "aggiudicato sotto la base d'asta e base d'asta in scala con l'assegnato"))

    # 5. il perimetro non può muoversi molto da un mese all'altro
    precedente_nome = None
    altri = sorted(p.name for p in ISTANTANEE.iterdir() if p.is_dir() and re.match(r"\d{4}-\d{2}$", p.name))
    prima_di = [m for m in altri if m < mese]
    if prima_di:
        precedente_nome = prima_di[-1]
    precedente = leggi_json(ISTANTANEE / precedente_nome / "sintesi.json") if precedente_nome else None
    if precedente:
        scarti = []
        for etichetta in MISURE:
            a = (precedente.get("misure", {}).get(etichetta) or {}).get("cup") or 0
            b = (misure.get(etichetta) or {}).get("cup") or 0
            if a and abs(b - a) / a * 100 > 3:
                scarti.append("%s: %s → %s" % (NOMI[etichetta], it(a), it(b)))
        esiti.append(voce("perimetro_stabile",
                          ROSSO if scarti else OK,
                          ("il perimetro si è mosso molto rispetto a %s: %s" % (precedente_nome, "; ".join(scarti)))
                          if scarti else "perimetro invariato rispetto a %s" % precedente_nome))
    else:
        esiti.append(voce("perimetro_stabile", OK, "prima istantanea: non c'è un mese con cui confrontare"))
    return esiti


# --------------------------------------------------------------------------- flussi
def controlla_flussi(mese: str) -> list:
    flussi = leggi_json(ISTANTANEE / mese / "flussi.json")
    if not flussi:
        return [voce("flussi_presenti", ATTENZIONE, "nessun flusso per %s: lancia flussi.py" % mese)]
    esiti = []
    f = flussi.get("flussi", {})
    finestra = flussi.get("finestra", [])

    # 1. i mesi sono in fila e finiscono col mese dell'istantanea
    attesi = []
    if finestra:
        a, m = (int(x) for x in finestra[0].split("-"))
        ultimo_a, ultimo_m = (int(x) for x in finestra[-1].split("-"))
        while (a, m) <= (ultimo_a, ultimo_m):
            attesi.append("%04d-%02d" % (a, m))
            m += 1
            if m == 13:
                a, m = a + 1, 1
    buchi = [m for m in attesi if m not in finestra]
    esiti.append(voce("flussi_mesi_contigui",
                      ROSSO if buchi else (ATTENZIONE if finestra and finestra[-1] != mese else OK),
                      ("mancano i mesi %s" % ", ".join(buchi[:6])) if buchi
                      else ("la serie finisce a %s invece che a %s" % (finestra[-1], mese)
                            if finestra and finestra[-1] != mese else
                            "%d mesi in fila, da %s a %s" % (len(finestra), finestra[0], finestra[-1]))))

    # 2. ogni mese prima dell'ultimo deve avere i suoi CUP e i suoi CIG
    scarni = []
    for m in finestra[:-1]:
        if not (f.get("cup_generati", {}).get(m) or 0):
            scarni.append("%s: nessun CUP generato" % m)
        if not (f.get("cig", {}).get(m) or 0):
            scarni.append("%s: nessun CIG pubblicato" % m)
    esiti.append(voce("flussi_mesi_pieni",
                      ROSSO if scarni else OK,
                      ("mesi senza dati: %s" % "; ".join(scarni[:4])) if scarni
                      else "tutti i mesi chiusi hanno CUP e CIG"))

    # 3. i CUP dei nostri perimetri non possono superare quelli nazionali
    rotte = []
    for m in finestra:
        naz = f.get("cup_generati", {}).get(m) or 0
        nostro = f.get("cup_generati_perimetri", {}).get(m) or 0
        if nostro > naz:
            rotte.append("%s: %s nei perimetri su %s in Italia" % (m, it(nostro), it(naz)))
    esiti.append(voce("flussi_coerenza_perimetri",
                      ROSSO if rotte else OK,
                      "; ".join(rotte[:4]) if rotte else "i CUP dei perimetri stanno dentro il totale nazionale"))

    # 4. se non ci sono aggiudicazioni non ci può essere importo
    rotte = []
    for m in finestra:
        n = f.get("gare_aggiudicate", {}).get(m) or 0
        imp = f.get("importo_aggiudicato", {}).get(m) or 0.0
        if n == 0 and imp > 0:
            rotte.append("%s: %s di importo senza aggiudicazioni" % (m, milioni(imp)))
    esiti.append(voce("flussi_importi_coerenti",
                      ROSSO if rotte else OK,
                      "; ".join(rotte[:4]) if rotte else "gli importi seguono le aggiudicazioni"))

    # 5. i CUP generati devono essere CUP, non righe: la somma dei mesi deve dare il totale dei
    #    CUP distinti scritto nel file dei conteggi. È l'errore del 19/12/2026 (i numeri del 2026
    #    erano gonfiati di quasi il doppio perché si contavano le righe dell'archivio OpenCUP).
    percorsi = [FONTI / "opencup" / "cup_generati_nazionali.json",
                PIPE / "cup_generati_nazionali.json"]
    percorso = next((p for p in percorsi if p.exists()), percorsi[0])
    conteggi = leggi_json(percorso)
    if not conteggi:
        esiti.append(voce("cup_generati_coerenti", ATTENZIONE,
                          "non c'è il file dei conteggi OpenCUP: %s" % percorso))
    else:
        somma = sum((conteggi.get("mesi") or {}).values())
        dichiarati = conteggi.get("cup_distinti") or 0
        if dichiarati and somma != dichiarati:
            esiti.append(voce("cup_generati_coerenti", ROSSO,
                              "la somma dei mesi (%s) non torna con i CUP distinti dichiarati (%s): "
                              "indizio che si stanno contando le righe invece dei CUP"
                              % (it(somma), it(dichiarati))))
        else:
            esiti.append(voce("cup_generati_coerenti", OK,
                              "%d mesi, somma %s = CUP distinti %s"
                              % (len(conteggi.get("mesi") or {}), it(somma), it(dichiarati))))
    return esiti


# --------------------------------------------------------------------------- segnali e aste
def controlla_pipeline(mese: str) -> list:
    """I controlli sulle pipeline nuove: segnali incrociati, aste, mappa delle fonti, indice."""
    esiti = []

    # --- segnali incrociati
    segnali = leggi_json(ISTANTANEE / mese / "segnali.json")
    if not segnali:
        esiti.append(voce("segnali_presenti", ATTENZIONE,
                          "nessun segnale per %s: lancia segnali.py" % mese))
    else:
        rotte = []
        for etichetta in MISURE:
            m = segnali.get("misure", {}).get(etichetta) or {}
            cup = m.get("cup") or 0
            if not cup:
                rotte.append("%s: nessun CUP" % NOMI[etichetta])
                continue
            for campo in ("senza_gara", "gara_senza_esito", "sal_senza_pagamenti"):
                quanti = (m.get(campo) or {}).get("cup") or 0
                if quanti > cup:
                    rotte.append("%s: %s %s > CUP %s" % (NOMI[etichetta], campo, it(quanti), it(cup)))
            if ((m.get("senza_gara") or {}).get("cup") or 0) + ((m.get("gara_senza_esito") or {}).get("cup") or 0) > cup:
                rotte.append("%s: senza gara + gara senza esito superano i CUP" % NOMI[etichetta])
            agg = m.get("aggiudicato_senza_sal") or {}
            if (agg.get("cig") or 0) > (agg.get("cig_aggiudicati") or 0):
                rotte.append("%s: CIG senza SAL %s > CIG aggiudicati %s"
                             % (NOMI[etichetta], it(agg.get("cig")), it(agg.get("cig_aggiudicati"))))
            costo = m.get("costo_diverso") or {}
            if (costo.get("cup") or 0) > (costo.get("confrontabili") or 0):
                rotte.append("%s: scostamenti %s > confrontabili %s"
                             % (NOMI[etichetta], it(costo.get("cup")), it(costo.get("confrontabili"))))
        esiti.append(voce("segnali_coerenti", ROSSO if rotte else OK,
                          "; ".join(rotte[:4]) if rotte else
                          "i segnali stanno dentro i perimetri: nessuna somma impossibile"))

    # --- aste
    aste = leggi_json(ISTANTANEE / mese / "aste.json")
    if not aste:
        esiti.append(voce("aste_presenti", ATTENZIONE, "nessuna asta per %s: lancia aste.py" % mese))
    else:
        rotte = []
        for etichetta in MISURE:
            m = aste.get("misure", {}).get(etichetta) or {}
            cig, coppie = m.get("cig") or 0, m.get("coppie") or 0
            if coppie > cig:
                rotte.append("%s: coppie %s > CIG %s" % (NOMI[etichetta], it(coppie), it(cig)))
            if coppie and not (m.get("base_asta") or 0):
                rotte.append("%s: coppie senza base d'asta" % NOMI[etichetta])
            ribasso = m.get("ribasso_medio")
            if ribasso is not None and (ribasso > 100 or ribasso < -50):
                rotte.append("%s: ribasso medio fuori scala (%s%%)" % (NOMI[etichetta], it(ribasso, 1)))
            if not m.get("serie_mensile"):
                rotte.append("%s: serie mensile vuota" % NOMI[etichetta])
        esiti.append(voce("aste_coerenti", ROSSO if rotte else OK,
                          "; ".join(rotte[:4]) if rotte else
                          "coppie dentro i CIG, ribassi in scala, serie mensile presente"))

    # --- mappa delle fonti
    mappa = PIPE / "MAPPA_FONTI.md"
    manifest = leggi_json(MANIFEST) or {}
    if not mappa.exists():
        esiti.append(voce("mappa_fonti_allineata", ATTENZIONE,
                          "manca MAPPA_FONTI.md: lancia mappa_fonti.py"))
    else:
        testo = mappa.read_text(encoding="utf-8")
        trovato = re.search(r"\((\d+) file,", testo)
        dichiarati = len(manifest.get("file", {}))
        if trovato and int(trovato.group(1)) != dichiarati:
            esiti.append(voce("mappa_fonti_allineata", ATTENZIONE,
                              "la mappa dice %s file, il catalogo ne ha %d: rilancia mappa_fonti.py"
                              % (trovato.group(1), dichiarati)))
        else:
            esiti.append(voce("mappa_fonti_allineata", OK,
                              "la mappa cita %s file come il catalogo" % (dichiarati or "n.d.")))

    # --- pagina di metodo dell'indice pubblico
    pagina = PIPE / "INDICE_CUP_CIG.md"
    if pagina.exists():
        testo = pagina.read_text(encoding="utf-8")
        impronte = re.findall(r"\b[0-9a-f]{64}\b", testo)
        esiti.append(voce("indice_pagina_metodo", OK if impronte else ROSSO,
                          "la pagina dichiara l'impronta del file" if impronte
                          else "la pagina dell'indice non riporta l'impronta sha256 del file"))
    return esiti


# --------------------------------------------------------------------------- pipeline generiche
# Le cinque pipeline che non dipendono dalle misure del Ministero: stato delle fonti, qualità del
# dato, PNRR per missione, appalti per comune, aggiudicatari. I loro file possono non esserci
# (in un repository dove non sono ancora girate): in quel caso si dice «attenzione», non «rosso».
def controlla_generiche(mese: str) -> list:
    esiti = []

    qualita = leggi_json(ISTANTANEE / mese / "qualita_anac.json")
    if qualita:
        rotte = []
        for m in qualita.get("mesi", []):
            distinti = m.get("cig_distinti") or 0
            for campo in ("senza_luogo", "senza_importo", "data_illeggibile", "con_esito",
                          "gia_visti_altrove"):
                if (m.get(campo) or 0) > distinti:
                    rotte.append("%s: %s (%s) oltre i CIG distinti (%s)"
                                 % (m.get("mese"), campo, it(m.get(campo)), it(distinti)))
            if distinti and (m.get("righe") or 0) < distinti:
                rotte.append("%s: più CIG distinti (%s) che righe (%s)"
                             % (m.get("mese"), it(distinti), it(m.get("righe"))))
        esiti.append(voce("qualita_anac_coerente", ROSSO if rotte else OK,
                          "; ".join(rotte[:4]) if rotte else
                          "le quote stanno dentro i CIG distinti di ogni mese"))

    pnrr = leggi_json(ISTANTANEE / mese / "pnrr.json")
    if pnrr:
        somma = sum((v or {}).get("cup") or 0 for v in (pnrr.get("missioni") or {}).values())
        totale = (pnrr.get("totale") or {}).get("cup") or 0
        if somma != totale:
            esiti.append(voce("pnrr_coerente", ROSSO,
                              "la somma delle missioni (%s) non torna col totale (%s)"
                              % (it(somma), it(totale))))
        else:
            esiti.append(voce("pnrr_coerente", OK,
                              "%s CUP in %d missioni, somma = totale"
                              % (it(totale), len(pnrr.get("missioni") or {}))))

    appalti = leggi_json(ISTANTANEE / mese / "appalti.json")
    if appalti:
        rotte = []
        for x in appalti.get("serie_nazionale", []):
            for campo in ("quota_affidamenti_diretti", "quota_gare_aperte", "quota_senza_luogo"):
                v = x.get(campo)
                if v is not None and not (0 <= v <= 100):
                    rotte.append("%s: %s = %s%%" % (x.get("mese"), campo, it(v, 1)))
            if (x.get("affidamenti_diretti") or 0) > (x.get("cig") or 0):
                rotte.append("%s: affidamenti diretti oltre i CIG" % x.get("mese"))
        esiti.append(voce("appalti_coerenti", ROSSO if rotte else OK,
                          "; ".join(rotte[:4]) if rotte else
                          "quote in scala e conteggi dentro i CIG, mese per mese"))

    vince = leggi_json(ISTANTANEE / mese / "chi_vince.json")
    if vince:
        rotte = []
        c = vince.get("concentrazione") or {}
        for chiave in ("primi_10", "primi_100", "primi_1000"):
            v = (c.get(chiave) or {}).get("quota")
            if v is not None and not (0 <= v <= 100):
                rotte.append("%s = %s%%" % (chiave, it(v, 1)))
        if ((c.get("primi_10") or {}).get("cig") or 0) > ((c.get("primi_100") or {}).get("cig") or 0):
            rotte.append("le prime 10 hanno più CIG delle prime 100")
        if (vince.get("cig_aggiudicati") or 0) > (vince.get("righe_aggiudicatari") or 0):
            rotte.append("più CIG aggiudicati che righe nel dataset")
        esiti.append(voce("chi_vince_coerente", ROSSO if rotte else OK,
                          "; ".join(rotte[:4]) if rotte else
                          "%s imprese, %s CIG: le quote di concentrazione crescono come devono"
                          % (it(vince.get("imprese")), it(vince.get("cig_aggiudicati")))))

    avanz = leggi_json(ISTANTANEE / mese / "avanzamento.json")
    if avanz:
        rotte = []
        s = avanz.get("sal") or {}
        totale = s.get("totale") or 0
        parti = sum((s.get(k) or 0) for k in ("in_linea", "in_ritardo", "in_anticipo", "senza_flag"))
        if parti != totale:
            rotte.append("in linea + in ritardo + in anticipo = %s, ma i SAL sono %s"
                         % (it(parti), it(totale)))
        for campo in ("quota_ritardo", "quota_anticipo", "quota_senza_flag"):
            v = s.get(campo)
            if v is not None and not (0 <= v <= 100):
                rotte.append("%s = %s%%" % (campo, it(v, 1)))
        if (avanz.get("cig") or 0) > totale:
            rotte.append("più CIG (%s) che SAL (%s): ogni CIG ne ha almeno uno"
                         % (it(avanz.get("cig")), it(totale)))
        r = avanz.get("ritardi") or {}
        if (r.get("con_giorni") or 0) > (s.get("in_ritardo") or 0):
            rotte.append("ritardi con i giorni (%s) oltre i SAL in ritardo (%s)"
                         % (it(r.get("con_giorni")), it(s.get("in_ritardo"))))
        if (r.get("oltre_un_anno") or 0) > (r.get("con_giorni") or 0):
            rotte.append("ritardi oltre un anno (%s) oltre i ritardi con i giorni (%s)"
                         % (it(r.get("oltre_un_anno")), it(r.get("con_giorni"))))
        catena = [r.get("giorni_mediana"), r.get("giorni_p90"), r.get("giorni_massimi")]
        if all(v is not None for v in catena) and not (catena[0] <= catena[1] <= catena[2]):
            rotte.append("giorni di ritardo fuori ordine: mediana %s, p90 %s, massimi %s"
                         % tuple(it(v) for v in catena))
        somma_anni = sum((x.get("sal") or 0) for x in avanz.get("per_anno") or [])
        if somma_anni > totale:
            rotte.append("la somma degli anni (%s) supera i SAL (%s)"
                         % (it(somma_anni), it(totale)))
        spc = avanz.get("sal_per_cig") or {}
        if sum((spc.get(k) or 0) for k in ("uno", "due", "tre", "quattro_o_piu")) > (avanz.get("cig") or 0):
            rotte.append("più CIG con SAL di quanti CIG ci siano")
        esiti.append(voce("avanzamento_coerente", ROSSO if rotte else OK,
                          "; ".join(rotte[:4]) if rotte else
                          "%s SAL in %s CIG, %s in ritardo (%s%%): i conti tornano"
                          % (it(totale), it(avanz.get("cig")), it(s.get("in_ritardo")),
                             it(s.get("quota_ritardo"), 1))))

    finanz = leggi_json(ISTANTANEE / mese / "finanziamento.json")
    if finanz:
        rotte = []
        with_fonte = finanz.get("righe_con_fonte") or 0
        if (finanz.get("senza_fonte") or 0) + with_fonte != (finanz.get("righe") or 0):
            rotte.append("senza fonte (%s) + con fonte (%s) non fa le righe (%s)"
                         % (it(finanz.get("senza_fonte")), it(with_fonte), it(finanz.get("righe"))))
        somma_famiglie = sum((f.get("importo") or 0) for f in finanz.get("famiglie") or [])
        totale = finanz.get("totale") or 0
        if totale and abs(somma_famiglie - totale) > max(1.0, totale * 1e-6):
            rotte.append("le famiglie sommano %s, il totale dichiarato è %s"
                         % (it(somma_famiglie), it(totale)))
        quote = sum((f.get("quota") or 0) for f in finanz.get("famiglie") or [])
        if finanz.get("famiglie") and not (99.0 <= quote <= 101.0):
            rotte.append("le quote delle famiglie sommano %s%% invece di 100" % it(quote, 1))
        nf = finanz.get("numero_fonti") or {}
        if sum((nf.get(k) or 0) for k in ("una", "due", "tre", "quattro_o_piu")) != with_fonte:
            rotte.append("le opere per numero di fonti non sommano alle righe con fonte")
        if (finanz.get("privati") or {}).get("righe", 0) > with_fonte:
            rotte.append("opere con privati (%s) oltre le righe con fonte (%s)"
                         % (it((finanz.get("privati") or {}).get("righe")), it(with_fonte)))
        for riga_voce in finanz.get("composizione") or []:
            q = riga_voce.get("quota")
            if q is not None and not (0 <= q <= 100):
                rotte.append("%s: quota %s%%" % (riga_voce.get("nome"), it(q, 1)))
        for a in finanz.get("per_anno") or []:
            for chiave, q in (a.get("quote") or {}).items():
                if q is not None and not (0 <= q <= 100):
                    rotte.append("%s: %s = %s%%" % (a.get("anno"), chiave, it(q, 1)))
        esiti.append(voce("finanziamento_coerente", ROSSO if rotte else OK,
                          "; ".join(rotte[:4]) if rotte else
                          "%s CIG, %s famiglie che sommano al totale, quote in scala"
                          % (it(finanz.get("cig")), len(finanz.get("famiglie") or []))))

    sub = leggi_json(ISTANTANEE / mese / "subappalti.json")
    if sub:
        rotte = []
        subappalti = sub.get("subappalti") or 0
        if subappalti > (sub.get("righe") or 0):
            rotte.append("più autorizzazioni (%s) che righe (%s)"
                         % (it(subappalti), it(sub.get("righe"))))
        if (sub.get("cig") or 0) > subappalti:
            rotte.append("più gare con subappalto (%s) che autorizzazioni (%s)"
                         % (it(sub.get("cig")), it(subappalti)))
        pcg = sub.get("per_cig") or {}
        somma_gare = sum((pcg.get(k) or 0) for k in ("uno", "due", "tre", "da_quattro_a_dieci",
                                                    "oltre_dieci"))
        if somma_gare != (sub.get("cig") or 0):
            rotte.append("le gare per numero di subappalti sommano %s, non %s"
                         % (it(somma_gare), it(sub.get("cig"))))
        conc = sub.get("concentrazione") or {}
        if (conc.get("con_un_solo") or 0) > (sub.get("subappaltatrici") or 0):
            rotte.append("imprese con un solo subappalto (%s) oltre le subappaltatrici (%s)"
                         % (it(conc.get("con_un_solo")), it(sub.get("subappaltatrici"))))
        for riga_categoria in (sub.get("categorie") or []) + (sub.get("lavorazioni") or {}).get("tipi", []):
            q = riga_categoria.get("quota")
            if q is not None and not (0 <= q <= 100):
                rotte.append("quota %s%% fuori scala" % it(q, 1))
        lav = sub.get("lavorazioni") or {}
        if (lav.get("cig_con_tipo") or 0) > (sub.get("cig") or 0):
            rotte.append("gare con il tipo di lavorazione (%s) oltre le gare con subappalto (%s)"
                         % (it(lav.get("cig_con_tipo")), it(sub.get("cig"))))
        if sum((a.get("subappalti") or 0) for a in sub.get("anni") or []) > subappalti:
            rotte.append("la somma degli anni supera le autorizzazioni")
        if (sub.get("stesso_soggetto") or 0) > (sub.get("righe") or 0):
            rotte.append("righe con lo stesso codice fiscale (%s) oltre le righe"
                         % it(sub.get("stesso_soggetto")))
        esiti.append(voce("subappalti_coerente", ROSSO if rotte else OK,
                          "; ".join(rotte[:4]) if rotte else
                          "%s autorizzazioni su %s gare, %s subappaltatrici: i conti tornano"
                          % (it(subappalti), it(sub.get("cig")), it(sub.get("subappaltatrici")))))

    stato = PIPE / "STATO_FONTI.md"
    if stato.exists():
        testo = stato.read_text(encoding="utf-8")
        esiti.append(voce("stato_fonti_presente", OK,
                          "la pagina dello stato delle fonti c'è (%d righe)" % len(testo.splitlines())))
    return esiti


# --------------------------------------------------------------------------- bollettino
PAROLE_VIETATE = [r"\bNone\b", r"\bnan\b", r"\bNaN\b", r"\binf\b", r"[{}]"]


def controlla_testo_bollettino(testo: str) -> list:
    """Guarda il testo del bollettino prima di scriverlo: un numero che non si legge è un rosso."""
    sporcizie = [p for p in PAROLE_VIETATE if re.search(p, testo)]
    esiti = [voce("bollettino_testo_pulito",
                  ROSSO if sporcizie else OK,
                  ("nel testo compaiono %s" % ", ".join(sporcizie)) if sporcizie
                  else "nessun segnaposto o numero illeggibile")]
    righe = [r for r in testo.splitlines() if r.startswith("| **")]
    esiti.append(voce("bollettino_righe_misure",
                      OK if len(righe) == len(MISURE) else ROSSO,
                      "%d righe di misura su %d attese" % (len(righe), len(MISURE))))
    return esiti


# --------------------------------------------------------------------------- tutto
def controlla_tutto(mese: str, testo_bollettino: str = None, impronte: bool = False,
                    con_fonti: bool = True) -> list:
    esiti = controlla_fonti(mese, impronte=impronte) if con_fonti else []
    esiti += controlla_date_osservazione(mese)
    esiti += controlla_istantanea(mese)
    esiti += controlla_flussi(mese)
    esiti += controlla_pipeline(mese)
    esiti += controlla_generiche(mese)
    if testo_bollettino is not None:
        esiti += controlla_testo_bollettino(testo_bollettino)
    return esiti


def riepilogo(esiti: list) -> dict:
    return {"ok": sum(1 for e in esiti if e["livello"] == OK),
            "attenzione": sum(1 for e in esiti if e["livello"] == ATTENZIONE),
            "rosso": sum(1 for e in esiti if e["livello"] == ROSSO)}


SIMBOLO = {OK: "ok  ", ATTENZIONE: "attenzione", ROSSO: "ROSSO"}


def stampa(esiti: list) -> None:
    for e in esiti:
        print("   [%-10s] %-30s %s" % (SIMBOLO[e["livello"]], e["nome"], e["dettaglio"]))
    r = riepilogo(esiti)
    print("   %d ok · %d attenzione · %d rossi" % (r["ok"], r["attenzione"], r["rosso"]))


def main() -> int:
    ap = argparse.ArgumentParser(description="Validatori del ciclo mensile CUP.")
    ap.add_argument("--mese", default=date.today().strftime("%Y-%m"))
    ap.add_argument("--impronte", action="store_true", help="verifica anche gli sha256 del manifest")
    args = ap.parse_args()
    esiti = controlla_tutto(args.mese, impronte=args.impronte)
    print("VALIDATORI — %s" % args.mese)
    stampa(esiti)
    return 1 if riepilogo(esiti)["rosso"] else 0


if __name__ == "__main__":
    sys.exit(main())
