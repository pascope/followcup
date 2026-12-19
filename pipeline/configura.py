# -*- coding: utf-8 -*-
"""Dove stanno le cose: un posto solo, così la pipeline gira anche su un altro computer.

Ogni script chiede a questo modulo i percorsi che gli servono. I percorsi si leggono da
`config.json`, accanto agli script; quelli scritti come percorso relativo partono dalla cartella
della pipeline, quelli assoluti si usano così come sono.

    da configura import CFG
    CFG.fonti            cartella delle fonti grezze
    CFG.cup_cig          indice CUP -> CIG (SQLite)
    CFG.gare             archivio ANAC dei bandi (SQLite)
    CFG.perimetri        cartella con i tre perimetri in CSV
    CFG.istantanee       cartella delle istantanee mensili
    CFG.bollettini       cartella dei bollettini
    CFG.manifest         catalogo delle fonti
    CFG.sentinelle       gli indirizzi da sorvegliare
"""
import json
from pathlib import Path

PIPE = Path(__file__).resolve().parent

PREDEFINITO = {
    "fonti": "fonti",
    "indici": {
        "cup_cig": "indici/anac_cup/cup_cig.sqlite3",
        "gare": "indici/anac_bando_cig/archivio_gare.sqlite3",
    },
    "perimetri": "perimetri",
    "istantanee": "istantanee",
    "bollettini": "bollettini",
    "manifest": "manifest.json",
    "sentinelle": "sentinelle.json",
}


class Configurazione:
    def __init__(self, dati: dict, cartella: Path):
        self._dati = dati
        self._cartella = cartella

    def percorso(self, valore):
        p = Path(valore)
        return p if p.is_absolute() else (self._cartella / p)

    @property
    def fonti(self) -> Path:
        return self.percorso(self._dati["fonti"])

    @property
    def indici(self) -> Path:
        return self.percorso(self._dati["indici"]["cup_cig"]).parent.parent

    @property
    def cup_cig(self) -> Path:
        return self.percorso(self._dati["indici"]["cup_cig"])

    @property
    def gare(self) -> Path:
        return self.percorso(self._dati["indici"]["gare"])

    @property
    def perimetri(self) -> Path:
        return self.percorso(self._dati["perimetri"])

    @property
    def istantanee(self) -> Path:
        return self.percorso(self._dati["istantanee"])

    @property
    def bollettini(self) -> Path:
        return self.percorso(self._dati["bollettini"])

    @property
    def manifest(self) -> Path:
        return self.percorso(self._dati["manifest"])

    @property
    def sentinelle(self) -> Path:
        return self.percorso(self._dati["sentinelle"])

    @property
    def analisi(self):
        """Cartella delle analisi complete, se c'è: serve solo a `--baseline`."""
        valore = self._dati.get("analisi")
        return self.percorso(valore) if valore else None

    def mancanti(self) -> list:
        """Che cosa non c'è ancora: si stampa prima di partire, per capire subito cosa fare."""
        elenco = []
        if not self.fonti.exists():
            elenco.append("fonti (lancia scarica_tutte.py)")
        for nome, p in (("indice CUP->CIG", self.cup_cig), ("archivio dei bandi", self.gare)):
            if not p.exists():
                elenco.append("%s: %s (lancia costruisci_indici.py)" % (nome, p))
        if not self.perimetri.exists() or not list(self.perimetri.glob("*.csv")):
            elenco.append("perimetri: %s (servono i tre CSV dei CUP)" % self.perimetri)
        return elenco


def carica() -> Configurazione:
    dati = json.loads(json.dumps(PREDEFINITO))
    percorso = PIPE / "config.json"
    if percorso.exists():
        letti = json.loads(percorso.read_text(encoding="utf-8"))
        for chiave, valore in letti.items():
            if chiave == "indici" and isinstance(valore, dict):
                dati["indici"].update(valore)
            else:
                dati[chiave] = valore
    return Configurazione(dati, PIPE)


CFG = carica()
