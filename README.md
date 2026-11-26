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
