import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from versets.references import find_references, normalize

CASES = [
    ("Comme il est écrit dans Jean 3:16, Dieu a tant aimé le monde", ["Jean 3:16"]),
    ("lisons Jean 3, 16", ["Jean 3:16"]),
    ("ouvrez vos bibles dans Jean chapitre 3 verset 16", ["Jean 3:16"]),
    ("Jean trois seize", ["Jean 3:16"]),
    ("Romains 8 versets 28 à 30", ["Romains 8:28-30"]),
    ("Romains huit, vingt-huit", ["Romains 8:28"]),
    ("le Psaume 23", ["Psaumes 23"]),
    ("le psaume cent dix-neuf verset cent cinq", ["Psaumes 119:105"]),
    ("la première épître aux Corinthiens chapitre 13", ["1 Corinthiens 13"]),
    ("1 Corinthiens 13:4-7", ["1 Corinthiens 13:4-7"]),
    ("deuxième Timothée 3 16", ["2 Timothée 3:16"]),
    ("au chapitre 3 de l'évangile de Jean, verset 16", ["Jean 3:16"]),
    ("le verset 16 du chapitre 3 de Jean", ["Jean 3:16"]),
    ("le chapitre 13 de la première épître aux Corinthiens", ["1 Corinthiens 13"]),
    ("1 Jean 4:8 nous dit que Dieu est amour", ["1 Jean 4:8"]),
    ("Apocalypse de Jean 21:4", ["Apocalypse 21:4"]),
    ("Genèse chapitre un verset un", ["Genèse 1:1"]),
    ("Genèse chapitre premier", ["Genèse 1"]),
    ("Ésaïe 53.5 et Matthieu 11:28", ["Ésaïe 53:5", "Matthieu 11:28"]),
    ("Isaïe 40 verset 31", ["Ésaïe 40:31"]),
    ("Philippiens 4:13 puis Hébreux 11:1", ["Philippiens 4:13", "Hébreux 11:1"]),
    ("le premier livre des Rois chapitre 19", ["1 Rois 19"]),
    ("Jean 3:16 et 1 Jean 4:8", ["Jean 3:16", "1 Jean 4:8"]),
    ("Jacques 1, versets 2 et 3", ["Jacques 1:2-3"]),
    ("Genèse 3, verset 6. Ecclésiastes 3, verset 2.", ["Genèse 3:6", "Ecclésiaste 3:2"]),
    ("Hébreux onze verset un", ["Hébreux 11:1"]),
    # Faux positifs à éviter
    ("Marc 12 ans est venu avec Luc", []),
    ("Jean est arrivé avec trois amis", []),
    ("Pierre a dit à Jean qu'il viendrait", []),
]

def main():
    bad = 0
    for text, want in CASES:
        got = [str(r) for r in find_references(text)]
        ok = got == want
        bad += not ok
        print(("OK  " if ok else "FAIL"), text, "->", got, "" if ok else f"(attendu {want}) | {normalize(text)}")
    print(f"\n{len(CASES) - bad}/{len(CASES)} réussis")
    sys.exit(1 if bad else 0)

if __name__ == "__main__":
    main()
