# -*- coding: utf-8 -*-
"""Pubblica l'indice CUP→CIG fra le release di GitHub.

Serve perché il 19/12/2026 si è scoperto che **i runner di GitHub non possono scaricare i dati
ANAC**: `dati.anticorruzione.it` risponde 403 alle loro richieste (e il sito di Italia Domani non
risponde affatto). Quindi l'indice va costruito e pubblicato da qui, non in cloud.

Il file non entra nel repository (67 MB): va fra gli allegati della release `indice-cup-cig`,
insieme a `INDICE_CUP_CIG.json` (che porta l'impronta sha256). La pagina di metodo
`INDICE_CUP_CIG.md` sta nel repository.

Il token di GitHub si prende da `GITHUB_TOKEN`, oppure dal gestore delle credenziali di git
(`git credential fill`) — così non si scrive da nessuna parte.

Uso: python pubblica_indice.py [--mese 2026-12] [--cartella dist] [--repo pascope/followcup]
                               [--prova]
"""
import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, str(Path(__file__).resolve().parent))

PIPE = Path(__file__).resolve().parent
TAG = "indice-cup-cig"
TITOLO = "Indice CUP→CIG"


def token_di_git() -> str:
    """Legge il token dal gestore delle credenziali di Windows, senza scriverlo da nessuna parte."""
    uscita = subprocess.run(["git", "credential", "fill"], input="protocol=https\nhost=github.com\n\n",
                            capture_output=True, text=True, cwd=str(PIPE))
    for riga in uscita.stdout.splitlines():
        if riga.startswith("password="):
            return riga.split("=", 1)[1].strip()
    return ""


def main() -> int:
    ap = argparse.ArgumentParser(description="Pubblica l'indice CUP→CIG fra le release di GitHub.")
    ap.add_argument("--mese", default=None)
    ap.add_argument("--cartella", default=str(PIPE / "dist"))
    ap.add_argument("--repo", default="pascope/followcup")
    ap.add_argument("--prova", action="store_true", help="dice che cosa farebbe, senza farlo")
    args = ap.parse_args()

    import os
    import requests

    cartella = Path(args.cartella)
    meta_path = cartella / "INDICE_CUP_CIG.json"
    if not meta_path.exists():
        print("manca %s: lancia prima indice_pubblico.py" % meta_path)
        return 1
    meta = json.loads(meta_path.read_text(encoding="utf-8"))
    mese = args.mese or meta.get("file", "").replace("cup_cig_", "").replace(".csv.gz", "")
    file_indice = cartella / meta["file"]
    if not file_indice.exists():
        print("manca %s" % file_indice)
        return 1

    token = os.environ.get("GITHUB_TOKEN") or os.environ.get("GH_TOKEN") or token_di_git()
    if not token:
        print("nessun token di GitHub: metti GITHUB_TOKEN nell'ambiente, o salva le credenziali di git")
        return 1

    h = {"Authorization": "Bearer " + token, "Accept": "application/vnd.github+json",
         "User-Agent": "pipeline-cup"}
    base = "https://api.github.com/repos/%s" % args.repo
    note = (PIPE / "INDICE_CUP_CIG.md")
    note_testo = note.read_text(encoding="utf-8") if note.exists() else "Indice CUP→CIG"

    print("indice: %s (%.1f MB, %s coppie, impronta %s…)"
          % (file_indice.name, file_indice.stat().st_size / 1e6,
             format(meta["righe"], ","), meta["sha256"][:16]))
    if args.prova:
        print("(prova) creerei/aggiornerei la release «%s» in %s con: %s, %s"
              % (TAG, args.repo, file_indice.name, meta_path.name))
        return 0

    r = requests.get("%s/releases/tags/%s" % (base, TAG), headers=h, timeout=60)
    esiste = r.status_code == 200
    if esiste:
        print("release «%s» già presente: aggiorno" % TAG)
        release_id = r.json()["id"]
        # gli allegati si tolgono prima di ricaricarli: della serie mensile resta solo il mese in
        # corso (un file da 67 MB al mese, se no si accumulano), e un file con lo stesso nome non
        # si può ricaricare senza cancellarlo prima
        for asset in r.json().get("assets", []):
            if asset["name"].startswith("cup_cig_") or asset["name"] == meta_path.name:
                d = requests.delete("%s/releases/assets/%s" % (base, asset["id"]), headers=h, timeout=60)
                print("   tolto l'allegato vecchio %s (HTTP %s)" % (asset["name"], d.status_code))
        e = requests.patch("%s/releases/%s" % (base, release_id), headers=h, timeout=60,
                           json={"body": note_testo, "name": "%s — %s" % (TITOLO, mese)})
        print("   note della release aggiornate (HTTP %s)" % e.status_code)
    else:
        print("release «%s» non c'è: la creo" % TAG)
        c = requests.post("%s/releases" % base, headers=h, timeout=60,
                          json={"tag_name": TAG, "name": "%s — %s" % (TITOLO, mese),
                                "body": note_testo, "draft": False, "prerelease": False})
        if not c.ok:
            print("   non creata: HTTP %s %s" % (c.status_code, c.text[:200]))
            return 1
        release_id = c.json()["id"]
        print("   creata (id %s)" % release_id)

    for percorso, etichetta in ((file_indice, "application/gzip"), (meta_path, "application/json")):
        with open(percorso, "rb") as fh:
            u = requests.post(
                "https://uploads.github.com/repos/%s/releases/%s/assets?name=%s"
                % (args.repo, release_id, percorso.name),
                headers={"Authorization": "Bearer " + token, "Content-Type": etichetta,
                         "User-Agent": "pipeline-cup"},
                data=fh, timeout=900)
        print("   allegato %-28s HTTP %s" % (percorso.name, u.status_code))
        if not u.ok:
            print("      %s" % u.text[:200])
            return 1

    print("fatto: https://github.com/%s/releases/tag/%s" % (args.repo, TAG))
    return 0


if __name__ == "__main__":
    sys.exit(main())
