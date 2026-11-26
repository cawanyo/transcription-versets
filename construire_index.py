"""Télécharge la Bible Louis Segond 1910 (domaine public) et construit l'index sémantique.
À lancer une seule fois :  python construire_index.py
"""
import argparse
import json
import re
import sys
import urllib.request

from versets.bible import DATA_DIR, VERSES_FILE
from versets.semantique import DEFAULT_MODEL, embeddings_path

SOURCE_URL = "https://api.getbible.net/v2/ls1910.json"


def download_bible():
    raw_path = DATA_DIR / "ls1910_source.json"
    if not raw_path.exists():
        print(f"Téléchargement de la Bible Louis Segond 1910 depuis {SOURCE_URL} …")
        req = urllib.request.Request(SOURCE_URL, headers={"User-Agent": "versets-transcription/1.0"})
        with urllib.request.urlopen(req, timeout=120) as r:
            raw_path.write_bytes(r.read())
    data = json.loads(raw_path.read_text(encoding="utf-8"))
    rows = []
    for book in data["books"]:
        nr = int(book["nr"])
        for chap in book["chapters"]:
            for v in chap["verses"]:
                text = re.sub(r"\s+", " ", v["text"]).strip()
                rows.append([nr, int(v["chapter"]), int(v["verse"]), text])
    rows.sort(key=lambda r: (r[0], r[1], r[2]))
    VERSES_FILE.write_text(json.dumps(rows, ensure_ascii=False), encoding="utf-8")
    print(f"{len(rows)} versets enregistrés dans {VERSES_FILE}")
    return rows


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--modele", default=DEFAULT_MODEL, help="modèle d'embeddings (défaut : %(default)s)")
    args = ap.parse_args()
    DATA_DIR.mkdir(exist_ok=True)
    rows = download_bible()

    from versets.semantique import encode_passages, load_model
    print(f"Calcul de l'index sémantique avec {args.modele} (quelques minutes, une seule fois) …")
    model = load_model(args.modele)
    import numpy as np
    emb = encode_passages(model, args.modele, [r[3] for r in rows])
    np.save(embeddings_path(args.modele), emb)
    print(f"Index enregistré : {embeddings_path(args.modele)}")


if __name__ == "__main__":
    sys.exit(main())
