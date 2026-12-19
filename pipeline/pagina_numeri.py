# -*- coding: utf-8 -*-
"""La pagina dei numeri: appalti, PNRR, aggiudicatari — nello stile e nel ritmo di FollowCUP.

Come è fatta. Ogni sezione dice **una frase con il numero dentro** (la tessera con la barra
arancione, come il verdetto della demo), poi mostra il grafico o le barre, e solo alla fine mette
le tabelle complete — chiuse, dietro un «mostra tutti i numeri» che è HTML nativo (`<details>`),
senza JavaScript. I numeri grandi sono in Space Grotesk, le etichette in monospazio maiuscolo.

Si genera dai file del mese (`istantanee/AAAAMM/`): flussi, qualità, PNRR, appalti, aggiudicatari,
sentinelle. Tavolozza e caratteri sono quelli di `index.html`: le due pagine sono la stessa cosa.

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


# --------------------------------------------------------------------------- stile
CSS = """
:root{
  --cream:#13120F; --ink:#EDE9DD; --surface:#1C1A15; --muted:#A39E8F;
  --border:rgba(243,241,234,0.12); --accent:#FF4D1C; --accent-text:#FFA06B;
  --accent-soft:#2E1B10; --ok:#5FD98A; --parziale:#D4C9A8; --radius:14px;
}
*{box-sizing:border-box;}
html{scroll-behavior:smooth;}
body{margin:0; padding-top:36px; background:var(--cream); color:var(--ink);
  font-family:'Inter',system-ui,sans-serif; font-size:17px; line-height:1.6;
  -webkit-font-smoothing:antialiased;}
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
.dentro{max-width:1080px; margin:0 auto; padding:0 48px;}
@media (max-width:680px){ .dentro{padding:0 20px;} body{font-size:16px;} }
header.hero{padding:104px 0 64px; border-bottom:1px solid var(--border);}
.occhiello{font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.14em;
  text-transform:uppercase; color:var(--accent-text); margin:0 0 20px;}
h1{font-family:'Space Grotesk',sans-serif; font-size:clamp(2.5rem,5.4vw,4.4rem); font-weight:700;
  line-height:1.03; letter-spacing:-.025em; margin:0 0 22px; max-width:17ch;}
h1 em{font-style:normal; color:var(--muted); display:block; font-size:.44em; font-weight:600;
  letter-spacing:-.005em; margin-top:.4em;}
p.sotto{max-width:60ch; color:var(--muted); margin:0; font-size:18px;}
.agganci{display:grid; grid-template-columns:repeat(auto-fit,minmax(205px,1fr)); gap:16px; margin:44px 0 0;}
.aggancio{border:1px solid var(--border); border-radius:var(--radius); padding:20px 22px;
  background:var(--surface); text-decoration:none; color:inherit; display:block;
  transition:border-color 180ms, transform 180ms;}
.aggancio:hover{border-color:var(--accent); transform:translateY(-2px);}
.aggancio span{display:block; font-family:'JetBrains Mono',monospace; font-size:11px;
  letter-spacing:.1em; text-transform:uppercase; color:var(--muted); margin-bottom:10px;}
.aggancio strong{display:block; font-family:'Space Grotesk',sans-serif; font-size:26px;
  font-weight:700; letter-spacing:-.02em; line-height:1.15;}
.aggancio em{font-style:normal; display:block; margin-top:6px; font-size:13.5px; color:var(--muted);}
section{padding:84px 0; border-bottom:1px solid var(--border);}
.etichetta{font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.14em;
  text-transform:uppercase; color:var(--accent-text); margin:0 0 12px;}
h2{font-family:'Space Grotesk',sans-serif; font-size:clamp(1.7rem,2.8vw,2.5rem); font-weight:600;
  letter-spacing:-.018em; margin:0 0 18px; max-width:24ch;}
.verdetto{position:relative; border:1px solid var(--border); border-radius:var(--radius);
  background:var(--surface); padding:30px 32px; margin:0 0 28px; max-width:840px; overflow:hidden;}
.verdetto::before{content:""; position:absolute; top:0; left:0; width:100%; height:3px;
  background:var(--accent);}
.verdetto strong{display:block; font-family:'Space Grotesk',sans-serif;
  font-size:clamp(1.35rem,2.2vw,1.9rem); font-weight:600; letter-spacing:-.015em; line-height:1.25;}
.verdetto strong b{color:var(--accent-text); font-weight:700;}
.verdetto span{display:block; margin-top:12px; color:var(--muted); font-size:15.5px;}
.colonne{display:grid; grid-template-columns:repeat(auto-fit,minmax(165px,1fr)); gap:14px; margin:0 0 30px;}
.numero{border:1px solid var(--border); border-radius:var(--radius); background:var(--surface); padding:18px 20px;}
.numero span{display:block; font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.1em;
  text-transform:uppercase; color:var(--muted); margin-bottom:8px;}
.numero strong{display:block; font-family:'Space Grotesk',sans-serif; font-size:25px; font-weight:700;
  letter-spacing:-.02em; line-height:1.1;}
.numero em{font-style:normal; display:block; margin-top:8px; font-size:12.5px; color:var(--muted);}
.grafico{width:100%; height:auto; margin:0 0 30px;}
.grafico .asse{font-family:'JetBrains Mono',monospace; font-size:10.5px; fill:var(--muted);}
.grafico .valore{font-family:'JetBrains Mono',monospace; font-size:11px; fill:var(--ink);}
.barre{margin:0 0 30px;}
.barra{display:grid; grid-template-columns:minmax(120px,1.1fr) 3fr minmax(88px,auto);
  gap:14px; align-items:center; padding:9px 0; border-bottom:1px solid var(--border); font-size:15px;}
.barra:last-child{border-bottom:none;}
.barra .nome{color:var(--ink); overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
.barra .pista{height:9px; background:rgba(243,241,234,.07); border-radius:999px; overflow:hidden;}
.barra .pieno{height:100%; background:var(--accent); border-radius:999px; opacity:.85;}
.barra .val{font-family:'JetBrains Mono',monospace; font-size:13.5px; color:var(--ink);
  text-align:right; font-variant-numeric:tabular-nums;}
.barra .val small{display:block; color:var(--muted); font-size:11.5px;}
details{border:1px solid var(--border); border-radius:var(--radius); background:var(--surface);
  margin:0 0 22px; overflow:hidden;}
details summary{cursor:pointer; padding:16px 20px; font-family:'JetBrains Mono',monospace;
  font-size:12px; letter-spacing:.1em; text-transform:uppercase; color:var(--muted);
  list-style:none; display:flex; justify-content:space-between; align-items:center;}
details summary::-webkit-details-marker{display:none;}
details summary::after{content:"+"; color:var(--accent-text); font-size:16px;}
details[open] summary::after{content:"\2013";}
details summary:hover{color:var(--ink);}
details .corpo{padding:0 20px 6px;}
table{border-collapse:collapse; width:100%; font-size:14.5px; margin:6px 0 18px;}
th{font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.09em; text-transform:uppercase;
  color:var(--muted); text-align:left; padding:10px 10px; border-bottom:1px solid var(--border); font-weight:500;}
td{padding:10px 10px; border-bottom:1px solid var(--border);}
tr:last-child td{border-bottom:none;}
td.num,th.num{text-align:right; font-variant-numeric:tabular-nums; font-family:'JetBrains Mono',monospace; font-size:13.5px;}
.nota{border-left:2px solid var(--accent); padding:16px 20px; margin:0 0 24px;
  background:rgba(46,27,16,.5); border-radius:0 var(--radius) var(--radius) 0; font-size:15px;}
.nota b{display:block; font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.1em;
  text-transform:uppercase; color:var(--accent-text); margin-bottom:8px;}
.fonti{display:grid; gap:2px;}
.fonte{display:grid; grid-template-columns:minmax(150px,1fr) 2fr auto; gap:16px; align-items:center;
  padding:14px 0; border-bottom:1px solid var(--border); font-size:15px;}
.fonte:last-child{border-bottom:none;}
.fonte .dettaglio{color:var(--muted);}
.fonte .stato{font-family:'JetBrains Mono',monospace; font-size:11px; letter-spacing:.08em;
  text-transform:uppercase; padding:5px 11px; border-radius:999px; border:1px solid var(--border); color:var(--muted);
  white-space:nowrap;}
.fonte .stato.ok{color:var(--ok); border-color:rgba(95,217,138,.4);}
.fonte .stato.ko{color:var(--accent-text); border-color:rgba(255,160,107,.45); background:var(--accent-soft);}
footer{padding:64px 0 80px; color:var(--muted); font-size:14px;}
footer a{color:var(--accent-text); text-decoration:none; border-bottom:1px solid rgba(255,160,107,.35);}
footer a:hover{border-bottom-color:var(--accent-text);}
.indietro{display:inline-block; margin-top:30px; font-family:'JetBrains Mono',monospace; font-size:12.5px;
  letter-spacing:.06em; text-transform:uppercase; color:var(--ink); text-decoration:none;
  border:1px solid var(--border); border-radius:999px; padding:10px 18px;}
.indietro:hover{border-color:var(--accent); color:var(--accent-text);}
"""


# --------------------------------------------------------------------------- pezzi
def grafico(valori):
    if not valori:
        return ""
    massimo = max(v for _, v in valori) or 1
    n = len(valori)
    L, H = 860, 170
    passo = L / max(n, 1)
    barra = min(passo * 0.5, 46)
    pezzi = ['<svg viewBox="0 0 %d %d" class="grafico" role="img">' % (L, H),
             '<line x1="0" y1="%d" x2="%d" y2="%d" stroke="rgba(243,241,234,0.12)"/>' % (H - 24, L, H - 24)]
    for i, (etichetta, valore) in enumerate(valori):
        h = max(2, (H - 40) * valore / massimo)
        x = i * passo + (passo - barra) / 2
        y = H - 24 - h
        pezzi.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="#FF4D1C" rx="2" opacity="%.2f"/>'
                     % (x, y, barra, h, 0.35 + 0.65 * (valore / massimo)))
        pezzi.append('<text x="%.1f" y="%d" text-anchor="middle" class="asse">%s</text>'
                     % (x + barra / 2, H - 8, html.escape(etichetta)))
        if valore == massimo or i == n - 1:
            pezzi.append('<text x="%.1f" y="%.1f" text-anchor="middle" class="valore">%s</text>'
                         % (x + barra / 2, max(12, y - 6), html.escape(it(valore))))
    pezzi.append("</svg>")
    return "\n".join(pezzi)


def barre(voci):
    """voci = [(nome, valore, testo, nota)] — barre orizzontali, come una classifica."""
    massimo = max((v for _, v, _, _ in voci), default=1) or 1
    pezzi = ['<div class="barre">']
    for nome, valore, testo, nota in voci:
        larghezza = max(2, 100 * valore / massimo)
        pezzi.append('<div class="barra"><div class="nome">%s</div>'
                     '<div class="pista"><div class="pieno" style="width:%.1f%%"></div></div>'
                     '<div class="val">%s%s</div></div>'
                     % (html.escape(nome), larghezza, html.escape(testo),
                        "<small>%s</small>" % html.escape(nota) if nota else ""))
    pezzi.append("</div>")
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


def chiuso(titolo, corpo):
    return '<details><summary>%s</summary><div class="corpo">%s</div></details>' % (
        html.escape(titolo), corpo)


def numero(etichetta, valore, nota=""):
    return ('<div class="numero"><span>%s</span><strong>%s</strong>%s</div>'
            % (html.escape(etichetta), html.escape(valore),
               '<em>%s</em>' % html.escape(nota) if nota else ""))


def verdetto(frase, sotto):
    return '<div class="verdetto"><strong>%s</strong><span>%s</span></div>' % (frase, sotto)


def sezione(etichetta, titolo, corpo):
    return "\n".join([
        "<section><div class=\"dentro\">",
        '<p class="etichetta">%s</p>' % html.escape(etichetta),
        "<h2>%s</h2>" % html.escape(titolo),
        corpo,
        "</div></section>",
    ])


# --------------------------------------------------------------------------- pagina
def pagina(mese: str) -> str:
    flussi = carica(CFG.istantanee / mese / "flussi.json") or {}
    qualita = carica(CFG.istantanee / mese / "qualita_anac.json") or {}
    pnrr = carica(CFG.istantanee / mese / "pnrr.json") or {}
    appalti = carica(CFG.istantanee / mese / "appalti.json") or {}
    vince = carica(CFG.istantanee / mese / "chi_vince.json") or {}
    sent = carica(CFG.istantanee / mese / "sentinelle.json") or {}

    serie = appalti.get("serie_nazionale") or []
    # il mese dei titoli è l'ultimo **chiuso**: i file ANAC sono delta pubblicati il 1° del mese
    # dopo, quindi il mese in corso ha uno o due giorni di dati (a dicembre: il 1° dicembre)
    mese_pieno = appalti.get("mese_pieno") or mese
    parziale = appalti.get("mese_in_corso") or None
    mese_voce = next((x for x in serie if x["mese"] == mese_pieno), None)
    etichetta_mese = mese_in_parole(mese_pieno)
    t_pnrr = pnrr.get("totale") or {}
    c_vince = vince.get("concentrazione") or {}

    p = ["<!doctype html>", '<html lang="it">', "<head>", '<meta charset="utf-8" />',
         '<meta name="viewport" content="width=device-width, initial-scale=1" />',
         "<title>FollowCUP · i numeri</title>",
         '<meta name="description" content="Gli appalti pubblici, il PNRR e i loro aggiudicatari nei '
         'dati aperti italiani: quanti bandi, quanto vale quello tipico, quanta parte è affidamento '
         'diretto." />',
         '<link rel="preconnect" href="https://fonts.googleapis.com">',
         '<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">',
         "<style>%s</style>" % CSS, "</head>", "<body>"]

    p.append('<div class="console-bar"><span class="console-wordmark">FollowCUP</span>'
             '<span class="console-section">numeri · al %s</span></div>'
             % date.today().strftime("%d/%m/%Y"))

    # ---------------------------------------------------------------- testata
    p.append('<header class="hero"><div class="dentro">')
    p.append('<p class="occhiello">I numeri, mese per mese</p>')
    p.append("<h1>Quello che i dati aperti dicono.<em>dati al %s</em></h1>"
             % date.today().strftime("%d/%m/%Y"))
    p.append('<p class="sotto">Appalti, PNRR, aggiudicatari: tutto da fonti pubbliche, lette dai nostri '
             'script e passate da 26 controlli prima di essere pubblicate. Ogni numero ha accanto '
             'che cosa vuol dire e che cosa no.</p>')
    p.append('<div class="agganci">')
    if mese_voce:
        p.append('<a class="aggancio" href="#appalti"><span>appalti · %s</span><strong>%s €</strong>'
                 '<em>il bando tipico</em></a>' % (etichetta_mese, it(mese_voce["importo_mediano"])))
        p.append('<a class="aggancio" href="#appalti"><span>affidamenti diretti</span><strong>%s%%</strong>'
                 '<em>dei bandi pubblicati</em></a>' % it(mese_voce["quota_affidamenti_diretti"], 1))
    if t_pnrr:
        p.append('<a class="aggancio" href="#pnrr"><span>PNRR pagato</span><strong>%s</strong>'
                 '<em>%s%% del finanziato</em></a>'
                 % (milioni(t_pnrr.get("pagato")), it(pnrr.get("totale_quota_pagata"), 1)))
    if c_vince:
        p.append('<a class="aggancio" href="#vince"><span>chi vince</span><strong>%s %%</strong>'
                 '<em>dei CIG alle prime 100 imprese</em></a>'
                 % it((c_vince.get("primi_100") or {}).get("quota"), 1))
    p.append("</div>")
    p.append('<a class="indietro" href="index.html">&larr; la verifica di un CUP</a>')
    p.append("</div></header>")
    p.append("<main>")

    # ---------------------------------------------------------------- appalti
    if mese_voce:
        corpo = [verdetto(
            "Il bando tipico vale <b>%s euro</b>, e il <b>%s%%</b> dei bandi è affidamento diretto."
            % (it(mese_voce["importo_mediano"]), it(mese_voce["quota_affidamenti_diretti"], 1)),
            "Nel mese chiuso di %s: %s CIG pubblicati, di cui %s senza gara; con procedura aperta "
            "solo il %s%%.%s"
            % (etichetta_mese, it(mese_voce["cig"]), it(mese_voce["affidamenti_diretti"]),
               it(mese_voce["quota_gare_aperte"], 1),
               (" Il mese in corso (%s) ha per ora %s CIG: i dati arrivano al %s."
                % (mese_in_parole(parziale["mese"]), it(parziale["cig"]), parziale["copertura"]))
               if parziale else ""))]
        corpo.append('<div class="colonne">')
        corpo.append(numero("CIG pubblicati", it(mese_voce["cig"]), "nel mese"))
        corpo.append(numero("importo mediano", it(mese_voce["importo_mediano"]) + " €", "metà dei bandi sta sotto"))
        corpo.append(numero("oltre 50 milioni", it(mese_voce["bandi_oltre_50_milioni"]),
                            "%s%% dei bandi" % it(mese_voce["quota_oltre_50_milioni"], 1)))
        corpo.append(numero("senza comune", it(mese_voce["quota_senza_luogo"], 1) + " %", "fuori dalla classifica"))
        corpo.append("</div>")
        ultimi = serie[-12:]
        corpo.append(grafico([(x["mese"][5:], x["cig"]) for x in ultimi]))
        comuni = appalti.get("comuni") or []
        if comuni:
            corpo.append('<p class="etichetta">Dove si bandisce di più · %s</p>'
                         % mese_in_parole(appalti.get("mese_classifica") or mese))
            corpo.append(barre([(c["comune"], c["cig"], it(c["cig"]),
                                 "%s ab. · %s%% diretti" % (it(c["popolazione"]),
                                                            it(c["quota_affidamenti_diretti"], 0)))
                                for c in comuni[:8]]))
        righe = [[mese_in_parole(x["mese"]), it(x["cig"]), it(x["importo_mediano"]) + " €",
                  it(x["quota_affidamenti_diretti"], 1) + " %", it(x["quota_gare_aperte"], 1) + " %"]
                 for x in reversed(ultimi)]
        corpo.append(chiuso("Tutti i numeri, mese per mese",
                            tabella(["mese", "CIG", "importo mediano", "affidamenti diretti",
                                     "gare aperte"], righe, numeriche=(1, 2, 3, 4))))
        righe = [[k, it(v), it(100 * v / (mese_voce["cig"] or 1), 1) + " %"]
                 for k, v in (mese_voce.get("per_classe") or {}).items()]
        corpo.append(chiuso("Come sono fatti i bandi del mese",
                            tabella(["classe di importo", "CIG", "quota"], righe, numeriche=(1, 2))))
        if comuni:
            righe = [[c["comune"], it(c["popolazione"]), it(c["cig"]),
                      it(c["cig_per_10mila_abitanti"], 1) if c["cig_per_10mila_abitanti"] else "n.d.",
                      it(c["importo_mediano"]) + " €", it(c["quota_affidamenti_diretti"], 1) + " %"]
                     for c in comuni[:20]]
            corpo.append(chiuso("Classifica dei comuni, per numero di bandi",
                                tabella(["comune", "abitanti", "CIG", "CIG ogni 10mila",
                                         "importo mediano", "affidamenti diretti"], righe,
                                        numeriche=(1, 2, 3, 4, 5))))
        corpo.append('<div class="nota"><b>Perché la mediana e non il totale</b>Nella banca dati ANAC '
                     'ci sono importi impossibili: in un solo mese 833 bandi sopra il miliardo di euro, '
                     'con valori ripetuti a milioni. Le somme risultano alterate, mentre la mediana non cambia: '
                     'la classifica dei comuni va per numero di bandi, non per importo.</div>')
        p.append('<a id="appalti"></a>')
        p.append(sezione("01 · appalti pubblici", "Quanto si spende, e come viene affidato",
                         "\n".join(corpo)))

    # ---------------------------------------------------------------- PNRR
    if pnrr.get("missioni"):
        corpo = [verdetto(
            "Su <b>%s</b> finanziati dal PNRR ne sono pagati <b>%s</b>: il <b>%s%%</b>."
            % (milioni(t_pnrr.get("finanziamento_pnrr")), milioni(t_pnrr.get("pagato")),
               it(pnrr.get("totale_quota_pagata"), 1)),
            "%s progetti in %d missioni. %s hanno già passato la data di fine prevista senza una "
            "data effettiva." % (it(t_pnrr.get("cup")), len(pnrr["missioni"]), it(t_pnrr.get("scaduti"))))]
        corpo.append('<div class="colonne">')
        corpo.append(numero("progetti PNRR", it(t_pnrr.get("cup")), "un progetto per CUP"))
        corpo.append(numero("finanziato PNRR", milioni(t_pnrr.get("finanziamento_pnrr")), "solo quota PNRR"))
        corpo.append(numero("in corso", it(t_pnrr.get("in_corso")), "conclusi: %s" % it(t_pnrr.get("conclusi"))))
        corpo.append(numero("scaduti", it(t_pnrr.get("scaduti")), "fine prevista passata"))
        corpo.append("</div>")
        corpo.append('<p class="etichetta">Quanto è pagato, missione per missione</p>')
        corpo.append(barre([("%s %s" % (k, NOMI_MISSIONI.get(k, "")), m["quota_pagata"] or 0,
                             it(m["quota_pagata"], 1) + " %",
                             "%s su %s" % (milioni(m["pagato"]), milioni(m["finanziamento_pnrr"])))
                            for k, m in pnrr["missioni"].items()]))
        righe = [[k, NOMI_MISSIONI.get(k, k), it(m["cup"]), milioni(m["finanziamento_pnrr"]),
                  milioni(m["pagato"]), it(m["quota_pagata"], 1) + " %", it(m["scaduti"])]
                 for k, m in pnrr["missioni"].items()]
        corpo.append(chiuso("La tabella delle missioni",
                            tabella(["", "missione", "progetti", "finanziato", "pagato", "quota pagata",
                                     "scaduti"], righe, numeriche=(2, 3, 4, 5, 6))))
        corpo.append('<div class="nota"><b>Attenzione alla data dell\'anagrafica</b>I progetti sono del '
                     'file con estrazione %s; i pagamenti di un altro rilascio (%s). Un progetto la cui '
                     'fine prevista cade dopo quella data risulta «scaduto» anche se nel frattempo è '
                     'stato chiuso.</div>'
                     % (html.escape(pnrr["fonti"].get("estrazione_progetti") or "n.d."),
                        html.escape(pnrr["fonti"].get("estrazione_pagamenti") or "n.d.")))
        p.append('<a id="pnrr"></a>')
        p.append(sezione("02 · PNRR", "Finanziato, pagato, e a che punto", "\n".join(corpo)))

    # ---------------------------------------------------------------- chi vince
    if vince.get("imprese"):
        prima = (vince.get("primi") or [{}])[0]
        corpo = [verdetto(
            "Il <b>%s%%</b> delle imprese ha vinto un solo CIG; le prime cento prendono il "
            "<b>%s%%</b> dei contratti."
            % (it(c_vince.get("quota_imprese_con_un_solo_cig"), 0), it(c_vince["primi_100"]["quota"], 0)),
            "%s imprese su %s CIG aggiudicati. In testa %s: %s CIG vinti, importo mediano %s euro."
            % (it(vince["imprese"]), it(vince["cig_aggiudicati"]),
               html.escape((prima.get("denominazione") or "")[:40]),
               it(prima.get("cig_vinti")), it(prima.get("importo_mediano"))))]
        corpo.append('<p class="etichetta">Le prime imprese per CIG vinti</p>')
        corpo.append(barre([(v["denominazione"][:36], v["cig_vinti"], it(v["cig_vinti"]),
                             "mediana %s €" % it(v["importo_mediano"]))
                            for v in (vince.get("primi") or [])[:8]]))
        corpo.append('<div class="colonne">')
        corpo.append(numero("prime 10 imprese", it(c_vince["primi_10"]["quota"], 1) + " %", "dei CIG"))
        corpo.append(numero("prime 100", it(c_vince["primi_100"]["quota"], 1) + " %", "dei CIG"))
        corpo.append(numero("prime 1.000", it(c_vince["primi_1000"]["quota"], 1) + " %", "dei CIG"))
        corpo.append(numero("un solo CIG vinto", it(c_vince["quota_imprese_con_un_solo_cig"], 1) + " %",
                            it(c_vince["imprese_con_un_solo_cig"]) + " imprese"))
        corpo.append("</div>")
        righe = [[v["denominazione"][:46], it(v["cig_vinti"]),
                  it(v["importo_mediano"]) + " €" if v["importo_mediano"] is not None else "n.d.",
                  milioni(v["importo_totale"]) if v["importo_totale"] is not None else "n.d."]
                 for v in (vince.get("primi") or [])]
        corpo.append(chiuso("Le %d imprese in testa" % len(vince.get("primi") or []),
                            tabella(["impresa", "CIG vinti", "importo mediano", "importo totale"],
                                    righe, numeriche=(1, 2, 3))))
        corpo.append('<div class="nota"><b>Vincere molti CIG non è un illecito</b>Ci sono imprese che '
                     'forniscono materiale sanitario o servizi e prendono migliaia di affidamenti '
                     'piccoli: per questo accanto al numero c\'è la mediana, che distingue molti contratti di '
                     'piccolo importo da poche opere di grande dimensione.</div>')
        p.append('<a id="vince"></a>')
        p.append(sezione("03 · aggiudicatari", "Chi vince gli appalti", "\n".join(corpo)))

    # ---------------------------------------------------------------- qualità del dato
    if qualita.get("mesi"):
        agg = qualita.get("aggiudicazioni") or {}
        ultimo = qualita["mesi"][-1]
        corpo = [verdetto(
            "Nel file di %s, il <b>%s%%</b> delle righe è ripetuto: lo stesso CIG scritto più volte."
            % (mese_in_parole(ultimo["mese"].replace("_", "-")),
               it(100 * ultimo["righe_ripetute"] / (ultimo["righe"] or 1), 1)),
            "E il %s%% dei CIG di quel mese era già comparso in un altro file: dal 2026 i file "
            "sono delta. Chi somma i mesi senza togliere i doppioni gonfia i numeri."
            % it(100 * ultimo["gia_visti_altrove"] / (ultimo["cig_distinti"] or 1), 1))]
        corpo.append('<div class="colonne">')
        corpo.append(numero("file mensili guardati", it(len(qualita["mesi"])), "gli ultimi della serie"))
        if agg:
            corpo.append(numero("righe nelle aggiudicazioni", it(agg.get("righe")), "tutte le annualità"))
            corpo.append(numero("date illeggibili",
                                it(100 * (agg.get("data_illeggibile") or 0) / (agg.get("righe") or 1), 1) + " %",
                                "non nella forma AAAA-MM-GG"))
            corpo.append(numero("senza importo", it(agg.get("senza_importo")),
                                "%s%% delle aggiudicate"
                                % it(100 * (agg.get("senza_importo") or 0) / (agg.get("aggiudicate") or 1), 1)))
        corpo.append("</div>")
        righe = [[mese_in_parole(m["mese"].replace("_", "-")), it(m["righe"]), it(m["cig_distinti"]),
                  it(100 * m["righe_ripetute"] / (m["righe"] or 1), 1) + " %",
                  it(100 * m["senza_luogo"] / (m["cig_distinti"] or 1), 1) + " %",
                  it(100 * m["gia_visti_altrove"] / (m["cig_distinti"] or 1), 1) + " %"]
                 for m in qualita["mesi"]]
        corpo.append(chiuso("Le misure, mese per mese",
                            tabella(["mese del file", "righe", "CIG distinti", "righe ripetute",
                                     "senza luogo", "già visti altrove"], righe, numeriche=(1, 2, 3, 4, 5))))
        corpo.append('<div class="nota"><b>Che cosa dicono queste misure</b>Riguardano la qualità '
                     'della fonte, non l\'andamento della spesa: dicono quanto pesare un dato quando '
                     'lo si usa in un incrocio. I file mensili dei CIG, inoltre, non contengono il '
                     'CUP: il collegamento con il progetto si trova nel dataset «cup», pubblicato a '
                     'parte.</div>')
        p.append(sezione("04 · qualità del dato", "Quanto ci si può fidare della fonte", "\n".join(corpo)))

    # ---------------------------------------------------------------- flussi
    f = flussi.get("flussi") or {}
    finestra = flussi.get("finestra") or []
    if finestra:
        copertura = flussi.get("copertura_cig") or {}
        chiusi = [m for m in finestra if copertura.get(m) and int(copertura[m][8:10]) >= 28]
        ultimo = chiusi[-1] if chiusi else finestra[-1]
        in_corso = finestra[-1] if finestra[-1] != ultimo else None
        corpo = [verdetto(
            "A %s sono stati pubblicati <b>%s CIG</b> e <b>%s CUP</b> nuovi in tutta Italia."
            % (mese_in_parole(ultimo), it(f.get("cig", {}).get(ultimo, 0)),
               it(f.get("cup_generati", {}).get(ultimo, 0))),
            "Flussi, non giacenze: quello che nasce nel mese. Gare aggiudicate: %s, per %s.%s"
            % (it(f.get("gare_aggiudicate", {}).get(ultimo, 0)),
               milioni(f.get("importo_aggiudicato", {}).get(ultimo, 0)),
               (" Il mese in corso (%s) ha per ora %s CIG: i file ANAC arrivano al %s."
                % (mese_in_parole(in_corso), it(f.get("cig", {}).get(in_corso, 0)),
                   copertura.get(in_corso) or "n.d.")) if in_corso else ""))]
        corpo.append(grafico([(m[5:], f.get("cig", {}).get(m, 0)) for m in finestra]))
        righe = [[mese_in_parole(m), it(f.get("cup_generati", {}).get(m, 0)), it(f.get("cig", {}).get(m, 0)),
                  it(f.get("gare_aggiudicate", {}).get(m, 0)),
                  milioni(f.get("importo_aggiudicato", {}).get(m, 0)),
                  it(f.get("sal", {}).get(m, 0))] for m in reversed(finestra)]
        corpo.append(chiuso("I dodici mesi, in tabella",
                            tabella(["mese", "CUP generati in Italia", "CIG pubblicati",
                                     "gare aggiudicate", "importo aggiudicato", "SAL emessi"],
                                    righe, numeriche=(1, 2, 3, 4, 5))))
        corpo.append('<div class="nota"><b>Il dataset delle aggiudicazioni arriva più tardi</b>'
                     'Le aggiudicazioni di un mese compaiono nel dataset ANAC quando questo viene '
                     'aggiornato: i mesi più recenti dell\'anno in corso sono quindi incompleti. I '
                     'CIG pubblicati, che arrivano dai file mensili, sono invece aggiornati di mese '
                     'in mese.</div>')
        p.append(sezione("05 · flussi", "Che cosa è nuovo, mese per mese", "\n".join(corpo)))

    # ---------------------------------------------------------------- stato delle fonti
    if sent:
        voci = []
        if sent.get("anac_cig"):
            ultimo_mese = sent["anac_cig"].get("ultimo_mese") or "n.d."
            voci.append(("ANAC · CIG mensili",
                         "ultimo file: %s (%s)"
                         % (mese_in_parole(ultimo_mese.replace("_", "-")) if "_" in ultimo_mese else ultimo_mese,
                            ultimo_mese), "ok", "ok"))
        if sent.get("anac_aggiudicazioni"):
            versioni = sent["anac_aggiudicazioni"].get("versioni") or []
            voci.append(("ANAC · aggiudicazioni", "ultima versione: %s" % (versioni[-1] if versioni else "n.d."),
                         "in ritardo sul 2026", "ko"))
        if sent.get("italia_domani_pagamenti"):
            oss = sent["italia_domani_pagamenti"].get("osservazioni") or []
            voci.append(("Italia Domani · pagamenti", "osservazione dichiarata: %s" % (oss[0] if oss else "n.d."), "ok", "ok"))
        if sent.get("opencup_complessivo"):
            byte = sent["opencup_complessivo"].get("byte")
            voci.append(("OpenCUP · archivio completo", "%s GB" % it(byte / 1e9, 2) if byte else "n.d.",
                         "a richiesta", "ok"))
        if sent.get("bdap_mop"):
            manutenzione = bool(sent["bdap_mop"].get("manutenzione"))
            voci.append(("OpenBDAP · opere pubbliche",
                         "manutenzione straordinaria" if manutenzione else "risponde",
                         "non risponde" if manutenzione else "ok", "ko" if manutenzione else "ok"))
        corpo = ['<div class="fonti">']
        for nome, dettaglio, stato, classe in voci:
            corpo.append('<div class="fonte"><div>%s</div><div class="dettaglio">%s</div>'
                         '<div class="stato %s">%s</div></div>'
                         % (html.escape(nome), html.escape(dettaglio), classe, html.escape(stato)))
        corpo.append("</div>")
        corpo.append('<div class="nota" style="margin-top:26px"><b>Perché questa sezione c\'è</b>'
                     'L\'accesso ai dati non è sempre disponibile: il catalogo OpenBDAP risponde a '
                     'ogni indirizzo con la pagina che annuncia manutenzione straordinaria, e le '
                     'banche dati italiane non consentono il download dai centri di elaborazione '
                     'dati. Per questo il rinnovo gira da una rete normale, non in cloud. I limiti '
                     'si dichiarano qui, prima che se ne accorga chi legge.</div>')
        p.append(sezione("06 · stato delle fonti", "A che punto sono i dati", "\n".join(corpo)))

    p.append("</main>")
    p.append('<footer><div class="dentro">')
    p.append("<p>Numeri calcolati da <code>flussi.py</code>, <code>qualita_anac.py</code>, "
             "<code>pnrr_missioni.py</code>, <code>appalti_comune.py</code>, <code>chi_vince.py</code> "
             "sulle fonti pubbliche, e passati da 26 controlli prima di essere pubblicati. "
             "Il codice e il metodo: <a href=\"%s/tree/main/pipeline\">pipeline/</a> · "
             "le fonti: <a href=\"%s/blob/main/pipeline/MAPPA_FONTI.md\">mappa delle fonti</a> · "
             "l'indice: <a href=\"%s/releases/tag/indice-cup-cig\">CUP→CIG</a>.</p>" % (REPO, REPO, REPO))
    p.append("<p>Dati dei rispettivi titolari: ANAC CC BY 4.0 · Presidenza del Consiglio dei ministri (Italia Domani), "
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
