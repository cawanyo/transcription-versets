"""Vérifie que la saisie dans la barre de versets de ProPresenter fonctionne.

  python test_propresenter.py                  # tape « Jean 3:16 » puis « Ésaïe 53:5 »
  python test_propresenter.py "Psaumes 23"     # tape la référence de votre choix
  python test_propresenter.py --diagnostic     # affiche ce que le programme voit dans ProPresenter
"""
import platform
import subprocess
import sys
import time
from pathlib import Path

from versets.propresenter import ProPresenter, charger_noms

ICI = Path(__file__).resolve().parent


def diagnostic():
    try:
        version = subprocess.run(["git", "log", "-1", "--format=%h %cd", "--date=short"], cwd=ICI,
                                 capture_output=True, text=True).stdout.strip()
    except Exception:
        version = "?"
    print(f"Programme : {version} · Python {platform.python_version()} · macOS {platform.mac_ver()[0]}")
    r = subprocess.run(["osascript", str(ICI / "versets" / "diagnostic.applescript")],
                       capture_output=True, text=True, timeout=180)
    print((r.stdout or "").replace("\r", "\n").strip())
    if r.returncode:
        print("ERREUR :", (r.stderr or "").strip())
    print("\n→ Copiez tout ce texte et envoyez-le pour analyse.")


def tester(refs):
    debut = [0.0]

    def resultat(t, ok, d):
        duree = time.time() - debut[0]
        if ok:
            print(f"✓ tapé en {duree:.1f} s : {t}   (contenu de la barre : « {d} »)", flush=True)
        else:
            print(f"✗ échec après {duree:.1f} s : {t} — {d}", flush=True)

    pp = ProPresenter(charger_noms(None), on_resultat=resultat)
    for r in refs:
        debut[0] = time.time()
        pp.envoyer_texte(r)
        pp.attendre()
        time.sleep(1.5)  # le temps de regarder ProPresenter


if __name__ == "__main__":
    if "--diagnostic" in sys.argv:
        diagnostic()
    else:
        tester(sys.argv[1:] or ["Jean 3:16", "Ésaïe 53:5"])
