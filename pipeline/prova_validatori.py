# -*- coding: utf-8 -*-
"""Prova dei validatori: si costruiscono istantanee sbagliate apposta e si controlla che
i validatori le prendano. Niente rete, niente fonti: solo la logica dei controlli.

Uso: python _test_validatori.py
"""
import json
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

import validatori as V  # noqa: E402

MESE = "2026-12"


def buona():
    misura = {"cup": 1000, "importo_assegnato": 1_000_000_000.0, "cig": 5000, "gare": 4000,
              "gare_aggiudicate": 3000, "base_asta_lotti_aggiudicati": 800_000_000.0,
              "cig_con_aggiudicazione": 2500, "aggiudicato": 700_000_000.0,
              "cig_con_sal": 500, "sal": 1200, "sal_in_ritardo": 10,
              "certificato_pagamento": 50_000_000.0, "pagato_pnrr": 400_000_000.0,
              "finanziamento_pnrr": 800_000_000.0, "cup_con_pagamenti": 900, "quota_pagata": 50.0}
    return {"mese": MESE, "generato_il": "2026-12-19T00:00:00Z",
            "fonti_usate": {"italia_domani_osservazione_file": "16/11/2026",
                            "italia_domani_osservazione_pagina": "13/06/26",
                            "anac_cig_mesi": ["cig_2026_12.zip"]},
            "misure": {e: dict(misura) for e in V.MISURE}}


def flussi_buoni():
    mesi = ["2026-11", "2026-12"]
    return {"mese": MESE, "finestra": mesi,
            "flussi": {"cup_generati": {m: 1000 for m in mesi},
                       "cup_generati_perimetri": {m: 0 for m in mesi},
                       "cig": {m: 500 for m in mesi},
                       "gare_aggiudicate": {m: 10 for m in mesi},
                       "importo_aggiudicato": {m: 1_000_000.0 for m in mesi},
                       "sal": {m: 5 for m in mesi},
                       "certificato": {m: 0.0 for m in mesi}}}


def esegui(istantanee: Path, mese=MESE, flussi=None, testo=None, fonti: Path = None):
    vecchio_i, vecchio_f = V.ISTANTANEE, V.FONTI
    V.ISTANTANEE = istantanee
    if fonti is not None:
        V.FONTI = fonti
    try:
        # senza i controlli sulle fonti: qui si provano le regole dell'istantanea e dei flussi,
        # e le fonti vere possono non esserci (chi clona il repository non le ha ancora scaricate)
        return V.controlla_tutto(mese, testo_bollettino=testo, con_fonti=False)
    finally:
        V.ISTANTANEE, V.FONTI = vecchio_i, vecchio_f


def livello(esiti, nome):
    return next((e["livello"] for e in esiti if e["nome"] == nome), None)


def scrivi(cartella: Path, sintesi, flussi=None, mese=MESE):
    (cartella / mese).mkdir(parents=True, exist_ok=True)
    (cartella / mese / "sintesi.json").write_text(json.dumps(sintesi), encoding="utf-8")
    if flussi is not None:
        (cartella / mese / "flussi.json").write_text(json.dumps(flussi), encoding="utf-8")


def caso(nome, modifica, atteso, campo, flussi_modifica=None):
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        sintesi = buona()
        modifica(sintesi)
        flussi = flussi_buoni()
        if flussi_modifica:
            flussi_modifica(flussi)
        scrivi(cartella, sintesi, flussi)
        esiti = esegui(cartella)
        ottenuto = livello(esiti, campo)
        esito = "ok" if ottenuto == atteso else "FALLITO"
        print("   [%-7s] %-42s %s: %s (atteso %s)" % (esito, nome, campo, ottenuto, atteso))
        return esito == "ok"


def main() -> int:
    print("PROVA DEI VALIDATORI")
    tutti = []

    # 1. istantanea sana: nessun rosso
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        scrivi(cartella, buona(), flussi_buoni())
        esiti = esegui(cartella)
        r = V.riepilogo(esiti)
        bene = r["rosso"] == 0
        print("   [%-7s] %-42s %d rossi su %d controlli" % ("ok" if bene else "FALLITO",
                                                           "istantanea sana", r["rosso"], len(esiti)))
        tutti.append(bene)

    # 2. quota pagata sbagliata
    def quota(s):
        s["misure"]["pui"]["quota_pagata"] = 91.0
    tutti.append(caso("quota pagata che non torna", quota, V.ROSSO, "quota_pagata_ricalcolata"))

    # 3. campo vuoto
    def buco(s):
        s["misure"]["medie_opere"]["sal"] = None
    tutti.append(caso("campo dell'istantanea mancante", buco, V.ROSSO, "istantanea_completa"))

    # 4. più gare che CIG
    def gerarchia(s):
        s["misure"]["rigenerazione_urbana"]["gare"] = 9000
    tutti.append(caso("gare in numero maggiore dei CIG", gerarchia, V.ROSSO, "conteggi_coerenti"))

    # 5. base d'asta uguale all'aggiudicato (l'errore del 4 novembre)
    def coincidono(s):
        s["misure"]["pui"]["aggiudicato"] = s["misure"]["pui"]["base_asta_lotti_aggiudicati"]
    tutti.append(caso("aggiudicato uguale alla base d'asta", coincidono, V.ROSSO, "importi_plausibili"))

    # 6. aggiudicato sopra la base d'asta
    def sopra(s):
        s["misure"]["medie_opere"]["aggiudicato"] = 900_000_000.0
    tutti.append(caso("aggiudicato sopra la base d'asta", sopra, V.ROSSO, "importi_plausibili"))

    # 7. perimetro che si muove del 20 per cento in un mese (serve anche il mese prima)
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        scrivi(cartella, buona(), flussi_buoni(), mese="2026-11")
        dicembre = buona()
        dicembre["misure"]["pui"]["cup"] = 800
        dicembre["misure"]["pui"]["cup_con_pagamenti"] = 700
        scrivi(cartella, dicembre, flussi_buoni(), mese=MESE)
        esiti = esegui(cartella)
        bene = livello(esiti, "perimetro_stabile") == V.ROSSO
        print("   [%-7s] %-42s perimetro_stabile: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "perimetro che salta in un mese",
                 livello(esiti, "perimetro_stabile"), V.ROSSO))
        tutti.append(bene)

    # 8. flussi: mese senza CIG
    def mese_vuoto(f):
        f["flussi"]["cig"]["2026-11"] = 0
    tutti.append(caso("mese chiuso senza CIG", lambda s: None, V.ROSSO, "flussi_mesi_pieni",
                      flussi_modifica=mese_vuoto))

    # 9. flussi: importo senza aggiudicazioni
    def importo_solo(f):
        f["flussi"]["gare_aggiudicate"]["2026-12"] = 0
    tutti.append(caso("importo aggiudicato senza gare", lambda s: None, V.ROSSO,
                      "flussi_importi_coerenti", flussi_modifica=importo_solo))

    # 10. flussi: più CUP nei perimetri che in Italia
    def troppi(f):
        f["flussi"]["cup_generati_perimetri"]["2026-12"] = 5000
    tutti.append(caso("CUP dei perimetri oltre il nazionale", lambda s: None, V.ROSSO,
                      "flussi_coerenza_perimetri", flussi_modifica=troppi))

    # 11. bollettino con un None dentro
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        scrivi(cartella, buona(), flussi_buoni())
        esiti = esegui(cartella, testo="| **misura** | None |\n| **b** | x |\n| **c** | y |\n")
        bene = livello(esiti, "bollettino_testo_pulito") == V.ROSSO
        print("   [%-7s] %-42s bollettino_testo_pulito: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "bollettino con un None dentro",
                 livello(esiti, "bollettino_testo_pulito"), V.ROSSO))
        tutti.append(bene)

    # 12. il file di Italia Domani più fresco della pagina: attenzione, non rosso
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        scrivi(cartella, buona(), flussi_buoni())
        esiti = esegui(cartella)
        bene = livello(esiti, "pagamenti_data_osservazione") == V.ATTENZIONE
        print("   [%-7s] %-42s pagamenti_data_osservazione: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "pagina e file con date diverse",
                 livello(esiti, "pagamenti_data_osservazione"), V.ATTENZIONE))
        tutti.append(bene)

    # 13. i CUP generati contati come righe invece che come CUP (l'errore del 19/12/2026):
    #     la somma dei mesi non torna con il totale dei CUP distinti
    with tempfile.TemporaryDirectory() as tmp:
        cartella, fonti = Path(tmp), Path(tmp) / "fonti"
        (fonti / "opencup").mkdir(parents=True)
        (fonti / "opencup" / "cup_generati_nazionali.json").write_text(json.dumps(
            {"cup_distinti": 1000, "mesi": {"2026-11": 900, "2026-12": 800}}), encoding="utf-8")
        scrivi(cartella, buona(), flussi_buoni())
        esiti = esegui(cartella, fonti=fonti)
        bene = livello(esiti, "cup_generati_coerenti") == V.ROSSO
        print("   [%-7s] %-42s cup_generati_coerenti: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "CUP contati come righe (numeri gonfiati)",
                 livello(esiti, "cup_generati_coerenti"), V.ROSSO))
        tutti.append(bene)

    # 14. gli stessi conteggi quando tornano: verde
    with tempfile.TemporaryDirectory() as tmp:
        cartella, fonti = Path(tmp), Path(tmp) / "fonti"
        (fonti / "opencup").mkdir(parents=True)
        (fonti / "opencup" / "cup_generati_nazionali.json").write_text(json.dumps(
            {"cup_distinti": 1700, "mesi": {"2026-11": 900, "2026-12": 800}}), encoding="utf-8")
        scrivi(cartella, buona(), flussi_buoni())
        esiti = esegui(cartella, fonti=fonti)
        bene = livello(esiti, "cup_generati_coerenti") == V.OK
        print("   [%-7s] %-42s cup_generati_coerenti: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "conteggi dei CUP che tornano",
                 livello(esiti, "cup_generati_coerenti"), V.OK))
        tutti.append(bene)

    # 15. segnali: un conteggio impossibile (più CUP senza gara dei CUP del perimetro)
    def segnali_impossibili(cartella: Path):
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        misure = {}
        for e in V.MISURE:
            misure[e] = {"cup": 100, "cig": 10,
                         "senza_gara": {"cup": 90, "quota": 90.0, "per_regione": {}},
                         "gara_senza_esito": {"cup": 30, "quota": 30.0, "per_regione": {}},
                         "sal_senza_pagamenti": {"cup": 0, "quota": 0.0, "per_regione": {}},
                         "aggiudicato_senza_sal": {"cig": 1, "quota": 10.0, "cig_aggiudicati": 10},
                         "costo_diverso": {"cup": 0, "confrontabili": 0, "primi": []},
                         "assente_da_opencup": {"cup": 0, "quota": 0.0}}
        (cartella / MESE / "segnali.json").write_text(
            json.dumps({"mese": MESE, "misure": misure}), encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        segnali_impossibili(cartella)
        scrivi(cartella, buona(), flussi_buoni())
        esiti = esegui(cartella)
        bene = livello(esiti, "segnali_coerenti") == V.ROSSO
        print("   [%-7s] %-42s segnali_coerenti: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "segnali con conteggi impossibili",
                 livello(esiti, "segnali_coerenti"), V.ROSSO))
        tutti.append(bene)

    # 16. aste: coppie in numero maggiore dei CIG del perimetro
    def aste_impossibili(cartella: Path):
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        misure = {}
        for e in V.MISURE:
            misure[e] = {"cig": 10, "coppie": 25, "quota_coppie": 250.0,
                         "base_asta": 1000.0, "aggiudicato": 900.0,
                         "ribasso_medio": 10.0, "ribasso_mediano": 0.0,
                         "serie_mensile": [{"mese": "2026-01", "coppie": 25}]}
        (cartella / MESE / "aste.json").write_text(
            json.dumps({"mese": MESE, "misure": misure}), encoding="utf-8")

    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        aste_impossibili(cartella)
        scrivi(cartella, buona(), flussi_buoni())
        esiti = esegui(cartella)
        bene = livello(esiti, "aste_coerenti") == V.ROSSO
        print("   [%-7s] %-42s aste_coerenti: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "più coppie che CIG",
                 livello(esiti, "aste_coerenti"), V.ROSSO))
        tutti.append(bene)

    # 17. aste: un ribasso medio fuori scala (per esempio un importo letto male)
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        aste_impossibili(cartella)
        dati = json.loads((cartella / MESE / "aste.json").read_text(encoding="utf-8"))
        for e in dati["misure"]:
            dati["misure"][e].update({"coppie": 5, "ribasso_medio": 180.0})
        (cartella / MESE / "aste.json").write_text(json.dumps(dati), encoding="utf-8")
        scrivi(cartella, buona(), flussi_buoni())
        esiti = esegui(cartella)
        bene = livello(esiti, "aste_coerenti") == V.ROSSO
        print("   [%-7s] %-42s aste_coerenti: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "ribasso medio fuori scala",
                 livello(esiti, "aste_coerenti"), V.ROSSO))
        tutti.append(bene)

    # 18. la mappa delle fonti che non torna con il catalogo
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        vecchio = (V.PIPE / "MAPPA_FONTI.md")
        finta = cartella / "MAPPA_FONTI.md"
        finta.write_text("# Mappa delle fonti\n\n## Le fonti in locale (7 file, 1.0 GB)\n", encoding="utf-8")
        vero_pipe = V.PIPE
        V.PIPE = cartella
        try:
            esiti = V.controlla_pipeline(MESE)
        finally:
            V.PIPE = vero_pipe
        bene = livello(esiti, "mappa_fonti_allineata") == V.ATTENZIONE
        print("   [%-7s] %-42s mappa_fonti_allineata: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "mappa con un numero di file sbagliato",
                 livello(esiti, "mappa_fonti_allineata"), V.ATTENZIONE))
        tutti.append(bene)

    # 19. qualità del dato: più CIG distinti che righe (impossibile)
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "qualita_anac.json").write_text(json.dumps(
            {"mese": MESE, "mesi": [{"mese": "2026_12", "righe": 100, "cig_distinti": 200,
                                      "senza_luogo": 5, "senza_importo": 1, "data_illeggibile": 0,
                                      "con_esito": 50, "gia_visti_altrove": 0}]}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "qualita_anac_coerente") == V.ROSSO
        print("   [%-7s] %-42s qualita_anac_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "più CIG distinti che righe",
                 livello(esiti, "qualita_anac_coerente"), V.ROSSO))
        tutti.append(bene)

    # 20. PNRR: la somma delle missioni non torna col totale
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "pnrr.json").write_text(json.dumps(
            {"mese": MESE, "totale": {"cup": 1000},
             "missioni": {"M1": {"cup": 400}, "M2": {"cup": 400}}}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "pnrr_coerente") == V.ROSSO
        print("   [%-7s] %-42s pnrr_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "missioni che non sommano al totale",
                 livello(esiti, "pnrr_coerente"), V.ROSSO))
        tutti.append(bene)

    # 21. appalti: una quota oltre il 100 per cento
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "appalti.json").write_text(json.dumps(
            {"mese": MESE, "serie_nazionale": [{"mese": "2026-11", "cig": 100,
                                                "affidamenti_diretti": 50,
                                                "quota_affidamenti_diretti": 180.0,
                                                "quota_gare_aperte": 5.0,
                                                "quota_senza_luogo": 1.0}]}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "appalti_coerenti") == V.ROSSO
        print("   [%-7s] %-42s appalti_coerenti: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "quota di affidamenti diretti al 180%",
                 livello(esiti, "appalti_coerenti"), V.ROSSO))
        tutti.append(bene)

    # 22. chi vince: le prime 10 con più CIG delle prime 100
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "chi_vince.json").write_text(json.dumps(
            {"mese": MESE, "imprese": 10, "cig_aggiudicati": 50, "righe_aggiudicatari": 100,
             "concentrazione": {"primi_10": {"cig": 90, "quota": 90.0},
                                "primi_100": {"cig": 50, "quota": 50.0},
                                "primi_1000": {"cig": 50, "quota": 50.0}}}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "chi_vince_coerente") == V.ROSSO
        print("   [%-7s] %-42s chi_vince_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "prime 10 con più CIG delle prime 100",
                 livello(esiti, "chi_vince_coerente"), V.ROSSO))
        tutti.append(bene)

    # 23. stato delle fonti: la pagina c'è e si legge
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / "STATO_FONTI.md").write_text("# Stato delle fonti\n\nriga\n", encoding="utf-8")
        vero_pipe = V.PIPE
        V.PIPE = cartella
        try:
            esiti = V.controlla_pipeline(MESE) + V.controlla_generiche(MESE)
        finally:
            V.PIPE = vero_pipe
        bene = livello(esiti, "stato_fonti_presente") == V.OK
        print("   [%-7s] %-42s stato_fonti_presente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "pagina dello stato delle fonti presente",
                 livello(esiti, "stato_fonti_presente"), V.OK))
        tutti.append(bene)

    # 24. avanzamento: una quota di ritardo impossibile
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "avanzamento.json").write_text(json.dumps(
            {"mese": MESE, "righe": 1000, "cig": 400,
             "sal": {"totale": 1000, "in_linea": 1000, "in_ritardo": 900, "in_anticipo": 0,
                     "senza_flag": 0, "quota_ritardo": 180.0, "quota_anticipo": 0.0,
                     "quota_senza_flag": 0.0}}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "avanzamento_coerente") == V.ROSSO
        print("   [%-7s] %-42s avanzamento_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "quota di SAL in ritardo al 180%",
                 livello(esiti, "avanzamento_coerente"), V.ROSSO))
        tutti.append(bene)

    # 25. avanzamento: i tre esiti non sommano ai SAL (e ritardi oltre i SAL in ritardo)
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "avanzamento.json").write_text(json.dumps(
            {"mese": MESE, "righe": 1000, "cig": 400,
             "sal": {"totale": 1000, "in_linea": 900, "in_ritardo": 50, "in_anticipo": 10,
                     "senza_flag": 0, "quota_ritardo": 5.0, "quota_anticipo": 1.0,
                     "quota_senza_flag": 0.0},
             "ritardi": {"con_giorni": 80, "giorni_mediana": 30, "giorni_p90": 200,
                         "giorni_massimi": 900, "oltre_un_anno": 5},
             "per_anno": [{"anno": 2025, "sal": 1000}],
             "sal_per_cig": {"uno": 100, "due": 100, "tre": 100, "quattro_o_piu": 100}}),
            encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "avanzamento_coerente") == V.ROSSO
        print("   [%-7s] %-42s avanzamento_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "esiti che non sommano ai SAL",
                 livello(esiti, "avanzamento_coerente"), V.ROSSO))
        tutti.append(bene)

    # 26. finanziamento: le quote delle famiglie non sommano a 100
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "finanziamento.json").write_text(json.dumps(
            {"mese": MESE, "righe": 100, "righe_con_fonte": 100, "senza_fonte": 0,
             "cig": 100, "totale": 1000.0,
             "famiglie": [{"chiave": "ente", "nome": "l'ente che appalta", "importo": 900.0,
                           "quota": 90.0, "righe": 100},
                          {"chiave": "privati", "nome": "i privati", "importo": 100.0,
                           "quota": 5.0, "righe": 1}],
             "composizione": [], "privati": {"righe": 1, "quota_righe": 1.0},
             "numero_fonti": {"una": 100, "due": 0, "tre": 0, "quattro_o_piu": 0},
             "per_anno": []}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "finanziamento_coerente") == V.ROSSO
        print("   [%-7s] %-42s finanziamento_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "quote delle famiglie che non fanno 100",
                 livello(esiti, "finanziamento_coerente"), V.ROSSO))
        tutti.append(bene)

    # 27. finanziamento: righe con e senza fonte che non fanno il totale delle righe
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "finanziamento.json").write_text(json.dumps(
            {"mese": MESE, "righe": 100, "righe_con_fonte": 60, "senza_fonte": 10,
             "cig": 60, "totale": 1000.0,
             "famiglie": [{"chiave": "ente", "nome": "l'ente che appalta", "importo": 1000.0,
                           "quota": 100.0, "righe": 60}],
             "composizione": [], "privati": {"righe": 1, "quota_righe": 1.7},
             "numero_fonti": {"una": 60, "due": 0, "tre": 0, "quattro_o_piu": 0},
             "per_anno": []}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "finanziamento_coerente") == V.ROSSO
        print("   [%-7s] %-42s finanziamento_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "righe con e senza fonte che non tornano",
                 livello(esiti, "finanziamento_coerente"), V.ROSSO))
        tutti.append(bene)

    # 28. subappalti: gare per numero di subappalti che non sommano ai CIG
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "subappalti.json").write_text(json.dumps(
            {"mese": MESE, "righe": 200, "subappalti": 150, "cig": 100,
             "subappaltanti": 10, "subappaltatrici": 40, "stesso_soggetto": 0,
             "per_cig": {"uno": 40, "due": 10, "tre": 5, "da_quattro_a_dieci": 5,
                         "oltre_dieci": 0, "mediana": 1, "massimo": 9},
             "concentrazione": {"con_un_solo": 20, "quota_con_un_solo": 50.0},
             "categorie": [{"codice": "OG1", "subappalti": 150, "quota": 100.0}],
             "anni": [{"anno": 2025, "subappalti": 150, "cig": 100}],
             "lavorazioni": {"cig_con_tipo": 90, "quota": 90.0, "tipi": []}}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "subappalti_coerente") == V.ROSSO
        print("   [%-7s] %-42s subappalti_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "gare per numero di subappalti che non sommano",
                 livello(esiti, "subappalti_coerente"), V.ROSSO))
        tutti.append(bene)

    # 29. subappalti: più gare con subappalto che autorizzazioni
    with tempfile.TemporaryDirectory() as tmp:
        cartella = Path(tmp)
        (cartella / MESE).mkdir(parents=True, exist_ok=True)
        (cartella / MESE / "subappalti.json").write_text(json.dumps(
            {"mese": MESE, "righe": 200, "subappalti": 50, "cig": 100,
             "subappaltanti": 10, "subappaltatrici": 40, "stesso_soggetto": 0,
             "per_cig": {"uno": 40, "due": 10, "tre": 5, "da_quattro_a_dieci": 40,
                         "oltre_dieci": 5, "mediana": 1, "massimo": 12},
             "concentrazione": {"con_un_solo": 20, "quota_con_un_solo": 50.0},
             "categorie": [], "anni": [],
             "lavorazioni": {"cig_con_tipo": 90, "quota": 90.0, "tipi": []}}), encoding="utf-8")
        esiti = esegui(cartella)
        bene = livello(esiti, "subappalti_coerente") == V.ROSSO
        print("   [%-7s] %-42s subappalti_coerente: %s (atteso %s)"
              % ("ok" if bene else "FALLITO", "più gare con subappalto che autorizzazioni",
                 livello(esiti, "subappalti_coerente"), V.ROSSO))
        tutti.append(bene)

    print()
    print("%d prove su %d passate" % (sum(1 for x in tutti if x), len(tutti)))
    return 0 if all(tutti) else 1


if __name__ == "__main__":
    sys.exit(main())
