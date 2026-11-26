"""Calibre la détection des allusions : paraphrases (doivent trouver le verset) et phrases banales (ne doivent rien trouver)."""
import os, sys
sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from versets.bible import Bible
from versets.semantique import VerseSearch

ALLUSIONS = [
    ("Jésus a dit qu'il est le chemin, la vérité et la vie, personne ne vient au Père sinon par lui", "Jean 14:6"),
    ("Dieu a tellement aimé le monde qu'il a donné son fils unique", "Jean 3:16"),
    ("venez à moi vous tous qui êtes fatigués et chargés et je vous donnerai du repos", "Matthieu 11:28"),
    ("le Seigneur est mon berger, je ne manque de rien", "Psaumes 23:1"),
    ("toutes choses concourent au bien de ceux qui aiment Dieu", "Romains 8:28"),
    ("je peux tout faire grâce à celui qui me donne la force", "Philippiens 4:13"),
    ("l'amour est patient, il est plein de bonté, il n'est pas envieux", "1 Corinthiens 13:4"),
    ("au commencement Dieu a créé le ciel et la terre", "Genèse 1:1"),
    ("la foi c'est être sûr de ce qu'on espère, convaincu de ce qu'on ne voit pas", "Hébreux 11:1"),
    ("vous êtes la lumière du monde, une ville sur une montagne ne peut pas être cachée", "Matthieu 5:14"),
    ("ta parole est une lampe pour mes pieds et une lumière sur mon chemin", "Psaumes 119:105"),
    ("ceux qui espèrent en l'Éternel renouvellent leurs forces, ils prennent leur envol comme les aigles", "Ésaïe 40:31"),
    ("Dieu essuiera toute larme de leurs yeux, il n'y aura plus de mort ni de deuil", "Apocalypse 21:4"),
    ("le salaire du péché c'est la mort mais le don de Dieu c'est la vie éternelle", "Romains 6:23"),
    ("cherchez d'abord le royaume de Dieu et sa justice et tout le reste vous sera donné en plus", "Matthieu 6:33"),
    ("ne vous inquiétez de rien, mais présentez vos demandes à Dieu par la prière", "Philippiens 4:6"),
]
BANAL = [
    "Bon, après le culte, nous partagerons un repas ensemble dans la grande salle",
    "N'oubliez pas que la réunion de jeunes est décalée à samedi prochain",
    "Merci à l'équipe de louange pour ce beau moment ce matin",
    "Je vais vous raconter ce qui m'est arrivé cette semaine au travail",
    "Les enfants peuvent maintenant rejoindre l'école du dimanche",
    "Nous allons faire une petite pause de cinq minutes",
    "Quelqu'un a laissé ses clés de voiture à l'entrée",
    "Aujourd'hui nous allons parler de la famille et de nos relations",
]

def main():
    bible = Bible()
    s = VerseSearch(bible)
    print("— Allusions —")
    for text, want in ALLUSIONS:
        res = s.search(text, k=5)
        labels = [Bible.label(*k) for _, k in res]
        rank = labels.index(want) + 1 if want in labels else None
        print(f"{res[0][1] and res[0][0]:.3f} {'OK ' if rank == 1 else ('~%d ' % rank if rank else 'NON')} {labels[0]:22} (attendu {want})")
    print("— Phrases banales (meilleur score) —")
    for text in BANAL:
        sc, k = s.search(text, k=1)[0]
        print(f"{sc:.3f} {Bible.label(*k):22} {text}")

if __name__ == "__main__":
    main()
