# -*- coding: utf-8 -*-
"""La pagina dei numeri: gli appalti, il PNRR, chi vince — nello stile di FollowCUP.

Si genera dai file del mese (`istantanee/AAAAMM/`): flussi, qualità del dato, PNRR, appalti,
aggiudicatari, sentinelle. Niente JavaScript, niente librerie: HTML, CSS e due grafici in SVG.
La grafica è quella della pagina della demo — fondo scuro, testo color crema, accento arancione,
etichette in monospazio — così le due pagine sono la stessa cosa.

Uso: python pagina_numeri.py [--mese 2026-12] [--uscita .../followcup/numeri.html]
"""
import argparse
import html
import json
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
REPO = "https://github.com/pascope/followcup"

MESI_IT = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
           "settembre", "ottobre", "novembre", "dicembre"]
NOMI_MISSIONI = {
    "M1": "Digitalizzazione", "M2": "Rivoluzione verde", "M3": "Mobilità sostenibile",
    "M4": "Istruzione e ricerca", "M5": "Inclusione e coesione", "M6": "Salute",
    "M7": "REPowerEU",
}


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def carica(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8")) if percorso.exists() else None


def mese_in_parole(mese: str) -> str:
    try:
        a, m = (int(x) for x in mese.split("-"))
        return "%s %d" % (MESI_IT[m - 1], a)
    except Exception:  # noqa: BLE001
        return mese


# --------------------------------------------------------------------------- pezzi di pagina
CSS = """
:root{
  --cream:#13120F; --ink:#EDE9DD; --surface:#1C1A15; --muted:#A39E8F;
  --border:rgba(243,241,234,0.12); --accent:#FF4D1C; --accent-text:#FFA06B;
  --ok:#5FD98A; --parziale:#D4C9A8;
  --radius:14px;
}
*{box-sizing:border-box;}
html{scroll-behavior:smooth;}
body{margin:0; padding-top:36px; background:var(--cream); color:var(--ink);
  font-family:'Inter',system-ui,sans-serif; -webkit-font-smoothing:antialiased; line-height:1.55;}
body::before{content:""; position:fixed; inset:0; z-index:-1; pointer-events:none;
  background-image:
    radial-gradient(circle, rgba(243,241,234,0.38) 1.3px, transparent 1.8px),
    radial-gradient(circle, rgba(255,77,28,0.18) 1.3px, transparent 1.8px),
    linear-gradient(rgba(255,77,28,0.05) 1px, transparent 1px),
    linear-gradient(90deg, rgba(255,77,28,0.05) 1px, transparent 1px);
  background-size:28px 28px, 72px 72px, 64px 64px, 64px 64px;}
.console-bar{position:fixed; top:0; left:0; right:0; height:36px; z-index:50; display:flex;
  justify-content:space-between; align-items:center; padding:0 20px;
  font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.04em;
  background:rgba(19,18,15,.92); border-bottom:1px solid var(--border); backdrop-filter:blur(8px);}
.console-wordmark{color:var(--ink); font-weight:600;}
.console-section{color:var(--muted);}
.dentro{max-width:1120px; margin:0 auto; padding:0 48px;}
@media (max-width:640px){ .dentro{padding:0 20px;} }
header.hero{padding:96px 0 56px; border-bottom:1px solid var(--border);}
.occhiello{font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.12em;
  text-transform:uppercase; color:var(--accent-text); margin:0 0 18px;}
h1{font-family:'Space Grotesk',sans-serif; font-size:clamp(2.4rem,5vw,4.2rem); font-weight:700;
  line-height:1.05; letter-spacing:-.02em; margin:0 0 20px; max-width:20ch;}
h1 em{font-style:normal; color:var(--muted); display:block; font-size:.45em; font-weight:600;
  letter-spacing:-.005em; margin-top:.35em;}
p.sotto{max-width:62ch; color:var(--muted); font-size:17px; margin:0;}
section{padding:64px 0; border-bottom:1px solid var(--border);}
.etichetta{font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.12em;
  text-transform:uppercase; color:var(--accent-text); margin:0 0 10px;}
h2{font-family:'Space Grotesk',sans-serif; font-size:clamp(1.6rem,2.6vw,2.3rem); font-weight:600;
  letter-spacing:-.015em; margin:0 0 14px;}
p.spiega{max-width:68ch; color:var(--muted); margin:0 0 26px; font-size:15.5px;}
.colonne{display:grid; grid-template-columns:repeat(auto-fit,minmax(180px,1fr)); gap:14px; margin:0 0 26px;}
.numero{border:1px solid var(--border); border-radius:var(--radius); background:var(--surface); padding:18px 20px;}
.numero span{display:block; font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.1em;
  text-transform:uppercase; color:var(--muted); margin-bottom:8px;}
.numero strong{display:block; font-family:'Space Grotesk',sans-serif; font-size:27px; font-weight:700;
  letter-spacing:-.02em; line-height:1.1;}
.numero em{font-style:normal; display:block; margin-top:8px; font-size:12.5px; color:var(--muted);}
.numero.accento{border-color:rgba(255,77,28,.45);}
.numero.accento strong{color:var(--accent-text);}
table{border-collapse:collapse; width:100%; font-size:14px; margin:0 0 22px;
  border:1px solid var(--border); border-radius:var(--radius); overflow:hidden;}
th{font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.09em; text-transform:uppercase;
  color:var(--muted); text-align:left; padding:11px 12px; background:var(--surface);
  border-bottom:1px solid var(--border); font-weight:500;}
td{padding:10px 12px; border-bottom:1px solid var(--border); color:var(--ink);}
tr:last-child td{border-bottom:none;}
tbody tr:hover{background:rgba(243,241,234,.03);}
td.num,th.num{text-align:right; font-variant-numeric:tabular-nums; font-family:'JetBrains Mono',monospace; font-size:13px;}
.nota{border-left:2px solid var(--accent); padding:12px 16px; margin:0 0 22px;
  background:rgba(46,27,16,.55); border-radius:0 var(--radius) var(--radius) 0; font-size:14px; color:var(--ink);}
.nota b{display:block; font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.1em;
  text-transform:uppercase; color:var(--accent-text); margin-bottom:6px;}
.grafico{width:100%; height:auto; margin:0 0 22px;}
.grafico .asse{font-family:'JetBrains Mono',monospace; font-size:10px; fill:var(--muted);}
.grafico .valore{font-family:'JetBrains Mono',monospace; font-size:10.5px; fill:var(--ink);}
footer{padding:56px 0 72px; color:var(--muted); font-size:13.5px;}
footer a{color:var(--accent-text); text-decoration:none; border-bottom:1px solid rgba(255,160,107,.35);}
footer a:hover{border-bottom-color:var(--accent-text);}
.indietro{display:inline-block; margin-top:26px; font-family:'JetBrains Mono',monospace; font-size:12.5px;
  letter-spacing:.06em; text-transform:uppercase; color:var(--ink); text-decoration:none;
  border:1px solid var(--border); border-radius:999px; padding:9px 16px;}
.indietro:hover{border-color:var(--accent); color:var(--accent-text);}
"""


def grafico(valori, unita=""):
    if not valori:
        return ""
    massimo = max(v for _, v in valori) or 1
    n = len(valori)
    L, H = 720, 150
    passo = L / max(n, 1)
    barra = min(passo * 0.58, 44)
    pezzi = ['<svg viewBox="0 0 %d %d" class="grafico" role="img">' % (L, H),
             '<line x1="0" y1="%d" x2="%d" y2="%d" stroke="rgba(243,241,234,0.12)"/>' % (H - 22, L, H - 22)]
    for i, (etichetta, valore) in enumerate(valori):
        h = max(2, (H - 34) * valore / massimo)
        x = i * passo + (passo - barra) / 2
        y = H - 22 - h
        pezzi.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#FF4D1C" rx="2" opacity="%.2f"/>'
                     % (x, y, barra, h, 0.45 + 0.55 * valore / massimo))
        pezzi.append('<text x="%.1f" y="%d" text-anchor="middle" class="asse">%s</text>'
                     % (x + barra / 2, H - 8, html.escape(etichetta)))
        if valore == massimo or i == n - 1:
            pezzi.append('<text x="%.1f" y="%.1f" text-anchor="middle" class="valore">%s</text>'
                         % (x + barra / 2, max(11, y - 5), html.escape(it(valore) + unita)))
    pezzi.append("</svg>")
    return "\n".join(pezzi)


def tabella(intestazioni, righe, numeriche=()):
    pezzi = ["<table><thead><tr>"]
    for i, h in enumerate(intestazioni):
        pezzi.append('<th class="num">%s</th>' % h if i in numeriche else "<th>%s</th>" % h)
    pezzi.append("</tr></thead><tbody>")
    for riga in righe:
        pezzi.append("<tr>" + "".join(
            ('<td class="num">%s</td>' % c) if i in numeriche else ("<td>%s</td>" % c)
            for i, c in enumerate(riga)) + "</tr>")
    pezzi.append("</tbody></table>")
    return "\n".join(pezzi)


def numero(etichetta, valore, nota="", accento=False):
    return ('<div class="numero%s"><span>%s</span><strong>%s</strong>%s</div>'
            % (" accento" if accento else "", html.escape(etichetta), html.escape(valore),
               '<em>%s</em>' % html.escape(nota) if nota else ""))


def sezione(etichetta, titolo, spiega, corpo):
    return "\n".join([
        "<section><div class=\"dentro\">",
        '<p class="etichetta">%s</p>' % html.escape(etichetta),
        "<h2>%s</h2>" % html.escape(titolo),
        '<p class="spiega">%s</p>' % spiega,
        corpo,
        "</div></section>",
    ])


def pagina(mese: str) -> str:
    flussi = carica(CFG.istantanee / mese / "flussi.json") or {}
    qualita = carica(CFG.istantanee / mese / "qualita_anac.json") or {}
    pnrr = carica(CFG.istantanee / mese / "pnrr.json") or {}
    appalti = carica(CFG.istantanee / mese / "appalti.json") or {}
    vince = carica(CFG.istantanee / mese / "chi_vince.json") or {}
    sent = carica(CFG.istantanee / mese / "sentinelle.json") or {}

    p = ["<!doctype html>", '<html lang="it">', "<head>", '<meta charset="utf-8" />',
         '<meta name="viewport" content="width=device-width, initial-scale=1" />',
         "<title>FollowCUP · i numeri</title>",
         '<meta name="description" content="Gli appalti pubblici, il PNRR e i loro aggiudicatari nei dati '
         'aperti italiani: quanti bandi, quanto è grande quello tipico, quanta parte è affidamento diretto." />',
         '<link rel="preconnect" href="https://fonts.googleapis.com">',
         '<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">',
         "<style>%s</style>" % CSS, "</head>", "<body>"]

    p.append('<div class="console-bar"><span class="console-wordmark">FollowCUP</span>'
             '<span class="console-section">numeri · %s</span></div>' % mese_in_parole(mese))

    p.append('<header class="hero"><div class="dentro">')
    p.append('<p class="occhiello">I numeri, mese per mese</p>')
    p.append("<h1>Quello che i dati aperti dicono.<em>Appalti, PNRR, aggiudicatari: %s.</em></h1>"
             % mese_in_parole(mese))
    p.append('<p class="sotto">Tutto quello che sta qui viene da fonti pubbliche (ANAC, Italia Domani, '
             'ISTAT, OpenCUP) lette dai nostri script, con i loro controlli: se un numero non torna, '
             'non si pubblica. Accanto a ogni numero c\'è che cosa vuol dire e che cosa no.</p>')
    p.append('<a class="indietro" href="index.html">&larr; la verifica di un CUP</a>')
    p.append("</div></header>")
    p.append("<main>")

    # ---------------------------------------------------------------- appalti
    serie = appalti.get("serie_nazionale") or []
    mese_voce = next((x for x in serie if x["mese"] == mese), None)
    if mese_voce:
        corpo = ['<div class="colonne">',
                 numero("CIG pubblicati nel mese", it(mese_voce["cig"])),
                 numero("importo mediano di un bando", it(mese_voce["importo_mediano"]) + " €",
                        "la metà dei bandi sta sotto", True),
                 numero("affidamenti diretti", it(mese_voce["quota_affidamenti_diretti"], 1) + " %",
                        "%s su %s bandi" % (it(mese_voce["affidamenti_diretti"]), it(mese_voce["cig"]))),
                 numero("gare con procedura aperta", it(mese_voce["quota_gare_aperte"], 1) + " %"),
                 "</div>"]
        ultimi = serie[-12:]
        corpo.append(grafico([(x["mese"][5:], x["cig"]) for x in ultimi]))
        righe = [[x["mese"], it(x["cig"]), it(x["importo_mediano"]) + " €",
                  it(x["quota_affidamenti_diretti"], 1) + " %", it(x["quota_gare_aperte"], 1) + " %"]
                 for x in reversed(ultimi)]
        corpo.append(tabella(["mese", "CIG pubblicati", "importo mediano", "affidamenti diretti",
                              "gare aperte"], righe, numeriche=(1, 2, 3, 4)))
        classi = mese_voce.get("per_classe") or {}
        if classi:
            righe = [[k, it(v), it(100 * v / (mese_voce["cig"] or 1), 1) + " %"] for k, v in classi.items()]
            corpo.append("<p class=\"etichetta\">Come sono fatti i bandi del mese</p>")
            corpo.append(tabella(["classe di importo", "CIG", "quota"], righe, numeriche=(1, 2)))
        comuni = appalti.get("comuni") or []
        if comuni:
            corpo.append("<p class=\"etichetta\">I comuni, nel mese chiuso (%s)</p>" % appalti.get("mese_classifica"))
            righe = [[c["comune"], it(c["popolazione"]), it(c["cig"]),
                      it(c["cig_per_10mila_abitanti"], 1) if c["cig_per_10mila_abitanti"] else "—",
                      it(c["importo_mediano"]) + " €", it(c["quota_affidamenti_diretti"], 1) + " %"]
                     for c in comuni[:12]]
            corpo.append(tabella(["comune", "abitanti", "CIG", "CIG ogni 10mila", "importo mediano",
                                  "affidamenti diretti"], righe, numeriche=(1, 2, 3, 4, 5)))
        corpo.append('<div class="nota"><b>Perché la mediana e non il totale</b>Nella banca dati ANAC '
                     'ci sono importi impossibili: in un solo mese 833 bandi sopra il miliardo di euro, '
                     'con valori ripetuti a milioni. Le somme si gonfiano; la mediana no. La classifica '
                     'dei comuni va per numero di bandi, non per importo.</div>')
        p.append(sezione("01 · appalti pubblici", "Quanto si spende, e come viene affidato",
                         "Dai file mensili ANAC dei CIG, con il codice ISTAT del luogo: ogni CIG conta "
                         "una volta, nel mese in cui è stato pubblicato. Il mese in corso è parziale.",
                         "\n".join(corpo)))

    # ---------------------------------------------------------------- PNRR
    if pnrr.get("missioni"):
        t = pnrr["totale"]
        corpo = ['<div class="colonne">',
                 numero("progetti PNRR", it(t["cup"]), "un progetto per CUP"),
                 numero("finanziato PNRR", milioni(t["finanziamento_pnrr"])),
                 numero("pagato PNRR", milioni(t["pagato"]),
                        it(pnrr.get("totale_quota_pagata"), 1) + " % del finanziato", True),
                 numero("scaduti", it(t["scaduti"]), "fine prevista passata, senza data effettiva"),
                 "</div>"]
        righe = [[k, NOMI_MISSIONI.get(k, k), it(m["cup"]), milioni(m["finanziamento_pnrr"]),
                  milioni(m["pagato"]), it(m["quota_pagata"], 1) + " %", it(m["scaduti"])]
                 for k, m in pnrr["missioni"].items()]
        corpo.append(tabella(["", "missione", "progetti", "finanziato PNRR", "pagato PNRR",
                              "quota pagata", "scaduti"], righe, numeriche=(2, 3, 4, 5, 6)))
        corpo.append('<div class="nota"><b>Attenzione alla data dell\'anagrafica</b>I progetti sono '
                     'quelli del file con estrazione %s; i pagamenti sono di un altro rilascio (estrazione '
                     '%s). Un progetto la cui fine prevista cade dopo la data dell\'anagrafica risulta '
                     '«scaduto» anche se nel frattempo è stato chiuso.</div>'
                     % (html.escape(pnrr["fonti"].get("estrazione_progetti") or "n.d."),
                        html.escape(pnrr["fonti"].get("estrazione_pagamenti") or "n.d.")))
        p.append(sezione("02 · PNRR", "Finanziato, pagato, e a che punto",
                         "Dai file di Italia Domani: l'anagrafica dei progetti (missione, stato, date di "
                         "inizio e fine previste ed effettive) e i pagamenti per CUP.",
                         "\n".join(corpo)))

    # ---------------------------------------------------------------- chi vince
    if vince.get("imprese"):
        c = vince["concentrazione"]
        corpo = ['<div class="colonne">',
                 numero("imprese aggiudicatarie", it(vince["imprese"])),
                 numero("CIG aggiudicati", it(vince["cig_aggiudicati"])),
                 numero("imprese con un solo CIG", it(c["quota_imprese_con_un_solo_cig"], 1) + " %",
                        it(c["imprese_con_un_solo_cig"]) + " imprese"),
                 numero("prime 100 imprese", it(c["primi_100"]["quota"], 1) + " %",
                        "dei CIG aggiudicati", True),
                 "</div>"]
        righe = [[v["denominazione"][:46], it(v["cig_vinti"]),
                  it(v["importo_mediano"]) + " €" if v["importo_mediano"] is not None else "—"]
                 for v in (vince.get("primi") or [])[:12]]
        corpo.append(tabella(["impresa", "CIG vinti", "importo mediano"], righe, numeriche=(1, 2)))
        corpo.append('<div class="nota"><b>Vincere molti CIG non è un illecito</b>Ci sono imprese che '
                     'forniscono materiale sanitario o servizi e prendono migliaia di affidamenti piccoli. '
                     'Per questo accanto al numero c\'è la mediana: dice se sono mille contrattini o '
                     'poche opere grandi.</div>')
        p.append(sezione("03 · aggiudicatari", "Chi vince gli appalti",
                         "Dai dataset ANAC «aggiudicatari» (chi vince, per CIG) e «aggiudicazioni» "
                         "(quanto). Imprese riconosciute dal codice fiscale; tutto il mercato nazionale.",
                         "\n".join(corpo)))

    # ---------------------------------------------------------------- qualità del dato
    if qualita.get("mesi"):
        agg = qualita.get("aggiudicazioni") or {}
        corpo = ['<div class="colonne">']
        if agg:
            corpo.append(numero("righe nel dataset aggiudicazioni", it(agg.get("righe")),
                                "nazionale, tutte le annualità"))
            corpo.append(numero("date di aggiudicazione illeggibili",
                                it(100 * (agg.get("data_illeggibile") or 0) / (agg.get("righe") or 1), 1) + " %",
                                "non nella forma AAAA-MM-GG"))
        corpo.append(numero("file mensili guardati", it(len(qualita["mesi"])), "ultimi della serie"))
        corpo.append("</div>")
        righe = [[m["mese"], it(m["righe"]), it(m["cig_distinti"]),
                  it(100 * m["righe_ripetute"] / (m["righe"] or 1), 1) + " %",
                  it(100 * m["senza_luogo"] / (m["cig_distinti"] or 1), 1) + " %",
                  it(100 * m["gia_visti_altrove"] / (m["cig_distinti"] or 1), 1) + " %"]
                 for m in qualita["mesi"]]
        corpo.append(tabella(["mese del file", "righe", "CIG distinti", "righe ripetute",
                              "senza luogo", "già visti in un altro mese"], righe, numeriche=(1, 2, 3, 4, 5)))
        corpo.append('<div class="nota"><b>A che cosa serve</b>Non dice che cosa succede nel mondo: dice '
                     'quanto pesare un dato quando lo si usa. Dal 2026 i file ANAC sono delta e '
                     'contengono anche bandi pubblicati prima: chi somma i mesi senza togliere i doppioni '
                     'gonfia i numeri. E i file mensili non hanno il CUP: il legame con il progetto sta '
                     'in un altro dataset.</div>')
        p.append(sezione("04 · qualità del dato", "Quanto ci si può fidare della fonte",
                         "Le misure che rendono difficile un incrocio: righe ripetute, campi vuoti, "
                         "date illeggibili, doppioni fra mesi.", "\n".join(corpo)))

    # ---------------------------------------------------------------- flussi
    f = flussi.get("flussi") or {}
    finestra = flussi.get("finestra") or []
    if finestra:
        corpo = [grafico([(m[5:], f.get("cig", {}).get(m, 0)) for m in finestra])]
        righe = [[m, it(f.get("cup_generati", {}).get(m, 0)), it(f.get("cig", {}).get(m, 0)),
                  it(f.get("gare_aggiudicate", {}).get(m, 0)),
                  milioni(f.get("importo_aggiudicato", {}).get(m, 0)),
                  it(f.get("sal", {}).get(m, 0))] for m in reversed(finestra)]
        corpo.append(tabella(["mese", "CUP generati in Italia", "CIG pubblicati", "gare aggiudicate",
                              "importo aggiudicato", "SAL emessi"], righe, numeriche=(1, 2, 3, 4, 5)))
        corpo.append('<div class="nota"><b>Flussi, non giacenze</b>Qui si conta quello che nasce nel '
                     'mese: CUP nuovi, CIG pubblicati, gare aggiudicate, stati di avanzamento. Il '
                     'dataset ANAC delle aggiudicazioni è in ritardo sul 2026: i mesi recenti si '
                     'riempiono quando ANAC lo aggiorna.</div>')
        p.append(sezione("05 · flussi", "Che cosa è nuovo, mese per mese",
                         "I CUP generati in tutta Italia (OpenCUP), i CIG pubblicati e le gare "
                         "aggiudicate (ANAC).", "\n".join(corpo)))

    # ---------------------------------------------------------------- stato delle fonti
    if sent:
        righe = []
        if sent.get("anac_cig"):
            righe.append(["ANAC — CIG mensili", sent["anac_cig"].get("ultimo_mese") or "n.d.", "ok"])
        if sent.get("anac_aggiudicazioni"):
            versioni = sent["anac_aggiudicazioni"].get("versioni") or []
            righe.append(["ANAC — aggiudicazioni", versioni[-1] if versioni else "n.d.",
                          "in ritardo sul 2026"])
        if sent.get("italia_domani_pagamenti"):
            oss = sent["italia_domani_pagamenti"].get("osservazioni") or []
            righe.append(["Italia Domani — pagamenti", oss[0] if oss else "n.d.", "ok"])
        if sent.get("opencup_complessivo"):
            byte = sent["opencup_complessivo"].get("byte")
            righe.append(["OpenCUP — archivio completo",
                          "%s GB" % it(byte / 1e9, 2) if byte else "n.d.", "a richiesta"])
        if sent.get("bdap_mop"):
            righe.append(["OpenBDAP — opere pubbliche",
                          "manutenzione straordinaria" if sent["bdap_mop"].get("manutenzione") else "ok",
                          "non risponde" if sent["bdap_mop"].get("manutenzione") else "ok"])
        corpo = [tabella(["fonte", "che cosa contiene oggi", "stato"], righe)]
        corpo.append('<div class="nota"><b>Perché questa sezione c\'è</b>I limiti si dichiarano prima '
                     'che li trovi qualcuno. Aprile 2026: il catalogo OpenBDAP risponde a ogni indirizzo '
                     'con la pagina del portale che annuncia manutenzione straordinaria; e le banche dati '
                     'italiane non si lasciano scaricare da un datacenter, per questo il rinnovo gira su '
                     'una rete normale e non in cloud.</div>')
        p.append(sezione("06 · stato delle fonti", "A che punto sono i dati",
                         "Per ogni fonte: che cosa contiene oggi e se risponde. È la pagina dei limiti "
                         "dichiarati.", "\n".join(corpo)))

    p.append("</main>")
    p.append('<footer><div class="dentro">')
    p.append("<p>Numeri calcolati da <code>flussi.py</code>, <code>qualita_anac.py</code>, "
             "<code>pnrr_missioni.py</code>, <code>appalti_comune.py</code>, <code>chi_vince.py</code> "
             "sulle fonti pubbliche, e passati da 26 controlli prima di essere pubblicati. "
             "Il codice e il metodo: <a href=\"%s/tree/main/pipeline\">pipeline/</a> · "
             "le fonti: <a href=\"%s/blob/main/pipeline/MAPPA_FONTI.md\">mappa delle fonti</a> · "
             "l'indice: <a href=\"%s/releases/tag/indice-cup-cig\">CUP→CIG</a>.</p>"
             % (REPO, REPO, REPO))
    p.append("<p>Dati dei rispettivi titolari: ANAC CC BY 4.0 · Presidenza del Consiglio — Italia "
             "Domani CC BY 4.0 · ISTAT CC BY 3.0 IT · OpenCUP CC BY. Pagina generata il %s.</p>"
             % date.today().strftime("%d/%m/%Y"))
    p.append("</div></footer>")
    p.append("</body></html>")
    return "\n".join(p) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Genera la pagina dei numeri.")
    ap.add_argument("--mese", default=None)
    ap.add_argument("--uscita", default=str(PIPE.parent / "followcup" / "numeri.html"))
    args = ap.parse_args()
    mesi = sorted(p.name for p in CFG.istantanee.iterdir()
                  if p.is_dir() and (p / "flussi.json").exists()) if CFG.istantanee.exists() else []
    if not mesi:
        print("nessun mese con i flussi: lancia prima flussi.py")
        return 1
    mese = args.mese or mesi[-1]
    uscita = Path(args.uscita)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(pagina(mese), encoding="utf-8")
    print("pagina dei numeri: %s (%.0f KB, mese %s)" % (uscita, uscita.stat().st_size / 1024, mese))
    return 0


if __name__ == "__main__":
    sys.exit(main())
