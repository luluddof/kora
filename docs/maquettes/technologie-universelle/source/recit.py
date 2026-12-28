"""Les mots de la page que le moteur n'écrit pas : trois futurs racontés (chaque nombre vient du moteur), le joueur, ce qui est raté."""
DEBUT = dict(peuple=0, an=5600, x=0, y=2, effet="fer", trois=30)
FUTURS = [
    dict(monde=(304, "vert"), titre="La lumière pousse, et l'on part", texte=[
        "Ici, le feu des étoiles ne tient pas dans une maison : on le garde dans le ciel. En l'an 14 300, un trait de lumière pousse une voile plus fine qu'un cheveu. On essayait, pour voir. Cent vingt ans après, des gens habitent le monde d'une autre étoile.",
        "Le voyage prend 39 ans. Mille ans après leur arrivée, ils sont trop nombreux pour attendre un ordre qui vient de si loin : ils deviennent un autre peuple, comme le clan qui quittait la bande."]),
    dict(monde=(311, "sec"), titre="Les atomes obéissent, et l'on reste", texte=[
        "Ce monde sec manquait de bras. En l'an 10 077 chaque atome tient un chiffre. En l'an 10 917 une poussière de machines creuse, trie et bâtit. En l'an 13 117 on pose les atomes un par un.",
        "Neuf personnes sur dix ne travaillent plus pour manger. On vit sous la roche, dans des villes à cent étages. La voile de lumière était à portée : personne ne l'a essayée."]),
    dict(monde=(301, "nôtre"), titre="Tout est à portée, et personne n'est libre", texte=[
        "L'étoile tient dans une maison, mais le pays se remplit peu : 60 millions de personnes au bord du Grand-Fleuve. Il faut tout ce monde pour tenir les métiers que l'on a déjà.",
        "Après l'an 12 551, plus rien de nouveau. Dix-huit effets n'attendent que quelqu'un pour les essayer. À côté, trois millions de gens du Pays-de-Sable tournent encore avec des moulins à vent : ils sont tombés 35 fois."]),
]
JOUEUR = [
    ("signes", "Il lit trois phrases", "Ce qui nous manque. Ce que l'on a vu d'étrange. Ce qui nous retient."),
    ("chaleur", "Il pousse une puissance, jamais une invention", "« Des feux plus chauds », « des gestes plus fins ». Ce qui sort du four, personne ne le choisit."),
    ("mouvement", "Il ouvre une route", "Le voisin sait fondre. Une route, un mariage, un artisan accueilli, et la lueur se rapproche."),
    ("matière", "Il fouille une ruine", "Les anciens savaient. Un objet que l'on ne sait plus faire est une piste venue du passé."),
    ("gens", "Il nourrit des gens qui ne cultivent pas", "Une longue chaîne demande des métiers. Trop de métiers, et une mauvaise récolte fait tout tomber."),
    ("lumière", "Il devine, et il a raison", "« Si je pousse la chaleur, quelque chose finit toujours par couler. » On apprend les lois, pas une liste."),
]
RATE = [
    ("matière", "La poterie vient après l'écriture", "Dans les 12 mondes faits comme le nôtre, sans exception. Chez nous, c'est l'inverse, de très loin. Sur 20 paires « ceci avant cela », 18 tiennent."),
    ("gens", "À la fin, tout le monde sait tout", "Deux pays du même monde partagent 98 % de leurs savoirs. Après l'an 8000, 84 découvertes sur 100 ont d'abord été vues chez un voisin. Il manque le secret, et la chose rare que l'on garde."),
    ("lumière", "Trop souvent, « on essayait, pour voir »", "45 découvertes sur 100 entre l'an 8000 et l'an 12000. C'est vrai dans la vie, mais le joueur n'y apprend rien."),
    ("mouvement", "Une porte peut se murer", "Un seuil déplacé d'un rien ferme jusqu'à 9 effets sur 120, et le monde entier s'arrête là. Chaque effet ajouté demande un contrôle automatique."),
    ("chaleur", "Nos seuils font notre ordre", "Que le fer demande plus de chaleur que le cuivre, c'est la nature. Mais les nombres de personnes et de signes, c'est nous qui les avons pesés à la main."),
    ("signes", "Le pays le plus pauvre reste bloqué", "Sur la carte du haut, le Pays-de-Sable tombe 28 fois. Dans 7 mondes sur 16, un pays tombe dix fois ou plus."),
]
