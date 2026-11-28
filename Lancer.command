#!/bin/bash
# Double-cliquez sur ce fichier dans le Finder pour lancer la transcription + ProPresenter.
# (L'installation décrite dans le README doit avoir été faite une première fois.)

cd "$(dirname "$0")" || exit 1
clear
echo "=============================================="
echo "   Transcription en direct + versets bibliques"
echo "=============================================="
echo

if [ ! -x .venv/bin/python ] || [ ! -f data/versets.json ]; then
  echo "⚠️  L'installation n'est pas terminée dans ce dossier."
  echo "    Suivez la section « Installation » du README, puis relancez."
  echo
  read -r -p "Appuyez sur Entrée pour fermer…"
  exit 1
fi

# Mise à jour automatique depuis GitHub (ignorée sans internet ou si des fichiers ont été modifiés ici)
if [ -d .git ] && command -v git >/dev/null; then
  avant=$(git rev-parse --short HEAD 2>/dev/null)
  ( git pull --ff-only -q >/dev/null 2>&1 ) & pid=$!
  ( sleep 15; kill $pid 2>/dev/null ) >/dev/null 2>&1 &
  wait $pid 2>/dev/null
  apres=$(git rev-parse --short HEAD 2>/dev/null)
  if [ "$avant" != "$apres" ]; then
    echo "⬇️  Programme mis à jour ($avant → $apres)"
    .venv/bin/pip install -q -r requirements.txt >/dev/null 2>&1
  else
    echo "Version : $apres"
  fi
  echo
fi

if ! pgrep -xq ProPresenter; then
  echo "ℹ️  ProPresenter n'est pas ouvert : ouverture…"
  open -a ProPresenter 2>/dev/null || echo "   (ProPresenter introuvable : les versets ne seront que affichés ici)"
  echo
fi

# On masque seulement les avertissements techniques, pas les vraies erreurs.
export PYTHONWARNINGS=ignore TRANSFORMERS_VERBOSITY=error HF_HUB_DISABLE_PROGRESS_BARS=1
.venv/bin/python transcrire.py --propresenter "$@" \
  2> >(grep -v -E "Redirects are currently|warnings\.warn|FutureWarning|HF_TOKEN|unauthenticated|Loading weights" >&2)
code=$?

echo
if [ $code -ne 0 ] && [ $code -ne 130 ]; then
  echo "⚠️  Le programme s'est arrêté avec une erreur (code $code)."
  echo "    Pour voir le détail : .venv/bin/python transcrire.py --propresenter"
fi
read -r -p "Appuyez sur Entrée pour fermer…"
