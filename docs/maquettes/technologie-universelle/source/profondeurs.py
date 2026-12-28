"""La partie profonde de la carte : ce que personne ne connaît, tiré de la graine du monde.

Comme dans un bon jeu de grottes, tout ne se tire pas séparément. La graine répond d'abord à SEPT QUESTIONS sur ce monde ;
puis chaque effet profond en découle (existe-t-il, à quel seuil, avec quel rendement, à quel prix, jusqu'où).
Une forme = (chose prise, chose rendue) + des bornes. Les noms des formes sont écrits à la main (une triche dite dans RESULTATS) ;
les seuils, les rendements, les prix, les déchets et les limites sont tirés.
"""
import random

QUESTIONS = {
    "air":     ("Le courant peut-il voyager sans fil ?", "jamais", "sans presque rien perdre"),
    "etoile":  ("Le feu des étoiles tient-il dans une maison ?", "oui", "non : il lui faut un monde entier"),
    "pensee":  ("Une machine peut-elle comprendre ?", "oui, et à bon marché", "à un prix énorme"),
    "matiere": ("Jusqu'où une matière peut-elle tenir ?", "à peine plus que l'acier", "assez pour une corde jusqu'au ciel"),
    "lumiere": ("La lumière pousse-t-elle ?", "à peine", "assez pour aller vers les étoiles"),
    "sommeil": ("Peut-on dormir cent ans ?", "non", "oui"),
    "atome":   ("Peut-on poser les atomes un par un ?", "trop lentement", "aussi vite que l'on coud"),
}
DECHETS = {"chaleur": "de la chaleur perdue", "poussiere": "une poussière qui retombe", "bruit": "un bruit d'ondes qui gêne tout", "boue": "une boue salée", "ombre": "une ombre sur le pays", "rien": "presque rien"}

# id, nom, phrase, case, prend [(port, seuil min, seuil max, quantité)], rend [(port, début min, début max, gain min, gain max)],
# prix, métiers, rendement (de, vers, min, max) ou None, viable(c) entre 0 et 1, famille
F = []


def f(id, fam, nom, phrase, case, prend, rend, prix, metiers, rendement, viable, **k):
    F.append(dict(id=id, fam=fam, nom=nom, phrase=phrase, case=case, prend=prend, rend=rend, prix=prix, metiers=metiers, rendement=rendement, viable=viable, k=k))


# ---- d'où vient la force
f("etoile_feu", "source", "l'étoile de maison|l'étoile de ville|l'étoile du ciel", "Un feu comme celui du soleil, tenu dans une maison.|Un feu comme celui du soleil, grand comme une ville.|Un feu comme celui du soleil, tenu dans le vide du ciel.",
  "prendre chaleur", [("chaleur", 9.9, 10.3, .1), ("aimant", 2.7, 2.8, .2), ("calcul", 3, 4.4, .1), ("tient", 4, 4, .2)], [("courant", 5.0, 5.8, 1.2, 2.2), ("chaleur", 10.8, 11.2, .3, .8)], (.02, .10), (14, 24), None, lambda c: .95, taille="etoile")
f("miroirs_ciel", "source", "le champ de miroirs du ciel", "Là-haut, le soleil ne se couche jamais : on renvoie sa lumière en bas.", "prendre lumière", [("orbite", 1.1, 1.5, .3), ("leger", 3.8, 3.9, .2), ("signes", 7, 7.8, 0), ("soleil", 0, 0, .05)], [("courant", 4.4, 5.0, 1.0, 2.0)], (.03, .10), (10, 18), None, lambda c: .35 + .5 * c["air"])
f("puits_feu", "source", "le puits de feu", "À trente kilomètres sous nos pieds, la roche est toujours brûlante.", "prendre chaleur", [("creuse", 3.6, 3.85, .4), ("tient", 4.05, 4.05, .2), ("eau_ouverte", 0, 0, .05), ("signes", 6, 7, 0)], [("courant", 4.3, 4.6, .5, 1.2)], (.02, .06), (8, 14), None, lambda c: .3 + .5 * c["etoile"])
f("roue_mer", "source", "la roue de la mer", "La lune tire la mer deux fois par jour ; une roue grande comme un port la prend au passage.", "prendre mouvement", [("mer", 0, 0, .05), ("tient", 4.05, 4.05, .2), ("force", 3.5, 4.1, .05), ("signes", 6, 7, 0)], [("force", 4.2, 4.6, .4, .9), ("courant", 4.2, 4.4, .4, .8)], (.02, .05), (7, 12), None, lambda c: .25 + .5 * c["etoile"])
f("matiere_force", "source", "la matière défaite", "Un grain de matière, défait tout entier, vaut une ville pendant un jour.", "prendre matière", [("chaleur", 11, 11.4, .1), ("finesse", 8, 8.4, .1), ("signes", 9.5, 10.5, 0), ("aimant", 2.8, 2.8, .2)], [("courant", 7.2, 8.0, .8, 1.6), ("force_legere", 6, 6.6, .8, 1.5)], (.05, .2), (24, 36), None, lambda c: .75 * (1 - c["pensee"]) + .3 * c["atome"])
# ---- porter le courant
f("courant_air", "porter", "le courant sans fil", "Une onde bien réglée porte la force à travers l'air : plus de fil, plus de réserve à bord.", "porter courant", [("courant", 3.5, 4.0, None), ("droite", 1.5, 2.6, .1), ("signes", 6.6, 7.6, 0)], [("reseau", 3.2, 3.8, .8, 1.8), ("force_legere", 3.4, 3.9, .6, 1.6)], (.02, .05), (8, 14), ("courant", "courant", .45, .93), lambda c: c["air"])
f("fil_parfait", "porter", "le fil qui ne perd rien", "Bien rangés, les atomes laissent passer le courant sans en garder.", "porter courant", [("courant", 2, 3, None), ("purete", 8, 8.8, .1), ("finesse", 6.4, 7.6, .1)], [("reseau", 3.3, 3.8, .7, 1.4), ("aimant", 3.3, 3.8, .8, 2.0)], (.02, .06), (8, 13), ("courant", "courant", .985, .998), lambda c: .3 + .4 * c["matiere"] + .2 * (1 - c["air"]))
f("rayon_force", "porter", "le rayon porteur", "Un trait de lumière porte la force d'un monde à l'autre.", "porter lumière", [("droite", 2.4, 2.9, .2), ("courant", 4.5, 5.2, None), ("orbite", 1.2, 1.7, .1)], [("reseau", 3.6, 4.0, 1.0, 1.8), ("force_legere", 3.6, 4.2, .8, 1.6)], (.04, .10), (12, 18), ("courant", "courant", .3, .7), lambda c: c["lumiere"])
# ---- garder la force
f("pile_dense", "garder", "la pile qui dure un an", "Une matière en feuillets garde cent fois plus de courant.", "garder courant", [("courant", 2, 3, None), ("purete", 6.5, 8, .1), ("finesse", 5.4, 6.6, .1)], [("force_legere", 3.3, 3.8, .7, 1.4)], (.02, .06), (8, 13), ("courant", "mouvement", .7, .93), lambda c: .45 + .3 * (1 - c["air"]))
f("roue_vide", "garder", "la roue qui ne s'arrête pas", "Dans le vide, une roue lancée tourne pendant des années.", "garder mouvement", [("tient", 5.2, 6, .2), ("vide", 2.2, 2.4, .1), ("force", 3.6, 4.2, None)], [("force_legere", 3.4, 4.0, .6, 1.4)], (.02, .06), (7, 11), ("mouvement", "mouvement", .8, .95), lambda c: .2 + .6 * c["matiere"])
f("lumiere_bouteille", "garder", "la lumière en bouteille", "Entre deux miroirs parfaits, la lumière attend qu'on ait besoin d'elle.", "garder lumière", [("droite", 2.6, 2.9, .1), ("finesse", 7.2, 7.9, .1), ("courant", 4, 5, None), ("clair", 4.9, 4.9, .1)], [("force_legere", 4.4, 5.2, .8, 1.6)], (.04, .12), (14, 22), ("courant", "mouvement", .5, .85), lambda c: .2 + .6 * c["lumiere"])
# ---- aller
f("voile_lumiere", "aller", "la voile de lumière", "Une voile plus fine qu'un cheveu, poussée par un trait de lumière.", "porter lumière", [("orbite", 1.3, 1.8, .2), ("leger", 3.9, 3.9, .3), ("droite", 2.5, 2.9, .2), ("courant", 4.6, 5.6, 2)], [("vitesse", 5.7, 6.3, .5, 1.9)], (.2, .6), (12, 20), ("courant", "mouvement", .05, .4), lambda c: c["lumiere"])
f("souffle_etoile", "aller", "le souffle d'étoile", "Le feu des étoiles sort par l'arrière.", "porter chaleur", [("orbite", 1.4, 1.8, .2), ("chaleur", 10.4, 10.9, .3), ("aimant", 2.8, 2.8, .2), ("tient", 4.05, 5, .2)], [("vitesse", 5.8, 6.4, .5, 1.3)], (.2, .7), (16, 26), ("chaleur", "mouvement", .2, .6), lambda c: .9 - .75 * c["etoile"])
f("aimant_lance", "aller", "le long aimant qui lance", "Un couloir d'aimants de cent kilomètres jette une charge hors du ciel.", "porter courant", [("aimant", 2.8, 2.9, .3), ("courant", 4.0, 5.0, 1.5), ("ensemble", 6.6, 7.2, 0), ("tient", 4.05, 4.05, .2)], [("vitesse", 4.8, 5.4, .4, 1.0), ("S:charge", 3.0, 3.4, .4, .8), ("orbite", 1.6, 2.0, .5, 1.0)], (.05, .2), (10, 16), ("courant", "mouvement", .6, .9), lambda c: .55 - .3 * c["matiere"])
f("corde_ciel", "aller", "la corde du ciel", "Une corde tendue entre le sol et le ciel : on y monte comme à un étage.", "porter matière", [("tient", 6.6, 7.4, .5), ("orbite", 1.4, 1.8, .1), ("ensemble", 6.6, 7.2, 0), ("courant", 3.5, 4, .1)], [("S:charge", 3.4, 4.0, .5, 1.0), ("orbite", 2.2, 2.6, .4, .8), ("vitesse", 4.6, 5.0, .2, .6)], (.03, .10), (12, 18), ("courant", "mouvement", .7, .9), lambda c: 1.5 * c["matiere"] - .55)
f("ville_voyage", "aller", "la ville qui voyage", "On n'arrive pas : ce sont les petits-enfants qui arrivent.", "porter gens", [("orbite", 1.7, 1.95, .5), ("tient", 5, 5.8, .4), ("ensemble", 7, 7.5, 0), ("courant", 5, 5.8, .5)], [("long_voyage", 1, 1, .5, 1), ("S:abri", 2.8, 3.2, .3, .8)], (.4, .9), (18, 28), None, lambda c: .75 - .5 * c["sommeil"])
f("long_sommeil", "aller", "le long sommeil", "Dans un froid bien réglé, une nuit dure cent ans.", "garder gens", [("froid", 2.3, 2.5, .3), ("calcul", 4.4, 5.6, .1), ("signes", 8, 9, 0)], [("long_voyage", 1, 1.2, .8, 1.5)], (.2, .6), (12, 20), None, lambda c: 1.6 * c["sommeil"] - .5)
# ---- calculer
f("calcul_lumiere", "calculer", "le calcul de lumière", "La lumière passe dans la pierre et ressort avec la réponse.", "changer signes", [("droite", 2.2, 2.8, .1), ("finesse", 6.2, 6.8, .1), ("clair", 4.9, 4.9, .1)], [("calcul", 4.8, 5.3, .7, 1.6), ("S:compter", 6, 6.6, .5, 1)], (.03, .1), (12, 18), ("lumière", "lumière", .2, .6), lambda c: .3 + .45 * c["lumiere"])
f("calcul_froid", "calculer", "le calcul glacé", "Près du froid absolu, une porte peut être ouverte et fermée à la fois.", "changer signes", [("froid", 2.3, 2.5, .2), ("finesse", 6.6, 7.6, .1), ("purete", 8.2, 8.8, .1)], [("calcul", 5.0, 5.6, 1.0, 2.2), ("S:compter", 6.4, 7, .6, 1.4)], (.1, .4), (16, 24), None, lambda c: .75 - .5 * c["pensee"])
f("calcul_atomes", "calculer", "le calcul d'atomes", "Chaque atome tient un chiffre.", "changer signes", [("finesse", 7.8, 8.3, .2), ("purete", 8.5, 8.85, .1)], [("calcul", 5.4, 6, 1.2, 2.4), ("S:compter", 6.8, 7.4, .6, 1.4), ("signes", 9, 9.4, .5, 1)], (.05, .2), (16, 26), None, lambda c: .1 + .8 * c["atome"])
f("anneau_calcul", "calculer", "l'anneau qui calcule", "Un anneau de machines autour du soleil ne fait que réfléchir.", "changer signes", [("orbite", 1.8, 2.4, .5), ("courant", 6, 6.8, 1), ("calcul", 5.4, 6.2, .3), ("ensemble", 7.4, 8, 0)], [("calcul", 6.8, 7.4, .8, 1.6), ("S:compter", 7.6, 8, .5, 1)], (.3, .9), (24, 34), None, lambda c: .2 + .6 * c["pensee"])
# ---- comprendre, décider
f("machine_comprend", "penser", "la machine qui comprend", "Elle demande pourquoi.", "commander signes", [("calcul", 4.8, 6.6, .4), ("signes", 7.8, 8.6, 0), ("courant", 3.5, 5, .3)], [("methode", 2, 2.4, .6, 1.4), ("bras_seul", 2, 2.2, .3, .8), ("S:travail", 3.2, 3.8, .5, 1.2)], (.04, .9), (12, 24), None, lambda c: 1.0 - .55 * c["pensee"], cher="pensee")
f("pensee_plusieurs", "penser", "la pensée à plusieurs", "Mille personnes cherchent ensemble comme une seule.", "assembler gens", [("S:dire", 6.2, 6.7, .2), ("calcul", 4.4, 5, .1), ("ensemble", 6.8, 7.4, 0)], [("methode", 1.8, 2.2, .5, 1.2), ("ensemble", 7.2, 7.6, .4, 1.0)], (.05, .2), (10, 16), None, lambda c: .25 + .55 * c["pensee"])
f("poussiere_travail", "penser", "la poussière qui travaille", "Des machines plus petites qu'un grain de sable creusent, trient et bâtissent.", "commander matière", [("finesse", 7.6, 8.2, .2), ("calcul", 4.6, 5.4, .1), ("courant", 3.5, 4.2, .1)], [("creuse", 4.4, 5, .6, 1.4), ("S:travail", 3.6, 4.2, .6, 1.2), ("bras_seul", 2, 2.4, .4, .8)], (.02, .08), (14, 22), None, lambda c: .9 * c["atome"])
# ---- s'entendre
f("loi_calcul", "entendre", "la loi qui se calcule", "La loi répond en un instant, la même pour tous, et personne ne sait plus l'expliquer.", "commander gens", [("calcul", 4.4, 5.2, .1), ("signes", 8, 8.6, 0), ("ensemble", 6.6, 7.2, 0)], [("ensemble", 7.4, 7.8, .5, 1.3)], (.05, .2), (10, 16), None, lambda c: .75 - .4 * c["pensee"])
f("presence", "entendre", "la présence de loin", "On se voit et on se touche à mille lieues.", "porter gens", [("S:dire", 6.0, 6.6, .2), ("calcul", 4.2, 4.8, .1), ("droite", 1.8, 2.5, .1)], [("ensemble", 7.2, 7.7, .4, 1.0), ("S:dire", 6.8, 7.2, .3, .6), ("vitesse", 3.2, 3.6, .2, .6)], (.05, .15), (10, 15), None, lambda c: .3 + .4 * c["lumiere"])
f("memoire_tous", "entendre", "la mémoire de tous", "Tout ce qu'un peuple a vécu reste ouvert à chacun.", "garder signes", [("signes", 9.2, 10.2, .1), ("S:dire", 6.2, 6.7, .1), ("ensemble", 6.8, 7.3, 0)], [("ensemble", 7.6, 8.2, .6, 1.4)], (.05, .2), (10, 16), None, lambda c: .25 + .5 * c["atome"])
# ---- retenir
f("memoire_verre", "retenir", "la mémoire de verre", "Des points de lumière dans un verre y restent dix mille ans.", "garder signes", [("clair", 4.9, 4.9, .1), ("droite", 1.8, 2.5, .1), ("finesse", 5.4, 6.4, .1)], [("signes", 8.7, 9.2, .8, 1.6)], (.03, .1), (8, 13), None, lambda c: .7)
f("memoire_atomes", "retenir", "la mémoire d'atomes", "Une bibliothèque entière tient sur la tête d'une épingle.", "garder signes", [("finesse", 7.7, 8.2, .1), ("purete", 8.4, 8.8, .1)], [("signes", 9.4, 10, 1.2, 2.2)], (.03, .1), (12, 18), None, lambda c: .15 + .7 * c["atome"])
f("lune_archive", "retenir", "la lune des livres", "Une lune creuse, froide et sans air garde tout ce qui a été dit.", "garder signes", [("orbite", 1.6, 1.95, .3), ("creuse", 3.4, 3.85, .2), ("signes", 8, 8.3, 0)], [("signes", 8.9, 9.4, .8, 1.8)], (.1, .3), (10, 16), None, lambda c: .55 - .4 * c["atome"])
# ---- la matière
f("matiere_tressee", "matiere", "la matière tressée", "Des fils d'atomes, tressés comme une corde.", "assembler matière", [("finesse", 6.2, 7.2, .3), ("purete", 7, 8.4, .2), ("matiere_huile", 0, 0, .3)], [("tient", 5, 5.4, .2, 3.8), ("leger", 4.8, 5.2, .5, 1.2), ("souple", 3.4, 3.8, .3, .8)], (.05, .2), (9, 15), None, lambda c: .3 + .7 * c["matiere"], tient="matiere")
f("verre_etoile", "matiere", "le verre d'étoile", "Du sable passé dans le feu des étoiles ne craint plus rien.", "changer matière", [("chaleur", 9.8, 10.4, .3), ("sable", 0, 0, .5), ("purete", 6, 7.5, .2)], [("feu", 6.5, 7.5, .5, 1.5), ("clair", 5.2, 5.6, .2, .6), ("tient", 4.6, 5, .5, 1.2)], (.05, .2), (10, 16), None, lambda c: .35 + .3 * (1 - c["etoile"]))
f("pierre_legere", "matiere", "la pierre légère", "Une pierre pleine de vide : dix fois plus légère que l'eau, dure comme l'os.", "changer matière", [("froid", 2, 2.4, .2), ("vide", 2.1, 2.4, .2), ("sable", 0, 0, .3)], [("leger", 4.6, 5, .6, 1.2), ("tient", 4.4, 4.8, .3, .8), ("isole", 4.6, 5, .4, .8)], (.04, .1), (8, 12), None, lambda c: .6 - .3 * c["matiere"])
f("metal_memoire", "matiere", "le métal qui se souvient", "Plié, brûlé, frappé, il reprend sa forme.", "garder matière", [("metal_leger", 0, 0, .4), ("purete", 6, 7.4, .2), ("chaleur", 6, 7, .2)], [("tient", 4.5, 5, .6, 1.4), ("souple", 3.6, 4, .3, .8)], (.05, .15), (8, 12), None, lambda c: .5)
# ---- fabriquer
f("machine_mere", "fabriquer", "la machine qui se copie", "Une machine qui fait une machine comme elle. Puis deux. Puis quatre.", "copier matière", [("bras_seul", 1.5, 1.7, .2), ("calcul", 4.2, 5, .1), ("finesse", 5.2, 6.4, .1)], [("S:outil", 4.2, 4.6, .8, 1.6), ("bras_seul", 2.2, 2.6, .4, 1)], (.01, .04), (14, 22), None, lambda c: .75 - .25 * c["pensee"])
f("atelier_atomes", "fabriquer", "l'atelier d'atomes", "On pose les atomes un par un, un milliard de fois par seconde.", "assembler matière", [("finesse", 7.8, 8.4, .3), ("calcul", 5, 5.8, .2), ("courant", 4, 5, .3)], [("S:outil", 5, 5.6, 1, 1.8), ("purete", 9.3, 9.5, .3, .5), ("tient", 5.4, 6, .4, 1.6)], (.03, .12), (18, 28), None, lambda c: 1.3 * c["atome"] - .3)
f("moule_lumiere", "fabriquer", "le moule de lumière", "Une forme de lumière, et la matière vient s'y poser.", "copier matière", [("droite", 2.3, 2.8, .1), ("finesse", 5.4, 6.6, .1), ("calcul", 4.2, 4.8, .1)], [("S:outil", 4, 4.4, .6, 1.2)], (.03, .08), (9, 14), None, lambda c: .3 + .4 * c["lumiere"])
# ---- nourrir
f("jardin_lampe", "nourrir", "le jardin sous lampe", "Mille étages de feuilles sous une lumière qui ne se couche pas.", "copier vivant", [("S:voir", 2.2, 2.6, .5), ("courant", 3.2, 4, .2), ("grain", 0, 0, .1), ("tient", 4, 4, .1)], [("S:nourrir", 2.3, 2.6, .3, .7)], (.05, .15), (6, 11), ("courant", "vivant", .01, .05), lambda c: .9, hors_sol=True)
f("farine_air", "nourrir", "la farine d'air", "Du courant, de l'air et de l'eau : au bout du tuyau, de la farine.", "changer matière", [("courant", 4.4, 5.4, .3), ("purete", 6, 7.6, .1), ("calcul", 3, 4.2, .05)], [("S:nourrir", 2.8, 3.1, .3, .8)], (.02, .08), (9, 15), ("courant", "vivant", .1, .4), lambda c: .25 + .5 * (1 - c["etoile"]), hors_sol=True)
f("champs_mer", "nourrir", "les champs de la mer", "On sème l'eau comme on semait la plaine.", "copier vivant", [("mer", 0, 0, .1), ("S:charge", 2.2, 2.4, .1), ("force", 3.4, 4.1, .05), ("signes", 6, 7.4, 0)], [("S:nourrir", 2.0, 2.3, .2, .6)], (.05, .12), (6, 10), None, lambda c: .3 + .4 * c["etoile"], hors_sol=True)
# ---- avoir de la place
f("ville_ciel", "place", "la ville du ciel", "Une roue grande comme une île tourne pour que l'on tienne debout.", "assembler gens", [("orbite", 1.7, 1.95, .3), ("tient", 4.6, 5.4, .3), ("leger", 3.9, 3.9, .2), ("courant", 4, 5, .1)], [("place", .8, 1, .4, 1.0), ("S:abri", 2.8, 3.1, .4, .8)], (.15, .5), (14, 22), None, lambda c: .3 + .5 * c["matiere"])
f("ville_creuse", "place", "la ville sous la roche", "Cent étages vers le bas, une rivière et un faux ciel.", "assembler gens", [("creuse", 3.4, 3.85, .3), ("S:voir", 2.4, 2.6, .1), ("tient", 4, 4, .3)], [("place", .5, .7, .2, .5), ("S:abri", 2.4, 2.7, .4, .8)], (.1, .3), (8, 13), None, lambda c: .75 - .5 * c["matiere"])
f("monde_doux", "place", "le monde réchauffé", "En mille ans, un monde mort apprend à pleuvoir.", "changer matière", [("courant", 5.6, 6.6, 1), ("ensemble", 7, 7.6, 0), ("signes", 8, 9, 0), ("orbite", 1.5, 1.9, .2)], [("doux", 1, 1, .5, 1), ("eau_champ", .7, .8, .2, .4)], (.2, .6), (16, 24), None, lambda c: .65)
f("coquille", "place", "la coquille du soleil", "Mille morceaux de mondes tournent autour du soleil et ne laissent plus passer un rayon.", "prendre lumière", [("tient", 6, 7, .5), ("orbite", 2.2, 2.6, .5), ("ensemble", 7.8, 8.4, 0), ("bras_seul", 2.2, 2.6, .3)], [("place", 1.8, 2, .5, 1.2), ("courant", 7.4, 8, .8, 1.2)], (.3, .9), (26, 38), None, lambda c: 1.1 * c["matiere"] - .1)
# ---- dire
f("rayon_parle", "dire", "le rayon qui parle", "Un trait de lumière bien droit porte une bibliothèque par seconde.", "porter signes", [("droite", 2.4, 2.9, .1), ("orbite", 1, 1.4, .1), ("signes", 7, 7.8, 0)], [("S:dire", 6.9, 7.3, .5, 1.0)], (.02, .08), (8, 12), None, lambda c: .75)
f("grande_oreille", "dire", "la grande oreille", "Un miroir large comme un pays entend un murmure entre deux étoiles.", "mesurer lumière", [("orbite", 1.6, 1.95, .3), ("calcul", 4, 4.8, .1), ("clair", 4.9, 4.9, .1)], [("S:dire", 7.2, 7.5, .4, .8), ("S:mesurer", 5, 5.6, .5, 1)], (.1, .3), (10, 15), None, lambda c: .45)
# ---- le geste
f("doigt_lumiere", "tailler", "le doigt de lumière", "Une lumière si serrée qu'elle prend un atome comme on prend une bille.", "assembler lumière", [("droite", 2.6, 2.9, .1), ("finesse", 7, 7.7, .1), ("calcul", 4.2, 5, .1)], [("finesse", 7.7, 8, .3, .9)], (.1, .4), (12, 18), None, lambda c: .4 + .3 * c["lumiere"])
f("main_atomes", "tailler", "la main d'atomes", "Une main faite de quelques atomes en range d'autres.", "copier matière", [("finesse", 7.4, 7.8, .2), ("calcul", 4.8, 5.4, .1), ("purete", 8, 8.8, .1)], [("finesse", 8.1, 8.4, .4, .8)], (.1, .3), (14, 22), None, lambda c: .2 + .7 * c["atome"])
f("tamis_parfait", "tailler", "le tamis parfait", "Des trous d'une taille exacte : un seul atome sur un milliard passe.", "séparer matière", [("finesse", 7, 7.7, .2), ("tient", 4.5, 5, .1)], [("purete", 9.1, 9.4, .3, .6)], (.1, .3), (10, 15), None, lambda c: .4)
f("coeur_serre", "tailler", "le cœur serré", "On serre la matière jusqu'à ce qu'elle brille.", "changer mouvement", [("droite", 2.7, 2.9, .3), ("force", 4.2, 4.2, 2), ("courant", 5, 5.8, 1)], [("chaleur", 10.6, 11, .5, 1.2)], (.2, .6), (14, 22), ("courant", "chaleur", .3, .7), lambda c: .25 + .5 * c["lumiere"])

PAR_FAMILLE = {"source": 3, "porter": 2, "garder": 2, "aller": 3, "calculer": 2, "penser": 2, "entendre": 2, "retenir": 2, "matiere": 3, "fabriquer": 2, "nourrir": 2, "place": 3, "dire": 1, "tailler": 3}


def questions(graine):
    """Les sept réponses, bien étalées de 0 à 1."""
    r = random.Random(f"questions|{graine}")
    return {q: round(r.random(), 3) for q in QUESTIONS}


def dessiner(graine):
    c = questions(graine)
    fams, effets = {}, {}
    for x in F:
        r = random.Random(f"prof|{graine}|{x['id']}")
        s = max(0, min(1, x["viable"](c))) + .25 * (r.random() - .5)
        fams.setdefault(x["fam"], []).append((s, x["id"], x))
    for fam, L in fams.items():
        for s, _, x in sorted(L, key=lambda t: (-t[0], t[1]))[:PAR_FAMILLE[fam]]:
            if s < .34:
                continue
            effets[x["id"]] = forme(x, c, graine)
    return dict(effets=effets, constantes=c)


def forme(x, c, graine):
    r = random.Random(f"forme|{graine}|{x['id']}")
    t = lambda a, b: a + (b - a) * r.random()
    k = x["k"]
    n = 0
    if "taille" in k:
        n = min(2, int(c[k["taille"]] * 3))
    noms, phrases = x["nom"].split("|"), x["phrase"].split("|")
    rdt = None
    if x["rendement"]:
        de, vers, a, b = x["rendement"]
        if x["id"] == "courant_air":
            rdt = (de, vers, round(a + (b - a) * c["air"], 3))
        elif x["id"] == "voile_lumiere":
            rdt = (de, vers, round(a + (b - a) * c["lumiere"], 3))
        else:
            rdt = (de, vers, round(t(a, b), 3))
    prend = []
    for port, a, b, q in x["prend"]:
        niv = round(t(a, b), 2)
        if q is None:                                  # la loi : pour rendre 1, il faut prendre 1 / rendement
            q = round(1 / rdt[2] + .005, 3)
        prend.append((port, niv, q))
    if n:                                              # plus le feu est grand, plus il faut de monde pour le tenir
        prend.append(("ensemble", [0, 6.4, 7.3][n], 0))
        if n == 2:
            prend.append(("orbite", 1.5, .2))
    rend = []
    for port, a, b, g1, g2 in x["rend"]:
        d = round(t(a, b), 2)
        g = t(g1, g2)
        if k.get("tient") and port == "tient":
            g = g1 + (g2 - g1) * c["matiere"]
        if x["id"] == "voile_lumiere":
            g = g1 + (g2 - g1) * c["lumiere"]
        lim = round(min(d + g, {"vitesse": 8.2, "S:dire": 8.3}.get(port, 99)), 2)
        rend.append((port, d, lim))
    pmin, pmax = x["prix"]
    prix = t(pmin, pmax) if "cher" not in k else pmin * (pmax / pmin) ** c[k["cher"]]
    met = round(t(*x["metiers"]))
    dech = r.choice([d for d in DECHETS])
    v, ch = x["case"].split()
    return dict(id=x["id"], nom=noms[min(n, len(noms) - 1)], phrase=phrases[min(n, len(phrases) - 1)], verbe=v, chose=ch, prend=prend, rend=rend, prix=round(prix, 4), metiers=met,
                depart=False, dif=round(t(50, 160), 1), rendement=rdt, use={"sol": {"rien": 0, "bruit": .02, "chaleur": .10, "poussiere": .14, "boue": .18, "ombre": .12}[dech]},
                options=[], profond=True, dechet=DECHETS[dech], famille=x["fam"], age=x["fam"] in ("source", "porter", "garder", "calculer", "penser", "matiere", "fabriquer", "place", "nourrir"), hors_sol=k.get("hors_sol", False))
