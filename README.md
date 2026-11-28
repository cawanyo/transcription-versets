# Transcription en direct + détection de versets

Transcrit en direct ce qui est dit au micro (en français) et repère les versets bibliques.
Tout fonctionne en local sur un Mac à puce Apple (M1, M2, M3…), sans internet une fois installé.

- **📖 Cité** : une référence prononcée — « Jean 3:16 », « Jean chapitre trois verset seize »,
  « le verset 16 du chapitre 3 de Jean », « la première épître aux Corinthiens chapitre 13 »…
- **💡 Allusion probable** : un verset évoqué ou paraphrasé sans référence —
  « Jésus a dit qu'il est le chemin, la vérité et la vie » → Jean 14:6.

```
Ouvrons nos Bibles dans Jean chapitre 3, verset 16.
   📖 Cité : Jean 3:16  Car Dieu a tant aimé le monde…
Vous savez, Jésus a dit qu'il est le chemin, la vérité et la vie…
   💡 Allusion probable (87%) : Jean 14:6  Jésus lui dit : Je suis le chemin, la vérité, et la vie…
```

Chaque session est enregistrée dans `transcriptions/AAAA-MM-JJ_HHhMM.md`.

## Installation (une seule fois)

Prérequis : macOS sur puce Apple, Python 3.11 ou plus récent.

```bash
python3 -m venv .venv
```

```bash
.venv/bin/pip install -r requirements.txt
```

```bash
.venv/bin/python construire_index.py
```

La dernière commande télécharge la Bible Louis Segond 1910 (domaine public) et calcule l'index
de recherche (quelques minutes). Les modèles (Whisper large-v3-turbo ~1,6 Go, BAAI/bge-m3 ~2,3 Go)
sont téléchargés au premier lancement. Ensuite, tout fonctionne hors ligne : dès que les modèles
sont sur le disque, `transcrire.py` n'accède plus du tout à internet.

## Utilisation

**Le plus simple : double-cliquer sur `Lancer.command`** dans le Finder. Il ouvre ProPresenter si
besoin, demande le micro (le dernier choisi est proposé par défaut) et le mode d'envoi des versets,
puis lance la transcription. Astuce : glissez-le dans le Dock ou sur le Bureau (clic droit →
Créer un alias) pour l'avoir sous la main.

Depuis un terminal :

```bash
.venv/bin/python transcrire.py
```

Choisir un autre micro :

```bash
.venv/bin/python transcrire.py --liste-micros
```

```bash
.venv/bin/python transcrire.py --micro 2
```

Options :

- `--seuil 0.80` : moins d'allusions (plus sûres) ; `--seuil 0.70` : davantage (défaut 0.74).
- `--sans-allusions` : uniquement les références citées.
- `--texte "..."` : teste la détection sur une phrase écrite.
- `--wav fichier.wav` : rejoue un enregistrement (`--rapide` pour ne pas attendre le temps réel).
- `python test_micro.py` : vérifie que le micro capte du son.

Conseil : rapprochez le micro de l'orateur et coupez les autres sources de son (vidéos…),
sinon elles sont transcrites aussi.

## ProPresenter

Le programme peut taper automatiquement les versets détectés dans la **barre de versets** de
ProPresenter (vue Bibles, champ « Recherche d'un manuscrit »), puis appuyer sur Entrée.
L'opérateur choisit toujours quand envoyer le passage à l'écran.

```bash
.venv/bin/python transcrire.py --propresenter
```

Au lancement, le programme demande, pour les versets cités puis pour les allusions :
**1) automatiquement**, **2) après validation** ou **3) jamais**. On peut aussi le préciser directement :

```bash
.venv/bin/python transcrire.py --propresenter --cites auto --allusions valider
```

Les versets « à valider » apparaissent dans un **panneau de validation** qui s'ouvre dans le navigateur
(http://localhost:8765) : un bouton « Envoyer » par verset, et un champ pour taper une référence à la main.

Prérequis :

- ProPresenter ouvert sur le même Mac, avec une Bible française installée.
- Autorisation **Accessibilité** pour l'application qui lance le programme (Terminal, Claude…) :
  Réglages Système → Confidentialité et sécurité → Accessibilité.
- Vérifier la saisie avant un culte : `.venv/bin/python test_propresenter.py "Jean 3:16"`.

Options : `--sans-entree` (taper sans valider), `--noms-livres fichier.json` (adapter un nom de livre à
la Bible de ProPresenter, ex. `{"Ésaïe": "Isaïe"}`), `--port` (port du panneau).

Fonctionnement : l'API réseau de ProPresenter n'a pas de commande pour la Bible, le programme simule
donc la saisie (AppleScript, `versets/propresenter.applescript`). Le premier envoi cherche la barre
dans la fenêtre (~2 s), les suivants vont directement à son emplacement mémorisé (~0,8 s).

## Tests

```bash
.venv/bin/python tests/test_references.py
```

```bash
.venv/bin/python tests/test_allusions.py
```

```bash
.venv/bin/python transcrire.py --wav tests/audio/sermon.wav --rapide --sans-journal
```

## Fonctionnement

| Étape | Outil |
|---|---|
| Capture du micro | sounddevice |
| Détection de la voix | Silero VAD (avec amplification automatique) |
| Transcription | Whisper large-v3-turbo via MLX (optimisé puce Apple) |
| Références citées | `versets/references.py` — analyse des formes orales françaises |
| Allusions | BAAI/bge-m3 — recherche sémantique sur les 31 170 versets de la Louis Segond 1910 |
