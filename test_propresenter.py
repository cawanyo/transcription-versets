"""Vérifie que la saisie dans la barre de versets de ProPresenter fonctionne.

  python test_propresenter.py                  # tape « Jean 3:16 » puis « Ésaïe 53:5 »
  python test_propresenter.py "Psaumes 23"     # tape la référence de votre choix
"""
import sys
import time

from versets.propresenter import ProPresenter, charger_noms

refs = sys.argv[1:] or ["Jean 3:16", "Ésaïe 53:5"]
debut = 0.0


def resultat(t, ok, d):
    duree = time.time() - debut
    if ok:
        print(f"✓ tapé en {duree:.1f} s : {t}   (contenu de la barre : « {d} »)", flush=True)
    else:
        print(f"✗ échec après {duree:.1f} s : {t} — {d}", flush=True)


pp = ProPresenter(charger_noms(None), on_resultat=resultat)
for r in refs:
    debut = time.time()
    pp.envoyer_texte(r)
    pp.attendre()
    time.sleep(1.5)  # le temps de regarder ProPresenter
