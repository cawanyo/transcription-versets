"""Transcription en direct du micro + détection des versets bibliques.

  python transcrire.py                    # écoute le micro par défaut
  python transcrire.py --liste-micros     # affiche les micros disponibles
  python transcrire.py --micro 2          # choisit le micro n°2
  python transcrire.py --texte "..."      # teste la détection sur une phrase
  python transcrire.py --wav fichier.wav  # rejoue un enregistrement comme si c'était le micro
"""
from __future__ import annotations

import os

# Hors ligne : si les modèles sont déjà téléchargés, on interdit tout appel à internet.
_HF_CACHE = os.path.join(os.environ.get("HF_HOME", os.path.expanduser("~/.cache/huggingface")), "hub")
if all(os.path.isdir(os.path.join(_HF_CACHE, m)) for m in
       ("models--mlx-community--whisper-large-v3-turbo", "models--BAAI--bge-m3")):
    os.environ.setdefault("HF_HUB_OFFLINE", "1")
    os.environ.setdefault("TRANSFORMERS_OFFLINE", "1")

import argparse
import collections
import queue
import threading
import re
import sys
import time
from datetime import datetime
from pathlib import Path

import numpy as np

from versets.bible import Bible
from versets.references import Reference, find_references

SR = 16000
BLOCK = 512  # taille de bloc imposée par le détecteur de voix Silero à 16 kHz
WHISPER_MODEL = "mlx-community/whisper-large-v3-turbo"
# Amorce volontairement sans références : sinon Whisper les recopie quand il hallucine.
PROMPT = "Prédication en français sur la Bible, avec des lectures de l'Évangile et des Psaumes."
# Phrases que Whisper invente sur du bruit ou du silence (une phrase réduite à « Merci. » est ignorée).
HALLUCINATIONS = re.compile(
    r"sous-titr|merci d'avoir regard|abonnez-vous|amara\.org|^\W*$"
    r"|^\W*(merci( beaucoup)?( à tous)?|au revoir|bonne (journée|soirée)|à bientôt|\.\.\.)\W*$", re.I)


# ---------------------------------------------------------------------------
# Affichage + journal
def E(texte: str) -> str:
    """Échappe les crochets pour que rich ne les prenne pas pour des balises de mise en forme
    (un message d'erreur contenant « [/Users/… » faisait planter l'affichage)."""
    from rich.markup import escape
    return escape(texte)


# ---------------------------------------------------------------------------
class Sortie:
    def __init__(self, log_dir: Path | None):
        from rich.console import Console
        self.c = Console(highlight=False)
        self.log = None
        if log_dir:
            log_dir.mkdir(exist_ok=True)
            path = log_dir / f"{datetime.now():%Y-%m-%d_%Hh%M}.md"
            self.log = path.open("a", encoding="utf-8")
            self.c.print(f"[dim]Journal : {E(str(path))}[/]")

    def _w(self, s: str):
        if self.log:
            self.log.write(s + "\n"); self.log.flush()

    def texte(self, t: str):
        h = datetime.now().strftime("%H:%M:%S")
        self.c.print(f"[dim]{h}[/]  {E(t)}")
        self._w(f"**{h}** {t}\n")

    def cite(self, ref: str, passage: str):
        self.c.print(f"   [bold green]📖 Cité : {E(ref)}[/]  [green]{E(passage)}[/]")
        self._w(f"> 📖 **Cité : {ref}** — {passage}\n")

    def allusion(self, ref: str, score: float, passage: str, autres: list[str]):
        extra = f"  [dim](autres pistes : {E(', '.join(autres))})[/]" if autres else ""
        self.c.print(f"   [bold yellow]💡 Allusion probable ({score:.0%}) : {E(ref)}[/]  [yellow]{E(passage)}[/]{extra}")
        self._w(f"> 💡 **Allusion probable ({score:.0%}) : {ref}** — {passage}\n")

    def info(self, t: str):
        self.c.print(f"[dim]{E(t)}[/]")


# ---------------------------------------------------------------------------
# Détection (références explicites + allusions)
# ---------------------------------------------------------------------------
class Detecteur:
    def __init__(self, bible: Bible, search, sortie: Sortie, seuil: float, on_detection=None):
        self.bible, self.search, self.out, self.seuil = bible, search, sortie, seuil
        self.on_detection = on_detection  # f(type "cite"|"allusion", Reference, score, texte)
        self.prev = ""
        self.vus: dict[object, float] = {}   # clé -> dernier affichage

    def _nouveau(self, key, delai: float) -> bool:
        now = time.time()
        if now - self.vus.get(key, 0) < delai:
            return False
        self.vus[key] = now
        return True

    def traiter(self, texte: str):
        self.out.texte(texte)
        contexte = (self.prev + " " + texte).strip()

        # 1) Références dites explicitement (on regarde aussi la fin de la phrase précédente,
        #    au cas où « Jean chapitre 3 » et « verset 16 » tombent dans deux segments).
        cites = set()
        refs = find_references(contexte, self.bible)
        avec_verset = {(r.book, r.chapter) for r in refs if r.v1}
        for ref in refs:
            if ref.v1 is None and (ref.book, ref.chapter) in avec_verset:
                continue  # « 1 Corinthiens 13 » déjà couvert par « 1 Corinthiens 13:2 »
            if ref.v1:
                cites.update((ref.book, ref.chapter, v) for v in range(ref.v1, (ref.v2 or ref.v1) + 1))
            if self._nouveau(ref, 60):
                passage = self.bible.passage(ref)
                self.out.cite(str(ref), passage)
                if self.on_detection:
                    self.on_detection("cite", ref, 1.0, passage)

        # 2) Allusions : versets évoqués sans référence.
        if self.search and len(texte.split()) >= 4:
            # D'abord la phrase seule, puis avec la précédente (allusion à cheval sur deux segments).
            for q in (texte, contexte):
                res = self.search.search(q, k=3)
                score, key = res[0]
                if score < self.seuil or key in cites:
                    continue
                if self._nouveau(key, 180):
                    autres = [Bible.label(*k) for s, k in res[1:] if s >= self.seuil - 0.05]
                    self.out.allusion(Bible.label(*key), score, self.bible.text[key], autres)
                    if self.on_detection:
                        self.on_detection("allusion", Reference(*key), score, self.bible.text[key])
                break
        self.prev = texte


# ---------------------------------------------------------------------------
# Audio : micro ou fichier -> blocs de 512 échantillons -> segments de parole
# ---------------------------------------------------------------------------
FICHIER_MICRO = Path(__file__).parent / ".micro"


def demander(invite: str) -> str:
    # input() écrit son invite sur stderr dans un terminal : on l'affiche nous-mêmes sur stdout,
    # sinon elle reste coincée quand stderr est filtré (Lancer.command).
    print(invite, end="", flush=True)
    return input().strip()


def choisir_micro() -> int | None:
    """Demande quel micro utiliser ; le dernier choix (mémorisé par son nom) est proposé par défaut."""
    import sounddevice as sd

    micros = [(i, d["name"]) for i, d in enumerate(sd.query_devices()) if d["max_input_channels"] > 0]
    if not micros:
        raise SystemExit("Aucun micro détecté : branchez un micro puis relancez.")
    dernier = FICHIER_MICRO.read_text(encoding="utf-8").strip() if FICHIER_MICRO.exists() else ""
    defaut = next((k for k, (i, n) in enumerate(micros, 1) if n == dernier), None)
    if defaut is None:
        systeme = sd.default.device[0]
        defaut = next((k for k, (i, n) in enumerate(micros, 1) if i == systeme), 1)
    print("🎙️  Quel micro utiliser ?")
    for k, (i, n) in enumerate(micros, 1):
        print(f"  {k}) {n}")
    while True:
        try:
            r = demander(f"  [{defaut}] : ")
        except EOFError:
            r = ""
        k = int(r) if r.isdigit() else (defaut if not r else 0)
        if 1 <= k <= len(micros):
            break
    i, nom = micros[k - 1]
    FICHIER_MICRO.write_text(nom, encoding="utf-8")
    print()
    return i


def blocs_micro(device):
    import sounddevice as sd
    q: queue.Queue = queue.Queue()

    def cb(indata, frames, t, status):
        q.put(indata[:, 0].copy())

    with sd.InputStream(samplerate=SR, channels=1, dtype="float32", blocksize=BLOCK,
                        callback=cb, device=device):
        reste = np.zeros(0, np.float32)
        while True:
            reste = np.concatenate([reste, q.get()])
            while len(reste) >= BLOCK:
                yield reste[:BLOCK]
                reste = reste[BLOCK:]


def blocs_wav(path: str, temps_reel: bool):
    import soundfile as sf
    audio, sr = sf.read(path, dtype="float32", always_2d=True)
    audio = audio.mean(axis=1)
    if sr != SR:
        idx = np.linspace(0, len(audio) - 1, int(len(audio) * SR / sr))
        audio = np.interp(idx, np.arange(len(audio)), audio).astype(np.float32)
    audio = np.concatenate([audio, np.zeros(SR * 2, np.float32)])  # silence final
    for i in range(0, len(audio) - BLOCK + 1, BLOCK):
        if temps_reel:
            time.sleep(BLOCK / SR)
        yield audio[i:i + BLOCK]


def segments(blocs, max_s: float = 12.0, on_level=None):
    import torch
    from silero_vad import VADIterator, load_silero_vad

    vad = VADIterator(load_silero_vad(), sampling_rate=SR, threshold=0.4,
                      min_silence_duration_ms=600, speech_pad_ms=200)
    avant = collections.deque(maxlen=10)  # ~0,3 s conservées avant le début de la parole
    buf: list[np.ndarray] = []
    parle = False
    env = 0.02  # enveloppe du niveau, pour l'amplification automatique
    n = 0
    for b in blocs:
        peak = float(np.abs(b).max())
        env = max(env * 0.995, peak, 0.002)
        gain = min(40.0, 0.5 / env)  # micro faible -> on amplifie (pour le détecteur de voix)
        ev = vad(torch.from_numpy(np.clip(b * gain, -1, 1).astype(np.float32)))
        n += 1
        if on_level and n % 8 == 0:
            on_level(min(1.0, peak * gain), parle)
        if parle:
            buf.append(b)
        if ev and "start" in ev and not parle:
            parle = True
            buf = list(avant) + [b]
        if ev and "end" in ev and parle:
            parle = False
            yield np.concatenate(buf); buf = []
        elif parle and len(buf) * BLOCK >= max_s * SR:
            yield np.concatenate(buf); buf = []
        avant.append(b)


def transcrire_segment(audio: np.ndarray, modele: str) -> str:
    import mlx_whisper
    if len(audio) < SR * 0.4:
        return ""
    peak = float(np.abs(audio).max())
    if peak > 1e-4:
        audio = (audio * min(40.0, 0.9 / peak)).astype(np.float32)  # normalise le volume
    r = mlx_whisper.transcribe(audio, path_or_hf_repo=modele, language="fr", initial_prompt=PROMPT,
                               condition_on_previous_text=False, temperature=0.0)
    parts = [s["text"].strip() for s in r.get("segments", [])
             if not (s.get("no_speech_prob", 0) > 0.6 and s.get("avg_logprob", 0) < -1.0)]
    texte = " ".join(_couper_boucle(p) for p in parts if p and not HALLUCINATIONS.search(p))
    if texte.strip() == PROMPT.strip():
        return ""
    return texte.strip()


def _couper_boucle(texte: str) -> str:
    """Whisper part parfois en boucle (« Jean 3, 2, 3, 2, 3, 2… »). Si une suite de 2 mots revient
    au moins 4 fois, on garde deux tours de la boucle et on jette le reste."""
    mots = [(m.group().lower(), m.start()) for m in re.finditer(r"\w+", texte)]
    paires = [(mots[i][0], mots[i + 1][0]) for i in range(len(mots) - 1)]
    compte = collections.Counter(paires)
    if not compte or compte.most_common(1)[0][1] < 4:
        return texte
    paire = compte.most_common(1)[0][0]
    vus = [i for i, p in enumerate(paires) if p == paire]
    fin = vus[1] + (vus[1] - vus[0])
    return texte[:mots[fin][1]].rstrip(" ,;") if fin < len(mots) else texte


# ---------------------------------------------------------------------------
# ProPresenter : envoi automatique ou après validation dans le panneau
# ---------------------------------------------------------------------------
MODES = ("auto", "valider", "non")
MODES_TEXTE = {"auto": "tapés automatiquement", "valider": "à valider", "non": "ignorés"}


def demander_mode(question: str, defaut: str) -> str:
    choix = {"1": "auto", "2": "valider", "3": "non"}
    num = {v: k for k, v in choix.items()}[defaut]
    while True:
        try:
            r = demander(f"{question}\n  1) automatiquement   2) après validation   3) jamais   [{num}] : ")
        except EOFError:
            return defaut
        if not r:
            return defaut
        if r in choix:
            return choix[r]


def ouvrir_navigateur(url: str):
    import subprocess
    import webbrowser
    try:
        if sys.platform == "darwin" and subprocess.run(["open", url], timeout=10).returncode == 0:
            return
    except Exception:
        pass
    webbrowser.open(url)


class Envoi:
    def __init__(self, sortie: Sortie, modes: dict, noms: list[str], entree: bool, port: int):
        from versets.panneau import Panneau
        from versets.propresenter import ProPresenter

        self.out, self.modes = sortie, modes
        self.pp = ProPresenter(noms, entree=entree, on_resultat=self._resultat)
        resume = (f"Versets cités : {MODES_TEXTE[modes['cite']]} · "
                  f"Allusions : {MODES_TEXTE[modes['allusion']]}")
        self.panneau = Panneau(self._envoyer_item, resume, port)
        self.url = self.panneau.demarrer()
        sortie.info(f"ProPresenter — {resume}")
        sortie.c.print(f"[bold]🌐 Panneau des versets (valider / renvoyer) : [link={self.url}]{self.url}[/link][/]")

    @classmethod
    def depuis_args(cls, args, sortie: Sortie) -> "Envoi":
        from versets.propresenter import charger_noms

        cites, allusions = args.cites, args.allusions
        if (cites is None or allusions is None) and sys.stdin.isatty():
            print()
            if cites is None:
                cites = demander_mode("📖 Versets cités (« Jean 3:16 ») — comment les envoyer à ProPresenter ?", "auto")
            if allusions is None:
                allusions = demander_mode("💡 Allusions (versets évoqués sans référence) — comment les envoyer ?", "valider")
            print()
        envoi = cls(sortie, {"cite": cites or "auto", "allusion": allusions or "valider"},
                    charger_noms(args.noms_livres), not args.sans_entree, args.port)
        # Le panneau sert à valider, mais aussi à renvoyer un verset ou en taper un à la main :
        # on l'ouvre donc toujours.
        if not args.texte and not args.sans_panneau:
            ouvrir_navigateur(envoi.url)
            threading.Thread(target=envoi._verifier_panneau, daemon=True).start()
        return envoi

    def _verifier_panneau(self):
        if self.panneau.ouvert.wait(10):
            self.out.c.print("[green]   ✓ Panneau des versets ouvert dans le navigateur[/]")
        else:
            self.out.c.print(f"[bold yellow]   ⚠️  Le navigateur ne s'est pas ouvert tout seul : ouvrez Safari ou Chrome "
                             f"et allez à l'adresse {self.url}[/]")

    def detection(self, type_: str, ref: Reference, score: float, texte: str):
        mode = self.modes[type_]
        if mode == "non":
            return
        tape = self.pp.texte(ref)
        it = self.panneau.ajouter(type_, tape, texte, "attente",
                                  score=f"{score:.0%}" if type_ == "allusion" else "", payload=tape)
        if mode == "auto":
            self._envoyer_item(it)
        else:
            self.out.info(f"   ⏸  {tape} : en attente de validation dans le panneau ({self.url})")

    def _envoyer_item(self, it: dict):
        it["statut"] = "envoi"
        it["_tape"] = it["_payload"]
        self.pp.envoyer_texte(it["_payload"])

    def _resultat(self, tape: str, ok: bool, detail: str):
        self.panneau.maj_par_ref(tape, ok, detail)
        if ok:
            self.out.c.print(f"   [bold blue]➡️  Tapé dans ProPresenter : {E(tape)}[/]")
        else:
            self.out.c.print(f"   [bold red]⚠️  ProPresenter : {E(tape)} non envoyé — {E(detail)}[/]")


# ---------------------------------------------------------------------------
def main():
    ap = argparse.ArgumentParser(description="Transcription en direct + détection de versets")
    ap.add_argument("--micro", type=int, default=None, help="numéro du micro (voir --liste-micros)")
    ap.add_argument("--liste-micros", action="store_true")
    ap.add_argument("--wav", help="rejouer un fichier audio au lieu du micro")
    ap.add_argument("--rapide", action="store_true", help="avec --wav : ne pas attendre le temps réel")
    ap.add_argument("--texte", help="tester la détection sur un texte, sans audio")
    ap.add_argument("--seuil", type=float, default=0.74, help="seuil de détection des allusions (défaut %(default)s)")
    ap.add_argument("--sans-allusions", action="store_true", help="désactive la recherche sémantique")
    ap.add_argument("--modele-whisper", default=WHISPER_MODEL)
    ap.add_argument("--sans-journal", action="store_true")
    pp = ap.add_argument_group("ProPresenter")
    pp.add_argument("--propresenter", action="store_true",
                    help="taper les versets dans la barre de versets de ProPresenter")
    pp.add_argument("--cites", choices=MODES, help="versets cités : auto | valider | non")
    pp.add_argument("--allusions", choices=MODES, help="allusions : auto | valider | non")
    pp.add_argument("--sans-entree", action="store_true", help="taper la référence sans appuyer sur Entrée")
    pp.add_argument("--noms-livres", help="fichier JSON pour adapter les noms de livres à la Bible de ProPresenter")
    pp.add_argument("--port", type=int, default=8765, help="port du panneau de validation (défaut %(default)s)")
    pp.add_argument("--sans-panneau", action="store_true", help="ne pas ouvrir le panneau dans le navigateur")
    args = ap.parse_args()

    if args.liste_micros:
        import sounddevice as sd
        print(sd.query_devices())
        return

    if args.micro is None and not (args.wav or args.texte) and sys.stdin.isatty():
        args.micro = choisir_micro()

    sortie = Sortie(None if (args.sans_journal or args.texte) else Path(__file__).parent / "transcriptions")
    envoi = Envoi.depuis_args(args, sortie) if args.propresenter else None
    bible = Bible()
    search = None
    if not args.sans_allusions:
        sortie.info("Chargement de la recherche sémantique …")
        from versets.semantique import VerseSearch
        search = VerseSearch(bible)
    det = Detecteur(bible, search, sortie, args.seuil, on_detection=envoi.detection if envoi else None)

    if args.texte:
        for phrase in re.split(r"(?<=[.!?])\s+|\n+", args.texte):
            if phrase.strip():
                det.traiter(phrase.strip())
        if envoi:
            envoi.pp.attendre()
        return

    sortie.info("Chargement de Whisper …")
    transcrire_segment(np.zeros(SR, np.float32), args.modele_whisper)  # préchargement
    blocs = blocs_wav(args.wav, not args.rapide) if args.wav else blocs_micro(args.micro)
    try:
        with sortie.c.status("🎙️  À l'écoute…") as status:
            def niveau(v: float, parle: bool):
                barre = "█" * int(v * 20)
                etat = "[green]voix détectée[/]" if parle else "[dim]silence[/]"
                status.update(f"🎙️  À l'écoute… {barre:<20} {etat}  [dim](Ctrl+C pour arrêter)[/]")

            for seg in segments(blocs, on_level=niveau):
                status.update("✍️  Transcription…")
                texte = transcrire_segment(seg, args.modele_whisper)
                if texte:
                    det.traiter(texte)
    except KeyboardInterrupt:
        sortie.info("Arrêt.")


if __name__ == "__main__":
    main()
