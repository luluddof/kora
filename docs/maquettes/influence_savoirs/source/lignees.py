"""LES 15 LIGNEES : ou va chacun des 93 savoirs du jeu, qui s'en sert, ce qui pousse, ce qui freine ;
les 7 generations a ajouter ; les 12 percees. Ecrit lignees.json et lignees.txt.
usage (depuis essai-gens) : python lignees.py"""
import json, os, sys
from pathlib import Path
ICI = Path(__file__).resolve().parent; JEU = ICI.parents[2] / "essai-gens"
sys.path.insert(0, str(JEU))

# QUI : (les mots a l'ecran, qui est compte dans le vrai jeu)
QUI = {
    "chasseurs": ("les chasseurs", "occupations : chasse"),
    "champs": ("les gens des champs", "occupations : champs ; sans champ : cueillette"),
    "cueilleurs": ("ceux qui cueillent", "occupations : cueillette"),
    "bergers": ("ceux qui gardent les bêtes", "ni aux champs ni aux métiers : chasse + cueillette (le jeu n'a pas de bergers)"),
    "adultes": ("tous les adultes", "adultes valides"),
    "hommes": ("les hommes", "hommes valides"),
    "guerriers": ("les hommes en âge de se battre", "hommes valides"),
    "pecheurs": ("les pêcheurs", "équipe de pêcheurs ; sans équipe : un quart de chasse + cueillette"),
    "porteurs": ("ceux qui vont sur les routes", "un adulte sur dix"),
    "compteurs": ("ceux qui comptent", "calculateurs, plus un adulte sur dix"),
}
# LES LIGNEES : (cle, nom, icone, qui s'en sert, qui la MAITRISE : le metier du jeu ou une part des adultes,
#   le mot pour un maitre, nature : "mains" un geste qui se pratique, "coutume" une facon de vivre ensemble)
LIGNEES = [
    ("chasse", "La chasse", "chasse", "chasseurs", ("groupe",), "maîtres chasseurs", "mains"),
    ("champs", "Cueillette et champs", "ble", "champs", ("groupe",), "maîtres des champs", "mains"),
    ("betes", "Les bêtes", "troupeau", "bergers", ("groupe",), "maîtres bergers", "mains"),
    ("reserves", "Les réserves", "grenier", "adultes", ("part", 8), "maîtres des vivres", "mains"),
    ("terre", "Feu et terre cuite", "poterie", "adultes", ("metier", "potiers", 12), "maîtres potiers", "mains"),
    ("pierre", "Pierre et métal", "hache", "hommes", ("metier", "tailleurs,fondeurs,obsidiennes,mineurs", 12), "maîtres tailleurs", "mains"),
    ("eau", "L'eau", "pirogue", "pecheurs", ("groupe",), "maîtres pêcheurs", "mains"),
    ("etoffes", "Peaux et étoffes", "cache", "adultes", ("metier", "pelletiers,tisserands", 10), "maîtres du fil", "mains"),
    ("maisons", "Les maisons", "hutte", "adultes", ("metier", "bucherons", 10), "maîtres bâtisseurs", "mains"),
    ("guerre", "Guerre et défense", "palissade", "guerriers", ("part", 6), "maîtres de guerre", "mains"),
    ("chemins", "Chemins et échanges", "route", "porteurs", ("groupe",), "maîtres des routes", "mains"),
    ("nombres", "Les nombres", "abaque", "compteurs", ("metier", "calculateurs", 15), "maîtres du compte", "mains"),
    ("rites", "Les rites", "menhir", "adultes", ("part", 12), "maîtres des rites", "coutume"),
    ("parole", "La parole", "peuples", "adultes", ("part", 12), "bons parleurs", "coutume"),
    ("chefs", "Les chefs", "chef", "adultes", ("part", 12), "anciens du conseil", "coutume"),
]
NOM = {k: n for k, n, *_ in LIGNEES}
T = "tournant"
# SAVOIR : (lignee, generation, qui ("" : celui de la lignee), ce qui pousse, ce qui freine, style)
# style : "groupe:nom court" quand il faut CHOISIR dans cette generation.
S = {
    # chasse
    "epieu": ("chasse", 1, "", "le gros gibier, la faim", "rien : une journée de travail", ""),
    "propulseur": ("chasse", 2, "", "les plaines ouvertes", "des années pour viser juste", ""),
    "arc": ("chasse", 3, "", "la forêt, les raids", "un bon bois, une longue pratique", ""),
    "chiens": ("chasse", 4, "", "les louveteaux, la nuit", "un chien mange aussi", "battue:avec des chiens"),
    "rabattages": ("chasse", 4, "", "de grands troupeaux, plusieurs clans", "il faut beaucoup de monde", "battue:à cent chasseurs"),
    "arc_composite": ("chasse", 5, "", "la steppe, la guerre", "corne, tendon, colle : un an par arc", ""),
    # champs
    "cueillette": ("champs", 1, "cueilleurs", "la faim, la forêt", "rien", ""),
    "brulis": ("champs", 2, "cueilleurs", "un sous-bois épais", "le feu fait peur", ""),
    "semis": ("champs", 3, "cueilleurs", "des graines sauvages, la faim", "il faut attendre la récolte", ""),
    "champs": ("champs", 4, "", "un village, plus de bouches", "un travail dur, toute l'année", ""),
    "jachere": ("champs", 5, "", "des champs fatigués", "laisser une terre vide fait peur", "terre:laisser reposer"),
    "irrigation": ("champs", 5, "", "les années sèches, une rivière", "creuser, puis curer chaque année", "terre:amener l'eau"),
    "araire": ("champs", 6, "", "des bœufs, de grandes plaines", "nourrir deux bœufs tout l'hiver", ""),
    "canaux": ("champs", 7, "", "la sécheresse, beaucoup de bras", "cent bras et un chef qui décide", ""),
    # betes
    "troupeau": ("betes", 1, "", "la steppe, le gibier qui part", "on ne tue plus quand on a faim", ""),
    "chevres": ("betes", 2, "", "des collines, les hivers durs", "les bêtes mangent les champs", ""),
    "bovins": ("betes", 3, "", "l'herbe, les champs à fumer", "une vache coûte cher à perdre", "troupeau:la viande et la force"),
    "lait": ("betes", 3, "", "la fin de l'hiver", "le lait frais rend malade l'adulte", "troupeau:le lait et la laine"),
    "fromage": ("betes", 4, "", "trop de lait en été", "il faut des passoires d'argile", ""),
    "cheval": ("betes", 5, "", "la steppe, la guerre", "rare, dangereux, long à dresser", ""),
    "transhumance": ("betes", 6, "", "l'herbe sèche en été", "partir des mois loin des siens", ""),
    # reserves
    "fumage": ("reserves", 1, "", "l'hiver", "rien", ""),
    "salaison": ("reserves", 2, "", "du sel tout près, ou par l'échange", "le sel est rare", ""),
    "greniers": ("reserves", 3, "", "la récolte, les rats", "un bâtiment à faire et à garder", ""),
    "calendrier_lune": ("reserves", 4, "", "des semailles manquées", "il faut des nuits et des anciens", "ciel:compter les lunes"),
    "grenier_temple": ("reserves", 5, "", "un temple, la peur de la disette", "donner son grain à d'autres", ""),
    # feu et terre cuite
    "feu": ("terre", 0, "", "connu de tous", "rien", ""),
    "poterie": ("terre", 1, "", "du grain à garder, l'argile", "des pots qui cassent en route", ""),
    "jarres": ("terre", 2, "", "de grosses récoltes", "lourdes, longues à sécher", "pot:de grandes jarres"),
    "vases_peints": ("terre", 2, "", "des voisins qui en veulent", "des couleurs rares", "pot:des vases peints"),
    "four": ("terre", 3, "", "du bois, des potiers à plein temps", "un four à bâtir, des fournées ratées", ""),
    "tournette": ("terre", 4, "", "beaucoup de pots à faire", "réapprendre tous ses gestes", ""),
    # pierre et metal
    "outils": ("pierre", 0, "", "connu de tous", "rien", ""),
    "lames": ("pierre", 1, "", "un bon silex", "des années de main", ""),
    "haches": ("pierre", 2, "", "la forêt à ouvrir", "des jours de polissage", ""),
    "cuivre": ("pierre", 3, "", "du cuivre à portée, le prestige", "rare, mou, cher", ""),
    "fonte": ("pierre", 4, "", "un four chaud, du minerai", "la fumée, des fournées perdues", ""),
    "bronze": ("pierre", 5, "", "la guerre, le prestige", "l'étain vient de très loin", ""),
    # eau
    "peche": ("eau", 1, "", "un rivage, la faim", "rien", ""),
    "pirogue": ("eau", 2, "", "une île ou une rive en vue", "un grand arbre, un mois de travail", ""),
    "filets": ("eau", 3, "", "le poisson en bancs", "des fibres, des mains patientes", ""),
    "voile": ("eau", 4, "", "un vent régulier, des échanges", "la mer prend ceux qui se trompent", ""),
    # peaux et etoffes
    "peaux": ("etoffes", 1, "", "le froid", "rien", ""),
    "tissage": ("etoffes", 2, "", "le lin, le froid", "un métier à bâtir, des mois par habit", ""),
    "laine": ("etoffes", 3, "", "des moutons à toison", "des moutons à trier pendant des années", ""),
    "feutre": ("etoffes", 4, "", "la steppe, la vie en marche", "beaucoup de laine", ""),
    # maisons
    "huttes": ("maisons", 1, "", "l'hiver, la pluie", "rien", ""),
    "campement": ("maisons", 2, "", "un lieu riche toute l'année", "on aime partir", ""),
    "maisons": ("maisons", 3, "", "un village, les naissances", "une saison de travail par maison", ""),
    "briques": ("maisons", 4, "", "peu de bois, beaucoup de monde", "beaucoup de bras", ""),
    # guerre
    "guetteurs": ("guerre", 1, "", "un raid, une peur", "des nuits sans dormir", ""),
    "palissade": ("guerre", 2, "", "un raid, un voisin fort", "des centaines de troncs", ""),
    "enceintes": ("guerre", 3, "", "un siège, un voisin fort", "des mois de terre à porter", "mur:se défendre"),
    "torches": ("guerre", 3, "", "une guerre voulue", "on brûle aussi ce qu'on veut prendre", "mur:attaquer"),
    "siege": ("guerre", 4, "", "une longue guerre", "personne ne s'exerce en paix", ""),
    "char": ("guerre", 5, "", "la steppe, un rival à chars", "deux chevaux, un charron, un pilote", ""),
    # chemins
    "portage": ("chemins", 1, "hommes", "la neige, la forêt", "rien", ""),
    "reperes": ("chemins", 2, "hommes", "plusieurs clans, un grand pays", "il faut revenir souvent", ""),
    "echanges": ("chemins", 3, "", "un voisin ami, un bien rare", "la peur de l'étranger", ""),
    "routes": ("chemins", 4, "", "du sel, du silex, des accords", "une guerre coupe la route", ""),
    "peages": ("chemins", 5, "", "des convois qui passent", "les voisins se fâchent", ""),
    "roue": ("chemins", 6, "", "des bœufs, des charges lourdes", "des chemins, un bon charpentier", ""),
    "chariots": ("chemins", 7, "", "la steppe, vivre en marche", "quatre roues, deux bœufs", ""),
    "etain": ("chemins", 8, "", "le bronze", "un an de marche", ""),
    # nombres
    "comptage": ("nombres", 1, "", "des bêtes et des jours à suivre", "rien", ""),
    "nombres": ("nombres", 2, "", "des réserves à partager", "on se fie à sa mémoire", ""),
    "valeurs": ("nombres", 3, "", "des échanges", "on préfère donner que vendre", ""),
    "jetons": ("nombres", 4, "", "de grands greniers, de l'argile", "un jeton se vole", "compte:avec de l'argile"),
    "argent_pese": ("nombres", 4, "", "un filon, des échanges", "le métal est rare", "compte:avec du métal"),
    "sceaux": ("nombres", 5, "", "le temple, les convois", "il faut des scribes", ""),
    # rites
    "rites": ("rites", 1, "", "la mort des proches", "rien", ""),
    "peintures": ("rites", 2, "", "une grotte, de l'ocre", "peu de gens savent peindre", ""),
    "chamanes": ("rites", 3, "", "la forêt, la maladie", "un chaman contredit le chef", "esprits:les esprits des bêtes"),
    "deesse": ("rites", 3, "", "les naissances, les champs", "les chasseurs n'y croient pas", "esprits:la Grande Mère"),
    "ancetres": ("rites", 4, "", "un village, des tombes", "l'ancien lieu des morts", ""),
    "megalithes": ("rites", 5, "", "un grand village, un chef", "cent bras pour une pierre", ""),
    "kourganes": ("rites", 6, "", "un grand chef mort", "tant de travail pour un seul", "tombe:un tertre pour le chef"),
    "dolmens": ("rites", 6, "", "un village uni", "la même tombe pour tous", "tombe:une tombe pour tous"),
    "calendrier_soleil": ("rites", 7, "", "des semailles manquées", "des années de guet", "ciel:suivre le soleil"),
    "temple": ("rites", 8, "", "une ville, un clergé", "nourrir ceux qui prient", ""),
    # parole
    "palabres": ("parole", 1, "", "un premier voisin", "rien", ""),
    "mariages": ("parole", 2, "", "un voisin ami", "laisser partir ses enfants", ""),
    "messagers": ("parole", 3, "", "une guerre, un voisin fort", "un serment se trahit", ""),
    "confederation": ("parole", 4, "", "des alliés, une menace", "chacun veut son chef", ""),
    "freres": ("parole", 5, "", "des villages nés du vôtre", "la distance", ""),
    "otages": ("parole", 6, "", "des tributaires", "la rancune", ""),
    # chefs
    "conte": ("chefs", 1, "", "les longs hivers", "rien", ""),
    "chefferie": ("chefs", 2, "", "beaucoup de clans", "les clans sont fiers", ""),
    "festins": ("chefs", 3, "", "des greniers pleins", "une mauvaise récolte", "rang:nourrir"),
    "biens_prestige": ("chefs", 3, "", "des biens rares, des voisins", "on envie celui qui montre", "rang:montrer"),
    "grand_chef": ("chefs", 4, "", "des voisins faibles", "ils se révoltent", ""),
    "palais": ("chefs", 5, "", "une ville, des scribes", "nourrir une cour", ""),
    "horde": ("chefs", 5, "", "des chars, des cavaliers", "elle meurt avec son chef", ""),
    # les grands tournants : ENTRE les lignees
    "clan": (T, 0, "adultes", "rites + parole", "", ""),
    "domestication": (T, 0, "adultes", "chasse + un camp", "", ""),
    "sedentarite": (T, 0, "adultes", "maisons + champs (semailles)", "", ""),
    "terre_ancetres": (T, 0, "adultes", "rites + chefs", "", ""),
    "don": (T, 0, "adultes", "parole (mariages)", "", ""),
    "cite": (T, 0, "adultes", "champs (araire) + maisons + réserves", "", ""),
    "steppe": (T, 0, "adultes", "bêtes (bœufs et lait)", "", ""),
}
# LES GENERATIONS QUI MANQUENT (7) : (nom, base historique, effets, cout). Effets : ce que l'essai suppose.
NEUFS = {
    "lames": ("Lames fines", "Des lames de silex débitées à la pression, montées en série : fin du Paléolithique et Mésolithique.", {"combat": 1.04, "food": "chasse+3%"}, 90),
    "jarres": ("Grandes jarres", "Les jarres de stockage de Mésopotamie et d'Anatolie, aux 7e et 6e millénaires.", {"granary": 3, "grain_rot": 0.8}, 240),
    "vases_peints": ("Vases peints", "Les vases de Samarra et de Halaf (6e millénaire) voyagent loin : on les échange, on les offre.", {"trade_price": 1.08, "diplo": 3}, 240),
    "four": ("Le four à étage", "Le feu en bas, les pots en haut : des fours de potier à Yarim Tepe (Irak) vers 6000 av. J.-C.", {"grain_rot": 0.85, "trade_price": 1.03}, 360),
    "tournette": ("La tournette", "Le plateau qui tourne à la main : Proche-Orient, 5e et 4e millénaires ; le tour rapide vient plus tard.", {"trade_price": 1.05, "granary": 1}, 500),
    "voile": ("La voile", "Un disque peint d'as-Sabiyah (Koweït, vers 5500-5000) montre peut-être un mât : c'est discuté.", {"trade_price": 1.04, "water_food": 0.08}, 500),
    "laine": ("La laine filée", "Les premiers tissus de laine sûrs sont du 4e millénaire (Caucase, Iran) ; avant, on tissait le lin.", {"winter_famine": 0.88, "stability": 2}, 500),
}
# LES PERCEES (12) : parents = (lignee, generation) tous dans LE MEME VILLAGE.
PERCEES = [
    ("sedentarite", "La sédentarité", [("maisons", 1), ("champs", 3)], "fonder un village",
     "Vraie dans les deux sens : au Levant, les Natoufiens vivent dans des maisons bien avant de semer. Les deux arts s'aident.", "tournant du jeu"),
    ("araire", "L'araire", [("champs", 5), ("betes", 3)], "+15 % de récolte ; la roue, la cité",
     "Des bœufs tirent déjà des charges vers 6000 dans les Balkans (os de pattes) ; les traces d'araire viennent un millénaire après.", "existe"),
    ("fromage", "Le fromage", [("betes", 3), ("terre", 1)], "le lait se garde",
     "Des passoires d'argile de Pologne, 6e millénaire, gardent du gras de lait. Le lien le mieux prouvé de la liste.", "existe, sans lien avec la poterie"),
    ("jetons", "Les jetons d'argile", [("nombres", 3), ("terre", 1)], "l'impôt, puis les sceaux",
     "De petits jetons d'argile partout au Proche-Orient dès le 8e millénaire ; qu'ils mènent à l'écriture reste discuté.", "existe"),
    ("laine", "La laine filée", [("betes", 3), ("etoffes", 2)], "des habits chauds ; le feutre",
     "Il faut des moutons triés pour leur toison : tissus sûrs au 4e millénaire. Une date au 7e est défendue par peu de gens.", "à ajouter"),
    ("calendrier_soleil", "Le calendrier des pierres", [("rites", 5), ("champs", 4)], "+5 % de récolte",
     "Des pierres alignées sur le soleil, oui ; un vrai calendrier des semailles, on le suppose.", "existe (tiré)"),
    ("fonte", "La fonte du cuivre", [("terre", 3), ("pierre", 3)], "le métal coulé ; le bronze",
     "À Vinča, vers 5000 : céramique au graphite et fonte naissent en même temps, des cousines, pas l'une avant l'autre. Ici, chacun des deux arts peut donc mûrir d'abord.", "existe, avec haches + poterie"),
    ("roue", "La roue", [("betes", 3), ("champs", 6), ("maisons", 3)], "les chariots, des charges lourdes",
     "Vers 3600-3300 en plusieurs lieux à la fois. Une étude de 2024 défend les mines de cuivre des Carpates : possible, pas prouvé.", "existe"),
    ("bronze", "Le bronze", [("pierre", 4), ("chemins", 4)], "les armes, les routes de l'étain",
     "Sans échange lointain, pas d'étain. Les premiers bronzes sont souvent à l'arsenic, sans étain.", "existe"),
    ("arc_composite", "L'arc composite", [("chasse", 3), ("betes", 3)], "l'arme de la steppe",
     "Bois, corne et tendon : il faut un archer et un éleveur. Steppe et Proche-Orient, 3e et 2e millénaires.", "existe"),
    ("char", "Le char léger", [("chemins", 6), ("betes", 5), ("guerre", 2)], "la guerre rapide",
     "Sintashta (Oural), vers 2000 : le cheval domestique d'aujourd'hui s'est répandu à partir de 2200.", "existe"),
    ("cite", "La cité", [("champs", 6), ("maisons", 3), ("reserves", 3)], "la voie des cités",
     "Uruk, 4e millénaire : des canaux, des réserves tenues, des quartiers.", "tournant du jeu"),
]
MAL_RANGES = {
    "feu, outils": "connus de tous dès le départ : la génération zéro, jamais affichée",
    "clan, domestication, sédentarité, terre des ancêtres, don, cité, steppe": "les 7 grands tournants : ils ont déjà deux parents et ils se répandent déjà chez les voisins. Ce SONT les premières percées. Une seule règle pour les deux",
    "messagers, frères, otages, confédération, grand chef": "des accords, pas des gestes : « 34 personnes savent faire un serment » ne veut rien dire. Ils s'ouvrent d'un coup, dès que le conseil l'accepte",
    "nombres, valeurs, argent pesé": "ils ouvrent un autre écran (la base, le trésor) : l'effet est ouvert ou fermé, pas à moitié",
    "péages": "un droit du chef, pas un savoir : il serait mieux dans les lois",
    "siège": "ne se pratique qu'en guerre : en paix, ses maîtres vieillissent et meurent",
    "transhumance, chariots, feutre, horde": "réservés à la voie des steppes : la ligne s'arrête là pour les autres",
    "les calendriers": "le soleil va aux rites, la lune aux réserves : une seule des deux naît dans le monde, comme aujourd'hui",
}
RACCOURCIS = {"outils": 0, "feu": 0}


def main():
    from src.kora import tech
    TE = tech.TECHS
    assert set(TE) == set(S) - set(NEUFS), (set(TE) - set(S), set(S) - set(TE) - set(NEUFS))
    savoirs = []
    for k, (lig, g, qui, pousse, freine, style) in S.items():
        l = next((x for x in LIGNEES if x[0] == lig), None)
        q = qui or (l[3] if l else "adultes")
        savoirs.append({"id": k, "nom": TE[k].name if k in TE else NEUFS[k][0], "lignee": lig, "generation": g, "qui": q, "qui_mots": QUI[q][0],
                        "nature": l[6] if l else "tournant", "pousse": pousse, "freine": freine,
                        "choix": style.split(":")[0] if style else "", "style": style.split(":")[1] if style else "",
                        "palier_actuel": TE[k].tier if k in TE else None, "cout": TE[k].cost if k in TE else NEUFS[k][3], "a_inventer": k in NEUFS,
                        "base": NEUFS[k][1] if k in NEUFS else ""})
    out = {"lignees": [{"id": k, "nom": n, "icone": i, "qui": q, "maitres": list(m), "mot_maitre": w, "nature": na} for k, n, i, q, m, w, na in LIGNEES],
           "qui": {k: {"mots": a, "compte": b} for k, (a, b) in QUI.items()}, "savoirs": savoirs,
           "percees": [{"id": k, "nom": n, "parents": [{"lignee": a, "generation": b} for a, b in p], "ouvre": o, "histoire": h, "aujourdhui": e} for k, n, p, o, h, e in PERCEES],
           "mal_ranges": MAL_RANGES}
    (ICI / "lignees.json").write_text(json.dumps(out, ensure_ascii=False, indent=1), encoding="utf-8")
    L = ["LES 93 SAVOIRS EN 15 LIGNEES", "", f"{len(TE)} savoirs du jeu : {sum(1 for k in TE if S[k][0] != T)} dans une lignée, {sum(1 for k in TE if S[k][0] == T)} grands tournants entre les lignées.",
         f"{len(NEUFS)} générations à ajouter (marquées +). « ou » : un choix à faire.", ""]
    for k, n, i, q, m, w, na in LIGNEES:
        rows = sorted((x for x in savoirs if x["lignee"] == k), key=lambda x: x["generation"])
        suite = {}
        for x in rows: suite.setdefault(x["generation"], []).append(("+" if x["a_inventer"] else "") + x["nom"])
        L += [f"{n.upper()}  ({QUI[q][0]} ; {'un geste qui se pratique' if na == 'mains' else 'une coutume qui se partage'})",
              "  " + "  >  ".join((" ou " if any(y["choix"] for y in rows if y["generation"] == g and y["choix"]) and len(v) > 1 else ", ").join(v) for g, v in suite.items())]
        for x in rows:
            if x["generation"] == 0: continue
            L.append(f"    {x['generation']}. {('+' if x['a_inventer'] else '') + x['nom']:<30} {x['qui_mots']:<32} pousse : {x['pousse']:<42} freine : {x['freine']}" + (f"   [{x['style']}]" if x["style"] else ""))
        L.append("")
    L += ["LES 12 PERCEES (des maîtres de chaque parent dans le MEME village)", ""]
    for k, n, p, o, h, e in PERCEES:
        L += [f"  {n}  =  " + "  +  ".join(f"{NOM[a]} (génération {b})" for a, b in p), f"      ouvre : {o}   [{e}]", f"      histoire : {h}"]
    L += ["", "LES 7 GENERATIONS A AJOUTER", ""] + [f"  {n} : {h}" for n, h, _e, _c in NEUFS.values()]
    L += ["", "CE QUI ENTRE MAL", ""] + [f"  {a} : {b}." for a, b in MAL_RANGES.items()]
    (ICI / "lignees.txt").write_text("\n".join(L) + "\n", encoding="utf-8")
    print(len(savoirs), "savoirs ;", {n: max(x["generation"] for x in savoirs if x["lignee"] == k) for k, n, *_ in LIGNEES})


if __name__ == "__main__":
    main()
