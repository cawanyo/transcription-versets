"""Envoi des versets vers la barre de versets de ProPresenter (macOS, par simulation du clavier).

ProPresenter n'a pas de commande « Bible » dans son API réseau : on active donc ProPresenter,
on clique dans la barre « Recherche d'un manuscrit », on tape la référence puis Entrée, et on
rend la main à l'application qui était au premier plan.

Nécessite l'autorisation Accessibilité (Réglages Système → Confidentialité et sécurité →
Accessibilité) pour l'application qui lance le programme (Terminal, Claude…).
"""
from __future__ import annotations

import json
import queue
import subprocess
import threading
from pathlib import Path
from typing import Callable

from .references import BOOK_NAMES, Reference

SCRIPT = Path(__file__).with_name("propresenter.applescript")


def charger_noms(path: str | None) -> list[str]:
    """Noms de livres à taper. Par défaut les noms français ; un fichier JSON
    {"Ésaïe": "Esaïe", ...} permet d'adapter à la Bible installée dans ProPresenter."""
    noms = list(BOOK_NAMES)
    if path:
        remplacements = json.loads(Path(path).read_text(encoding="utf-8"))
        noms = [remplacements.get(n, n) for n in noms]
    return noms


def format_ref(ref: Reference, noms: list[str]) -> str:
    s = f"{noms[ref.book - 1]} {ref.chapter}"
    if ref.v1:
        s += f":{ref.v1}"
        if ref.v2 and ref.v2 > ref.v1:
            s += f"-{ref.v2}"
    return s


class ProPresenter:
    """Envoie les références une par une, dans un fil séparé, sans bloquer la transcription."""

    def __init__(self, noms: list[str], entree: bool = True,
                 on_resultat: Callable[[str, bool, str], None] | None = None):
        self.noms, self.entree, self.on_resultat = noms, entree, on_resultat
        self.chemin = ""  # emplacement mémorisé de la barre de versets dans la fenêtre
        self.q: queue.Queue = queue.Queue()
        threading.Thread(target=self._boucle, daemon=True).start()

    def texte(self, ref: Reference) -> str:
        return format_ref(ref, self.noms)

    def envoyer(self, ref: Reference) -> str:
        t = self.texte(ref)
        self.q.put(t)
        return t

    def envoyer_texte(self, t: str):
        self.q.put(t)

    def attendre(self):
        """Attend que tous les envois en cours soient terminés."""
        self.q.join()

    def _boucle(self):
        while True:
            t = self.q.get()
            try:
                try:
                    ok, detail = self._taper(t)
                except Exception as e:  # jamais de plantage : le fil d'envoi doit rester vivant
                    ok, detail = False, f"erreur inattendue : {e}"
                if self.on_resultat:
                    try:
                        self.on_resultat(t, ok, detail)
                    except Exception as e:
                        print(f"(erreur d'affichage : {e})", flush=True)
            finally:
                self.q.task_done()

    def _taper(self, t: str) -> tuple[bool, str]:
        try:
            r = subprocess.run(["osascript", str(SCRIPT), t, "1" if self.entree else "0", "1", self.chemin],
                               capture_output=True, text=True, timeout=30)
        except subprocess.TimeoutExpired:
            return False, "ProPresenter ne répond pas"
        sortie = (r.stdout or "").strip()
        if r.returncode == 0 and sortie.startswith("OK"):
            valeur, _, chemin = sortie[2:].strip().rpartition("|")
            self.chemin = chemin  # emplacement de la barre, pour aller plus vite la fois suivante
            return True, valeur
        brut = (r.stderr or sortie).strip()
        if "accès d’aide" in brut or "assistive access" in brut or "-25211" in brut:
            return False, ("autorisation Accessibilité manquante. Réglages Système → Confidentialité et "
                           "sécurité → Accessibilité : activez « Terminal », puis quittez Terminal (⌘Q) "
                           "et relancez Lancer.command")
        if "-600" in brut or "isn’t running" in brut or "n’est pas ouverte" in brut:
            return False, "ProPresenter n'est pas ouvert"
        return False, brut or f"code {r.returncode}"
