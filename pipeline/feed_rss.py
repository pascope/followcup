# -*- coding: utf-8 -*-
"""Il feed RSS dei numeri: un avviso per ogni mese chiuso.

Chi vuole seguire i dati senza tornare a guardare la pagina si iscrive al feed: un elemento per
ogni mese chiuso, con i numeri di testa (CIG pubblicati, bando tipico, quanti affidamenti diretti)
e il collegamento alla pagina. I numeri sono gli stessi di `numeri.html`: si leggono dagli stessi
file di `istantanee/`, mese per mese, quindi il feed non può dire una cosa diversa dalla pagina.

Uso:
    python feed_rss.py                              (scrive feed.xml accanto agli script)
    python feed_rss.py --uscita ..\\followcup\\feed.xml
    python feed_rss.py --mesi 12                    (quanti mesi mettere nel feed)
"""
import argparse
import html
import json
import sys
from datetime import datetime, timezone
from email.utils import format_datetime
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from configura import CFG  # noqa: E402

PAGINA = "https://pascope.github.io/followcup/numeri.html"
FEED = "https://pascope.github.io/followcup/feed.xml"
REPO = "https://github.com/pascope/followcup"
TITOLO = "FollowCUP — i numeri dei dati aperti"
DESCRIZIONE = ("Appalti pubblici, PNRR e aggiudicatari letti dalle fonti pubbliche italiane "
               "(ANAC, Italia Domani, ISTAT, OpenCUP): un avviso al mese, con i numeri del mese "
               "chiuso e il metodo per ricontrollarli.")

MESI = ["gennaio", "febbraio", "marzo", "aprile", "maggio", "giugno", "luglio", "agosto",
        "settembre", "ottobre", "novembre", "dicembre"]


def it(n, decimali=0):
    return format(float(n or 0), ",.%df" % decimali).replace(",", "X").replace(".", ",").replace("X", ".")


def pc(v, decimali=1):
    return (format(float(v or 0), ".%df" % decimali).replace(".", ",") + "%")


def mese_in_parole(chiave: str) -> str:
    """«2026-11» -> «novembre 2026»."""
    try:
        anno, mese = chiave.split("-")
        return "%s %s" % (MESI[int(mese) - 1], anno)
    except (ValueError, IndexError):
        return chiave


def data_rfc(testo: str) -> str:
    """La data di copertura (AAAA-MM-GG) come la vuole un feed: RFC 822, in UTC."""
    for formato in ("%Y-%m-%d", "%d/%m/%Y"):
        try:
            giorno = datetime.strptime((testo or "")[:10], formato)
            return format_datetime(giorno.replace(tzinfo=timezone.utc))
        except ValueError:
            continue
    return format_datetime(datetime.now(timezone.utc))


def carica(percorso: Path):
    try:
        return json.loads(percorso.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None


def mese_corrente() -> str:
    """Il mese dell'istantanea più recente che c'è in cartella."""
    if not CFG.istantanee.exists():
        return ""
    cartelle = sorted(p.name for p in CFG.istantanee.iterdir() if p.is_dir())
    return cartelle[-1] if cartelle else ""


def elemento(voce: dict) -> str:
    """Un mese chiuso: i numeri di testa e il collegamento alla pagina."""
    mese = voce.get("mese", "")
    titolo = "Appalti pubblici, %s: %s CIG" % (mese_in_parole(mese), it(voce.get("cig")))
    descrizione = (
        "Nel mese chiuso di %s l'ANAC ha pubblicato %s CIG. Il bando tipico vale %s euro; "
        "il %s dei bandi è affidamento diretto, con procedura aperta solo il %s. "
        "Bandi oltre 50 milioni: %s."
        % (mese_in_parole(mese), it(voce.get("cig")), it(voce.get("importo_mediano")),
           pc(voce.get("quota_affidamenti_diretti")), pc(voce.get("quota_gare_aperte")),
           it(voce.get("bandi_oltre_50_milioni"))))
    collegamento = "%s#appalti" % PAGINA
    return "\n".join([
        "    <item>",
        "      <title>%s</title>" % html.escape(titolo),
        "      <link>%s</link>" % html.escape(collegamento),
        '      <guid isPermaLink="false">followcup-%s</guid>' % html.escape(mese),
        "      <pubDate>%s</pubDate>" % data_rfc(voce.get("copertura")),
        "      <description>%s</description>" % html.escape(descrizione),
        "    </item>",
    ])


def feed(mesi: int = 12) -> str:
    istantanea = CFG.istantanee / mese_corrente()
    appalti = carica(istantanea / "appalti.json") or {}
    serie = [v for v in (appalti.get("serie_nazionale") or []) if not v.get("in_corso")]
    serie = sorted(serie, key=lambda v: v.get("mese", ""))[-mesi:]
    if not serie:
        return ""

    voci = [elemento(v) for v in reversed(serie)]
    adesso = format_datetime(datetime.now(timezone.utc))
    return "\n".join([
        '<?xml version="1.0" encoding="UTF-8"?>',
        '<rss version="2.0" xmlns:atom="http://www.w3.org/2005/Atom">',
        "  <channel>",
        "    <title>%s</title>" % html.escape(TITOLO),
        "    <link>%s</link>" % html.escape(PAGINA),
        '    <atom:link href="%s" rel="self" type="application/rss+xml" />' % html.escape(FEED),
        "    <description>%s</description>" % html.escape(DESCRIZIONE),
        "    <language>it-IT</language>",
        "    <lastBuildDate>%s</lastBuildDate>" % adesso,
        "    <generator>FollowCUP — pipeline dei numeri</generator>",
        "    <copyright>Dati dei rispettivi titolari: ANAC CC BY 4.0, Italia Domani CC BY 4.0, "
        "ISTAT CC BY 3.0 IT, OpenCUP CC BY. Codice: %s</copyright>" % html.escape(REPO),
        *voci,
        "  </channel>",
        "</rss>",
        "",
    ])


def main() -> int:
    ap = argparse.ArgumentParser(description="Scrive il feed RSS dei numeri.")
    ap.add_argument("--uscita", default=str(Path(__file__).resolve().parent / "feed.xml"))
    ap.add_argument("--mesi", type=int, default=12, help="quanti mesi chiusi mettere nel feed")
    args = ap.parse_args()

    testo = feed(args.mesi)
    if not testo:
        print("niente da pubblicare: manca l'istantanea con la serie dei mesi")
        return 1
    uscita = Path(args.uscita)
    uscita.write_text(testo, encoding="utf-8")
    elementi = testo.count("<item>")
    print("feed dei numeri: %s (%d elementi, %.0f KB)"
          % (uscita, elementi, uscita.stat().st_size / 1024))
    return 0


if __name__ == "__main__":
    sys.exit(main())
