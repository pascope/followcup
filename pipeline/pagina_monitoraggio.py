# -*- coding: utf-8 -*-
"""La pagina pubblica del monitoraggio: i numeri del mese in una pagina che si legge.

Si genera dai file del mese — `sintesi.json`, `flussi.json`, `segnali.json`, `aste.json` — e non
da un modello scritto a mano: se un numero cambia, cambia anche la pagina. Niente JavaScript e
niente librerie esterne: solo HTML e un paio di grafici in SVG, così si apre anche da sola.

Uso: python pagina_monitoraggio.py [--mese 2026-12] [--uscita .../followcup/monitoraggio.html]
"""
import argparse
import html
import json
import sqlite3
import sys
from datetime import date
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PIPE = Path(__file__).resolve().parent
REPO = "https://github.com/pascope/followcup"

MISURE = ["medie_opere", "rigenerazione_urbana", "pui"]
NOMI = {"medie_opere": "Medie opere (comma 139)", "rigenerazione_urbana": "Rigenerazione urbana",
        "pui": "Piani Urbani Integrati"}
MESI_IT = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
           "settembre", "ottobre", "novembre", "dicembre"]


def it(v, dec=0):
    if v is None:
        return "n.d."
    return format(round(float(v), dec), ",." + str(dec) + "f").replace(",", "§").replace(".", ",").replace("§", ".")


def milioni(v):
    return "n.d." if v is None else it(v / 1e6, 1) + " M€"


def carica(percorso: Path):
    return json.loads(percorso.read_text(encoding="utf-8")) if percorso.exists() else None


def data_in_parole(iso: str) -> str:
    """'2026-12-19T16:41:27Z' -> '19/12/2026 alle 16:41'."""
    try:
        giorno, ora = iso.split("T")
        a, m, g = giorno.split("-")
        return "%s/%s/%s alle %s" % (g, m, a, ora[:5])
    except Exception:  # noqa: BLE001
        return iso or "n.d."


def mese_in_parole(mese: str) -> str:
    try:
        a, m = (int(x) for x in mese.split("-"))
        return "%s %d" % (MESI_IT[m - 1], a)
    except Exception:  # noqa: BLE001
        return mese


def mese_prima(mese: str):
    mesi = sorted(p.name for p in CFG.istantanee.iterdir()
                  if p.is_dir() and (p / "sintesi.json").exists()) if CFG.istantanee.exists() else []
    prima = [m for m in mesi if m < mese]
    return prima[-1] if prima else None


# --------------------------------------------------------------------------- pezzi di pagina
def grafico_a_barre(titolo: str, valori: list, unita: str, colore: str = "#3E7CC1") -> str:
    """Un grafico a barre in SVG: valori = [(etichetta, numero), …]. Niente librerie."""
    if not valori:
        return ""
    massimo = max(v for _, v in valori) or 1
    n = len(valori)
    larghezza, altezza = 720, 150
    passo = larghezza / max(n, 1)
    barra = min(passo * 0.62, 46)
    pezzi = ['<svg viewBox="0 0 %d %d" role="img" aria-label="%s" class="grafico">' % (larghezza, altezza, html.escape(titolo))]
    pezzi.append('<line x1="0" y1="%d" x2="%d" y2="%d" stroke="#E3E9F0" stroke-width="1"/>' % (altezza - 22, larghezza, altezza - 22))
    for i, (etichetta, valore) in enumerate(valori):
        h = max(2, (altezza - 34) * valore / massimo)
        x = i * passo + (passo - barra) / 2
        y = altezza - 22 - h
        pezzi.append('<rect x="%.1f" y="%.1f" width="%.1f" height="%.1f" fill="%s" rx="2"/>' % (x, y, barra, h, colore))
        pezzi.append('<text x="%.1f" y="%d" text-anchor="middle" class="asse">%s</text>' % (x + barra / 2, altezza - 8, html.escape(etichetta)))
        if valore == massimo or i == n - 1:
            pezzi.append('<text x="%.1f" y="%.1f" text-anchor="middle" class="valore">%s</text>'
                         % (x + barra / 2, max(11, y - 5), html.escape(it(valore) + unita)))
    pezzi.append("</svg>")
    return "\n".join(pezzi)


def tabella(intestazioni: list, righe: list, classe: str = "") -> str:
    pezzi = ['<table class="%s">' % classe, "<thead><tr>"]
    pezzi += ["<th>%s</th>" % h for h in intestazioni]
    pezzi.append("</tr></thead><tbody>")
    for riga in righe:
        pezzi.append("<tr>" + "".join("<td>%s</td>" % c for c in riga) + "</tr>")
    pezzi.append("</tbody></table>")
    return "\n".join(pezzi)


CSS = """
:root { --ink:#0B1F3A; --accent:#3E7CC1; --filo:#E3E9F0; --soft:#F5F8FB; --grigio:#5A6B80; }
* { box-sizing: border-box; }
body { margin:0; font-family: -apple-system, "Segoe UI", Roboto, Helvetica, Arial, sans-serif;
       color: var(--ink); background:#fff; line-height:1.5; }
header { background: var(--ink); color:#fff; padding: 34px 20px 26px; }
header .dentro, main, footer .dentro { max-width: 1060px; margin: 0 auto; }
header h1 { margin:0 0 6px; font-size: 27px; letter-spacing:-0.2px; }
header p { margin:0; color:#B9C8DA; font-size: 14px; }
header a { color:#fff; }
main { padding: 8px 20px 40px; }
h2 { font-size: 19px; margin: 34px 0 6px; padding-bottom:6px; border-bottom: 2px solid var(--accent); }
h3 { font-size: 15px; margin: 20px 0 6px; color: var(--grigio); font-weight:600; }
p.sotto { color: var(--grigio); font-size: 13px; margin: 4px 0 14px; }
table { border-collapse: collapse; width: 100%; font-size: 14px; margin: 10px 0 18px; }
th, td { text-align: left; padding: 7px 10px; border-bottom: 1px solid var(--filo); }
th { background: var(--soft); font-size: 12.5px; text-transform: uppercase; letter-spacing:.3px; color: var(--grigio); }
td.num, th.num { text-align: right; font-variant-numeric: tabular-nums; }
tbody tr:hover { background: #FAFCFF; }
.grafico { width: 100%; height: auto; margin: 6px 0 18px; }
.grafico .asse { font-size: 10px; fill: var(--grigio); }
.grafico .valore { font-size: 10.5px; fill: var(--ink); font-weight: 600; }
.avviso { background: var(--soft); border-left: 3px solid var(--accent); padding: 12px 16px;
          font-size: 13.5px; margin: 14px 0; }
.avviso b { display:block; margin-bottom:4px; }
.colonne { display: grid; grid-template-columns: repeat(auto-fit, minmax(190px, 1fr)); gap: 12px; margin: 14px 0 6px; }
.numero { background: var(--soft); border: 1px solid var(--filo); border-radius: 6px; padding: 12px 14px; }
.numero span { display:block; font-size: 12px; color: var(--grigio); text-transform: uppercase; letter-spacing:.3px; }
.numero strong { font-size: 21px; font-variant-numeric: tabular-nums; }
.numero em { font-style: normal; font-size: 12.5px; color: var(--accent); }
footer { border-top: 1px solid var(--filo); padding: 22px 20px 40px; color: var(--grigio); font-size: 13px; }
footer a { color: var(--accent); }
"""


def pagina(mese: str) -> str:
    sintesi = carica(CFG.istantanee / mese / "sintesi.json") or {}
    flussi = carica(CFG.istantanee / mese / "flussi.json") or {}
    segnali = carica(CFG.istantanee / mese / "segnali.json") or {}
    aste = carica(CFG.istantanee / mese / "aste.json") or {}
    prima = mese_prima(mese)
    sintesi_prima = carica(CFG.istantanee / prima / "sintesi.json") if prima else None
    fonti_usate = sintesi.get("fonti_usate", {})
    misure = sintesi.get("misure", {})

    p = []
    p.append("<!DOCTYPE html>")
    p.append('<html lang="it">')
    p.append("<head>")
    p.append('<meta charset="utf-8">')
    p.append('<meta name="viewport" content="width=device-width, initial-scale=1">')
    p.append("<title>Monitoraggio CUP — %s</title>" % mese_in_parole(mese))
    p.append("<style>%s</style>" % CSS)
    p.append("</head>")
    p.append("<body>")
    p.append("<header><div class=\"dentro\">")
    p.append("<h1>Monitoraggio CUP — %s</h1>" % mese_in_parole(mese))
    p.append('<p>Medie opere, rigenerazione urbana e piani urbani integrati: i CUP del Ministero '
             'dell\'interno, letti nelle fonti pubbliche. Numeri del %s. '
             '<a href="%s">Il codice e il metodo</a></p>' % (
                 html.escape(data_in_parole(sintesi.get("generato_il") or "")), REPO + "/tree/main/pipeline"))
    p.append("</div></header>")
    p.append("<main>")

    # --- i numeri del mese
    p.append("<h2>I numeri del mese</h2>")
    p.append('<p class="sotto">Le tre misure del Ministero dell\'interno. Pagamenti e '
             'finanziamenti: file di Italia Domani con estrazione del <b>%s</b>. '
             'Gare e aggiudicazioni: ANAC.</p>' %
             html.escape(fonti_usate.get("italia_domani_osservazione_file") or "n.d."))
    righe = []
    for k in MISURE:
        d = misure.get(k, {})
        righe.append([("<b>%s</b>" % NOMI[k]), it(d.get("cup")), milioni(d.get("importo_assegnato")),
                      milioni(d.get("base_asta_lotti_aggiudicati")),
                      milioni(d.get("aggiudicato")),
                      milioni(d.get("pagato_pnrr")) if d.get("pagato_pnrr") else "—",
                      (it(d.get("quota_pagata"), 1) + " %") if d.get("quota_pagata") else "—",
                      it(d.get("sal"))])
    p.append(tabella(["misura", "CUP", "assegnato", "base d'asta dei lotti aggiudicati",
                      "aggiudicato", "pagato PNRR", "quota pagata", "SAL"], righe))
    p.append('<div class="avviso"><b>Due grandezze da non confondere</b>La «base d\'asta dei lotti '
             'aggiudicati» è il prezzo di partenza (archivio ANAC dei bandi); l\'«importo aggiudicato» '
             'è il prezzo di aggiudicazione (dataset ANAC «aggiudicazioni»). Sono due campi distinti.</div>')

    # --- che cosa è cambiato
    if sintesi_prima:
        p.append("<h2>Che cosa è cambiato dal mese prima</h2>")
        p.append('<p class="sotto">Confronto con %s. Si segnalano solo le variazioni sopra lo 0,5 per '
                 'cento sugli importi e sopra un CUP sui conteggi: sotto sono rumore di '
                 'aggiornamento.</p>' % mese_in_parole(prima))
        cambi = []
        for k in MISURE:
            a = (sintesi_prima.get("misure") or {}).get(k, {})
            b = misure.get(k, {})
            for campo, nome in (("pagato_pnrr", "pagato PNRR"), ("quota_pagata", "quota pagata"),
                                ("cup_con_pagamenti", "CUP con pagamenti"), ("sal", "stati di avanzamento"),
                                ("aggiudicato", "importo aggiudicato")):
                va, vb = a.get(campo), b.get(campo)
                if va is None or vb is None or va == vb:
                    continue
                if campo == "quota_pagata":
                    if abs(vb - va) < 0.1:
                        continue
                    cambi.append([NOMI[k], nome, it(va, 1) + " %",
                                  it(vb, 1) + " %",
                                  "%s punti" % ("+" if vb > va else "") + it(vb - va, 1)])
                elif campo in ("cup_con_pagamenti", "sal"):
                    if abs(vb - va) < 1:
                        continue
                    cambi.append([NOMI[k], nome, it(va), it(vb), "%s%d" % ("+" if vb > va else "", vb - va)])
                else:
                    if not va or abs(vb - va) / abs(va) * 100 < 0.5:
                        continue
                    cambi.append([NOMI[k], nome, milioni(va), milioni(vb),
                                  "%s%.1f%%" % ("+" if vb > va else "", (vb - va) / va * 100)])
        if cambi:
            p.append(tabella(["misura", "che cosa", "prima", "dopo", "variazione"], cambi))
        else:
            p.append('<div class="avviso"><b>Nessuna variazione</b>Oltre le soglie dichiarate: i dati '
                     'del mese sono gli stessi del mese prima.</div>')

    # --- i flussi
    f = flussi.get("flussi", {})
    finestra = flussi.get("finestra", [])
    if finestra:
        p.append("<h2>Che cosa è nuovo, mese per mese</h2>")
        p.append('<p class="sotto">Non la giacenza: i CUP che nascono, i CIG che vengono pubblicati, '
                 'le gare che si aggiudicano. I mesi recenti delle aggiudicazioni sono in ritardo: il '
                 'dataset ANAC si riempie dopo.</p>')
        p.append(grafico_a_barre("CIG pubblicati per mese",
                                 [(m[5:], f.get("cig", {}).get(m, 0)) for m in finestra],
                                 ""))
        righe = []
        for m in finestra:
            righe.append([m, it(f.get("cup_generati", {}).get(m, 0)),
                          it(f.get("cup_generati_perimetri", {}).get(m, 0)),
                          it(f.get("cig", {}).get(m, 0)),
                          it(f.get("gare_aggiudicate", {}).get(m, 0)),
                          milioni(f.get("importo_aggiudicato", {}).get(m, 0)),
                          it(f.get("sal", {}).get(m, 0))])
        p.append(tabella(["mese", "CUP generati (Italia)", "di cui nei tre perimetri", "CIG pubblicati",
                          "gare aggiudicate", "importo aggiudicato", "SAL emessi"], righe))

    # --- i segnali
    if segnali.get("misure"):
        p.append("<h2>Dove le fonti non dicono la stessa cosa</h2>")
        p.append('<p class="sotto">Ogni segnale nasce dall\'incrocio di due o più fonti. Dice dove '
                 'guardare, non che cosa è successo.</p>')
        righe = []
        for k in MISURE:
            m = segnali["misure"].get(k, {})
            costo = m.get("costo_diverso", {})
            righe.append([
                "<b>%s</b>" % NOMI[k], it(m.get("cup")), it(m.get("cig")),
                "%s (%s%%)" % (it(m.get("senza_gara", {}).get("cup")), it(m.get("senza_gara", {}).get("quota"), 1)),
                "%s (%s%%)" % (it(m.get("gara_senza_esito", {}).get("cup")), it(m.get("gara_senza_esito", {}).get("quota"), 1)),
                "%s su %s" % (it(m.get("aggiudicato_senza_sal", {}).get("cig")),
                              it(m.get("aggiudicato_senza_sal", {}).get("cig_aggiudicati"))),
                "%s (%s%%)" % (it(m.get("sal_senza_pagamenti", {}).get("cup")), it(m.get("sal_senza_pagamenti", {}).get("quota"), 1)),
                ("%s su %s" % (it(costo.get("cup")), it(costo.get("confrontabili"))))
                if costo.get("confrontabili") else "—",
            ])
        p.append(tabella(["misura", "CUP", "CIG", "senza gara", "gara senza esito",
                          "aggiudicati senza SAL", "SAL senza pagamenti", "costo diverso"], righe))
        p.append('<div class="avviso"><b>Come si legge</b>Un CUP senza CIG può avere i lavori in '
                 'economia o un accordo quadro; un CIG senza SAL può avere una comunicazione non '
                 'ancora arrivata (la banca dati ANAC degli stati di avanzamento copre solo una '
                 'parte dei contratti); un costo diverso in OpenCUP può comprendere altre fonti di '
                 'finanziamento. La domanda giusta, per ognuno, è una: chiedere all\'ente che ha in '
                 'bilancio l\'opera.</div>')

    # --- le aste
    if aste.get("misure"):
        p.append("<h2>Dal bando all'aggiudicazione</h2>")
        p.append('<p class="sotto">Per i CIG dove esistono tutti e due i dati: quanto si parte '
                 '(base d\'asta) e quanto si arriva (aggiudicato).</p>')
        righe = []
        for k in MISURE:
            m = aste["misure"].get(k, {})
            righe.append(["<b>%s</b>" % NOMI[k],
                          "%s su %s" % (it(m.get("coppie")), it(m.get("cig"))),
                          milioni(m.get("base_asta")), milioni(m.get("aggiudicato")),
                          it(m.get("ribasso_medio"), 1) + " %",
                          it(m.get("ribasso_mediano"), 1) + " %",
                          it(m.get("offerte_mediane"), 1)])
        p.append(tabella(["misura", "coppie con base e aggiudicato", "base d'asta", "aggiudicato",
                          "ribasso medio", "ribasso mediano", "offerte mediane"], righe))
        p.append('<p class="sotto">Un ribasso mediano a zero vuol dire che almeno metà dei lotti è '
                 'stata aggiudicata al prezzo di partenza.</p>')

    # --- i numeri in breve
    p.append("<h2>In quattro numeri</h2>")
    p.append('<div class="colonne">')
    totale_cup = sum((misure.get(k, {}) or {}).get("cup") or 0 for k in MISURE)
    pagato = sum((misure.get(k, {}) or {}).get("pagato_pnrr") or 0 for k in MISURE)
    cig = sum((misure.get(k, {}) or {}).get("cig") or 0 for k in MISURE)
    senza_gara = sum((segnali.get("misure", {}).get(k, {}) or {}).get("senza_gara", {}).get("cup") or 0
                     for k in MISURE)
    for etichetta, valore, nota in (
            ("CUP nei tre perimetri", it(totale_cup), "dagli allegati ai decreti"),
            ("CIG collegati", it(cig), "indice ANAC CUP→CIG"),
            ("pagato PNRR", milioni(pagato), "Italia Domani, estrazione %s" % (fonti_usate.get("italia_domani_osservazione_file") or "n.d.")),
            ("CUP senza nessuna gara", it(senza_gara), "da verificare, non è un illecito")):
        p.append('<div class="numero"><span>%s</span><strong>%s</strong><em>%s</em></div>'
                 % (html.escape(etichetta), html.escape(valore), html.escape(nota)))
    p.append("</div>")

    p.append("</main>")
    p.append("<footer><div class=\"dentro\">")
    p.append("<p>Numeri calcolati da <code>ciclo_mensile.py</code>, <code>flussi.py</code>, "
             "<code>segnali.py</code> e <code>aste.py</code> sulle fonti pubbliche (ANAC, Italia "
             "Domani, OpenCUP, ISTAT, decreti del Ministero dell'interno). Prima di essere "
             "pubblicati passano da 21 controlli: se uno è rosso, il bollettino non si scrive.</p>")
    p.append("<p><a href=\"%s/blob/main/pipeline/MAPPA_FONTI.md\">La mappa delle fonti</a> · "
             "<a href=\"%s/blob/main/pipeline/INDICE_CUP_CIG.md\">L'indice CUP→CIG</a> · "
             "<a href=\"%s/releases/tag/indice-cup-cig\">La release con l'indice</a> · "
             "<a href=\"%s/blob/main/pipeline/bollettini/%s-bollettino.md\">Il bollettino del mese</a></p>"
             % (REPO, REPO, REPO, REPO, mese))
    p.append("<p>Dati dei rispettivi titolari: ANAC CC BY 4.0 · Italia Domani CC BY 4.0 · ISTAT CC BY "
             "3.0 IT · OpenCUP CC BY. Pagina generata il %s.</p>" % date.today().strftime("%d/%m/%Y"))
    p.append("</div></footer>")
    p.append("</body></html>")
    return "\n".join(p) + "\n"


def main() -> int:
    ap = argparse.ArgumentParser(description="Genera la pagina pubblica del monitoraggio.")
    ap.add_argument("--mese", default=None)
    ap.add_argument("--uscita", default=str(PIPE.parent / "followcup" / "monitoraggio.html"))
    args = ap.parse_args()

    mesi = sorted(p.name for p in CFG.istantanee.iterdir()
                  if p.is_dir() and (p / "sintesi.json").exists()) if CFG.istantanee.exists() else []
    if not mesi:
        print("nessuna istantanea: lancia prima ciclo_mensile.py --istantanea")
        return 1
    mese = args.mese or mesi[-1]
    uscita = Path(args.uscita)
    uscita.parent.mkdir(parents=True, exist_ok=True)
    uscita.write_text(pagina(mese), encoding="utf-8")
    print("pagina del monitoraggio: %s (%.0f KB, mese %s)" % (uscita, uscita.stat().st_size / 1024, mese))
    return 0


if __name__ == "__main__":
    sys.exit(main())
