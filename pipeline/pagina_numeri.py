# -*- coding: utf-8 -*-
"""La pagina dei numeri: appalti, PNRR, aggiudicatari — nello stile e nel ritmo di FollowCUP.

Come è fatta. Ogni sezione dice **una frase con il numero dentro** (la tessera con la barra
arancione, come il verdetto della demo), poi mostra il grafico o le barre, e solo alla fine mette
le tabelle complete, chiuse dietro un «mostra tutti i numeri» che è HTML nativo (`<details>`),
senza JavaScript. I numeri grandi sono in Space Grotesk, le etichette in monospazio maiuscolo.

Dopo una revisione di design (19/12/2026): le barre delle classifiche sono una griglia sola (le
colonne combaciano fra una riga e l'altra), le tabelle scorrono invece di essere tagliate, il
grafico è in HTML e non in SVG (il testo resta leggibile anche da telefono), ogni blocco ha un
titolo vero per chi naviga per intestazioni, e le tabelle hanno `scope`, `caption` e intestazioni
di riga.

Uso: python pagina_numeri.py [--mese 2026-12] [--uscita .../followcup/numeri.html]
"""
import argparse
import html
import json
import re
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
REPO = "https://github.com/pascope/followcup"


def quanti_controlli() -> int:
    """Quanti controlli hanno passato questi numeri. Si contano dal codice dei validatori
    (i nomi distinti che possono rispondere), così la pagina non resta indietro quando se
    ne aggiunge uno."""
    testo = (PIPE / "validatori.py").read_text(encoding="utf-8")
    return len(set(re.findall(r'voce\(\s*"([A-Za-z0-9_]+)"', testo)))

MESI_IT = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
           "settembre", "ottobre", "novembre", "dicembre"]
MESI_BREVI = ["gen", "feb", "mar", "apr", "mag", "giu", "lug", "ago", "set", "ott", "nov", "dic"]
NOMI_MISSIONI = {
    "M1": "Digitalizzazione", "M2": "Rivoluzione verde", "M3": "Mobilità sostenibile",
    "M4": "Istruzione e ricerca", "M5": "Inclusione e coesione", "M6": "Salute",
    "M7": "REPowerEU",
}


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def miliardi(v):
    return "n.d." if v is None else it(v / 1e9, 1) + " mld €"


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def pc(v, dec=1):
    """Percentuale come si scrive in italiano: numero, virgola, spazio, simbolo."""
    return "n.d." if v is None else it(v, dec) + " %"


def carica(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8")) if percorso.exists() else None


def mese_in_parole(mese: str) -> str:
    try:
        a, m = (int(x) for x in mese.split("-"))
        return "%s %d" % (MESI_IT[m - 1], a)
    except Exception:  # noqa: BLE001
        return mese


def data_in_parole(iso) -> str:
    """'2026-12-01' -> '1° dicembre 2026'."""
    try:
        a, m, g = (int(x) for x in str(iso)[:10].split("-"))
        return "%d%s %s %d" % (g, "°" if g == 1 else "", MESI_IT[m - 1], a)
    except Exception:  # noqa: BLE001
        return str(iso or "n.d.")


def mese_breve(mese: str) -> str:
    try:
        _, m = (int(x) for x in mese.split("-"))
        return MESI_BREVI[m - 1]
    except Exception:  # noqa: BLE001
        return mese


# --------------------------------------------------------------------------- stile
CSS = """
:root{
  --cream:#13120F; --ink:#EDE9DD; --surface:#1C1A15; --muted:#A39E8F;
  --border:rgba(243,241,234,0.12); --accent:#FF4D1C; --accent-text:#FFA06B;
  --accent-soft:#2E1B10; --ok:#5FD98A; --ok-soft:#15261C;
  --danger:#FF6F61; --danger-soft:#2B1512;
  --parziale:#D4C9A8; --parziale-soft:#26231A;
  --radius:14px; --radius-sm:10px;
  --ease-out:cubic-bezier(.16,1,.3,1); --dur-fast:200ms;
  color-scheme:dark;
}
*{box-sizing:border-box;}
html{scroll-behavior:smooth; scrollbar-color:var(--border) var(--surface);}
@media (prefers-reduced-motion: reduce){ html{scroll-behavior:auto;} .scroll-meter{display:none;} }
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
.visually-hidden{position:absolute; width:1px; height:1px; padding:0; margin:-1px; overflow:hidden;
  clip:rect(0,0,0,0); white-space:nowrap; border:0;}
.console-bar{position:fixed; top:0; left:0; right:0; height:36px; z-index:50; display:flex;
  justify-content:space-between; align-items:center; padding:0 20px;
  font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.08em;
  text-transform:uppercase; background:rgba(19,18,15,.92); border-bottom:1px solid var(--border);
  backdrop-filter:blur(8px);}
.console-wordmark{color:var(--ink); font-weight:600;}
.console-section{color:var(--muted);}
.scroll-meter{position:fixed; top:36px; left:0; right:0; height:2px; background:transparent;
  z-index:49; pointer-events:none;}
.scroll-meter-fill{display:block; height:100%; width:100%; background:var(--accent);
  transform-origin:left; transform:scaleX(0);}
@supports (animation-timeline: scroll()){
  .scroll-meter-fill{animation:scrollGrow linear; animation-timeline:scroll(root);}
  @keyframes scrollGrow{to{transform:scaleX(1);}}
}
.dentro{max-width:1080px; margin:0 auto; padding:0 48px;}
a:focus-visible, summary:focus-visible, details .corpo:focus-visible{
  outline:2px solid var(--ink); outline-offset:3px; border-radius:4px;}
summary:focus-visible{outline-offset:-2px;}
header.hero{padding:104px 0 64px;}
.occhiello{font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.14em;
  text-transform:uppercase; color:var(--accent-text); margin:0 0 20px;}
h1{font-family:'Space Grotesk',sans-serif; font-size:clamp(2.5rem,5.4vw,4.4rem); font-weight:700;
  line-height:1.03; letter-spacing:-.025em; margin:0 0 22px; max-width:17ch;}
h1 .riga-2{display:block; color:var(--muted); font-size:.48em; font-weight:600;
  letter-spacing:-.005em; margin-top:.4em;}
p.sotto{max-width:60ch; color:var(--muted); margin:0; font-size:18px;}
.agganci{display:grid; grid-template-columns:repeat(auto-fit,minmax(205px,1fr)); gap:14px; margin:44px 0 0;}
.aggancio{border:1px solid var(--border); border-radius:var(--radius); padding:20px 22px;
  background:var(--surface); text-decoration:none; color:inherit; display:block;
  transition:border-color var(--dur-fast) var(--ease-out), transform var(--dur-fast) var(--ease-out);}
.aggancio:hover{border-color:var(--accent); transform:translateY(-2px);}
.aggancio span{display:block; font-family:'JetBrains Mono',monospace; font-size:13px;
  letter-spacing:.08em; text-transform:uppercase; color:var(--muted); margin-bottom:10px;}
.aggancio strong{display:block; font-family:'Space Grotesk',sans-serif;
  font-size:clamp(1.75rem,3.2vw,2.6rem); font-weight:700; letter-spacing:-.02em; line-height:1.1;
  font-variant-numeric:tabular-nums;}
.aggancio em{font-style:normal; display:block; margin-top:8px; font-size:13.5px; color:var(--muted);}
section{padding:84px 0; scroll-margin-top:56px;}
/* la cucitura fra un blocco e l'altro si ferma dove finisce il testo: da bordo a bordo
   sembrava un taglio nella pagina, non una pausa */
header.hero, section{position:relative;}
header.hero::after, section::after{content:""; position:absolute; bottom:0; left:50%;
  transform:translateX(-50%); width:min(calc(100% - 96px), 984px); height:1px;
  background:var(--border);}
.etichetta{font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.14em;
  text-transform:uppercase; color:var(--accent-text); margin:0 0 12px; font-weight:400;}
h2{font-family:'Space Grotesk',sans-serif; font-size:clamp(1.7rem,2.8vw,2.5rem); font-weight:600;
  letter-spacing:-.018em; margin:0 0 18px; max-width:24ch;}
.verdetto{position:relative; border:1px solid var(--border); border-radius:var(--radius);
  background:var(--surface); padding:30px 32px; margin:0 0 28px; overflow:hidden;
  --verdetto-barra:var(--accent); --verdetto-numero:var(--accent-text);}
.verdetto::before{content:""; position:absolute; top:0; left:0; width:100%; height:3px;
  background:var(--verdetto-barra);}
/* la barra e il numero dicono che cosa è la frase: arancione quando è il numero, sabbia quando
   è un avviso su come leggerlo */
.verdetto-cautela{--verdetto-barra:var(--parziale); --verdetto-numero:var(--parziale);}
.verdetto strong{display:block; font-family:'Space Grotesk',sans-serif;
  font-size:clamp(1.35rem,2.2vw,1.9rem); font-weight:600; letter-spacing:-.015em; line-height:1.25;}
.verdetto strong b{color:var(--verdetto-numero); font-weight:700; font-variant-numeric:tabular-nums;}
.verdetto span{display:block; margin-top:12px; color:var(--muted); font-size:15.5px;}
.colonne{display:grid; grid-template-columns:repeat(auto-fit,minmax(165px,1fr)); gap:14px; margin:0 0 30px;}
.numero{border:1px solid var(--border); border-radius:var(--radius); background:var(--surface); padding:18px 20px;}
.numero span{display:block; font-family:'JetBrains Mono',monospace; font-size:13px; letter-spacing:.08em;
  text-transform:uppercase; color:var(--muted); margin-bottom:8px;}
.numero strong{display:block; font-family:'Space Grotesk',sans-serif;
  font-size:clamp(1.75rem,3.2vw,2.6rem); font-weight:700; letter-spacing:-.02em; line-height:1.1;
  font-variant-numeric:tabular-nums;}
.numero em{font-style:normal; display:block; margin-top:8px; font-size:13px; color:var(--muted);}
/* il grafico è fatto di colonne in HTML: si adatta da sé e il testo resta del corpo della pagina */
.grafico{margin:0 0 30px;}
.colonne-barra{display:grid; grid-auto-flow:column; grid-auto-columns:minmax(0,1fr);
  gap:8px; align-items:end;}
.colonna{display:flex; flex-direction:column; align-items:center; gap:6px;}
.colonna .pista-v{width:100%; max-width:46px; height:170px; display:flex; flex-direction:column;
  justify-content:flex-end; align-items:center; border-bottom:1px solid var(--border);}
.colonna .valore{font-family:'JetBrains Mono',monospace; font-size:12px; color:var(--ink);
  white-space:nowrap; margin-bottom:5px;}
.colonna .pieno-v{width:100%; background:var(--accent); border-radius:3px 3px 0 0; min-height:2px;
  flex:0 0 auto;}
.colonna .mese{font-family:'JetBrains Mono',monospace; font-size:12px; color:var(--muted);}
/* barre orizzontali: una griglia sola per tutte le righe, così le colonne combaciano */
.barre{display:grid; grid-template-columns:minmax(110px,1.1fr) minmax(0,3fr) max-content;
  column-gap:14px; margin:0 0 30px;}
.barra{display:contents;}
/* il padding va sul nome e sul valore, non sulla pista: con box-sizing:border-box la
   pista alta 9 px si mangiava il riempimento e le barre restavano vuote */
.barra > div{border-bottom:1px solid var(--border); align-self:center;}
.barra > .nome, .barra > .val{padding:10px 0;}
.barra:last-child > div{border-bottom:none;}
.barra .nome{overflow:hidden; text-overflow:ellipsis; white-space:nowrap;}
.barra .pista{height:9px; background:rgba(243,241,234,.12); border-radius:999px; overflow:hidden;}
.barra .pieno{height:100%; background:var(--accent); border-radius:999px; opacity:.85;}
.barra .val{font-family:'JetBrains Mono',monospace; font-size:13.5px; color:var(--ink);
  text-align:right; font-variant-numeric:tabular-nums; white-space:nowrap;}
.barra .val small{display:block; color:var(--muted); font-size:12px;}
details{border:1px solid var(--border); border-radius:var(--radius); background:var(--surface);
  margin:0 0 22px;}
details summary{cursor:pointer; padding:16px 20px; font-family:'JetBrains Mono',monospace;
  font-size:12px; letter-spacing:.1em; text-transform:uppercase; color:var(--muted);
  list-style:none; display:flex; justify-content:space-between; align-items:center; gap:14px;}
details summary::-webkit-details-marker{display:none;}
details summary::after{content:"+"; color:var(--accent-text); font-size:16px; flex:none;}
details[open] summary::after{content:"\\2212";}
details summary:hover{color:var(--ink);}
/* le tabelle scorrono invece di essere tagliate: sul telefono sono più larghe del foglio */
details .corpo{padding:0 20px 6px; overflow-x:auto;}
table{border-collapse:collapse; width:100%; min-width:max-content; font-size:14.5px; margin:6px 0 18px;}
th{font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.06em; text-transform:uppercase;
  color:var(--muted); text-align:left; padding:11px 12px; border-bottom:1px solid var(--border);
  font-weight:500; white-space:nowrap;}
td{padding:11px 12px; border-bottom:1px solid var(--border);}
tbody th{font-family:'Inter',sans-serif; font-size:14.5px; letter-spacing:0; text-transform:none;
  color:var(--ink); font-weight:500; white-space:normal;}
tr:last-child td, tr:last-child th{border-bottom:none;}
td.num,th.num{text-align:right; font-variant-numeric:tabular-nums; font-family:'JetBrains Mono',monospace; font-size:13.5px;}
.nota{border-left:2px solid var(--accent); padding:16px 20px; margin:0 0 24px;
  background:rgba(46,27,16,.5); border-radius:0 var(--radius) var(--radius) 0; font-size:15px;}
.fonti + .nota{margin-top:26px;}
.nota b{display:block; font-family:'JetBrains Mono',monospace; font-size:12px; letter-spacing:.1em;
  text-transform:uppercase; color:var(--accent-text); margin-bottom:8px; font-weight:400;}
.fonti{display:table; width:100%; border-collapse:collapse;}
.fonte{display:table-row;}
.fonte > div{display:table-cell; padding:15px 16px 15px 0; border-bottom:1px solid var(--border);
  vertical-align:middle; font-size:15px;}
.fonte:last-child > div{border-bottom:none;}
.fonte > div:first-child{width:30%; color:var(--ink); padding-left:2px;}
.fonte > div:nth-child(2){color:var(--muted);}
.fonte > .stato-cella{text-align:right; padding-right:2px; white-space:nowrap;}
.fonte .stato{display:inline-block; font-family:'JetBrains Mono',monospace; font-size:12px;
  letter-spacing:.06em; text-transform:uppercase; padding:6px 12px; border-radius:999px;
  border:1px solid transparent; white-space:nowrap;}
.fonte .stato.ok{color:var(--ok); background:var(--ok-soft);}
.fonte .stato.ko{color:var(--danger); background:var(--danger-soft);}
.fonte .stato.attesa{color:var(--parziale); background:var(--parziale-soft);}
footer{padding:64px 0 80px; color:var(--muted); font-size:14px;}
footer a{color:var(--accent-text); text-decoration:none; border-bottom:1px solid rgba(255,160,107,.35);}
footer a:hover{border-bottom-color:var(--accent-text);}
.indietro{display:inline-block; margin-top:30px; font-family:'JetBrains Mono',monospace; font-size:13px;
  letter-spacing:.06em; text-transform:uppercase; color:var(--ink); text-decoration:none;
  border:1px solid var(--border); border-radius:999px; padding:10px 18px;
  transition:border-color var(--dur-fast) var(--ease-out);}
.indietro:hover{border-color:var(--accent); color:var(--accent-text);}

/* un solo punto di rottura per tutto il foglio: sotto i 640 px la pagina si stringe e basta */
@media (max-width:640px){
  body{font-size:16px;}
  .dentro{padding:0 20px;}
  header.hero{padding:56px 0 40px;}
  section{padding:56px 0;}
  footer{padding:44px 0 56px;}
  header.hero::after, section::after{width:calc(100% - 40px);}
  .verdetto{padding:22px 20px;}
  .colonna .pista-v{height:120px;}
  .colonna .valore{font-size:11px;}
  .barre{display:block;}
  .barra{display:grid; grid-template-columns:1fr auto; grid-template-areas:"nome val" "pista pista";
    gap:7px 12px; padding:12px 0; border-bottom:1px solid var(--border);}
  .barra > div{border-bottom:none; padding:0;}
  .barra:last-child{border-bottom:none;}
  .barra .nome{grid-area:nome; white-space:normal;}
  .barra .val{grid-area:val;}
  .barra .pista{grid-area:pista;}
  details .corpo{padding:0 12px 6px;}
  .fonti, .fonte, .fonte > div{display:block; width:auto;}
  .fonte{padding:16px 0; border-bottom:1px solid var(--border);}
  .fonte > div{border-bottom:none; padding:2px 0; width:auto !important;}
  .fonte > .stato-cella{text-align:left; padding-top:10px;}
}
"""


# --------------------------------------------------------------------------- pezzi
def grafico(valori, etichetta, descrizione):
    """Grafico a colonne in HTML: valori = [(mese, numero)], con la descrizione per chi non vede."""
    if not valori:
        return ""
    massimo = max(v for _, v in valori) or 1
    pezzi = ['<div class="grafico" role="img" aria-label="%s">' % html.escape(descrizione),
             '<h3 class="etichetta">%s</h3>' % html.escape(etichetta),
             '<div class="colonne-barra">']
    ultimo = len(valori) - 1
    for i, (mese, valore) in enumerate(valori):
        altezza = max(1.5, 88 * valore / massimo)
        mostra = valore == massimo or i == ultimo
        pezzi.append('<div class="colonna">'
                     '<div class="pista-v">'
                     '<span class="valore">%s</span>'
                     '<div class="pieno-v" style="height:%.1f%%"></div>'
                     '</div>'
                     '<span class="mese">%s</span></div>'
                     % (html.escape(it(valore)) if mostra else "&nbsp;",
                        altezza, html.escape(mese_breve(mese))))
    pezzi.append("</div></div>")
    return "\n".join(pezzi)


def barre(voci, massimo=None):
    """voci = [(nome, valore, testo, nota)] — barre orizzontali in una griglia sola.

    Con `massimo` la scala è fissa (per esempio 100 per le percentuali); senza, si scala al valore
    più grande.
    """
    if not voci:
        return ""
    tetto = massimo or max((v for _, v, _, _ in voci), default=1) or 1
    pezzi = ['<div class="barre">']
    for nome, valore, testo, nota in voci:
        larghezza = max(2, min(100, 100 * valore / tetto))
        pezzi.append('<div class="barra"><div class="nome">%s</div>'
                     '<div class="pista"><div class="pieno" style="width:%.1f%%"></div></div>'
                     '<div class="val">%s%s</div></div>'
                     % (html.escape(nome), larghezza, html.escape(testo),
                        "<small>%s</small>" % html.escape(nota) if nota else ""))
    pezzi.append("</div>")
    return "\n".join(pezzi)


def tabella(intestazioni, righe, numeriche=(), didascalia=None):
    pezzi = ["<table>"]
    if didascalia:
        pezzi.append('<caption class="visually-hidden">%s</caption>' % html.escape(didascalia))
    pezzi.append("<thead><tr>")
    for i, h in enumerate(intestazioni):
        pezzi.append('<th scope="col" class="num">%s</th>' % html.escape(h) if i in numeriche
                     else '<th scope="col">%s</th>' % html.escape(h))
    pezzi.append("</tr></thead><tbody>")
    for riga in righe:
        celle = []
        for i, c in enumerate(riga):
            if i == 0:
                celle.append('<th scope="row">%s</th>' % c)
            elif i in numeriche:
                celle.append('<td class="num">%s</td>' % c)
            else:
                celle.append("<td>%s</td>" % c)
        pezzi.append("<tr>" + "".join(celle) + "</tr>")
    pezzi.append("</tbody></table>")
    return "\n".join(pezzi)


def chiuso(titolo, corpo):
    return ('<details><summary>%s</summary><div class="corpo" tabindex="0" role="group" '
            'aria-label="tabella, scorre in orizzontale">%s</div></details>'
            % (html.escape(titolo), corpo))


def numero(etichetta, valore, nota=""):
    return ('<div class="numero"><span>%s</span><strong>%s</strong>%s</div>'
            % (html.escape(etichetta), html.escape(valore),
               '<em>%s</em>' % html.escape(nota) if nota else ""))


def _quota_famiglia(famiglie, chiave):
    """La quota di una famiglia di finanziamento, se c'è."""
    for f in famiglie:
        if f.get("chiave") == chiave:
            return f.get("quota")
    return None


def verdetto(frase, sotto, tipo=""):
    """La tessera con la frase del numero. Con tipo="cautela" la barra in cima diventa sabbia:
    si usa quando la frase non è solo un numero ma un avviso su come leggerlo."""
    classe = "verdetto verdetto-%s" % tipo if tipo else "verdetto"
    return '<div class="%s"><strong>%s</strong><span>%s</span></div>' % (classe, frase, sotto)


def sezione(ancora, occhiello, titolo, corpo):
    return "\n".join([
        '<section id="%s" aria-labelledby="tit-%s"><div class="dentro">' % (ancora, ancora),
        '<p class="etichetta">%s</p>' % html.escape(occhiello),
        '<h2 id="tit-%s">%s</h2>' % (ancora, html.escape(titolo)),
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
    avanz = carica(CFG.istantanee / mese / "avanzamento.json") or {}
    finanz = carica(CFG.istantanee / mese / "finanziamento.json") or {}
    sub = carica(CFG.istantanee / mese / "subappalti.json") or {}
    sent = carica(CFG.istantanee / mese / "sentinelle.json") or {}

    serie = appalti.get("serie_nazionale") or []
    mese_pieno = appalti.get("mese_pieno") or mese
    parziale = appalti.get("mese_in_corso") or None
    mese_voce = next((x for x in serie if x["mese"] == mese_pieno), None)
    etichetta_mese = mese_in_parole(mese_pieno)
    copertura = (parziale or {}).get("copertura")
    t_pnrr = pnrr.get("totale") or {}
    c_vince = vince.get("concentrazione") or {}
    agg = qualita.get("aggiudicazioni") or {}
    oggi = date.today()

    p = ["<!doctype html>", '<html lang="it">', "<head>", '<meta charset="utf-8" />',
         '<meta name="viewport" content="width=device-width, initial-scale=1" />',
         "<title>FollowCUP · i numeri</title>",
         '<meta name="description" content="Gli appalti pubblici, il PNRR e i loro aggiudicatari nei '
         'dati aperti italiani: quanti bandi, quanto vale quello tipico, quanta parte è affidamento '
         'diretto." />',
         '<link rel="icon" href="data:image/svg+xml,%3Csvg xmlns=\'http://www.w3.org/2000/svg\' '
         'viewBox=\'0 0 100 100\'%3E%3Crect width=\'100\' height=\'100\' rx=\'20\' fill=\'%2313120F\'/%3E'
         '%3Ccircle cx=\'50\' cy=\'50\' r=\'28\' fill=\'%23FF4D1C\'/%3E%3C/svg%3E" />',
         '<link rel="alternate" type="application/rss+xml" title="FollowCUP — i numeri dei dati '
         'aperti" href="feed.xml" />',
         '<link rel="preconnect" href="https://fonts.googleapis.com">',
         '<link href="https://fonts.googleapis.com/css2?family=Space+Grotesk:wght@500;600;700&family=Inter:wght@400;500;600&family=JetBrains+Mono:wght@400;500&display=swap" rel="stylesheet">',
         "<style>%s</style>" % CSS, "</head>", "<body>"]

    p.append('<div class="console-bar" aria-hidden="true">'
             '<span class="console-wordmark">FollowCUP</span>'
             '<span class="console-section">numeri · %s</span></div>' % etichetta_mese)
    p.append('<div class="scroll-meter" aria-hidden="true"><span class="scroll-meter-fill"></span></div>')

    # ---------------------------------------------------------------- testata
    p.append('<header class="hero"><div class="dentro">')
    p.append('<p class="occhiello">I numeri, mese per mese</p>')
    p.append('<h1>Quello che i dati aperti dicono.'
             '<span class="riga-2">numeri di %s%s</span></h1>'
             % (etichetta_mese, ", aggiornati al %s" % data_in_parole(copertura) if copertura else ""))
    p.append('<p class="sotto">Appalti, PNRR, aggiudicatari: tutto da fonti pubbliche, lette dai nostri '
             'script e passate da %d controlli prima di essere pubblicate. Ogni numero ha accanto '
             'che cosa vuol dire e che cosa no.</p>' % quanti_controlli())
    p.append('<nav class="agganci" aria-label="Le sezioni della pagina">')
    if mese_voce:
        p.append('<a class="aggancio" href="#appalti"><span>CIG pubblicati</span><strong>%s</strong>'
                 '<em>nel mese di %s</em></a>' % (it(mese_voce["cig"]), etichetta_mese))
    if finanz.get("famiglie"):
        prima_famiglia = finanz["famiglie"][0]
        p.append('<a class="aggancio" href="#finanzia"><span>chi paga le opere</span>'
                 '<strong>%s</strong><em>%s: la quota più grande</em></a>'
                 % (pc(prima_famiglia.get("quota")), html.escape(prima_famiglia["nome"])))
    if t_pnrr:
        p.append('<a class="aggancio" href="#pnrr"><span>PNRR finanziato</span><strong>%s</strong>'
                 '<em>milioni di euro, su %s progetti</em></a>'
                 % (it((t_pnrr.get("finanziamento_pnrr") or 0) / 1e6, 1), it(t_pnrr.get("cup"))))
    if avanz.get("sal"):
        p.append('<a class="aggancio" href="#avanzamento"><span>lavori in ritardo</span>'
                 '<strong>%s</strong><em>degli stati di avanzamento, su %s CIG</em></a>'
                 % (pc(avanz["sal"].get("quota_ritardo")), it(avanz.get("cig"))))
    if c_vince:
        p.append('<a class="aggancio" href="#vince"><span>imprese aggiudicatarie</span><strong>%s</strong>'
                 '<em>su %s CIG</em></a>' % (it(vince.get("imprese")), it(vince.get("cig_aggiudicati"))))
    if sub.get("subappalti"):
        p.append('<a class="aggancio" href="#subappalto"><span>gare con un subappalto</span>'
                 '<strong>%s</strong><em>su %s imprese subappaltatrici</em></a>'
                 % (it(sub.get("cig")), it(sub.get("subappaltatrici"))))
    if agg:
        p.append('<a class="aggancio" href="#qualita"><span>righe ANAC</span>'
                 '<strong>%s</strong><em>aggiudicazioni, tutte le annualità</em></a>' % it(agg.get("righe")))
    p.append("</nav>")
    p.append('<a class="indietro" href="index.html">&larr; Torna alla verifica di un CUP</a>')
    p.append("</div></header>")
    p.append("<main>")

    # ---------------------------------------------------------------- appalti
    if mese_voce:
        corpo = [verdetto(
            "Il bando tipico vale <b>%s euro</b>, e il <b>%s</b> dei bandi è affidamento diretto."
            % (it(mese_voce["importo_mediano"]), pc(mese_voce["quota_affidamenti_diretti"])),
            "Nel mese chiuso di %s: %s CIG pubblicati, di cui %s senza gara; con procedura aperta "
            "solo il %s.%s"
            % (etichetta_mese, it(mese_voce["cig"]), it(mese_voce["affidamenti_diretti"]),
               pc(mese_voce["quota_gare_aperte"]),
               (" Il mese in corso (%s) ha per ora %s CIG: i dati arrivano al %s."
                % (mese_in_parole(parziale["mese"]), it(parziale["cig"]), data_in_parole(parziale["copertura"])))
               if parziale else ""))]
        corpo.append('<div class="colonne">')
        corpo.append(numero("comuni con almeno un bando", it(appalti.get("comuni_con_bandi")),
                            "nel mese chiuso"))
        corpo.append(numero("bandi oltre 50 milioni", it(mese_voce["bandi_oltre_50_milioni"]),
                            "%s dei bandi" % pc(mese_voce["quota_oltre_50_milioni"])))
        corpo.append(numero("senza luogo dichiarato", pc(mese_voce["quota_senza_luogo"]),
                            "resta fuori dalle classifiche per comune"))
        corpo.append("</div>")
        ultimi = serie[-12:]
        corpo.append(grafico([(x["mese"], x["cig"]) for x in ultimi],
                             "CIG pubblicati, mese per mese",
                             "CIG pubblicati nei dodici mesi: minimo %s, massimo %s, in %s."
                             % (it(min(x["cig"] for x in ultimi)), it(max(x["cig"] for x in ultimi)),
                                mese_in_parole(max(ultimi, key=lambda x: x["cig"])["mese"]))))
        comuni = appalti.get("comuni") or []
        if comuni:
            corpo.append('<h3 class="etichetta">Dove si bandisce di più · %s</h3>'
                         % mese_in_parole(appalti.get("mese_classifica") or mese))
            corpo.append(barre([(c["comune"], c["cig"], it(c["cig"]),
                                 "%s abitanti · %s diretti" % (it(c["popolazione"]),
                                                              pc(c["quota_affidamenti_diretti"], 0)))
                                for c in comuni[:8]]))
        righe = [[mese_in_parole(x["mese"]), it(x["cig"]), it(x["importo_mediano"]) + " €",
                  pc(x["quota_affidamenti_diretti"]), pc(x["quota_gare_aperte"])]
                 for x in reversed(ultimi)]
        corpo.append(chiuso("Tutti i numeri, mese per mese",
                            tabella(["mese", "CIG", "importo mediano", "affidamenti diretti",
                                     "gare aperte"], righe, numeriche=(1, 2, 3, 4),
                                    didascalia="CIG pubblicati per mese, importo mediano e quota di "
                                              "affidamenti diretti")))
        righe = [[k, it(v), pc(100 * v / (mese_voce["cig"] or 1))]
                 for k, v in (mese_voce.get("per_classe") or {}).items()]
        corpo.append(chiuso("Come sono fatti i bandi del mese",
                            tabella(["classe di importo", "CIG", "quota"], righe, numeriche=(1, 2),
                                    didascalia="Bandi del mese per classe di importo")))
        if comuni:
            righe = [[c["comune"], it(c["popolazione"]), it(c["cig"]),
                      it(c["cig_per_10mila_abitanti"], 1) if c["cig_per_10mila_abitanti"] else "n.d.",
                      it(c["importo_mediano"]) + " €", pc(c["quota_affidamenti_diretti"])]
                     for c in comuni[:20]]
            corpo.append(chiuso("Classifica dei comuni, per numero di bandi",
                                tabella(["comune", "abitanti", "CIG", "CIG ogni 10mila",
                                         "importo mediano", "affidamenti diretti"], righe,
                                        numeriche=(1, 2, 3, 4, 5),
                                        didascalia="I venti comuni con più bandi nel mese chiuso")))
        corpo.append('<div class="nota"><b>Perché la mediana e non il totale</b>Nella banca dati ANAC '
                     'ci sono importi impossibili: in un solo mese 833 bandi sopra il miliardo di euro, '
                     'con valori ripetuti a milioni. Le somme risultano alterate, mentre la mediana non '
                     'cambia: la classifica dei comuni va per numero di bandi, non per importo.</div>')
        p.append(sezione("appalti", "01 · appalti pubblici", "Quanto si spende, e come viene affidato",
                         "\n".join(corpo)))

    # ---------------------------------------------------------------- chi paga le opere
    if finanz.get("famiglie"):
        fam = finanz["famiglie"]
        nf_f = finanz.get("numero_fonti") or {}
        pr_f = finanz.get("privati") or {}
        co_f = finanz.get("copertura_anni") or {}
        corpo = [verdetto(
            "L'ente che appalta mette il <b>%s</b> dei soldi, lo Stato il <b>%s</b>; i privati "
            "l'<b>%s</b>." % (pc(fam[0].get("quota")), pc(_quota_famiglia(fam, "stato")),
                              pc(pr_f.get("quota"))),
            "Su %s opere con un finanziamento dichiarato (%s in tutto, ordine di grandezza): "
            "l'opera tipica vale %s euro e nel %s dei casi ha <b>una sola</b> fonte."
            % (it(finanz.get("righe_con_fonte")), miliardi(finanz.get("totale")),
               it(finanz.get("mediana_opera")), pc(nf_f.get("quota_una"))))]
        corpo.append('<div class="colonne">')
        corpo.append(numero("opere con una fonte", it(nf_f.get("una")), "una sola voce di copertura"))
        corpo.append(numero("una sola fonte", pc(nf_f.get("quota_una")), "delle opere con finanziamento"))
        corpo.append(numero("fonti per opera", it(nf_f.get("media"), 2), "in media"))
        corpo.append(numero("senza nessuna fonte", it(finanz.get("senza_fonte")),
                            "%s delle righe" % pc(finanz.get("quota_senza_fonte"))))
        corpo.append("</div>")
        corpo.append('<h3 class="etichetta">Chi mette i soldi, per famiglia</h3>')
        corpo.append(barre([(f["nome"], round(f.get("quota") or 0, 1), pc(f.get("quota")),
                             "%s · %s opere" % (miliardi(f.get("importo")), it(f.get("righe"))))
                            for f in fam], massimo=100))
        righe = [[v["nome"], miliardi(v["importo"]), pc(v.get("quota")), it(v.get("righe")),
                  it(v.get("mediana")) + " €" if v.get("mediana") is not None else "n.d."]
                 for v in (finanz.get("composizione") or [])]
        corpo.append(chiuso("Le tredici voci del dataset, in ordine di importo",
                            tabella(["voce di finanziamento", "importo", "quota", "opere",
                                     "importo mediano"], righe, numeriche=(1, 2, 3, 4),
                                    didascalia="Voci di copertura finanziaria delle opere "
                                              "pubbliche, per importo dichiarato")))
        if finanz.get("per_anno"):
            righe = [[str(a["anno"]), it(a["opere"]), miliardi(a["totale"]),
                      pc((a.get("quote") or {}).get("ente")), pc((a.get("quote") or {}).get("stato")),
                      pc((a.get("quote") or {}).get("vincolate")),
                      pc((a.get("quote") or {}).get("privati"))]
                     for a in reversed(finanz["per_anno"])]
            corpo.append(chiuso("Chi paga, anno per anno",
                                tabella(["anno", "opere", "totale", "l'ente", "lo Stato",
                                         "risorse vincolate", "i privati"], righe,
                                        numeriche=(1, 2, 3, 4, 5, 6),
                                        didascalia="Quota di ogni famiglia sul totale "
                                                  "finanziato, per anno di pubblicazione della "
                                                  "gara")))
        corpo.append('<div class="nota"><b>Che cosa si vede e che cosa no</b>Le «risorse vincolate» '
                     'sono la famiglia da cui passano i fondi comunitari e il PNRR: il dataset non '
                     'ha una colonna «PNRR», quindi il finanziamento europeo si legge lì. La lettura '
                     'per anno copre solo le opere presenti anche nell\'archivio dei bandi (%s: '
                     'l\'anno è quello di pubblicazione della gara).</div>'
                     % pc(co_f.get("quota_con_anno")))
        p.append(sezione("finanzia", "02 · chi paga le opere",
                         "Di chi sono i soldi che pagano le opere", "\n".join(corpo)))

    # ---------------------------------------------------------------- PNRR
    if pnrr.get("missioni"):
        corpo = [verdetto(
            "Su <b>%s</b> finanziati dal PNRR ne sono pagati <b>%s</b>: il <b>%s</b>."
            % (milioni(t_pnrr.get("finanziamento_pnrr")), milioni(t_pnrr.get("pagato")),
               pc(pnrr.get("totale_quota_pagata"))),
            "%s progetti in %d missioni. %s hanno già passato la data di fine prevista senza una "
            "data effettiva." % (it(t_pnrr.get("cup")), len(pnrr["missioni"]), it(t_pnrr.get("scaduti"))))]
        corpo.append('<div class="colonne">')
        corpo.append(numero("progetti PNRR", it(t_pnrr.get("cup")), "un progetto per CUP"))
        corpo.append(numero("finanziato PNRR", milioni(t_pnrr.get("finanziamento_pnrr")), "solo quota PNRR"))
        corpo.append(numero("in corso", it(t_pnrr.get("in_corso")), "conclusi: %s" % it(t_pnrr.get("conclusi"))))
        corpo.append(numero("scaduti", it(t_pnrr.get("scaduti")), "fine prevista passata"))
        corpo.append("</div>")
        corpo.append('<h3 class="etichetta">Quanto è pagato, missione per missione</h3>')
        corpo.append(barre([("%s %s" % (k, NOMI_MISSIONI.get(k, "")), m["quota_pagata"] or 0,
                             pc(m["quota_pagata"]),
                             "%s su %s" % (milioni(m["pagato"]), milioni(m["finanziamento_pnrr"])))
                            for k, m in pnrr["missioni"].items()], massimo=100))
        righe = [["%s %s" % (k, NOMI_MISSIONI.get(k, "")), it(m["cup"]), milioni(m["finanziamento_pnrr"]),
                  milioni(m["pagato"]), pc(m["quota_pagata"]), it(m["scaduti"])]
                 for k, m in pnrr["missioni"].items()]
        corpo.append(chiuso("La tabella delle missioni",
                            tabella(["missione", "progetti", "finanziato", "pagato", "quota pagata",
                                     "scaduti"], righe, numeriche=(1, 2, 3, 4, 5),
                                    didascalia="PNRR per missione: progetti, finanziato, pagato e scaduti")))
        corpo.append('<div class="nota"><b>Attenzione alla data dell\'anagrafica</b>I progetti sono del '
                     'file con estrazione %s; i pagamenti di un altro rilascio (%s). Un progetto la cui '
                     'fine prevista cade dopo quella data risulta «scaduto» anche se nel frattempo è '
                     'stato chiuso.</div>'
                     % (html.escape(pnrr["fonti"].get("estrazione_progetti") or "n.d."),
                        html.escape(pnrr["fonti"].get("estrazione_pagamenti") or "n.d.")))
        p.append(sezione("pnrr", "03 · PNRR", "Finanziato, pagato, e a che punto", "\n".join(corpo)))

    # ---------------------------------------------------------------- avanzamento dei lavori
    if avanz.get("sal"):
        s_av = avanz["sal"]
        r_av = avanz.get("ritardi") or {}
        c_av = avanz.get("certificazione") or {}
        p_av = avanz.get("proroghe") or {}
        anni_av = avanz.get("per_anno") or []
        corpo = [verdetto(
            "Il <b>%s</b> degli stati di avanzamento è <b>in ritardo</b>: %s su %s."
            % (pc(s_av.get("quota_ritardo")), it(s_av.get("in_ritardo")), it(s_av.get("totale"))),
            "Su %s CIG con almeno un SAL, dal %d. Quando un ritardo c'è, la metà dei casi sta "
            "entro %s giorni; %s ritardi superano l'anno."
            % (it(avanz.get("cig")), anni_av[0]["anno"] if anni_av else 0,
               it(r_av.get("giorni_mediana")), it(r_av.get("oltre_un_anno"))))]
        corpo.append('<div class="colonne">')
        corpo.append(numero("CIG con un SAL", it(avanz.get("cig")), "almeno uno stato di avanzamento"))
        corpo.append(numero("SAL emessi", it(s_av.get("totale")), "dal %d a oggi"
                            % (anni_av[0]["anno"] if anni_av else 0)))
        corpo.append(numero("pagamento certificato", pc(c_av.get("quota")),
                            "dei SAL: mediana %s €" % it(c_av.get("importo_mediano"))))
        corpo.append(numero("ritardi oltre l'anno", it(r_av.get("oltre_un_anno")),
                            "%s dei ritardi" % pc(r_av.get("quota_oltre_un_anno"))))
        corpo.append("</div>")
        ultimi_anni = anni_av[-12:]
        corpo.append(grafico([(str(x["anno"]), x["sal"]) for x in ultimi_anni],
                             "Stati di avanzamento emessi, anno per anno",
                             "SAL emessi negli ultimi dodici anni: minimo %s, massimo %s, in %s."
                             % (it(min(x["sal"] for x in ultimi_anni)),
                                it(max(x["sal"] for x in ultimi_anni)),
                                max(ultimi_anni, key=lambda x: x["sal"])["anno"])))
        corpo.append('<h3 class="etichetta">Quanta parte è in ritardo, anno per anno</h3>')
        corpo.append(barre([(str(x["anno"]), round(x["quota_ritardo"] or 0, 1),
                             pc(x["quota_ritardo"]), "%s SAL, %s in ritardo"
                             % (it(x["sal"]), it(x["in_ritardo"])))
                            for x in anni_av[-8:]]))
        righe = [[str(x["anno"]), it(x["sal"]), it(x["in_ritardo"]), pc(x["quota_ritardo"]),
                  it(x["importo_mediano"]) + " €" if x["importo_mediano"] is not None else "n.d.",
                  it(x["certificati"])]
                 for x in reversed(anni_av[-10:])]
        corpo.append(chiuso("Tutti i numeri, anno per anno",
                            tabella(["anno", "SAL", "in ritardo", "quota", "importo mediano del SAL",
                                     "certificati"], righe, numeriche=(1, 2, 3, 4, 5),
                                    didascalia="Stati di avanzamento per anno: quanti, quanti in "
                                              "ritardo e quanto vale quello tipico")))
        corpo.append('<div class="nota"><b>Un SAL non è un pagamento</b>Lo stato di avanzamento '
                     'dice quanti lavori sono stati eseguiti a quella data; il pagamento certificato '
                     'è un\'altra cosa e c\'è solo per il %s dei SAL. E l\'importo del SAL è '
                     'cumulativo (a tutto il SAL): per questo si mostra la mediana e non la '
                     'somma.</div>' % pc(c_av.get("quota")))
        p.append(sezione("avanzamento", "04 · avanzamento dei lavori",
                         "I lavori procedono, e di quanto sono in ritardo", "\n".join(corpo)))

    # ---------------------------------------------------------------- chi vince
    if vince.get("imprese"):
        prima = (vince.get("primi") or [{}])[0]
        corpo = [verdetto(
            "Il <b>%s</b> delle imprese ha vinto un solo CIG; le prime cento prendono il <b>%s</b> "
            "dei contratti." % (pc(c_vince.get("quota_imprese_con_un_solo_cig")),
                                pc(c_vince["primi_100"]["quota"])),
            "%s imprese su %s CIG aggiudicati. In testa %s: %s CIG vinti, importo mediano %s euro."
            % (it(vince["imprese"]), it(vince["cig_aggiudicati"]),
               html.escape((prima.get("denominazione") or "")[:40]),
               it(prima.get("cig_vinti")), it(prima.get("importo_mediano"))))]
        corpo.append('<h3 class="etichetta">Le prime imprese per CIG vinti</h3>')
        corpo.append(barre([(v["denominazione"][:36], v["cig_vinti"], it(v["cig_vinti"]),
                             "mediana %s €" % it(v["importo_mediano"]))
                            for v in (vince.get("primi") or [])[:8]]))
        corpo.append('<div class="colonne">')
        corpo.append(numero("CIG aggiudicati", it(vince["cig_aggiudicati"]), "in tutto il dataset"))
        corpo.append(numero("prime 10 imprese", pc(c_vince["primi_10"]["quota"]), "dei CIG"))
        corpo.append(numero("prime 1.000", pc(c_vince["primi_1000"]["quota"]), "dei CIG"))
        corpo.append(numero("con un solo CIG", it(c_vince["imprese_con_un_solo_cig"]),
                            "imprese"))
        corpo.append("</div>")
        righe = [[v["denominazione"][:46], it(v["cig_vinti"]),
                  it(v["importo_mediano"]) + " €" if v["importo_mediano"] is not None else "n.d.",
                  milioni(v["importo_totale"]) if v["importo_totale"] is not None else "n.d."]
                 for v in (vince.get("primi") or [])]
        corpo.append(chiuso("Le %d imprese in testa" % len(vince.get("primi") or []),
                            tabella(["impresa", "CIG vinti", "importo mediano", "importo totale"],
                                    righe, numeriche=(1, 2, 3),
                                    didascalia="Prime imprese per numero di CIG vinti")))
        corpo.append('<div class="nota"><b>Vincere molti CIG non è un illecito</b>Ci sono imprese che '
                     'forniscono materiale sanitario o servizi e prendono migliaia di affidamenti '
                     'piccoli: per questo accanto al numero c\'è la mediana, che distingue molti '
                     'contratti di piccolo importo da poche opere di grande dimensione.</div>')
        p.append(sezione("vince", "05 · aggiudicatari", "Chi vince gli appalti", "\n".join(corpo)))

    # ---------------------------------------------------------------- subappalto
    if sub.get("subappalti"):
        cat = sub.get("categorie") or []
        lav = sub.get("lavorazioni") or {}
        pcg = sub.get("per_cig") or {}
        conc = sub.get("concentrazione") or {}
        prima_cat = cat[0] if cat else {}
        corpo = [verdetto(
            "Il subappalto è autorizzato in <b>%s</b> gare: la categoria più frequente è "
            "<b>%s</b> (%s dei subappalti)."
            % (it(sub.get("cig")), html.escape(prima_cat.get("codice") or "n.d."),
               pc(prima_cat.get("quota"))),
            "%s autorizzazioni in tutto. Le imprese che ricevono un subappalto sono %s, e per il "
            "%s ne ricevono <b>uno solo</b>; in %s gare il subappalto è uno solo."
            % (it(sub.get("subappalti")), it(sub.get("subappaltatrici")),
               pc(conc.get("quota_con_un_solo")), it(pcg.get("uno"))), "cautela")]
        corpo.append('<div class="colonne">')
        corpo.append(numero("autorizzazioni", it(sub.get("subappalti")), "di subappalto registrate"))
        corpo.append(numero("gare con subappalto", it(sub.get("cig")), "CIG con almeno un'autorizzazione"))
        corpo.append(numero("chi subappalta", it(sub.get("subappaltanti")), "imprese"))
        corpo.append(numero("chi lo riceve", it(sub.get("subappaltatrici")), "imprese subappaltatrici"))
        corpo.append("</div>")
        corpo.append('<h3 class="etichetta">In quali categorie di lavoro (SOA)</h3>')
        corpo.append(barre([(c["codice"], c["subappalti"], it(c["subappalti"]),
                             (c.get("descrizione") or "")[:44]) for c in cat]))
        if lav.get("tipi"):
            righe = [[x["tipo"], it(x["cig"]), pc(x.get("quota"))] for x in lav["tipi"]]
            corpo.append(chiuso("Che lavori sono quelli subappaltati",
                                tabella(["tipo di lavorazione", "gare con subappalto", "quota"], righe,
                                        numeriche=(1, 2),
                                        didascalia="Tipo di lavorazione delle gare che hanno "
                                                  "almeno un subappalto")))
        if sub.get("anni"):
            righe = [[str(a["anno"]), it(a["subappalti"]), it(a["cig"])]
                     for a in reversed(sub["anni"][-10:])]
            corpo.append(chiuso("Anno per anno",
                                tabella(["anno", "autorizzazioni", "gare"], righe, numeriche=(1, 2),
                                        didascalia="Autorizzazioni di subappalto e gare con "
                                                  "subappalto, per anno di autorizzazione")))
        corpo.append('<div class="nota"><b>Qui non ci sono soldi</b>Il dataset «subappalti» non '
                     'ha importi: dice <i>quante</i> autorizzazioni sono state date e <i>fra '
                     'chi</i>, non quanto valgono. Subappaltare è previsto dal codice dei '
                     'contratti: quello che si conta è l\'autorizzazione registrata, non un '
                     'sospetto.</div>')
        p.append(sezione("subappalto", "06 · il subappalto",
                         "Chi fa il lavoro, quando non lo fa chi ha vinto", "\n".join(corpo)))

    # ---------------------------------------------------------------- qualità del dato
    if qualita.get("mesi"):
        ultimo = qualita["mesi"][-1]
        corpo = [verdetto(
            "Nel file di %s, il <b>%s</b> delle righe è ripetuto: lo stesso CIG scritto più volte."
            % (mese_in_parole(ultimo["mese"].replace("_", "-")),
               pc(100 * ultimo["righe_ripetute"] / (ultimo["righe"] or 1))),
            "E l'%s dei CIG di quel mese era già comparso in un altro file: dal 2026 i file sono "
            "delta. Chi somma i mesi senza togliere i doppioni gonfia i numeri."
            % pc(100 * ultimo["gia_visti_altrove"] / (ultimo["cig_distinti"] or 1)), "cautela")]
        corpo.append('<div class="colonne">')
        corpo.append(numero("file mensili guardati", it(len(qualita["mesi"])), "gli ultimi della serie"))
        if agg:
            corpo.append(numero("date illeggibili",
                                pc(100 * (agg.get("data_illeggibile") or 0) / (agg.get("righe") or 1)),
                                "non nella forma AAAA-MM-GG"))
            corpo.append(numero("senza importo", it(agg.get("senza_importo")),
                                "il %s delle aggiudicate"
                                % pc(100 * (agg.get("senza_importo") or 0) / (agg.get("aggiudicate") or 1))))
            corpo.append(numero("aggiudicate", it(agg.get("aggiudicate")),
                                "il %s delle righe"
                                % pc(100 * (agg.get("aggiudicate") or 0) / (agg.get("righe") or 1))))
        corpo.append("</div>")
        righe = [[mese_in_parole(m["mese"].replace("_", "-")), it(m["righe"]), it(m["cig_distinti"]),
                  pc(100 * m["righe_ripetute"] / (m["righe"] or 1)),
                  pc(100 * m["senza_luogo"] / (m["cig_distinti"] or 1)),
                  pc(100 * m["gia_visti_altrove"] / (m["cig_distinti"] or 1))]
                 for m in qualita["mesi"]]
        corpo.append(chiuso("Le misure, mese per mese",
                            tabella(["mese del file", "righe", "CIG distinti", "righe ripetute",
                                     "senza luogo", "già visti altrove"], righe, numeriche=(1, 2, 3, 4, 5),
                                    didascalia="Misure di qualità dei file mensili ANAC")))
        corpo.append('<div class="nota"><b>Che cosa dicono queste misure</b>Riguardano la qualità '
                     'della fonte, non l\'andamento della spesa: dicono quanto pesare un dato quando '
                     'lo si usa in un incrocio. I file mensili dei CIG, inoltre, non contengono il '
                     'CUP: il collegamento con il progetto si trova nel dataset «cup», pubblicato a '
                     'parte.</div>')
        p.append(sezione("qualita", "07 · qualità del dato", "Quanto ci si può fidare della fonte",
                         "\n".join(corpo)))

    # ---------------------------------------------------------------- flussi
    f = flussi.get("flussi") or {}
    finestra = flussi.get("finestra") or []
    if finestra:
        copertura_cig = flussi.get("copertura_cig") or {}
        chiusi = [m for m in finestra if copertura_cig.get(m) and int(copertura_cig[m][8:10]) >= 28]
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
                   data_in_parole(copertura_cig.get(in_corso)))) if in_corso else ""))]
        corpo.append(grafico([(m, f.get("cup_generati", {}).get(m, 0)) for m in finestra],
                             "CUP generati in Italia, mese per mese",
                             "CUP generati in Italia nei dodici mesi: massimo %s in %s."
                             % (it(max(f.get("cup_generati", {}).get(m, 0) for m in finestra)),
                                mese_in_parole(max(finestra, key=lambda m: f.get("cup_generati", {}).get(m, 0))))))
        righe = [[mese_in_parole(m), it(f.get("cup_generati", {}).get(m, 0)),
                  it(f.get("cig", {}).get(m, 0)), it(f.get("gare_aggiudicate", {}).get(m, 0)),
                  milioni(f.get("importo_aggiudicato", {}).get(m, 0)), it(f.get("sal", {}).get(m, 0))]
                 for m in reversed(finestra)]
        corpo.append(chiuso("I dodici mesi, in tabella",
                            tabella(["mese", "CUP generati in Italia", "CIG pubblicati",
                                     "gare aggiudicate", "importo aggiudicato", "SAL emessi"],
                                    righe, numeriche=(1, 2, 3, 4, 5),
                                    didascalia="Flussi nazionali per mese: CUP, CIG, gare, SAL")))
        corpo.append('<div class="nota"><b>Il dataset delle aggiudicazioni arriva più tardi</b>'
                     'Le aggiudicazioni di un mese compaiono nel dataset ANAC quando questo viene '
                     'aggiornato: i mesi più recenti dell\'anno in corso sono quindi incompleti. I '
                     'CIG pubblicati, che arrivano dai file mensili, sono invece aggiornati di mese '
                     'in mese.</div>')
        p.append(sezione("flussi", "08 · flussi", "Che cosa è nuovo, mese per mese", "\n".join(corpo)))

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
            voci.append(("ANAC · aggiudicazioni",
                         "ultima versione: %s" % (versioni[-1] if versioni else "n.d."),
                         "in ritardo sul 2026", "attesa"))
        if sent.get("italia_domani_pagamenti"):
            oss = sent["italia_domani_pagamenti"].get("osservazioni") or []
            voci.append(("Italia Domani · pagamenti",
                         "osservazione dichiarata: %s" % (oss[0] if oss else "n.d."), "ok", "ok"))
        if sent.get("opencup_complessivo"):
            byte = sent["opencup_complessivo"].get("byte")
            voci.append(("OpenCUP · archivio completo",
                         "%s GB" % it(byte / 1e9, 2) if byte else "n.d.", "a richiesta", "attesa"))
        if sent.get("bdap_mop"):
            manutenzione = bool(sent["bdap_mop"].get("manutenzione"))
            voci.append(("OpenBDAP · opere pubbliche",
                         "manutenzione straordinaria" if manutenzione else "risponde",
                         "non risponde" if manutenzione else "ok", "ko" if manutenzione else "ok"))
        corpo = ['<p class="etichetta">verde: disponibile · giallo: da sapere · rosso: non risponde</p>',
                 '<div class="fonti">']
        for nome, dettaglio, stato, classe in voci:
            corpo.append('<div class="fonte"><div>%s</div><div class="dettaglio">%s</div>'
                         '<div class="stato-cella"><span class="stato %s">%s</span></div></div>'
                         % (html.escape(nome), html.escape(dettaglio), classe, html.escape(stato)))
        corpo.append("</div>")
        corpo.append('<div class="nota"><b>Perché lo dichiariamo</b>'
                     'L\'accesso ai dati non è sempre disponibile: il catalogo OpenBDAP risponde a '
                     'ogni indirizzo con la pagina che annuncia manutenzione straordinaria, e le '
                     'banche dati italiane non consentono il download dai centri di elaborazione '
                     'dati. Per questo il rinnovo gira da una rete normale, non in cloud. I limiti '
                     'dei dati sono dichiarati qui, accanto ai numeri che riguardano.</div>')
        p.append(sezione("fonti", "09 · stato delle fonti", "A che punto sono i dati", "\n".join(corpo)))

    p.append("</main>")
    p.append('<footer><div class="dentro">')
    p.append("<p>Numeri calcolati da <code>flussi.py</code>, <code>qualita_anac.py</code>, "
             "<code>pnrr_missioni.py</code>, <code>appalti_comune.py</code>, <code>chi_vince.py</code> "
             "sulle fonti pubbliche, e passati da %d controlli prima di essere pubblicati. "
             "Il <a href=\"%s/tree/main/pipeline\">codice e il metodo sono su GitHub</a>; "
             "le fonti con licenze e indirizzi nella <a href=\"%s/blob/main/pipeline/MAPPA_FONTI.md\">"
             "mappa delle fonti</a>; l'<a href=\"%s/releases/tag/indice-cup-cig\">indice CUP→CIG in CSV</a>.</p>"
             % (quanti_controlli(), REPO, REPO, REPO))
    p.append("<p>Dati dei rispettivi titolari: ANAC CC BY 4.0 · Presidenza del Consiglio dei ministri "
             "(Italia Domani) CC BY 4.0 · ISTAT CC BY 3.0 IT · OpenCUP CC BY. "
             "Pagina generata il %s.</p>" % oggi.strftime("%d/%m/%Y"))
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
