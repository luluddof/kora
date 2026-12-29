"""LES NOMS : dire en bon francais ce que le moteur invente (inventer.py), pour que le joueur comprenne du premier coup.

Une technique est une suite de gestes. Le DERNIER geste donne le mot principal, selon l'usage (TETES) : « Impot commun » pour s'accorder,
« Offrande due » pour croire. Le geste le plus remarquable avant lui donne le complement (PLUS). Les facons disent le moyen (« Charrue a boeufs »).

UN GESTE NEUF dans gestes.py = une ligne dans MOTS, et c'est tout (l'assert le reclame). Un mot plus juste pour un usage : TETES. Un complement
plus joli selon la chose nommee : PLUS. Fonctions pures, sans hasard ; module de simulation : jamais pygame.
"""
from __future__ import annotations

from copy import copy
from typing import NamedTuple

from src.kora.gestes import APRES, GESTES, GRANDEURS, SOURCES, USAGES
from src.kora.inventer import Facon, Generation, Specialite, Technique, plat, rend

LARGE, LARGE_FACON, LARGE_EFFET = 30, 36, 90


class Mot(NamedTuple):
    """LES MOTS D'UN GESTE. genre : m f mp fp, et M F pour ce qui ne se compte pas (du bronze, de la farine)."""

    savoir: str  # le savoir-faire, avec son article : « le labour »
    chose: str  # ce que le geste donne, sans article : « charrue »
    genre: str
    bref: str  # un mot nu, pour « avec ... », « sans ... », « ... d'abord »
    on: str  # on ...
    inf: str  # pour ..., sans ...


# {troupeau} : boeufs, chevaux... ; {dur} : de silex... ; {metal} : de cuivre... ; {laine} : de laine, de lin ; {e} {s} : l'accord.
_M = Mot
MOTS = {
    "tailler": _M("la pierre taillée", "lames {dur}", "fp", "lame taillée", "taille une lame {dur}", "tailler la pierre"),
    "os_pointe": _M("la pointe d'os", "pointes d'os", "fp", "os", "tire une pointe d'un os", "tailler l'os"),
    "emmancher": _M("l'outil à manche", "outils à manche", "mp", "manche", "met un manche à la lame", "mettre un manche"),
    "polir": _M("la pierre polie", "lames polies", "fp", "polissage", "polit la lame", "polir les lames"),
    "denteler": _M("la lame à dents", "lames à dents", "fp", "dents", "fait des dents à la lame", "faire des dents aux lames"),
    "aiguiser": _M("la lame de métal", "lames {metal}", "fp", "lame de métal", "aiguise une lame {metal}", "aiguiser le métal"),
    "marteler": _M("le métal martelé", "{nu_metal} martelé", "M", "marteau", "martèle le métal", "marteler le métal"),
    "fondre": _M("le métal fondu", "{nu_metal} fondu", "M", "métal fondu", "fond la roche pour en tirer le métal", "fondre le métal"),
    "mouler": _M("le moulage du métal", "{nu_metal} moulé", "M", "moule", "coule le métal dans un moule", "mouler le métal"),
    "allier": _M("le bronze", "bronze", "M", "bronze", "mêle deux métaux pour faire du bronze", "faire du bronze"),
    "tremper": _M("le fer trempé", "fer trempé", "M", "fer trempé", "forge le fer et le trempe", "forger le fer"),
    "ecorcher": _M("la préparation des peaux", "peaux", "fp", "peau", "prépare des peaux", "préparer les peaux"),
    "tanner": _M("le cuir", "cuir", "M", "cuir", "tanne les peaux à l'écorce", "tanner les peaux"),
    "coudre": _M("la couture", "peaux cousues", "fp", "couture", "coud les peaux", "coudre les peaux"),
    "tresser": _M("la corde", "cordes", "fp", "corde", "tresse des cordes", "tresser des cordes"),
    "nouer": _M("le filet", "filets", "mp", "filet", "noue des filets", "nouer des filets"),
    "filer": _M("le filage", "fil {laine}", "M", "fil", "file {la_laine}", "filer {la_laine}"),
    "fouler": _M("le feutre", "feutre", "M", "feutre", "foule la laine en feutre", "faire du feutre"),
    "tisser": _M("le tissage", "toile", "F", "toile", "tisse de la toile", "tisser la toile"),
    "teindre": _M("la teinture", "toile teinte", "F", "teinture", "teint les étoffes", "teindre les étoffes"),
    "panier": _M("le panier", "paniers", "mp", "panier", "tresse des paniers", "faire des paniers"),
    "outre": _M("l'outre de peau", "outres de peau", "fp", "outre", "coud des outres de peau", "faire des outres"),
    "evider": _M("le coffre de bois", "coffres de bois", "mp", "coffre", "creuse des coffres dans des troncs", "creuser des coffres"),
    "modeler": _M("la poterie", "jarres d'argile", "fp", "argile", "modèle des jarres d'argile", "modeler l'argile"),
    "cuire": _M("la poterie cuite", "jarres cuites", "fp", "cuisson", "cuit les jarres", "cuire les jarres"),
    "enduire": _M("la jarre étanche", "jarres étanches", "fp", "enduit", "enduit les pots de résine", "enduire les pots"),
    "monter_tour": _M("le tour du potier", "jarres faites au tour", "fp", "tour du potier", "monte les jarres au tour", "monter les jarres"),
    "cercler": _M("le tonneau", "tonneaux", "mp", "tonneau", "cercle des planches en tonneau", "faire des tonneaux"),
    "four": _M("le four", "fours", "mp", "four", "enferme le feu dans un four", "bâtir le four"),
    "charbon": _M("le charbon de bois", "charbon de bois", "M", "charbon", "brûle du charbon de bois", "faire le charbon"),
    "souffler": _M("le soufflet", "soufflets", "mp", "soufflet", "attise le feu au soufflet", "attiser le feu"),
    "roche_noire": _M("le feu de roche noire", "roche noire", "F", "roche noire", "brûle de la roche noire", "brûler la roche noire"),
    "secher": _M("le séchage des vivres", "vivres séchés", "mp", "séchage", "sèche et fume les vivres", "sécher les vivres"),
    "saler": _M("le salage", "vivres salés", "mp", "sel", "sale les vivres", "saler les vivres"),
    "enfouir": _M("la réserve enterrée", "réserves enterrées", "fp", "trou à réserves", "enterre les réserves", "enterrer les réserves"),
    "cailler": _M("le fromage", "fromage", "M", "fromage", "fait du fromage avec le lait", "faire du fromage"),
    "bouillir": _M("la cuisine au pot", "plats cuits au pot", "mp", "pot", "cuit les vivres dans un pot", "cuire au pot"),
    "moudre": _M("la farine", "farine", "F", "farine", "moud le grain en farine", "moudre le grain"),
    "engranger": _M("le grenier", "grain du grenier", "M", "grenier", "remplit un grenier", "remplir le grenier"),
    "lever": _M("le levier", "leviers", "mp", "levier", "soulève au levier", "soulever"),
    "atteler": _M("l'attelage", "{troupeau} attelé{e}{s}", "b", "attelage", "attelle les bêtes", "atteler les bêtes"),
    "corvee": _M("la corvée", "corvée", "f", "corvée", "tire tous ensemble", "la corvée"),
    "treuil": _M("le treuil", "treuils", "mp", "treuil", "tire au treuil", "tirer la corde"),
    "tourner": _M("la roue", "roue", "f", "roue", "fait tourner une roue", "faire tourner la roue"),
    "pale": _M("le moulin à eau", "moulin à eau", "m", "moulin à eau", "fait tourner un moulin à eau", "le moulin à eau"),
    "aile": _M("le moulin à vent", "moulin à vent", "m", "moulin à vent", "fait tourner un moulin à vent", "le moulin à vent"),
    "engrener": _M("l'engrenage", "engrenage", "m", "engrenage", "relie des roues à dents", "l'engrenage"),
    "vapeur": _M("la machine à vapeur", "machine à vapeur", "f", "vapeur", "fait marcher une machine à vapeur", "la machine à vapeur"),
    "lancer": _M("le javelot", "javelots", "mp", "javelot", "lance un javelot", "lancer le javelot"),
    "fronder": _M("la fronde", "frondes", "fp", "fronde", "jette des pierres à la fronde", "tirer à la fronde"),
    "brandon": _M("la torche lancée", "torches lancées", "fp", "torche", "jette des torches", "jeter des torches"),
    "propulser": _M("le lancer au crochet", "javelots à crochet", "mp", "crochet", "lance plus loin grâce à un crochet", "lancer au crochet"),
    "plier": _M("l'arc", "arcs", "mp", "arc", "tire à l'arc", "faire des arcs"),
    "lamer": _M("l'arc à corne", "arcs à corne", "mp", "corne", "colle de la corne sur le bois de l'arc", "coller la corne"),
    "allonger": _M("le grand arc", "grands arcs", "mp", "grand arc", "fait des arcs plus grands", "allonger les arcs"),
    "contrepoids": _M("la catapulte", "catapultes", "fp", "catapulte", "lance des rochers à la catapulte", "bâtir la catapulte"),
    "manivelle": _M("l'arbalète", "arbalètes", "fp", "manivelle", "tend l'arc avec une manivelle", "tendre l'arbalète"),
    "radeau": _M("le radeau", "radeaux", "mp", "radeau", "assemble des troncs en radeau", "assembler le radeau"),
    "coracle": _M("la barque de peau", "barques de peau", "fp", "barque de peau", "tend des peaux pour faire une barque", "faire la barque"),
    "coque": _M("la pirogue", "pirogues", "fp", "coque", "creuse une pirogue", "creuser la pirogue"),
    "ramer": _M("la rame", "barques à rames", "fp", "rames", "rame tous ensemble", "ramer"),
    "border": _M("le bateau de planches", "bateaux de planches", "mp", "planches", "bâtit le bateau en planches", "poser les planches"),
    "greer": _M("la voile", "bateaux à voile", "mp", "voile", "avance à la voile", "avancer à la voile"),
    "gouverner": _M("le gouvernail", "bateaux à gouvernail", "mp", "gouvernail", "tient le cap avec un gouvernail", "tenir le cap"),
    "trainer": _M("le traîneau", "traîneaux", "mp", "traîneau", "tire un traîneau", "tirer le traîneau"),
    "bater": _M("la bête à sacoches", "{troupeau} à sacoches", "b", "sacoches", "charge des sacoches sur les bêtes", "charger les bêtes"),
    "rouler": _M("le chariot", "chariots", "mp", "roues", "met la charge sur des roues", "faire rouler le chariot"),
    "aplanir": _M("la route", "routes", "fp", "route", "aplanit une route", "faire la route"),
    "rail": _M("le chemin de fer", "wagons sur rails", "mp", "rails", "pose des rails", "poser les rails"),
    "rigole": _M("la rigole", "rigoles", "fp", "rigole", "creuse des rigoles", "creuser des rigoles"),
    "barrer": _M("la digue", "digues", "fp", "digue", "retient l'eau avec une digue", "bâtir la digue"),
    "monter_eau": _M("l'eau montée au seau", "eau montée au seau", "F", "seau", "monte l'eau au seau", "monter l'eau"),
    "semer": _M("les semailles", "champ semé", "m", "semis", "sème du grain", "semer"),
    "bruler_champ": _M("le brûlis", "champ sur brûlis", "m", "brûlis", "brûle le bois du champ", "brûler le bois"),
    "labourer": _M("le labour", "champ labouré", "m", "labour", "laboure la terre", "labourer"),
    "arroser": _M("l'irrigation", "champ irrigué", "m", "irrigation", "mène l'eau jusqu'au champ", "irriguer"),
    "fumer_terre": _M("le fumier au champ", "champ au fumier", "m", "fumier", "nourrit la terre au fumier", "mettre du fumier"),
    "trier": _M("le choix du grain", "champ de grain choisi", "m", "grain choisi", "sème les plus beaux grains", "choisir le grain"),
    "reposer": _M("le repos de la terre", "champ au repos", "m", "repos", "laisse le champ se reposer", "laisser reposer la terre"),
    "bon_jour": _M("le calendrier des semailles", "champ semé au bon jour", "m", "calendrier", "sème au bon jour", "trouver le bon jour"),
    "planter": _M("le verger", "verger", "m", "arbres", "plante des arbres à fruits", "planter des arbres"),
    "suivre": _M("la marche avec les troupeaux", "{troupeau} suivi{e}{s}", "b", "marche", "suit les troupeaux", "suivre les troupeaux"),
    "apprivoiser": _M("l'apprivoisement", "{troupeau} apprivoisé{e}{s}", "b", "dressage", "apprivoise les petits des bêtes", "apprivoiser les bêtes"),
    "parquer": _M("l'enclos", "{troupeau} en enclos", "b", "enclos", "garde les bêtes dans un enclos", "garder dans l'enclos"),
    "affourager": _M("le foin d'hiver", "{troupeau} au foin", "b", "foin", "nourrit les bêtes au foin l'hiver", "nourrir les bêtes"),
    "choisir": _M("le choix des portées", "{troupeau} de race", "b", "choix des petits", "élève les petits des plus belles bêtes", "choisir les petits"),
    "monter": _M("l'art de monter à cheval", "cavaliers", "mp", "cavaliers", "monte à cheval", "monter à cheval"),
    "pieux": _M("le mur de pieux", "murs de pieux", "mp", "pieux", "plante des pieux", "planter des pieux"),
    "fosse": _M("le fossé", "fossés", "mp", "fossé", "creuse un fossé", "creuser le fossé"),
    "terre_crue": _M("le mur de terre", "murs de terre", "mp", "terre", "bâtit des murs de terre", "bâtir en terre"),
    "tente": _M("la tente", "tentes", "fp", "tente", "tend une tente sur des perches", "tendre la tente"),
    "dresser": _M("le mur de pierre", "murs de pierre", "mp", "pierre", "dresse de grosses pierres", "dresser les pierres"),
    "charpente": _M("la charpente", "charpentes", "fp", "charpente", "assemble une charpente", "assembler la charpente"),
    "briques": _M("la brique", "murs de briques", "mp", "briques", "moule des briques", "faire des briques"),
    "ajuster": _M("la pierre ajustée", "murs ajustés", "mp", "pierre ajustée", "ajuste les pierres entre elles", "ajuster les pierres"),
    "vouter": _M("la voûte", "voûtes", "fp", "voûte", "ferme le toit par une voûte", "bâtir la voûte"),
    "reciter": _M("le récit appris par cœur", "récits par cœur", "mp", "récit", "répète les récits mot pour mot", "répéter les récits"),
    "marquer": _M("la marque gravée", "marques gravées", "fp", "marques", "grave des marques", "graver des marques"),
    "peindre": _M("la peinture", "peintures", "fp", "peinture", "peint des images", "peindre"),
    "cordelettes": _M("la corde à nœuds", "cordes à nœuds", "fp", "nœuds", "compte sur une corde à nœuds", "nouer les comptes"),
    "feux": _M("le signal de fumée", "signaux de fumée", "mp", "signaux", "se parle de loin par la fumée", "faire des signaux"),
    "guetter_ciel": _M("la lecture du ciel", "lecture du ciel", "f", "lecture du ciel", "suit les astres", "suivre les astres"),
    "compter": _M("le compte", "comptes", "mp", "comptes", "tient des comptes", "tenir les comptes"),
    "sceller": _M("le sceau", "sceaux", "mp", "sceau", "ferme les pots avec un sceau", "sceller les pots"),
    "ecrire": _M("l'écriture", "écrits", "mp", "écriture", "écrit", "écrire"),
    "mesurer": _M("la mesure", "mesures", "fp", "mesures", "prend des mesures", "mesurer"),
    "imprimer": _M("l'imprimerie", "livres imprimés", "mp", "presse", "imprime des livres à la presse", "imprimer"),
    "jurer": _M("le serment", "serment", "m", "serment", "prête serment", "prêter serment"),
    "chanter": _M("le chant commun", "chants", "mp", "chants", "chante ensemble", "chanter ensemble"),
    "festoyer": _M("le festin", "festins", "mp", "festin", "mange tous ensemble", "le festin"),
    "donner_betes": _M("le don de bêtes", "dons de bêtes", "mp", "don de bêtes", "se donne des bêtes entre familles", "donner des bêtes"),
    "rassembler": _M("la grande place", "réunions sur la place", "fp", "réunion", "se réunit sur la place", "se réunir"),
    "garder_feu": _M("le feu toujours allumé", "feu gardé", "m", "feu gardé", "ne laisse jamais mourir le feu", "garder le feu"),
    "ranger": _M("le chef de groupe", "chefs de groupe", "mp", "chefs de groupe", "chaque chef mène son groupe", "commander un groupe"),
    "part_due": _M("l'impôt", "impôt", "m", "impôt", "chacun paie sa part", "lever l'impôt"),
    "peser": _M("le paiement au poids", "paiement au poids", "m", "métal pesé", "pèse le métal pour payer", "peser le métal"),
    "tirer_sort": _M("le tour de rôle", "tour de rôle", "m", "tour de rôle", "chacun commande à son tour", "changer de chef"),
    "loi": _M("la loi", "loi", "f", "loi", "suit la même loi pour tous", "faire la loi"),
    "adopter": _M("l'étranger adopté", "étrangers adoptés", "mp", "parents adoptés", "fait de l'étranger un parent", "adopter l'étranger"),
    "juger": _M("le conseil des anciens", "conseil des anciens", "m", "conseil", "laisse les anciens juger les querelles", "juger les querelles"),
    "heriter": _M("la charge héritée", "charges héritées", "fp", "lignée", "passe la charge de parent à enfant", "hériter d'une charge"),
    "sacrer": _M("le chef sacré", "chef sacré", "m", "chef sacré", "écoute un chef qui parle au nom du ciel", "sacrer un chef"),
    "confrerie": _M("la confrérie", "confréries", "fp", "confrérie", "s'entraide entre gens du même métier", "s'entraider"),
    "solder": _M("le serviteur nourri", "serviteurs nourris", "mp", "serviteurs", "nourrit ceux qui servent", "nourrir ceux qui servent"),
    "voter": _M("l'assemblée qui décide", "assemblée qui décide", "f", "assemblée", "décide tous ensemble", "décider ensemble"),
    "ambre": _M("l'électricité", "électricité", "F", "électricité", "tire de l'électricité d'un aimant qui tourne", "faire de l'électricité"),
    "moteur": _M("le moteur électrique", "moteurs électriques", "mp", "moteur", "fait tourner un moteur électrique", "faire tourner le moteur"),
    "fil_parlant": _M("le téléphone", "téléphones", "mp", "téléphone", "se parle au loin par un fil", "se parler au loin"),
    "verre": _M("le verre", "verre", "M", "verre", "fond le sable en verre", "faire du verre"),
    "lentille": _M("la lentille de verre", "lentilles de verre", "fp", "lentille", "regarde le lointain dans une lentille", "tailler la lentille"),
    "portance": _M("la machine volante", "machines volantes", "fp", "ailes", "vole avec une machine", "voler"),
    "froid": _M("la machine à froid", "machine à froid", "f", "froid", "garde les vivres au froid d'une machine", "faire du froid"),
    "calculer": _M("la machine à calculer", "machines à calculer", "fp", "calcul", "fait calculer une machine", "faire calculer la machine"),
    "regler_seul": _M("la machine automatique", "machines automatiques", "fp", "automate", "laisse la machine se régler seule", "régler la machine"),
    "capter": _M("le panneau solaire", "panneaux solaires", "mp", "panneau solaire", "tire de l'électricité du soleil", "capter le soleil"),
}
del _M
assert not set(GESTES) - set(MOTS), f"gestes sans mots (noms.MOTS) : {sorted(set(GESTES) - set(MOTS))}"

# LES SOURCES : (le mot nu, genre, « avec ... », « au lieu ... », le complement d'un nom).
MOTS_SOURCES = {
    "*bras": ("bras", "mp", "la force des bras", "des bras", "à bras"),
    "*main": ("mains", "fp", "les mains", "des mains", "à la main"),
    "*voix": ("voix", "fp", "la voix", "de la voix", "de vive voix"),
    "*feu": ("feu", "m", "un feu", "d'un feu", "au feu"),
    "*soleil": ("soleil", "m", "le soleil", "du soleil", "au soleil"),
    "*gibier": ("bêtes sauvages", "fp", "des bêtes sauvages", "des bêtes sauvages", "de bêtes sauvages"),
    "*sol": ("terre", "f", "la terre", "de la terre", "en pleine terre"),
    "*eau_vive": ("rivière", "f", "la rivière", "de la rivière", "sur la rivière"),
    "*vent": ("vent", "m", "le vent", "du vent", "au vent"),
    "*ciel": ("ciel", "m", "le ciel", "du ciel", "d'après le ciel"),
}
assert not set(SOURCES) - set(MOTS_SOURCES), f"sources sans mots : {sorted(set(SOURCES) - set(MOTS_SOURCES))}"

# LES USAGES : (on ..., pour ..., ce que l'on ajoute a un nom, ou l'on met une facon, le but d'une regle commune).
MOTS_USAGES = {
    "chasser": ("chasse", "chasser", "de chasse", "à la chasse", "pour la chasse"),
    "pecher": ("pêche", "pêcher", "de pêche", "à la pêche", "pour la pêche"),
    "cultiver": ("cultive", "cultiver", "des champs", "aux champs", "pour les champs"),
    "elever": ("élève des bêtes", "élever des bêtes", "du troupeau", "près des troupeaux", "pour les troupeaux"),
    "garder": ("garde les vivres", "garder les vivres", "de réserve", "pour les réserves", "pour les réserves"),
    "vetir": ("se tient chaud", "se tenir chaud", "de la maison", "au foyer", "pour le foyer"),
    "batir": ("bâtit", "bâtir", "de la maison", "pour bâtir", "pour bâtir"),
    "porter": ("transporte", "transporter", "de voyage", "sur les chemins", "pour les chemins"),
    "frapper": ("se bat", "se battre", "de guerre", "à la guerre", "pour la guerre"),
    "proteger": ("se défend", "se défendre", "de défense", "pour la défense", "pour la défense"),
    "echanger": ("fait des échanges", "échanger", "d'échange", "pour l'échange", "pour l'échange"),
    "retenir": ("garde le savoir", "garder le savoir", "de mémoire", "pour le savoir", "pour le savoir"),
    "accorder": ("se met d'accord", "se mettre d'accord", "de l'assemblée", "à l'assemblée", "pour l'assemblée"),
    "croire": ("prie", "prier", "de prière", "pour la prière", "pour la prière"),
}
assert not set(USAGES) - set(MOTS_USAGES)

MOTS_GRANDEURS = {
    "chaud": "la chaleur des feux", "fin": "la précision des mains", "fort": "la force au travail", "dur": "la dureté des outils",
    "memoire": "la mémoire du peuple", "nombre": "l'art d'agir à beaucoup",
}
assert not set(GRANDEURS) - set(MOTS_GRANDEURS)

# LE MOT PRINCIPAL, selon l'usage : {usage: {dernier geste: (genre, nom, nom plus court...)}}. Rien ici : le mot de MOTS et celui de l'usage.
TETES = {
    "chasser": {
        "tresser": ("m", "Piège à corde"), "nouer": ("m", "Filet de chasse"), "filer": ("m", "Piège à fil {laine}", "Piège à fil"), "brandon": ("f", "Chasse à la torche"),
        "suivre": ("m", "Gibier suivi à la trace"),
    },
    "pecher": {
        "tresser": ("f", "Ligne de pêche en corde", "Ligne de pêche"), "nouer": ("m", "Filet de pêche"), "filer": ("f", "Ligne de pêche en fil"), "brandon": ("f", "Pêche à la torche"),
    },
    "cultiver": {
        "semer": ("m", "Champ semé"), "bruler_champ": ("m", "Champ sur brûlis"), "arroser": ("m", "Champ irrigué"), "fumer_terre": ("m", "Champ au fumier"),
        "trier": ("m", "Champ de grain choisi"), "reposer": ("m", "Champ au repos"), "bon_jour": ("m", "Semis au bon jour"), "planter": ("m", "Verger"),
    },
    "elever": {"suivre": ("mp", "Troupeaux sauvages suivis")},
    "garder": {"froid": ("f", "Réserve au froid")},
    "vetir": {
        "charbon": ("m", "Foyer à charbon"), "four": ("m", "Four de la maison", "Four"), "souffler": ("m", "Foyer à soufflet"), "roche_noire": ("m", "Foyer à roche noire"),
        "tresser": ("m", "Habit de corde tressée"), "nouer": ("m", "Habit en filet"), "filer": ("m", "Habit de fil {laine}"),
    },
    "batir": {
        "pieux": ("f", "Hutte de pieux"), "fosse": ("f", "Maison creusée"), "terre_crue": ("f", "Maison de terre"), "dresser": ("f", "Cabane de pierre"),
        "charpente": ("f", "Maison à charpente"), "briques": ("f", "Maison de briques"), "ajuster": ("f", "Maison de pierre"), "vouter": ("f", "Maison à voûte"),
    },
    "porter": {
        "suivre": ("f", "Marche avec les troupeaux"), "rail": ("mp", "Wagons sur rails"), "portance": ("f", "Machine volante"),
    },
    "frapper": {"contrepoids": ("f", "Catapulte"), "brandon": ("fp", "Torches lancées")},
    "proteger": {
        "pieux": ("f", "Palissade"), "fosse": ("m", "Fossé de défense"), "terre_crue": ("m", "Mur de terre"), "dresser": ("m", "Mur de pierre"),
        "charpente": ("f", "Tour de guet en bois"), "briques": ("m", "Rempart de briques"), "ajuster": ("m", "Rempart de pierre"), "vouter": ("m", "Fort à voûtes"),
        "jurer": ("m", "Serment de défense"), "chanter": ("mp", "Chants de garde"), "festoyer": ("m", "Festin des gardes"), "donner_betes": ("fp", "Bêtes données aux gardes"),
        "rassembler": ("f", "Place où l'on se replie", "Place de repli"), "garder_feu": ("m", "Feu de garde"), "ranger": ("f", "Garde par groupes"), "part_due": ("f", "Garde obligatoire"),
        "peser": ("mp", "Gardes payés en métal"), "tirer_sort": ("f", "Garde à tour de rôle"), "loi": ("f", "Loi de défense"),
        "adopter": ("mp", "Frères de garde"), "juger": ("f", "Paix des anciens"), "heriter": ("fp", "Familles de gardes"), "sacrer": ("f", "Garde sacrée"), "confrerie": ("f", "Confrérie de gardes"),
        "solder": ("mp", "Gardes nourris par tous", "Gardes nourris"), "voter": ("f", "Garde voulue par tous", "Garde de tous"),
    },
    "echanger": {
        "jurer": ("m", "Troc sur parole"), "chanter": ("m", "Troc avec chants"), "festoyer": ("m", "Festin d'échange"), "donner_betes": ("mp", "Échange de bêtes"),
        "rassembler": ("f", "Place du marché"), "garder_feu": ("m", "Feu des échanges"), "ranger": ("mp", "Marchands par groupes", "Marchands groupés"), "part_due": ("f", "Part due sur les échanges", "Taxe sur l'échange"),
        "peser": ("m", "Paiement en métal pesé"), "tirer_sort": ("mp", "Échanges à tour de rôle"), "loi": ("f", "Loi des échanges"),
        "adopter": ("mp", "Parents chez les voisins"), "juger": ("mp", "Juges des échanges"), "heriter": ("fp", "Familles de marchands"), "sacrer": ("mp", "Échanges sacrés"),
        "confrerie": ("f", "Confrérie de marchands"), "solder": ("mp", "Marchands du chef"), "voter": ("mp", "Prix fixés ensemble"),
        "reciter": ("mp", "Messages par cœur"), "marquer": ("fp", "Marques de marchand"), "peindre": ("fp", "Enseignes peintes"), "cordelettes": ("fp", "Dettes en nœuds"),
        "feux": ("mp", "Signaux aux marchands"), "guetter_ciel": ("fp", "Foires à date fixe"), "compter": ("mp", "Comptes de marchand"), "sceller": ("m", "Sceau de marchand"),
        "ecrire": ("mp", "Contrats écrits"), "mesurer": ("fp", "Mesures de marchand"), "imprimer": ("mp", "Billets imprimés"),
        "fil_parlant": ("m", "Téléphone de marchand"), "lentille": ("f", "Longue-vue de marchand"), "calculer": ("m", "Calcul des prix à la machine"),
    },
    "retenir": {
        "reciter": ("mp", "Récits par cœur"), "marquer": ("fp", "Marques gravées"), "peindre": ("mp", "Récits peints"), "cordelettes": ("fp", "Cordes à nœuds"),
        "feux": ("mp", "Signaux de fumée"), "guetter_ciel": ("f", "Lecture du ciel"), "compter": ("mp", "Comptes"), "sceller": ("mp", "Sceaux sur les jarres"),
        "ecrire": ("f", "Écriture"), "mesurer": ("fp", "Mesures"), "imprimer": ("mp", "Livres imprimés"), "fil_parlant": ("m", "Téléphone"), "lentille": ("f", "Longue-vue"), "calculer": ("f", "Machine à calculer"),
    },
    "accorder": {
        "jurer": ("m", "Serment"), "chanter": ("mp", "Chants de l'assemblée"), "festoyer": ("m", "Festin commun"), "donner_betes": ("mp", "Dons de bêtes"),
        "rassembler": ("f", "Place de l'assemblée"), "garder_feu": ("m", "Feu commun"), "ranger": ("mp", "Chefs de groupe"), "part_due": ("m", "Impôt commun"),
        "peser": ("fp", "Amendes en métal pesé"), "tirer_sort": ("mp", "Chefs à tour de rôle"), "loi": ("f", "Loi pour tous"),
        "adopter": ("mp", "Étrangers adoptés"), "juger": ("m", "Conseil des anciens"), "heriter": ("f", "Lignée de chefs"), "sacrer": ("m", "Chef sacré"), "confrerie": ("fp", "Confréries de métier", "Confréries"),
        "solder": ("mp", "Serviteurs du chef"), "voter": ("f", "Assemblée de tous"),
    },
    "croire": {
        "jurer": ("m", "Serment sacré"), "chanter": ("mp", "Chants sacrés"), "festoyer": ("m", "Festin sacré"), "donner_betes": ("f", "Offrande de bêtes"),
        "rassembler": ("f", "Place de prière"), "garder_feu": ("m", "Feu sacré"), "ranger": ("m", "Chef des prêtres"), "part_due": ("f", "Offrande obligatoire", "Offrande due"),
        "peser": ("f", "Offrande de métal pesé"), "tirer_sort": ("mp", "Prêtres à tour de rôle"), "loi": ("f", "Loi sacrée"),
        "adopter": ("m", "Culte ouvert à l'étranger", "Culte ouvert"), "juger": ("m", "Jugement sacré"), "heriter": ("f", "Lignée de prêtres"), "sacrer": ("m", "Grand prêtre"), "confrerie": ("f", "Confrérie de prière"),
        "solder": ("mp", "Prêtres nourris par tous", "Prêtres nourris"), "voter": ("fp", "Fêtes voulues par tous", "Fêtes de tous"),
        "pieux": ("m", "Cercle de pieux sacré"), "fosse": ("m", "Fossé sacré"), "terre_crue": ("m", "Autel de terre"), "dresser": ("fp", "Pierres sacrées"),
        "charpente": ("m", "Temple de bois"), "briques": ("m", "Temple de briques"), "ajuster": ("m", "Temple de pierre"), "vouter": ("m", "Temple à voûte"),
        "reciter": ("fp", "Prières par cœur"), "marquer": ("mp", "Signes sacrés gravés"), "peindre": ("fp", "Peintures sacrées"), "cordelettes": ("fp", "Cordes à prières"),
        "feux": ("f", "Fumée sacrée"), "guetter_ciel": ("f", "Prière aux astres"), "compter": ("m", "Compte des jours sacrés"), "sceller": ("fp", "Jarres sacrées scellées"),
        "ecrire": ("mp", "Livres sacrés"), "mesurer": ("fp", "Mesures sacrées"), "imprimer": ("mp", "Livres sacrés imprimés"), "fil_parlant": ("fp", "Prières au téléphone"),
        "lentille": ("fp", "Astres vus à la lentille"), "calculer": ("fp", "Fêtes calculées en machine"),
    },
}
assert all(u in USAGES and not set(x) - set(GESTES) for u, x in TETES.items())

# LE COMPLEMENT, selon la sorte de chose que l'on nomme : {sorte: {geste: du plus long au plus court}}. Seuls ces gestes parlent d'eux-memes ;
# les autres ne servent qu'a separer deux noms egaux (distingue).
_PEINE = {"lever": ("au levier",), "atteler": ("avec des {troupeau}", "avec {troupeau}"), "corvee": ("par corvée",), "treuil": ("au treuil",), "vapeur": ("à la vapeur",), "moteur": ("au moteur",), "regler_seul": ("à la machine",)}
PLUS = {
    "pousse": {
        "bruler_champ": ("sur brûlis",), "labourer": ("avec {labour}", "et {labour}"), "arroser": ("avec irrigation", "et irrigation", "m:irrigué"), "fumer_terre": ("avec fumier", "et fumier"),
        "trier": ("de grain choisi", "et grain choisi", ", grain choisi"), "reposer": ("avec repos", "et repos"), "bon_jour": ("et calendrier",), "planter": ("avec arbres", "et arbres"),
    },
    "accord": {
        "loi": ("selon la loi", "et loi"), "part_due": ("avec impôt", "et impôt"), "ranger": ("par groupes",), "tirer_sort": ("à tour de rôle",), "jurer": ("sur serment", "et serment"),
        "chanter": ("avec chants", "et chants"), "festoyer": ("avec festin", "et festin"), "donner_betes": ("et don de bêtes", "et dons"), "rassembler": ("sur la place",),
        "garder_feu": ("autour du feu",), "peser": ("en métal pesé",), "adopter": ("entre parents",), "juger": ("et conseil",), "heriter": ("avec une lignée", "et lignée"), "sacrer": ("au nom du ciel",),
        "confrerie": ("et confréries",), "solder": ("et serviteurs",), "voter": ("et assemblée",),
    },
    "ouvrage": {
        **_PEINE, "pieux": ("sur pieux",), "fosse": ("et fossé",), "terre_crue": ("et murs de terre", "et terre"), "dresser": ("et murs de pierre", "et pierre"), "briques": ("et briques",),
        "charpente": ("et charpente",), "ajuster": ("de pierre",), "vouter": ("à voûte",),
    },
    "vivres": {  # le grenier : comment il est bati
        "pieux": ("sur pieux",), "terre_crue": ("de terre",), "dresser": ("de pierre",), "charpente": ("à charpente",), "briques": ("de briques",), "ajuster": ("de pierre ajustée",),
        "vouter": ("à voûte",), "tente": ("sous la tente",), "four": ("au four",), "charbon": ("au charbon",), "souffler": ("au soufflet",),
    },
    "siege": {"vapeur": ("à vapeur",), "moteur": ("à moteur",), "lever": ("à levier",), "atteler": ("à {troupeau}",), "corvee": ("par corvée",), "treuil": ("à treuil",)},
    "signe": {
        "reciter": ("par cœur",), "marquer": ("gravé{e}{s}",), "peindre": ("peint{e}{s}",), "cordelettes": ("en nœuds",), "guetter_ciel": ("des astres",), "feux": ("par signaux",),
        "sceller": ("scellé{e}{s}",), "compter": ("et comptes",), "mesurer": ("et mesures",), "ecrire": ("écrit{e}{s}",), "imprimer": ("imprimé{e}{s}",),
    },
    "bete": {"apprivoiser": ("apprivoisé{e}{s}",), "parquer": ("en enclos",), "affourager": ("au foin",), "choisir": ("de race",), "monter": ("et cavaliers",)},
    "chaud": {"four": ("et four",), "charbon": ("et charbon",), "souffler": ("et soufflet",), "roche_noire": ("et roche noire",)},
    "nage": {"vapeur": ("à vapeur",), "moteur": ("à moteur",), "ramer": ("à rames", "et à rames"), "greer": ("à voile",), "gouverner": ("à gouvernail",), "border": ("de planches",)},
    "charroi": {"aplanir": ("sur route",), "rouler": ("à roues",), "rail": ("sur rails",)},
    "metal": {"mouler": ("moulé{e}{s}",)},
}
PLUS["elan"] = {"four": ("au four",), "charbon": ("au charbon",), "souffler": ("au soufflet",), "roche_noire": ("à la roche noire",)}
# Le meme geste, dit autrement apres un autre : {(dernier geste, geste)}. « ! » : avec le nom le plus court ; « m: » : si le nom est masculin.
PLUS_APRES = {
    ("four", "souffler"): ("!à soufflet",), ("four", "charbon"): ("!à charbon",), ("four", "roche_noire"): ("!à roche noire",), ("parquer", "affourager"): ("avec foin", "et foin"),
    ("rail", "aplanir"): (), ("rail", "rouler"): (), ("monter", "parquer"): (), ("monter", "affourager"): (), ("monter", "apprivoiser"): (), ("ajuster", "dresser"): (), ("moudre", "charpente"): (), ("moudre", "vouter"): (), ("planter", "trier"): ("et grain choisi",),
    ("rassembler", "dresser"): ("en pierre",), ("rassembler", "ajuster"): ("en pierre",), ("rassembler", "briques"): ("en briques",), ("rassembler", "terre_crue"): ("en terre",),
    ("rassembler", "charpente"): ("couverte",), ("rassembler", "vouter"): ("sous voûte",), ("rassembler", "tente"): ("sous la tente",), ("rassembler", "pieux"): ("entre des pieux",), ("rassembler", "fosse"): ("et fossé",),
}
# Le meme geste, dit autrement dans un usage.
PLUS_USAGE = {
    ("croire", "part_due"): ("avec offrande", "et offrande"), ("proteger", "part_due"): ("obligatoire", "et impôt"), ("echanger", "part_due"): ("avec taxe", "et taxe"),
    ("retenir", "feux"): ("des signaux",), ("echanger", "ranger"): ("par groupes",),
}

# CE QUI FAIT UN NOM : plus c'est haut, plus vite on le dit. Rien ici : le plus haut seuil que veut le geste.
REMARQUE = {
    "labourer": 3.0, "arroser": 3.4, "fumer_terre": 1.6, "bruler_champ": 2.4, "trier": 1.2, "reposer": 2.0, "bon_jour": 1.8, "planter": 3.0, "semer": 0.0,
    "suivre": 0.0, "apprivoiser": 1.0, "parquer": 1.4, "affourager": 1.2, "choisir": 2.0, "monter": 3.0,
    "jurer": 0.8, "chanter": 0.8, "festoyer": 2.0, "donner_betes": 1.2, "rassembler": 1.6, "garder_feu": 1.8, "ranger": 1.5, "part_due": 1.8, "tirer_sort": 1.7,
    "adopter": 1.6, "juger": 1.8, "heriter": 1.9, "sacrer": 2.2, "confrerie": 2.0, "solder": 2.2, "voter": 2.3,
    "corvee": 1.6, "atteler": 2.4, "treuil": 2.6, "lever": 1.0, "pieux": 1.2, "fosse": 1.0, "dresser": 1.4, "tente": 0.6, "terre_crue": 1.2,
    "reciter": 1.4, "marquer": 1.6, "peindre": 1.6, "cordelettes": 1.6, "guetter_ciel": 1.8, "feux": 1.5,
}
NEUF = 2.5  # ce que gagne le geste qui est neuf dans cette technique : c'est lui qui la separe de sa mere

BETES = {"bœufs": ("bœufs", "mp", "de vache"), "chevaux": ("chevaux", "mp", "de jument"), "rennes": ("rennes", "mp", "de renne"), "chèvres": ("chèvres", "fp", "de chèvre"), "bêtes": ("bêtes", "fp", "")}

# OU VA UNE FACON, quand son hote est un geste. Rien ici : « pour » et le verbe du geste. {(hote, sorte) ou hote: ...}
LIEUX = {
    ("labourer", "force"): "à la charrue", "corvee": "pour la corvée", "souffler": "au soufflet", "four": "au four", "engranger": "au grenier", "bouillir": "pour la cuisine",
    "bater": "pour les sacoches", "parquer": "pour l'enclos", "aplanir": "pour les routes", "ecrire": "pour l'écriture", "part_due": "pour l'impôt", "loi": "pour la loi",
    "compter": "pour les comptes", "contrepoids": "à la catapulte", "ranger": "pour les chefs de groupe", "festoyer": "au festin", "rouler": "sous le chariot", "pale": "au moulin à eau",
    "aile": "au moulin à vent", "engrener": "aux engrenages", "vapeur": "à la machine à vapeur", "greer": "pour la voile", "guetter_ciel": "pour lire le ciel", "charpente": "à la charpente",
    "vouter": "pour la voûte", "bon_jour": "pour le jour des semailles", "arroser": "pour irriguer", "affourager": "pour nourrir les bêtes", "fumer_terre": "pour fumer le champ",
    "ramer": "à la rame", "ajuster": "pour les murs", "dresser": "pour lever les pierres", "pieux": "pour les pieux", "fosse": "pour le fossé", "tanner": "pour le cuir", "fouler": "pour le feutre", "emmancher": "pour les manches",
    "secher": "pour le séchage", "enfouir": "pour les réserves", "marteler": "pour le métal", "barrer": "pour la digue", "briques": "pour les briques", "charbon": "pour le charbon", "feux": "pour les signaux", "cailler": "pour le fromage",
    "garder_feu": "pour le feu gardé", "apprivoiser": "pour les petits", "tourner": "à la roue", "evider": "pour les coffres", "outre": "pour les outres", "moudre": "pour la farine", "marquer": "pour les marques", "verre": "pour le verre",
    "fondre": "pour fondre le métal", "tremper": "pour forger le fer", "coudre": "pour la couture", "mesurer": "pour les mesures", "sceller": "pour les sceaux", "treuil": "au treuil", "atteler": "pour l'attelage", "monter_eau": "pour monter l'eau",
    "rassembler": "pour la grande place", "choisir": "pour choisir les petits", "monter": "pour les cavaliers",
}
# CE QUI SE DIT D'UN SEUL MOT : {(hote, sorte, dernier geste): nom}.
FACONS = {
    ("frapper", "bete", "monter"): "Cavalerie", ("chasser", "bete", "monter"): "Chasse à cheval", ("polir", "tour", "tourner"): "Meule qui tourne", ("filer", "tour", "tourner"): "Rouet",
    ("moudre", "tour", "tourner"): "Meule à grain qui tourne", ("moudre", "tour", "pale"): "Moulin à eau pour le grain", ("moudre", "tour", "aile"): "Moulin à vent pour le grain",
    ("monter_tour", "tour", "tourner"): "Tour du potier", ("rouler", "tour", "tourner"): "Roues sous le chariot", ("garder", "signe", "sceller"): "Sceaux sur les jarres",
    ("engranger", "signe", "sceller"): "Grenier scellé", ("frapper", "accord", "ranger"): "Troupes avec leurs chefs", ("frapper", "accord", "chanter"): "Chants de guerre",
    ("frapper", "accord", "part_due"): "Service de guerre obligatoire", ("frapper", "signe", "feux"): "Signaux de fumée à la guerre",
}
FACONS.update({
    ("croire", "bete", "monter"): "Cavaliers sacrés", ("labourer", "piece", "emmancher"): "Houe à manche", ("labourer", "force", "*bras"): "Labour à bras", ("labourer", "force", "lever"): "Bâton à fouir", ("labourer", "force", "corvee"): "Labour en corvée",
    ("fouler", "force", "*bras"): "Feutre foulé à bras", ("fouler", "force", "corvee"): "Feutre foulé en corvée", ("batir", "force", "*bras"): "Chantier à bras", ("batir", "force", "lever"): "Chantier aux leviers",
    ("batir", "force", "corvee"): "Chantier en corvée", ("echanger", "charroi", "aplanir"): "Routes d'échange", ("proteger", "flot", "barrer"): "Douves derrière une digue",
    ("frapper", "signe", "feux"): "Signaux de guerre", ("proteger", "signe", "feux"): "Signaux d'alarme", ("chasser", "signe", "feux"): "Signaux de chasse", ("porter", "signe", "feux"): "Signaux sur les chemins",
    ("affourager", "pousse", "reposer"): "Bêtes sur le champ au repos", ("affourager", "pousse", "arroser"): "Foin du pré arrosé",
    ("affourager", "pousse", "fumer_terre"): "Foin du pré engraissé", ("affourager", "pousse", "labourer"): "Paille des champs",
    ("elever", "accord", "donner_betes"): "Bergers payés en bêtes", ("elever", "accord", "solder"): "Bergers payés en vivres", ("elever", "accord", "heriter"): "Familles de bergers",
    ("elever", "accord", "confrerie"): "Confrérie de bergers", ("frapper", "accord", "solder"): "Guerriers nourris par tous", ("frapper", "accord", "heriter"): "Familles de guerriers",
    ("frapper", "accord", "confrerie"): "Confréries de guerriers", ("frapper", "accord", "sacrer"): "Guerre au nom du ciel", ("frapper", "accord", "adopter"): "Frères de guerre",
    ("proteger", "accord", "adopter"): "Frères de garde", ("proteger", "accord", "heriter"): "Familles de gardes", ("proteger", "accord", "confrerie"): "Confrérie de gardes",
    ("retenir", "accord", "heriter"): "Savoir de parent à enfant", ("retenir", "accord", "confrerie"): "Secrets de confrérie", ("cultiver", "accord", "adopter"): "Champs partagés entre parents", ("rassembler", "signe", "feux"): "Signaux d'assemblée", ("retenir", "signe", "feux"): "Signaux de loin",
})
# LE NOM D'UNE PLACE, dit comme on parle : {(hote, sorte): tournure} ; {Nom} et {nom} : le moyen, au pluriel le plus souvent.
NOM_PLACE = {
    ("fumer_terre", "bete"): "Champ engraissé par des {nom}", ("chasser", "bete"): "Chasse avec des {nom}", ("parquer", "ouvrage"): "Enclos à {nom}", ("pecher", "nage"): "Pêche sur des {nom}",
    ("croire", "bete"): "Sacrifice de {nom}", ("greer", "toile"): "Voile en {nom}", ("croire", "ouvrage"): "{Nom} du lieu sacré", ("croire", "toile"): "{Nom} du lieu sacré", ("croire", "chaud"): "{Nom} du lieu sacré",
    ("secher", "ouvrage"): "{Nom} du séchoir", ("accorder", "ouvrage"): "{Nom} de l'assemblée", ("garder", "ouvrage"): "{Nom} des réserves", ("garder", "chaud"): "{Nom} au fumoir", ("batir", "chaud"): "{Nom} dans la maison",
    ("fouler", "bete"): "Feutre foulé par des {nom}", ("fouler", "force"): "Feutre roulé par des {nom}", ("batir", "force"): "Chantier avec des {nom}",
    ("proteger", "elan"): "Défense aux {nom}", ("guetter_ciel", "ouvrage"): "{Nom} face au ciel", ("porter", "ouvrage"): "{Nom} au relais", ("labourer", "piece"): "Houe à {nom}", ("pecher", "piece"): "Poisson ouvert aux {nom}",
    ("bouillir", "vase"): "Cuisine en {nom}", ("ecorcher", "piece"): "Peaux raclées aux {nom}", ("vetir", "peau"): "Couvertures de {nom}", ("accorder", "piece"): "{Nom} en cadeau", ("garder_feu", "ouvrage"): "{Nom} du feu gardé",
    ("charbon", "piece"): "Bois coupé aux {nom}", ("cailler", "vase"): "Fromage dans des {nom}", ("elever", "piece"): "Tonte aux {nom}", ("part_due", "vivres"): "Impôt payé en {nom}", ("monter", "peau"): "Selles de {nom}",
    ("proteger", "peau"): "Cuirasses de {nom}", ("frapper", "peau"): "Boucliers de {nom}", ("retenir", "ouvrage"): "École à {nom}", ("coque", "piece"): "Pirogue creusée aux {nom}", ("pieux", "piece"): "Pieux taillés aux {nom}",
    ("feux", "ouvrage"): "Signaux du haut des {nom}", ("echanger", "nage"): "Marchands sur des {nom}", ("echanger", "charroi"): "Marchands avec des {nom}", ("echanger", "toile"): "{Nom} à échanger",
    ("fosse", "piece"): "Fossé creusé aux {nom}", ("monter_eau", "vase"): "Eau montée dans des {nom}", ("enfouir", "vase"): "Fosses à {nom}", ("garder", "vase"): "Vivres dans des {nom}", ("enfouir", "piece"): "Fosses creusées aux {nom}",
    ("elever", "charroi"): "{Nom} des bergers", ("charpente", "piece"): "Charpente taillée aux {nom}", ("chasser", "fil"): "Pièges à {nom}", ("chasser", "vase"): "{Nom} de cueillette", ("apprivoiser", "fil"): "{Nom} pour attraper les petits",
}
# UN METIER FAIT TOUS ENSEMBLE : ce que l'on fait, puis comment on s'entend : « Grande chasse par groupes », « Enseignement autour du feu ».
ENSEMBLE = {"chasser": "Grande chasse", "cultiver": "Travail des champs", "elever": "Garde des bêtes", "frapper": "Service de guerre", "proteger": "Garde", "retenir": "Enseignement", "dresser": "Levée des pierres"}
ENTENTE = {
    "jurer": "sous serment", "chanter": "en chantant", "festoyer": "avec festin", "donner_betes": "payé{e} en bêtes", "rassembler": "en commun", "garder_feu": "autour du feu", "ranger": "par groupes", "part_due": "obligatoire",
    "peser": "payé{e} en métal", "tirer_sort": "à tour de rôle", "loi": "selon la loi", "adopter": "entre parents", "juger": "selon les anciens", "heriter": "de parent à enfant", "sacrer": "au nom du ciel",
    "confrerie": "en confrérie", "solder": "payé{e} en vivres", "voter": "décidé{e} ensemble",
}
# CE QUE L'ON RETIENT : « Mémoire des dettes », « Compte du gibier », « Registre des offrandes ».
RETENU = {
    "chasser": "du gibier", "pecher": "des poissons", "garder": "des réserves", "engranger": "du grain", "frapper": "des guerriers", "proteger": "des gardes", "accorder": "des promesses", "part_due": "de l'impôt",
    "rassembler": "des réunions", "croire": "des offrandes", "porter": "des chemins", "echanger": "des dettes", "bon_jour": "des saisons",
}
TRACE = {"reciter": "Mémoire", "compter": "Compte", "cordelettes": "Cordes à nœuds", "marquer": "Marques", "ecrire": "Registre", "sceller": "Sceaux", "peindre": "Peintures", "mesurer": "Mesures"}
SELON_LE_CIEL = {"chasser": "Chasse", "pecher": "Pêche", "frapper": "Guerre", "porter": "Marche", "croire": "Prières", "bon_jour": "Semailles", "rassembler": "Réunions", "cultiver": "Champs"}
assert not {l for l, _q in NOM_PLACE} - set(MOTS) - set(MOTS_USAGES) and not (set(ENTENTE) | set(TRACE)) - set(MOTS)
# COMMENT ON FAIT, quand le moyen est une entente : « avec un serment » ne se dit pas.
COMMENT = {
    "jurer": "après avoir prêté serment", "chanter": "en chantant ensemble", "festoyer": "après un festin", "donner_betes": "en se donnant des bêtes", "rassembler": "en se réunissant sur la place",
    "garder_feu": "autour d'un feu toujours allumé", "ranger": "par groupes avec un chef", "part_due": "grâce à la part que chacun doit", "peser": "en payant au poids du métal",
    "tirer_sort": "en commandant à tour de rôle", "loi": "selon une même loi", "adopter": "en se traitant comme des parents", "juger": "en écoutant le conseil des anciens",
    "heriter": "avec une charge qui passe de parent à enfant", "sacrer": "derrière un chef qui parle au nom du ciel", "confrerie": "entre gens du même métier",
    "solder": "en nourrissant ceux qui servent", "voter": "en décidant tous ensemble",
}
COMMENT.update({"corvee": "tous ensemble, à la corvée", "guetter_ciel": "en lisant le ciel", "reciter": "grâce aux récits appris par cœur"})
# CE QUE FAIT L'HOTE, dans la phrase d'une facon, quand la phrase de MOTS dit deja un moyen.
FAIT = {
    "souffler": "pousse le soufflet", "cercler": "cercle les tonneaux", "treuil": "enroule la corde du treuil", "barrer": "bâtit la digue", "contrepoids": "monte la catapulte", "gouverner": "tient le cap",
    "manivelle": "tend l'arbalète", "monter_eau": "monte l'eau", "corvee": "appelle tout le monde à la corvée", "vouter": "bâtit la voûte", "coracle": "fait la barque", "outre": "coud les outres",
    "border": "pose les planches du bateau", "radeau": "assemble le radeau", "four": "bâtit le four", "charbon": "fait le charbon", "secher": "sèche les vivres", "moudre": "moud le grain", "feux": "fait des signaux",
    "fondre": "fond le métal", "mouler": "moule le métal", "aiguiser": "aiguise le métal", "tremper": "forge le fer", "festoyer": "prépare le festin", "garder_feu": "garde le feu", "peser": "pèse le métal",
    "loi": "fait la loi", "vapeur": "fait marcher la machine à vapeur", "bon_jour": "choisit le jour des semailles", "arroser": "mène l'eau au champ", "choisir": "choisit les petits", "tanner": "tanne les peaux",
    "evider": "creuse les coffres", "tourner": "fait tourner la roue", "pale": "bâtit le moulin à eau", "aile": "bâtit le moulin à vent", "engrener": "fait les roues à dents", "affourager": "nourrit les bêtes",
    "fumer_terre": "nourrit la terre", "ajuster": "ajuste les pierres", "emmancher": "attache le manche", "plier": "fait des arcs", "brandon": "fait des torches", "trainer": "tire le traîneau", "ecorcher": "prépare les peaux",
}
# UNE PLACE QUI SE DIT AUTREMENT : {(hote, sorte): (le nom, la phrase)} ; {Nom} : le moyen ; {du} : « du champ » ; {un} : « un champ ». « » : comme d'habitude.
TOURNURES = {
    ("affourager", "pousse"): ("Foin {du}", "On nourrit les bêtes avec le foin {d_un}"), ("fumer_terre", "bete"): ("", "On laisse {un} sur le champ pour nourrir la terre"),
    ("rouler", "tour"): ("", "On met la charge sur des roues, au lieu de la traîner"), ("batir", "chaud"): ("{Nom} pour la maison", "On chauffe la maison avec {un}"),
    ("porter", "ouvrage"): ("", "On protège les chemins avec {un}"), ("retenir", "ouvrage"): ("", "On abrite le savoir derrière {un}"), ("croire", "nage"): ("", "On va prier sur l'eau avec {un}"),
    ("croire", "bete"): ("", "On amène {un} à la prière"), ("chasser", "bete"): ("", "On s'approche du gibier derrière {un}, qui rapporte ensuite la viande"), ("frapper", "nage"): ("", "On va se battre sur l'eau avec {un}"), ("pecher", "nage"): ("", "On pêche loin de la rive avec {un}"), ("pecher", "piece"): ("", "On ouvre et on vide le poisson avec {un}"),
    ("frapper", "charroi"): ("", "On va à la guerre avec {un}"), ("echanger", "charroi"): ("", "On va échanger au loin avec {un}"), ("echanger", "nage"): ("", "On va échanger par l'eau avec {un}"),
    ("frapper", "peau"): ("", "On se protège des coups avec {un}"), ("chasser", "vase"): ("", "On rapporte la cueillette dans {un}"), ("echanger", "vase"): ("", "On porte les biens à échanger dans {un}"),
    ("croire", "vase"): ("", "On apporte les offrandes dans {un}"), ("cultiver", "charroi"): ("", "On rentre la récolte avec {un}"), ("elever", "charroi"): ("", "On suit les troupeaux avec {un}"),
    ("accorder", "piece"): ("", "On offre {un} pour sceller l'accord"), ("echanger", "metal"): ("", "On échange aussi {un}"), ("frapper", "signe"): ("", "On donne les ordres au combat grâce à {un}"),
    ("chasser", "signe"): ("", "On prépare la chasse grâce à {un}"), ("pecher", "signe"): ("", "On choisit où pêcher grâce à {un}"), ("proteger", "signe"): ("", "On prépare la défense grâce à {un}"),
    ("accorder", "signe"): ("", "On garde la trace des accords grâce à {un}"), ("echanger", "signe"): ("", "On sait qui doit quoi grâce à {un}"), ("ranger", "bete"): ("", "Chaque chef mène son groupe avec {un}"),
    ("croire", "toile"): ("", "On pare le lieu de prière avec {un}"), ("echanger", "toile"): ("", "On échange aussi {un}"), ("croire", "chaud"): ("", "On prie devant {un}"), ("elever", "piece"): ("", "On garde les bêtes avec {un} à la main"),
    ("parquer", "ouvrage"): ("", "On ferme l'enclos avec {un}"), ("engranger", "signe"): ("", "On sait ce que le grenier contient grâce à {un}"), ("garder", "ouvrage"): ("", "On met les vivres à l'abri derrière {un}"),
    ("garder", "signe"): ("", "On sait ce que l'on a en réserve grâce à {un}"), ("batir", "charroi"): ("", "On amène les matériaux avec {un}"), ("proteger", "peau"): ("", "On se couvre avec {un} pour se défendre"),
    ("porter", "signe"): ("", "On trouve son chemin grâce à {un}"), ("secher", "ouvrage"): ("", "On sèche les vivres à l'abri, avec {un}"), ("accorder", "ouvrage"): ("", "On s'assemble devant {un}"),
    ("croire", "ouvrage"): ("", "On prie devant {un}"), ("souffler", "peau"): ("", "On fait le soufflet avec {un}"), ("atteler", "peau"): ("", "On attelle les bêtes avec {un}"),
}
_DANS = {"bater", "compter", "ecrire"}  # les hotes ou un vase n'est pas « dans » : on charge, on compte, on ecrit
# LA SUITE D'UNE PHRASE : « ..., puis on les garde dans un enclos ». Rien ici : la phrase de MOTS.
PUIS = {
    "parquer": "les garde en enclos", "affourager": "les nourrit au foin", "apprivoiser": "apprivoise leurs petits", "choisir": "garde les plus beaux petits", "monter": "monte dessus",
    "bater": "les charge de sacoches", "atteler": "les attelle", "emmancher": "lui met un manche", "polir": "la polit", "denteler": "lui fait des dents", "lancer": "la lance",
    "plier": "la tire à l'arc", "tanner": "les tanne à l'écorce", "coudre": "les coud", "teindre": "teint l'étoffe", "cuire": "les cuit au feu", "donner_betes": "s'en donne entre familles",
    "bouillir": "cuit le tout dans un pot", "saler": "sale le tout", "cailler": "fait du fromage avec leur lait", "ecrire": "met tout cela par écrit",
}


# ----------------------------------------------------------------------------------------------------------------------
# LA GRAMMAIRE
# ----------------------------------------------------------------------------------------------------------------------

_MUETS = ("herbe", "huile", "homme", "habit", "hiver")


def _voyelle(mot: str) -> bool:
    return mot[:1].lower() in "aâàeéèêiîoôuûyœ" or mot.lower().startswith(_MUETS)


def _de(mot: str) -> str:
    return ("d'" if _voyelle(mot) else "de ") + mot


def _un(mot: str, genre: str) -> str:
    """« une loi », « des bœufs », « du bronze », « de l'eau »."""
    if genre in "MF":
        return "de l'" + mot if _voyelle(mot) else ("du " if genre == "M" else "de la ") + mot
    return ("des " if genre.endswith("p") else "une " if genre == "f" else "un ") + mot


def _du(mot: str, genre: str) -> str:
    """« du champ », « de la toile », « de l'enclos », « des champs »."""
    if genre.endswith("p"):
        return "des " + mot
    return "de l'" + mot if _voyelle(mot) else ("du " if genre in "mM" else "de la ") + mot


def _au_lieu(mot: str, genre: str) -> str:
    return "au lieu " + (_de(mot) if genre in "MF" or genre.endswith("p") else "d'" + _un(mot, genre))


def _haut(mot: str) -> str:
    return mot[:1].upper() + mot[1:]


def _joint(tete: str, plus: str, bete: bool = False) -> str:
    """Coller un complement ; « | » dans le nom : la place de ce qui se dit des betes (« Bœufs| à sacoches »)."""
    p = ("" if plus[:1] == "," else " ") + plus
    return tete.replace("|", p) if bete else tete.replace("|", "") + p


_ENCORE = {  # deux noms egaux que rien ne separe en un mot : le plus jeune, l'aine, un autre
    "m": ("Nouveau", "Ancien", "Autre"), "f": ("Nouvelle", "Ancienne", "Autre"), "mp": ("Nouveaux", "Anciens", "Autres"), "fp": ("Nouvelles", "Anciennes", "Autres"),
}


def _encore(nom: str, genre: str, i: int) -> str:
    mot = _ENCORE[{"M": "m", "F": "f"}.get(genre, genre)][i]
    return ("Nouvel" if mot == "Nouveau" and _voyelle(nom) else mot) + " " + nom[:1].lower() + nom[1:]


def _betes(mat, ch=()) -> tuple:
    """Quelles betes, ici : celles que l'on monte, celles qui tirent, sinon les chevres."""
    m = mat or {}
    if "monter" in ch and m.get("monture", (0, ""))[1] in BETES:
        return BETES[m["monture"][1]]
    nom = m.get("trait", (0, ""))[1]
    return BETES.get(nom) or BETES["chèvres" if m.get("laine", (0, ""))[1] == "laine" else "bêtes"]


def _metal(mat, ch) -> str:
    m = mat or {}
    if "tremper" in ch:
        return "fer trempé"
    if "allier" in ch:
        return "bronze"
    return m.get("fusible" if "fondre" in ch else "malleable", (0, "métal"))[1]


def _dit(texte: str, genre: str, mat, ch=(), s=None) -> str:
    """Remplir un texte des tables : les betes, les matieres, l'accord."""
    if "{" not in texte:
        return texte
    m = mat or {}
    laine = m.get("laine", (0, "laine"))[1]
    b, gb, _lait = _betes(mat, ch)
    if genre == "b":
        genre = gb
    x = texte.replace("{troupeau}", b).replace("{dur}", _de(m.get("dur", (0, "pierre"))[1])).replace("{nu_metal}", _metal(mat, ch)).replace("{metal}", _de(_metal(mat, ch)))
    x = x.replace("{laine}", _de(laine)).replace("{la_laine}", "la laine" if laine == "laine" else "le " + laine)
    x = x.replace("{labour}", "charrue" if _tire(s) else "labour")
    return x.replace("{e}", "e" if genre in ("f", "fp", "F") else "").replace("{s}", "s" if genre.endswith("p") else "")


def _place(s, hote: str, sorte: str) -> tuple:
    """Ce que ce peuple met dans cette place (la chaine, ou ())."""
    f = s.facons.get(hote, {}).get(sorte) if s else None
    return (f.chaine if f.part >= 0.5 or not f.avant else f.avant) if f else ()


def _tire(s) -> bool:
    """Laboure-t-on ici avec des betes ?"""
    return "atteler" in _place(s, "labourer", "force")


# ----------------------------------------------------------------------------------------------------------------------
# LE MOT PRINCIPAL : [(nom, ...du plus long au plus court)], genre, les gestes deja dits
# ----------------------------------------------------------------------------------------------------------------------


def _lame(ch: tuple, mat, en: bool = False) -> str:
    """De quoi est faite la lame ou la pointe : « de silex », « d'os », « de bronze » (en : « en silex »)."""
    x = _metal(mat, ch) if "aiguiser" in ch else "os" if "os_pointe" in ch else (mat or {}).get("dur", (0, "pierre"))[1]
    return "en " + x if en else _de(x)


_LAMES = {  # {usage: (sans manche, avec un manche)}, chacun (nom, genre)
    "frapper": (("Couteau", "m"), ("Hache", "f")), "chasser": (("Couteau de chasse", "m"), ("Lance de chasse", "f")), "pecher": (("Harpon", "m"), ("Long harpon", "m")),
}
_JETS = {"frapper": "", "chasser": " de chasse", "pecher": " de pêche"}


def _tete_piece(usage: str, ch: tuple, mat):
    nu, manche = _LAMES.get(usage, _LAMES["frapper"])
    nom, g = manche if "emmancher" in ch else nu
    if "os_pointe" in ch:
        nom, g = {"frapper": ("Lance" if "emmancher" in ch else "Dague", "f"), "pecher": ("Harpon" if "emmancher" in ch else "Hameçon", "m")}.get(usage, (nom, g))
    elif "aiguiser" in ch and usage == "frapper":
        nom, g = ("Lance", "f") if "emmancher" in ch else ("Épée", "f")
    e = "e" if g == "f" else ""
    de = _lame(ch, mat, nom.endswith("chasse"))
    fini = [x for x in (("poli" + e) if "polir" in ch else "", ("dentelé" + e) if "denteler" in ch else "") if x]
    if "emmancher" in ch and "polir" in ch and ch.index("polir") < ch.index("emmancher"):
        return [f"{nom} à lame polie", f"{nom} poli{e}"], g, {"tailler", "polir", "emmancher"}
    if len(fini) == 2:
        return [f"{nom} {fini[0]} et {fini[1]}", f"{nom} {fini[1]}"], g, {"tailler", "os_pointe", "polir", "denteler", "emmancher"}
    f = " " + fini[0] if fini else ""
    return [f"{nom} {de}{f}", f"{nom}{f}"], g, {"tailler", "os_pointe", "polir", "denteler", "emmancher", "aiguiser"}


def _tete_elan(usage: str, ch: tuple, mat):
    pour, dit = _JETS.get(usage, ""), {"tailler", "os_pointe", "polir", "denteler", "emmancher", "aiguiser", "lancer"}
    if "fronder" in ch:
        return ["Fronde" + (pour or " de guerre")], "f", dit
    if "brandon" in ch:
        g, *noms = TETES.get(usage, {}).get("brandon", ("fp", "Torches lancées"))
        return noms, g, dit
    fini = "polie" if "polir" in ch else "dentelée" if "denteler" in ch else ""
    de = _lame(ch, mat)
    if "plier" in ch:
        arc = "Arbalète" if "manivelle" in ch else ("Grand arc" if "allonger" in ch else "Arc")
        fin = " à corne" if "lamer" in ch else ""
        longues = "longues " if "emmancher" in ch else ""
        fl = f" à {longues}flèches {fini + 's' if fini else de}"
        if len(ch) and GESTES[ch[-1]].prend == ("elan",):  # l'arc lui-meme a change : on le dit d'abord
            return [arc + pour + fin + fl, arc + fin + fl, arc + pour + fin, arc + fin], "f" if arc == "Arbalète" else "m", dit | {"plier", "lamer", "allonger", "manivelle"}
        return [arc + pour + fl, arc + fl, arc + pour + fl.replace("longues ", ""), arc + fl.replace("longues ", ""), arc + pour + fin], "m", dit | {"plier", "lamer", "allonger", "manivelle"}
    nom = ("Harpon lancé" if usage == "pecher" else ("Long javelot" if "emmancher" in ch else "Javelot") + pour)
    if "propulser" in ch:
        return [f"{nom} à crochet et pointe {de}", f"{nom} à crochet"], "m", dit | {"propulser"}
    pointe = f"pointe {fini or de}"
    return [f"{nom} à {pointe}", f"{nom} {_lame(ch, mat, bool(pour))}", nom], "m", dit


def _tete_bete(usage: str, ch: tuple, mat):
    b, g, _lait = _betes(mat, ch)
    l = ch[-1]
    if usage == "chasser":
        b, g = "gibier", "m"
    elif usage == "porter":
        b += " porteurs" if g == "mp" else " porteuses"
    if l == "monter":
        return [{"chasser": "Chasse à cheval|", "porter": "Voyage à cheval|"}.get(usage, "Bergers à cheval|")], {"chasser": "f", "porter": "m"}.get(usage, "mp"), {l}
    court = " des porteurs" if usage == "porter" and g == "mp" else ""
    if l == "parquer":
        return [f"Enclos à {b}|"] + ["Enclos" + court] * bool(court), "m", {l}
    if l == "affourager":
        return [f"Foin pour {b}|"] + ["Foin" + court] * bool(court), "m", {l}
    return [_haut(b) + " " + _dit(PLUS["bete"].get(l, (MOTS[l].bref,))[0], g, mat, ch) + "|"], g, {l}


def _tete_pousse(usage: str, ch: tuple, mat, s):
    if ch[-1] != "labourer":
        return None
    f, p = _place(s, "labourer", "force"), _place(s, "labourer", "piece")
    if "atteler" in f:
        return ["Charrue à " + _betes(mat)[0]], "f", {"labourer"}
    for l, x in _MACHINES.items():
        if l in f:
            return ["Charrue " + x], "f", {"labourer"}
    if "treuil" in f:
        return ["Charrue à treuil"], "f", {"labourer"}
    if "corvee" in f:
        return ["Charrue tirée par tous", "Charrue à bras"], "f", {"labourer"}
    return [f"Labour à la houe {_lame(p, mat)}" if p else "Labour à la houe", "Labour à la houe"], "m", {"labourer"}


_VIVRES = {  # ce que l'on garde, d'apres le geste qui l'a fait : {geste: ((nom, genre), (cuit au pot), (en farine), (sale))}
    "secher": (("Vivres séchés", "mp"), ("Vivres séchés cuits au pot", "mp"), ("Farine de grain séché", "f"), ("Vivres séchés et salés", "mp")),
    "enfouir": (("Réserves enterrées", "fp"), ("Réserves cuites au pot", "fp"), ("Farine de grain enterré", "f"), ("Réserves enterrées et salées", "fp")),
    "engranger": (("Grenier", "m"), ("Bouillie de grain", "f"), ("Farine du grenier", "f"), ("Grain salé au grenier", "m")),
    "cailler": (("Fromage {lait}|", "m"), ("Fromage cuit {lait}|", "m"), ("Poudre de fromage {lait}|", "f"), ("Fromage salé {lait}|", "m")),
}


def _tete_vivres(usage: str, ch: tuple, mat, s):
    l, base = ch[-1], next((x for x in reversed(ch) if x in _VIVRES), "")
    if not base or l not in ("saler", "bouillir", "moudre", base):
        return None
    nom, g = _VIVRES[base][{"bouillir": 1, "moudre": 2, "saler": 3}.get(l, 0)]
    if base == "cailler":
        lait = _betes(mat, ch)[2]
        nom = nom.replace("{lait}", lait) if lait else nom.replace(" {lait}|", "")
    noms, dit = [nom], {l, base}
    if l == base == "engranger" and "sceller" in _place(s, "engranger", "signe"):
        noms = ["Grenier scellé"]
    if "saler" in ch and l != "saler":
        noms = [nom.replace("cuit", "salé et cuit") if base == "cailler" else nom.replace("séchés", "salés") if base == "secher" and l == "bouillir" else nom + " et sel"]
        dit.add("saler")
        if base == "cailler" and l == "bouillir":
            noms.append(nom.replace("cuit", "salé"))
    if base == "secher" and l == "bouillir":
        noms.append("Vivres cuits au pot")
    return noms, g, dit


def _tete_vase(usage: str, ch: tuple, mat):
    if "sceller" in ch:
        return None
    nom, g = ("Tonneau", "m") if "cercler" in ch else ("Panier", "m") if "panier" in ch else ("Outre", "f") if "outre" in ch else ("Coffre de bois", "m") if "evider" in ch else ("Jarre", "f")
    fin = [x for l, x in (("cuire", "cuite"), ("monter_tour", "faite au tour"), ("enduire", "étanche")) if l in ch]
    if nom == "Jarre" and not fin:
        fin = ["d'argile"]
    court = f"{nom} de réserve {fin[-1]}" if fin else f"{nom} de réserve"
    return [f"{nom} {fin[-1]}" if fin else nom if nom == "Coffre de bois" else court, court], g, set(ch[1:])


def _etoffe(ch: tuple) -> str:
    x = "de feutre" if "fouler" in ch else "de toile" if "tisser" in ch else "de cuir" if "tanner" in ch else "de peau"
    if "coudre" in ch:
        x += " cousu" if x == "de cuir" else " cousue"
    return x


def _tete_etoffe(usage: str, ch: tuple, mat):
    noms = {"vetir": ("Manteau", "m"), "proteger": ("Cuirasse", "f")}
    nom, g = noms.get(usage, ("Étoffe", "f"))
    teint = (" teint" + ("e" if g == "f" else "")) if "teindre" in ch else ""
    return [f"{nom} {_etoffe(ch)}{teint}"], g, {"ecorcher", "tanner", "coudre", "fouler", "tisser", "teindre"}


def _tete_nage(usage: str, ch: tuple, mat):
    pour = " de pêche" if usage == "pecher" else ""
    if "border" in ch:
        nom, g, de = "Bateau", "m", " de planches"
    elif "coque" in ch:
        nom, g, de = "Pirogue", "f", ""
    elif "coracle" in ch:
        nom, g, de = "Barque", "f", " de peau" if not pour else " en peau"
    else:
        nom, g, de = "Radeau", "m", ""
    agres = [x for l, x in (("greer", "à voile"), ("ramer", "à rames"), ("gouverner", "à gouvernail")) if l in ch]
    if ch[-1] in ("ramer", "gouverner") and len(agres) > 1:
        agres = [PLUS["nage"][ch[-1]][0]] + [x for x in agres if x != PLUS["nage"][ch[-1]][0]]
    fins = ([" " + agres[0] + " et " + agres[1], " " + agres[0]] if len(agres) > 1 else [" " + agres[0]]) if agres else [""]
    return [nom + pour + d + f for d in (de, "") for f in fins], g, {"radeau", "coracle", "coque", "border", "greer", "ramer", "gouverner"}


# Une machine tire mieux que des bras : {geste: ce que l'on ajoute au chariot, a la charrue}.
_MACHINES = {"regler_seul": "automatique", "moteur": "à moteur", "vapeur": "à vapeur"}


def _tete_charroi(usage: str, ch: tuple, mat):
    b = _betes(mat, ch)[0]
    tire = next((x for l, x in _MACHINES.items() if l in ch), "") or ("à " + b if "bater" in ch or "atteler" in ch else "à treuil" if "treuil" in ch else "par corvée" if "corvee" in ch else "à bras")
    l, dit = ch[-1], {"trainer", "bater", "atteler", "treuil", "corvee", "rouler", *_MACHINES}
    if "rail" in ch:
        return ["Wagons sur rails"], "mp", dit | {"rail"}
    if l == "aplanir":
        return ["Route à chariots" if "rouler" in ch else f"Route pour {b}|" if "bater" in ch else "Route à traîneaux", "Route à chariots" if "rouler" in ch else "Route"], "f", dit | {"aplanir"}
    if "rouler" in ch:
        return ["Chariot " + tire + "|"], "m", dit
    if "bater" in ch:
        return [_haut(b) + "| à sacoches"], _betes(mat, ch)[1], dit
    return ["Traîneau " + tire + "|"], "m", dit


def _tete_metal(usage: str, ch: tuple, mat):
    fini = " martelé" if ch[-1] == "marteler" else " moulé" if "mouler" in ch else ""
    return [f"Bouclier {_de(_metal(mat, ch))}{fini}"], "m", {"marteler", "fondre", "allier", "tremper", "mouler"}


def _tete_ouvrage(usage: str, ch: tuple, mat):
    if ch[-1] != "tente":
        return None
    x = _etoffe(ch)
    x = {"de peau": "de peaux", "de peau cousue": "de peaux cousues"}.get(x, x) + (" teinte" if "teindre" in ch else "")
    nom = {"proteger": "Camp de tentes", "croire": "Tente sacrée"}.get(usage)
    return [nom + " " + x if nom else "Tente " + x, nom or "Tente"], "m" if usage == "proteger" else "f", {"tente", "ecorcher", "tanner", "coudre", "fouler", "tisser", "teindre"}


def _tete(usage: str, ch: tuple, s, mat):
    """([noms du plus long au plus court], genre, les gestes que ce nom dit deja)."""
    l, sorte = ch[-1], rend(ch)
    if sorte == "signe" and l == "ecrire" and "reciter" in ch and usage == "retenir":
        return ["Récits écrits"], "mp", {"ecrire", "reciter"}
    mot = TETES.get(usage, {}).get(l)
    if mot and sorte != "elan":
        g, *noms = mot
        return [_dit(x, g, mat, ch, s) for x in noms], g, {l}
    x = None
    if sorte == "piece":
        x = _tete_piece(usage, ch, mat)
    elif sorte == "elan":
        x = _tete_elan(usage, ch, mat)
    elif sorte == "bete":
        x = _tete_bete(usage, ch, mat)
    elif sorte == "pousse":
        x = _tete_pousse(usage, ch, mat, s)
    elif sorte == "vivres":
        x = _tete_vivres(usage, ch, mat, s)
    elif sorte == "vase":
        x = _tete_vase(usage, ch, mat)
    elif sorte in ("peau", "toile"):
        x = _tete_etoffe(usage, ch, mat)
    elif sorte == "nage":
        x = _tete_nage(usage, ch, mat)
    elif sorte == "charroi":
        x = _tete_charroi(usage, ch, mat)
    elif sorte == "metal":
        x = _tete_metal(usage, ch, mat)
    elif sorte == "ouvrage":
        x = _tete_ouvrage(usage, ch, mat)
    if x:
        return x
    # Un geste neuf : sa chose, et le mot de l'usage.
    m = MOTS[l]
    nom = _haut(_dit(m.chose, m.genre, mat, ch, s))
    return [f"{nom} {MOTS_USAGES[usage][2]}", nom], _betes(mat, ch)[1] if m.genre == "b" else m.genre, {l}


# ----------------------------------------------------------------------------------------------------------------------
# LE NOM D'UNE TECHNIQUE
# ----------------------------------------------------------------------------------------------------------------------


def _ordre(t: Technique) -> list:
    """Les gestes de la chaine, sauf le dernier, du plus remarquable au moins."""
    ch = t.chaine
    n = len(ch)

    def poids(i):
        l = ch[i]
        p = REMARQUE.get(l, max(GESTES[l].veut.values(), default=0.5))
        return p + (NEUF if l == t.quoi and t.d_ou != "moins" else 0.0) + 0.1 * i / n
    return [ch[i] for i in sorted(range(1, n - 1), key=poids, reverse=True)]


def _complements(usage: str, ch: tuple, l: str) -> tuple:
    """Ce que ce geste ajoute au nom de cette chaine (rien : il ne parle pas de la chose nommee)."""
    dernier, sorte = ch[-1], rend(ch)
    if (dernier, l) in PLUS_APRES:
        return PLUS_APRES[dernier, l]
    if APRES.get(dernier) == (l,):  # cela va de soi : une brique est en terre
        return ()
    if sorte == "vivres" and (dernier == "bouillir" or "engranger" not in ch and GESTES[l].rend == "ouvrage"):
        return ()
    if "cailler" in ch and l in ("apprivoiser", "monter"):
        return ()
    if GESTES[l].rend == "bete":
        return PLUS["bete"].get(l, ())
    return (GESTES[l].rend == sorte and PLUS_USAGE.get((usage, l))) or PLUS.get(sorte, {}).get(l, ())


def _support(ch: tuple, s) -> str:
    """Sur quoi l'on ecrit, ici."""
    if ch[-1] != "ecrire":
        return ""
    for q, x in (("peau", "sur peau"), ("toile", "sur toile"), ("vase", "sur argile")):
        if _place(s, "ecrire", q):
            return x
    return ""


def _tient(noms, plus, genre, mat, ch, s, l: str = "", gibier: bool = False) -> str:
    """Le premier nom avec complement qui tient dans la ligne. l : le geste dit (une bete se dit pres de la bete)."""
    bete = bool(l) and GESTES[l].rend == "bete"
    for p in plus:
        court, p = p[:1] == "!", p.lstrip("!")
        if p[:2] == "m:":
            if genre != "m":
                continue
            p = p[2:]
        for nom in noms[-1:] if court else noms:
            if bete and ("|" not in nom or not nom.endswith("|") and l in ("parquer", "affourager")):  # « Bœufs en enclos à sacoches » ne se lit pas
                continue
            g = ("m" if gibier or " à cheval" in nom else _betes(mat, ch)[1]) if bete else genre
            x = _joint(nom, _dit(p, g, mat, ch, s), bete)
            if len(x) <= LARGE:
                return x
    return ""


def _nus(noms) -> str:
    noms = [x.replace("|", "") for x in noms]
    return next((x for x in noms if len(x) <= LARGE), "") or noms[-1][:LARGE].rsplit(" ", 1)[0]


def _ouvre(x):
    """La meme chose, geste par geste : une specialite (« semer+labourer ») se nomme par ses gestes."""
    avant = getattr(x, "avant", ())
    if not any("+" in l for l in x.chaine + tuple(avant)):
        return x
    y = copy(x)
    y.chaine = plat(x.chaine)
    if avant:
        y.avant = plat(avant)
    return y


def technique(t: Technique, s=None, matieres=None) -> str:
    """LE NOM D'UNE TECHNIQUE, 30 caracteres au plus : « Charrue à bœufs et fumier » ; celui de sa naissance, si elle en a un (arbre.nommer)."""
    if t.nom:
        return t.nom
    t = _ouvre(t)
    ch = t.chaine
    noms, g, dit = _tete(t.usage, ch, s, matieres)
    for l in _ordre(t):
        if l not in dit:
            x = _tient(noms, _complements(t.usage, ch, l), g, matieres, ch, s, l, t.usage == "chasser")
            if x:
                return x
    sur = _support(ch, s)
    return sur and _tient(noms, (sur,), g, matieres, ch, s) or _nus(noms)


# ----------------------------------------------------------------------------------------------------------------------
# UNE LISTE : jamais deux fois le meme nom
# ----------------------------------------------------------------------------------------------------------------------

_RANGS = ("à l'ancienne", "autre façon", "troisième façon", "quatrième façon", "cinquième façon", "sixième façon", "septième façon", "huitième façon", "neuvième façon", "dixième façon")


def _separe(t: Technique, nu: Technique, autres: list, s, mat):
    """Les noms qui disent en quoi t n'est pas les autres, du meilleur au dernier recours. nu : celle qui garde le nom tout court."""
    ch, sorte = t.chaine, rend(t.chaine)
    noms, g, dit = _tete(t.usage, ch, s, mat)
    ordre, gibier = _ordre(t), t.usage == "chasser"
    siens = [l for l in ordre if l not in nu.chaine]

    def dit_bien(l):
        return _complements(t.usage, ch, l)
    # Ce qu'il a, et pas les autres ; puis ce que les autres ont, et pas lui.
    for l in siens:
        yield _tient(noms, dit_bien(l), g, mat, ch, s, l, gibier)
    for l in nu.chaine[1:]:
        if l not in ch and GESTES[l].rend == sorte and dit_bien(l):
            yield _tient(noms, ("sans " + MOTS[l].bref,), g, mat, ch, s)
    # Les memes gestes, dans un autre ordre.
    if ch != nu.chaine and set(ch) == set(nu.chaine):
        l = next(l for l, m in zip(ch, nu.chaine) if l != m)
        if GESTES[l].rend == sorte:
            yield _tient([x.replace("|", "") for x in noms], (f", {MOTS[l].bref} d'abord", f", {MOTS[l].bref} avant"), g, mat, ch, s)
    # Rien qui se dise en un mot : la nouvelle, l'ancienne, une autre.
    tout = technique(t, s, mat)
    for i in ((0, 2) if t.ne > nu.ne else (1, 2)):
        for x in [tout] + [n.replace("|", "") for n in noms]:
            yield _encore(x, g, i)
    # Un mot nu, a defaut de mieux.
    for l in siens + [l for l in ordre if any(l not in x.chaine for x in autres)]:
        yield _tient(noms, ("avec " + MOTS[l].bref, "et " + MOTS[l].bref, ", " + MOTS[l].bref), g, mat, ch, s)
    if any(x.chaine[0] != ch[0] for x in autres):
        yield _tient(noms, (MOTS_SOURCES[ch[0]][4],), g, mat, ch, s)
    for i in (0, 1, 2):
        for x in [tout] + [n.replace("|", "") for n in noms]:
            yield _encore(x, g, i)
    for l in ["", ch[-1]] + ordre:
        for x in _RANGS:
            yield _tient([MOTS[l].bref.capitalize()] if l else noms, (", " + x,), g, mat, ch, s)


def _cle(nom: str) -> frozenset:
    """Deux noms faits des memes mots se lisent comme un seul."""
    return frozenset(nom.casefold().replace(",", " ").replace("'", " ").split())


def distingue(techniques: list, s=None, matieres=None) -> list:
    """LES NOMS D'UNE LISTE affichee ensemble : deux noms egaux recoivent ce qui les separe."""
    techniques = [_ouvre(t) for t in techniques]
    noms = [technique(t, s, matieres) for t in techniques]
    par: dict = {}
    for i, x in enumerate(noms):
        par.setdefault(_cle(x), []).append(i)
    pris = set(par)
    for lot in par.values():
        if len(lot) < 2:
            continue
        # La plus pratiquee garde le nom tout court ; les autres disent ce qui les en separe.
        lot = sorted(lot, key=lambda i: (not techniques[i].nom, -techniques[i].part, techniques[i].n, i))
        if techniques[lot[0]].nom:  # ceux qui ont deja leur nom de naissance le gardent
            lot = [lot[0]] + [i for i in lot[1:] if not techniques[i].nom]
        nu = techniques[lot[0]]
        for i in lot[1:]:
            t = techniques[i]
            for x in _separe(t, nu, [techniques[j] for j in lot if j != i], s, matieres):
                if x and len(x) <= LARGE and _cle(x) not in pris:
                    break
            else:  # une liste sans fin : le geste, et un rang
                x = next(y for k in range(1, 10 ** 6) for y in [f"{MOTS[t.chaine[-1]].bref.capitalize()}, façon n° {k}"] if _cle(y) not in pris)
            noms[i] = x
            pris.add(_cle(x))
    return noms


# ----------------------------------------------------------------------------------------------------------------------
# LES FACONS
# ----------------------------------------------------------------------------------------------------------------------


def _chose(ch: tuple, mat, quoi: str = "") -> tuple:
    """Ce qui remplit une place : (nom sans article, genre). quoi : le geste a dire en plus."""
    if len(ch) == 1:
        return MOTS_SOURCES[ch[0]][:2]
    l, sorte = ch[-1], rend(ch)
    m = MOTS[l]
    b, gb, _lait = _betes(mat, ch)
    if sorte == "bete" and l != "monter" and not quoi:
        return b, gb
    g = gb if m.genre == "b" else m.genre
    nom = _dit(m.chose, m.genre, mat, ch)
    if quoi and quoi != l and quoi in ch:
        plus = PLUS.get(sorte, {}).get(quoi, ())
        if plus:
            return _joint(nom, _dit(plus[min(1, len(plus) - 1)] if sorte == "pousse" else plus[0], g, mat, ch)), g
    return nom, g


def _moyen(f: Facon, mat) -> tuple:
    """(les noms du moyen, du plus precis au plus court ; vrai si c'est la meme chose qu'avant, en mieux)."""
    ici = _chose(f.chaine, mat)
    if not f.avant or rend(f.avant) != rend(f.chaine) or ici != _chose(f.avant, mat):
        return [ici], False
    neufs = sorted((l for l in f.chaine[1:] if l not in f.avant), key=lambda l: l != f.quoi)
    return [n for n in (_chose(f.chaine, mat, l) for l in neufs) if n != ici] + [ici], True


def facon(f: Facon, matieres=None) -> str:
    """LE NOM D'UNE FACON, 36 caracteres au plus : « Bœufs attelés à la charrue » ; celui de sa naissance, si elle en a un."""
    if f.nom:
        return f.nom
    f = _ouvre(f)
    noms, meme = _moyen(f, matieres)
    bout = f.chaine[-1]
    mot = FACONS.get((f.hote, f.sorte, bout))
    if not mot and f.sorte == "accord" and f.hote in ENSEMBLE and bout in ENTENTE:
        mot = f"{ENSEMBLE[f.hote]} {ENTENTE[bout]}".replace("{e}", "" if f.hote in ("cultiver", "frapper", "retenir") else "e")
    if not mot and f.sorte == "signe" and f.hote in RETENU and bout in TRACE:
        mot = f"{TRACE[bout]} {RETENU[f.hote]}"
    if not mot and bout == "guetter_ciel" and f.hote in SELON_LE_CIEL:
        mot = f"{SELON_LE_CIEL[f.hote]} selon le ciel"
    if mot:
        return mot + ", en mieux" if meme and len(mot) + 10 <= LARGE_FACON else mot
    if f.hote in USAGES:
        lieu = MOTS_USAGES[f.hote][4 if rend(f.chaine) in ("accord", "ouvrage", "metal", "toile", "peau") else 3]
    else:
        lieu = LIEUX.get((f.hote, f.sorte)) or LIEUX.get(f.hote) or "pour " + _dit(MOTS[f.hote].inf, "m", matieres, f.chaine)
    tour = NOM_PLACE.get((f.hote, f.sorte)) or TOURNURES.get((f.hote, f.sorte), ("", ""))[0] or "{Nom} " + lieu
    if meme and len(noms) == 1:
        noms = [(_encore(noms[0][0], noms[0][1], 0), noms[0][1])] + noms
    for nom, g in noms:
        x = tour.replace("{Nom}", _haut(nom)).replace("{nom}", nom).replace("{du}", _du(nom, g))
        if len(x) <= LARGE_FACON:
            return x
    x = _haut(noms[-1][0])
    return x if len(x) <= LARGE_FACON else x[:LARGE_FACON].rsplit(" ", 1)[0]


# ----------------------------------------------------------------------------------------------------------------------
# LES PHRASES
# ----------------------------------------------------------------------------------------------------------------------


def _on(texte: str) -> str:
    """« on laboure », mais « chacun paie »."""
    return texte if texte.startswith(("chacun ", "chaque ")) else "on " + texte


def _premiere(*phrases) -> str:
    return next((x for x in phrases if x and len(x) <= LARGE_EFFET), "") or phrases[-1][:LARGE_EFFET].rsplit(" ", 1)[0]


def _phrase_facon(f: Facon, nom: tuple, mat) -> str:
    un = MOTS_SOURCES[f.chaine[0]][2] if len(f.chaine) == 1 else "la lecture du ciel" if f.chaine[-1] == "guetter_ciel" else _un(*nom)
    tour = TOURNURES.get((f.hote, f.sorte), ("", ""))[1]
    if tour:
        if f.chaine[-1] == "aplanir":  # une route : on passe par la
            tour = tour.replace("avec {un}", "par {un}")
        return tour.replace("{un}", un).replace("{d_un}", _de(nom[0]) if nom[1].endswith("p") or nom[1] in "MF" else "d'" + un).replace("à les ", "aux ").replace("à le ", "au ")
    fait = _haut(_on(MOTS_USAGES[f.hote][0] if f.hote in USAGES else FAIT.get(f.hote) or _dit(MOTS[f.hote].on, "m", mat, f.chaine)))
    if len(f.chaine) > 1 and f.chaine[-1] in COMMENT:
        return f"{fait} {COMMENT[f.chaine[-1]]}"
    prep = "sur" if f.hote == "ecrire" else "dans" if f.sorte == "vase" and f.hote not in _DANS else "avec"
    return f"{fait} {prep} {un}"


def _effet_facon(f: Facon, mat) -> str:
    noms, meme = _moyen(f, mat)
    par = [_phrase_facon(f, x, mat) for x in noms]
    if meme:  # la meme chose, en mieux : ce qui est neuf
        if f.quoi in MOTS and f.quoi in f.chaine and f.quoi not in f.avant:
            return _premiere(f"{par[-1]} ; et maintenant, {_on(_dit(MOTS[f.quoi].on, 'm', mat, f.chaine))}", *par)
        return _premiere(par[-1] + " : moins de peine", *par)
    if not f.avant or f.hote == "rouler" and f.sorte == "tour":
        return _premiere(*par)
    if len(f.avant) == 1:
        avant = "au lieu " + MOTS_SOURCES[f.avant[0]][3]
    elif f.avant[-1] in COMMENT:
        avant = "et non plus " + COMMENT[f.avant[-1]]
    else:
        avant = _au_lieu(*_chose(f.avant, mat))
    return _premiere(*(f"{x}, {avant}" for x in par), *par)


def _effet_technique(t: Technique, mat) -> str:
    ch, sorte = t.chaine, rend(t.chaine)
    fait, pour = MOTS_USAGES[t.usage][:2]
    b = ch[-1]

    def dire(l):
        return _on(_dit(MOTS[l].on, "m", mat, ch))
    if t.d_ou == "moins" and t.quoi in MOTS and t.quoi not in ch and GESTES[t.quoi].rend == sorte:
        return _premiere(f"Pour {pour}, {dire(b)}, sans {_dit(MOTS[t.quoi].inf, 'm', mat, ch)} : moins de peine", f"Pour {pour}, {dire(b)}, avec moins de peine")
    # La phrase dit la meme chose que le nom : le geste neuf s'il s'entend dans le nom, sinon le plus remarquable.
    ordre = [l for l in _ordre(t) if l not in ("semer", "suivre") or len(ch) == 3]
    memes = {sorte, "bete"} if sorte == "vivres" or b == "bater" else {sorte}
    parle = [l for l in ordre if GESTES[l].rend in memes or GESTES[l].rend != "bete" and _complements(t.usage, ch, l)]
    phrases = []
    for a in parle + [l for l in ordre if l not in parle and GESTES[l].rend in GESTES[b].prend]:
        suite = PUIS.get(b) if GESTES[a].rend in GESTES[b].prend and a != "monter" else None
        lien = "et" if sorte == "pousse" else "puis"
        phrases.append(f"Pour {pour}, {dire(a)}{' ' if lien == 'et' else ', '}{lien} {_on(suite) if suite else dire(b)}")
    return _premiere(*phrases, f"Pour {pour}, {dire(b)}", _haut(dire(b)))


# Une generation : ce qu'elle a de plus. Le deuxieme jeu de mots sert aux choses qui ne se portent pas (un semis, une loi).
_TRAITS = {
    "puissant": (("plus fort", "plus forte"), ("plus fort", "plus forte"), "On en tire plus qu'avant."),
    "leger": (("plus léger", "plus légère"), ("plus rapide", "plus rapide"), "On va plus vite, surtout quand on se déplace."),
    "simple": (("plus simple", "plus simple"), ("plus simple", "plus simple"), "Il faut moins de monde pour le faire."),
    "precis": (("plus soigné", "plus soignée"), ("plus soigné", "plus soignée"), "Ce soin ouvre la porte à d'autres inventions."),
}
_NE_SE_PORTE_PAS = {"accord", "signe", "bete", "pousse", "vivres", "chaud", "flot", "force"}


_AU_FEMININ = {"semer", "arroser", "ecrire", "imprimer"}  # l'article ne le dit pas, et la chose qu'ils donnent est au masculin


def generation(x: Generation) -> str:
    """« L'arc plus fort, 3e génération »."""
    mot = MOTS[x.geste]
    fem = mot.savoir.startswith("la ") or x.geste in _AU_FEMININ or mot.savoir.startswith("l'") and mot.genre[:1] in "fF"
    adj = _TRAITS[x.trait][rend((x.geste,)) in _NE_SE_PORTE_PAS][fem]
    if mot.savoir.startswith("les "):
        adj += "s"
    return f"{_haut(mot.savoir)} {adj}, {x.gen}e génération"


def effet(x, matieres=None) -> str:
    """Une phrase : ce que les gens font autrement."""
    if getattr(x, "dit", ""):
        return x.dit
    if isinstance(x, Generation):
        return _TRAITS[x.trait][2].rstrip(".")
    if isinstance(x, Specialite):
        m = x.geste.split("+")
        a, b = (_on(_dit(MOTS[l].on, "m", matieres, (l,))) for l in (m[-2], m[-1]))
        return f"Des gens ne vivent plus que de cela : {a}, puis {b}"
    x = _ouvre(x)
    return _effet_facon(x, matieres) if isinstance(x, Facon) else _effet_technique(x, matieres)


def _maitres(savoir: str) -> str:
    """« le labour » : « du labour »."""
    for a, b in (("le ", "du "), ("les ", "des ")):
        if savoir.startswith(a):
            return b + savoir[len(a):]
    return "de " + savoir


def specialite(x) -> str:
    """« Les maîtres du labour et du fumier » : le nom d'un geste neuf dit d'ou il vient."""
    m = (x if isinstance(x, str) else x.geste).split("+")
    return f"Les maîtres {_maitres(MOTS[m[0]].savoir)} et {_maitres(MOTS[m[-1]].savoir)}"


def geste(l: str) -> str:
    """Le savoir-faire, avec son article : « le labour »."""
    return specialite(l).replace("Les m", "les m") if "+" in l else MOTS[l].savoir


def grandeur(g: str) -> str:
    return MOTS_GRANDEURS[g]
