"""LES NOMS : dire en bon francais ce que le moteur invente (inventer.py), pour que le joueur comprenne du premier coup.

Une technique est une suite de gestes. Le DERNIER geste donne le mot principal, selon l'usage (TETES) : « Impot commun » pour s'accorder,
« Offrande due » pour croire. Le geste le plus remarquable avant lui donne le complement (PLUS). Une facon dit la chose ou le travail de sa place
(PLACES), et ce que le moyen y ajoute (« Labour aux bœufs », « Forge en briques ») ; sa phrase finit par ce que cela sert (_sert_a).

UN GESTE NEUF dans gestes.py = une ligne dans MOTS, et c'est tout (l'assert le reclame). Un mot plus juste pour un usage : TETES. Un complement
plus joli selon la chose nommee : PLUS. Fonctions pures, sans hasard ; module de simulation : jamais pygame.
"""
from __future__ import annotations

from copy import copy
from functools import lru_cache
from itertools import count
from typing import NamedTuple

from src.kora.gestes import APRES, GESTES, GRANDEURS, PAS_AU_BOUT, SOURCES, USAGES
from src.kora.inventer import Facon, Generation, Specialite, Technique, pieces, plat, rend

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
    "balancier": _M("le balancier", "pirogues à balancier", "fp", "balancier", "met un flotteur à côté de la pirogue", "faire le balancier"),
    "collet": _M("le collet", "collets", "mp", "collet", "tend des collets", "tendre des collets"),
    "trappe": _M("la trappe", "trappes", "fp", "trappe", "creuse une trappe sur la piste", "creuser la trappe"),
    "hamecon": _M("l'hameçon", "lignes à hameçon", "fp", "hameçon", "pêche à la ligne avec un hameçon", "faire l'hameçon"),
    "nasse": _M("la nasse", "nasses", "fp", "nasse", "pose des nasses dans l'eau", "faire les nasses"),
    "claies": _M("le barrage à poissons", "barrages à poissons", "mp", "barrage", "retient le poisson derrière un barrage", "faire le barrage"),
    "appater": _M("l'appât", "appâts", "mp", "appât", "met un appât", "mettre un appât"),
    "vivier": _M("le vivier", "viviers", "mp", "vivier", "garde le poisson vivant dans un vivier", "garder le poisson vivant"),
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
    "pilotis": _M("les pilotis", "maisons sur pilotis", "fp", "pilotis", "bâtit au-dessus de l'eau", "bâtir sur pilotis"),
    "briques": _M("la brique", "murs de briques", "mp", "briques", "moule des briques", "faire des briques"),
    "ajuster": _M("la pierre ajustée", "murs ajustés", "mp", "pierre ajustée", "ajuste les pierres entre elles", "ajuster les pierres"),
    "vouter": _M("la voûte", "voûtes", "fp", "voûte", "ferme le toit par une voûte", "bâtir la voûte"),
    "reciter": _M("le récit appris par cœur", "récits par cœur", "mp", "récit", "répète les récits mot pour mot", "répéter les récits"),
    "marquer": _M("la marque gravée", "marques gravées", "fp", "marques", "grave des marques", "graver des marques"),
    "peindre": _M("la peinture", "peintures", "fp", "peinture", "peint des images", "peindre"),
    "cordelettes": _M("la corde à nœuds", "cordes à nœuds", "fp", "nœuds", "compte sur une corde à nœuds", "nouer les comptes"),
    "feux": _M("le signal de fumée", "signaux de fumée", "mp", "signaux", "se parle de loin par la fumée", "faire des signaux"),
    "guetter_ciel": _M("la lecture du ciel", "lecture du ciel", "f", "lecture du ciel", "suit les astres", "suivre les astres"),
    "lire_eau": _M("la lecture des courants", "lecture des courants", "f", "courants", "suit les vents et les courants", "suivre les courants"),
    "enfiler": _M("le collier de coquillages", "colliers de coquillages", "mp", "coquillages", "enfile des coquillages", "enfiler des coquillages"),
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
    # « Un impôt dans une tribu de 235 personnes » (le septieme joueur neuf) : la part que chacun donne, a tout age.
    "part_due": _M("la part commune", "part commune", "f", "part commune", "chacun donne sa part", "mettre une part en commun"),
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
    "memoire": "la mémoire des anciens", "nombre": "l'art d'agir à beaucoup",
}
assert not set(GRANDEURS) - set(MOTS_GRANDEURS)
# CE QUI LES FAIT MONTER, en une phrase (le joueur neuf : « la precision des mains, la memoire du peuple : rien ne dit comment les faire avancer »).
MONTE = {
    "chaud": "Il y faut de meilleurs feux : un four, un soufflet, du charbon de bois.",
    "fin": "Il y faut des mains plus précises : filer, tisser, polir, coudre.",
    "fort": "Il y faut plus que la force des bras : un levier, des bêtes, un moulin.",
    "dur": "Il y faut des outils plus durs : la pierre polie, puis le métal.",
    "memoire": "Il y faut mieux garder ce que l'on sait : des comptes, des marques, des signes écrits.",
    "nombre": "Il y faut savoir agir à beaucoup : un chef, un conseil, une corvée, une part commune.",
}
# POURQUOI CE GESTE LA DEMANDE (« le cuir demande de la mémoire ? », le septieme joueur neuf).
IL_Y_FAUT = {
    "chaud": "Il y faut un feu plus chaud.", "fin": "Il y faut des mains plus précises.", "fort": "Il y faut plus que la force des bras.", "dur": "Il y faut des outils plus durs.",
    "memoire": "C'est une longue suite de gestes à retenir.", "nombre": "Il faut s'y mettre à beaucoup.",
}
assert not set(GRANDEURS) - (set(MONTE) & set(IL_Y_FAUT))

# LE MOT PRINCIPAL, selon l'usage : {usage: {dernier geste: (genre, nom, nom plus court...)}}. Rien ici : le mot de MOTS et celui de l'usage.
TETES = {
    "chasser": {
        "tresser": ("m", "Piège à corde"), "nouer": ("m", "Filet de chasse"), "filer": ("m", "Piège à fil {laine}", "Piège à fil"), 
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
        "tresser": ("f", "Cape d'herbes tressées"), "filer": ("m", "Habit de fil {laine}"),
    },
    "batir": {
        "pilotis": ("f", "Maison sur pilotis"), "pieux": ("f", "Hutte de pieux"), "fosse": ("f", "Maison creusée"), "terre_crue": ("f", "Maison de terre"), "dresser": ("f", "Cabane de pierre"),
        "charpente": ("f", "Maison de bois"), "briques": ("f", "Maison de briques"), "ajuster": ("f", "Maison de pierre"), "vouter": ("f", "Maison à voûte"),
    },
    "porter": {
        "suivre": ("f", "Marche avec les troupeaux"), "portance": ("f", "Machine volante"),
    },
    "frapper": {"contrepoids": ("f", "Catapulte"), "brandon": ("fp", "Torches lancées")},
    "proteger": {
        "pilotis": ("m", "Refuge sur pilotis"), "pieux": ("f", "Palissade"), "fosse": ("m", "Fossé de défense"), "terre_crue": ("m", "Mur de terre"), "dresser": ("m", "Mur de pierre"),
        "charpente": ("m", "Rempart de bois"), "briques": ("m", "Rempart de briques"), "ajuster": ("m", "Rempart de pierre"), "vouter": ("m", "Fort à voûtes"),
        "jurer": ("m", "Serment de défense"), "chanter": ("mp", "Chants de garde"), "festoyer": ("m", "Festin des gardes"), "donner_betes": ("fp", "Bêtes données aux gardes"),
        "rassembler": ("f", "Place où l'on se replie", "Place de repli"), "garder_feu": ("m", "Feu de garde"), "ranger": ("f", "Garde par groupes"), "part_due": ("f", "Garde obligatoire"),
        "peser": ("mp", "Gardes payés en métal"), "tirer_sort": ("f", "Garde à tour de rôle"), "loi": ("f", "Loi de défense"),
        "adopter": ("mp", "Gardes venus d'ailleurs", "Gardes d'ailleurs"), "juger": ("f", "Paix jugée par les anciens", "Paix des anciens"), "heriter": ("fp", "Familles de gardes"), "sacrer": ("f", "Garde sacrée"), "confrerie": ("f", "Confrérie de gardes"),
        "solder": ("mp", "Gardes nourris par tous", "Gardes nourris"), "voter": ("f", "Garde voulue par tous", "Garde votée"),
    },
    "echanger": {
        "jurer": ("m", "Troc sur parole"), "chanter": ("m", "Troc avec chants"), "festoyer": ("m", "Festin d'échange"), "donner_betes": ("mp", "Échange de bêtes"),
        "rassembler": ("f", "Place du marché"), "garder_feu": ("m", "Feu des échanges"), "ranger": ("mp", "Marchands par groupes", "Marchands groupés"), "part_due": ("f", "Caisse des marchands"),
        "peser": ("m", "Paiement en métal pesé"), "tirer_sort": ("mp", "Échanges à tour de rôle"), "loi": ("f", "Loi des échanges"),
        "adopter": ("mp", "Parents chez les voisins", "Parents adoptés"), "juger": ("mp", "Juges des échanges"), "heriter": ("fp", "Familles de marchands"), "sacrer": ("mp", "Échanges sacrés"),
        "confrerie": ("f", "Confrérie de marchands"), "solder": ("mp", "Marchands du chef"), "voter": ("mp", "Prix fixés ensemble"),
        "reciter": ("mp", "Messages par cœur"), "marquer": ("fp", "Marques de marchand"), "peindre": ("fp", "Enseignes peintes"), "cordelettes": ("fp", "Dettes en nœuds"),
        "enfiler": ("m", "Paiement en coquillages"), "guetter_ciel": ("fp", "Foires à date fixe"), "compter": ("mp", "Comptes de marchand"), "sceller": ("m", "Sceau de marchand"),
        "ecrire": ("mp", "Contrats écrits"), "mesurer": ("fp", "Mesures de marchand"), "imprimer": ("mp", "Billets imprimés"),
        "fil_parlant": ("m", "Téléphone de marchand"), "lentille": ("f", "Longue-vue de marchand"), "calculer": ("m", "Calcul des prix à la machine"),
    },
    "retenir": {
        "reciter": ("mp", "Récits par cœur"), "marquer": ("fp", "Marques gravées"), "peindre": ("mp", "Récits peints"), "cordelettes": ("fp", "Cordes à nœuds"),
        "enfiler": ("mp", "Colliers de mémoire"), "lire_eau": ("f", "Lecture des courants", "Lecture de l'eau"), "guetter_ciel": ("f", "Lecture du ciel"), "feux": ("mp", "Signaux de fumée"), "compter": ("mp", "Comptes du peuple", "Comptes"), "sceller": ("mp", "Sceaux sur les jarres"),
        "ecrire": ("f", "Écriture"), "mesurer": ("fp", "Mesures communes à tous", "Mesures"), "imprimer": ("mp", "Livres imprimés"), "fil_parlant": ("m", "Téléphone"), "lentille": ("f", "Longue-vue"), "calculer": ("f", "Machine à calculer"),
    },
    "accorder": {
        "jurer": ("m", "Serment"), "chanter": ("mp", "Chants de l'assemblée"), "festoyer": ("m", "Festin commun"), "donner_betes": ("mp", "Dons de bêtes"),
        "rassembler": ("f", "Place de l'assemblée", "Place de réunion"), "garder_feu": ("m", "Feu commun"), "ranger": ("mp", "Chefs de groupe"), "part_due": ("f", "Part commune"),
        "peser": ("fp", "Amendes en métal pesé"), "tirer_sort": ("mp", "Chefs à tour de rôle"), "loi": ("f", "Loi pour tous"),
        "adopter": ("mp", "Étrangers adoptés"), "juger": ("m", "Conseil des anciens"), "heriter": ("f", "Lignée de chefs"), "sacrer": ("m", "Chef sacré"), "confrerie": ("fp", "Confréries de métier", "Confréries"),
        "solder": ("mp", "Serviteurs du chef"), "voter": ("f", "Assemblée de tous"),
    },
    "croire": {
        "jurer": ("m", "Serment sacré"), "chanter": ("mp", "Chants sacrés"), "festoyer": ("m", "Festin sacré"), "donner_betes": ("f", "Offrande de bêtes"),
        "rassembler": ("f", "Place de prière"), "garder_feu": ("m", "Feu sacré"), "ranger": ("m", "Chef des prêtres"), "part_due": ("f", "Offrande obligatoire", "Offrande due"),
        "peser": ("f", "Offrande de métal pesé"), "tirer_sort": ("mp", "Prêtres à tour de rôle"), "loi": ("f", "Loi sacrée"),
        "adopter": ("m", "Culte ouvert à l'étranger", "Culte ouvert"), "juger": ("m", "Jugement sacré"), "heriter": ("f", "Lignée de prêtres"), "sacrer": ("m", "Grand prêtre"), "confrerie": ("f", "Confrérie de prière"),
        "solder": ("mp", "Prêtres nourris par tous", "Prêtres nourris"), "voter": ("fp", "Fêtes voulues par tous", "Fêtes votées"),
        "enfiler": ("mp", "Colliers sacrés"), "pilotis": ("m", "Sanctuaire sur pilotis"), "pieux": ("m", "Enclos sacré de pieux", "Enclos sacré"), "fosse": ("m", "Fossé sacré"), "terre_crue": ("m", "Autel de terre"), "dresser": ("fp", "Pierres sacrées"),
        "charpente": ("m", "Temple de bois"), "briques": ("m", "Temple de briques"), "ajuster": ("m", "Temple de pierre"), "vouter": ("m", "Temple à voûte"),
        "reciter": ("fp", "Prières par cœur"), "marquer": ("mp", "Signes sacrés gravés"), "peindre": ("fp", "Peintures sacrées"), "cordelettes": ("fp", "Cordes à prières"),
        "guetter_ciel": ("f", "Prière aux astres"), "compter": ("m", "Compte des jours sacrés"), "sceller": ("fp", "Jarres sacrées scellées"),
        "ecrire": ("mp", "Livres sacrés"), "mesurer": ("fp", "Heures de prière mesurées"), "imprimer": ("mp", "Livres sacrés imprimés"), "fil_parlant": ("fp", "Prières au téléphone"),
        "lentille": ("fp", "Astres vus à la lentille"), "calculer": ("fp", "Fêtes calculées à la machine"),
    },
}
assert all(u in USAGES and not set(x) - set(GESTES) for u, x in TETES.items())

# LE COMPLEMENT, selon la sorte de chose que l'on nomme : {sorte: {geste: du plus long au plus court}}. Seuls ces gestes parlent d'eux-memes ;
# les autres se taisent (« Conseil des anciens et levier », « Bouillie de grain, serviteurs » : le joueur neuf, 2026-12-29). « = » : un nom entier.
_PEINE = {"lever": ("bâti{e}{s} au levier", "au levier"), "atteler": ("bâti{e}{s} avec des {troupeau}", "et attelages"), "corvee": ("bâti{e}{s} à plusieurs", "bâti{e}{s} ensemble", "à plusieurs"), "treuil": ("bâti{e}{s} au treuil", "au treuil"),
          "vapeur": (", grue à vapeur", "à la vapeur"), "moteur": (", grue à moteur", "au moteur"), "regler_seul": (", grue mécanique", "à la machine")}
PLUS = {
    "pousse": {
        "bruler_champ": ("sur brûlis",), "labourer": ("et labouré",), "arroser": ("et irrigué",), "fumer_terre": ("au fumier", "et fumier"), "trier": ("et grain choisi",), "reposer": (", puis repos",),
        "bon_jour": ("semé au bon jour", "et calendrier"), "planter": ("et verger",),
    },
    "accord": {
        "loi": ("selon la loi", "et loi"), "part_due": ("avec part commune", "et part commune"), "ranger": ("et chefs de groupe", "avec des chefs", "et seconds"), "tirer_sort": ("à tour de rôle",), "jurer": ("sous serment", "et serment"),
        "chanter": ("avec chants", "et chants"), "festoyer": ("avec festin", "et festin"), "donner_betes": ("et don de bêtes", "et dons"), "rassembler": ("sur la place",),
        "garder_feu": ("autour du feu",), "peser": ("et métal pesé",), "adopter": ("avec des étrangers", "et étrangers"), "juger": ("et conseil d'anciens", "et conseil"), "heriter": ("et charges héritées", "et lignée"),
        "sacrer": ("au nom du ciel",), "confrerie": ("et confréries",), "solder": ("et serviteurs",), "voter": ("et assemblée",),
    },
    "ouvrage": {
        **_PEINE, "pilotis": ("sur pilotis",), "pieux": ("sur pieux",), "terre_crue": ("et de terre",), "dresser": ("et de pierre",), "briques": ("et de briques",), "charpente": ("et de bois",),
    },
    "vivres": {  # le grenier : comment il est bati ; les vivres : au-dessus de quoi ils sechent
        "pilotis": ("sur pilotis",), "pieux": ("sur pieux",), "terre_crue": ("de terre",), "dresser": ("de pierre",), "charpente": ("de bois",), "briques": ("de briques",), "ajuster": ("de pierre taillée",),
        "vouter": ("à voûte",), "tente": ("sous la tente",), "four": ("au four",), "charbon": ("au charbon de bois", "au charbon"),
    },
    "siege": {"vapeur": ("à vapeur",), "moteur": ("à moteur",), "lever": ("à levier",), "atteler": ("tirée par des {troupeau}",), "corvee": ("tirée à plusieurs",), "treuil": ("à treuil",)},
    "signe": {
        "reciter": ("appris{e} par cœur",), "marquer": ("gravé{e}{s}",), "peindre": ("peint{e}{s}",), "cordelettes": ("à la corde à nœuds", "en nœuds"), "guetter_ciel": ("des astres",), "lire_eau": ("et des courants",), "enfiler": ("en coquillages",),
        "sceller": ("sous sceau",), "compter": ("et comptes",), "mesurer": ("et mesures",), "ecrire": ("écrit{e}{s}",), "imprimer": ("imprimé{e}{s}",),
    },
    "bete": {"apprivoiser": ("apprivoisé{e}{s}",), "parquer": ("en enclos",), "affourager": ("nourri{e}{s} au foin", "et foin"), "choisir": ("de race",)},
    "piege": {"appater": ("avec appât",)},
    "nage": {"balancier": ("à balancier",), "vapeur": ("à vapeur",), "moteur": ("à moteur",), "ramer": ("à rames",), "greer": ("à voile",), "gouverner": ("à gouvernail",), "border": ("de planches",)},
    "charroi": {"aplanir": ("sur route",), "choisir": ("de race",)},
}
# Le meme geste, dit autrement apres un autre : {(dernier geste, geste)} ; () : cela va de soi, ou ne veut rien dire la.
PLUS_APRES = {
    ("reposer", "labourer"): ("=Champ labouré, puis au repos",), ("reposer", "arroser"): ("=Champ irrigué, puis au repos",), ("reposer", "fumer_terre"): ("=Champ au fumier, puis au repos",), ("reposer", "bruler_champ"): ("=Champ sur brûlis, puis repos",),
    ("reposer", "trier"): ("=Grain choisi, champ au repos",), ("reposer", "bon_jour"): ("=Semis au bon jour, puis repos",), ("reposer", "planter"): ("=Verger et champ au repos",),
    ("bon_jour", "labourer"): ("après labour",), ("semer", "bon_jour"): ("=Champ semé au bon jour",), **{(a, "fumer_terre"): ("et fumier",) for a in ("bon_jour", "labourer", "bruler_champ")}, ("bon_jour", "arroser"): ("irrigué",), ("bon_jour", "trier"): (", grain choisi",), ("bon_jour", "reposer"): ("après repos",),
    ("planter", "labourer"): ("labouré",), ("planter", "arroser"): ("irrigué",), ("planter", "bon_jour"): ("planté au bon jour",), ("planter", "reposer"): ("et champ au repos",),
    ("labourer", "arroser"): ("et irrigation",), ("labourer", "bon_jour"): ("et calendrier",), ("labourer", "reposer"): ("et repos",), ("trier", "labourer"): ("=Champ labouré, grain choisi",), ("trier", "arroser"): ("=Champ irrigué, grain choisi",),
    ("parquer", "affourager"): ("=Enclos et foin pour {troupeau}",), ("affourager", "parquer"): ("=Enclos et foin pour {troupeau}",), ("monter", "parquer"): ("et enclos",), ("monter", "affourager"): ("et foin",), ("monter", "apprivoiser"): (), ("parquer", "apprivoiser"): (), ("affourager", "apprivoiser"): (),
    ("vouter", "ajuster"): ("de pierre",), ("vouter", "dresser"): ("de pierre",), ("vouter", "briques"): ("de briques",), ("vouter", "terre_crue"): ("de terre",), ("vouter", "charpente"): (),
    ("vouter", "pieux"): (), ("pilotis", "pieux"): (), ("pilotis", "charpente"): ("de bois",), ("rail", "aplanir"): (), ("ajuster", "dresser"): (), ("fosse", "lever"): ("au levier",), ("fosse", "atteler"): ("et attelages",), ("fosse", "corvee"): ("à plusieurs",), ("fosse", "treuil"): ("au treuil",),
    **{(a, b): (f", murs {x}", f", mur {x}", "et murs") for a in ("pieux", "fosse", "tente") for b, x in (("terre_crue", "de terre"), ("dresser", "de pierre"), ("charpente", "de bois"), ("briques", "de briques"))},
    ("rassembler", "dresser"): ("en pierre",), ("rassembler", "ajuster"): ("en pierre",), ("rassembler", "briques"): ("en briques",), ("rassembler", "terre_crue"): ("en terre",),
    ("rassembler", "charpente"): ("couverte",), ("rassembler", "vouter"): ("sous voûte",), ("rassembler", "tente"): ("sous la tente",), ("rassembler", "pieux"): ("entre des pieux",),
    ("compter", "reciter"): ("appris par cœur", "par cœur"), ("compter", "guetter_ciel"): ("=Compte des astres",), ("mesurer", "reciter"): ("apprises par cœur", "par cœur"), ("calculer", "guetter_ciel"): ("les astres",), **{(a, b): () for a in ("ecrire", "imprimer", "calculer") for b in ("marquer", "cordelettes", "sceller", "ecrire", "reciter")},
    ("calculer", "peindre"): (), ("calculer", "compter"): (), ("calculer", "imprimer"): (), ("calculer", "mesurer"): (), ("ecrire", "peindre"): ("et images",), ("imprimer", "peindre"): ("et images",), ("imprimer", "guetter_ciel"): ("sur les astres",),
}
# Le meme geste, dit autrement dans un usage.
PLUS_USAGE = {
    ("croire", "part_due"): ("avec offrande", "et offrande"), ("echanger", "part_due"): ("avec caisse commune", "et caisse"), ("echanger", "guetter_ciel"): (), ("proteger", "fosse"): ("et fossé",), ("batir", "fosse"): ("à cave",),
    ("porter", "apprivoiser"): (), ("porter", "parquer"): (), ("porter", "affourager"): ("et foin",), ("croire", "peser"): ("et métal offert",), ("croire", "guetter_ciel"): ("sur les astres",),
}
_BREF_ICI = {("croire", "part_due"): "offrande", ("echanger", "part_due"): "taxe", ("proteger", "part_due"): "garde due", ("cultiver", "arroser"): "arrosage", ("cultiver", "planter"): "verger", ("retenir", "imprimer"): "livres"}
# CE QUE L'ON FAIT TOUS ENSEMBLE : deux remparts pareils ne different que par les gens qui les font (« Rempart de bois des confréries »).
_OUVRIERS = {"sacrer": ("du chef sacré",), "confrerie": ("des confréries",), "voter": ("voulu{e}{s} par tous",), "tirer_sort": ("à tour de rôle",), "juger": ("des anciens",), "heriter": ("des grandes familles", "des familles")}
# CE QUI NE SE DISTINGUE PLUS PAR UN MOT : un rang, avec le mot de la chose (« Harpon de silex, 2e modele »).
_RANG = {"piege": "modèle", "engranger": "modèle", "accord": "manière", "signe": "manière", "bete": "méthode", "pousse": "méthode", "vivres": "recette"}
_ATTEND = set("de du des à au aux en et sur par pour la le les chez un une avec sans puis tour bâti bâtie bâtis bâties nourris nourries tiré tirée semé planté".split())

# CE QUI FAIT UN NOM : plus c'est haut, plus vite on le dit. Rien ici : le plus haut seuil que veut le geste.
REMARQUE = {
    "labourer": 3.0, "arroser": 3.4, "fumer_terre": 1.6, "bruler_champ": 2.4, "trier": 1.2, "reposer": 2.0, "bon_jour": 1.8, "planter": 3.0, "semer": 0.0,
    "suivre": 0.0, "apprivoiser": 1.0, "parquer": 1.4, "affourager": 1.2, "choisir": 2.0, "monter": 3.0,
    "jurer": 0.8, "chanter": 0.8, "festoyer": 2.0, "donner_betes": 1.2, "rassembler": 1.6, "garder_feu": 1.8, "ranger": 1.5, "part_due": 1.8, "tirer_sort": 1.7,
    "adopter": 1.6, "juger": 1.8, "heriter": 1.9, "sacrer": 2.2, "confrerie": 2.0, "solder": 2.2, "voter": 2.3,
    "corvee": 1.6, "atteler": 2.4, "treuil": 2.6, "lever": 1.0, "pilotis": 2.0, "balancier": 1.8, "pieux": 1.2, "fosse": 1.0, "dresser": 1.4, "tente": 0.6, "terre_crue": 1.2,
    "reciter": 1.4, "marquer": 1.6, "peindre": 1.6, "cordelettes": 1.6, "guetter_ciel": 1.8, "feux": 1.5,
}
NEUF = 2.5  # ce que gagne le geste qui est neuf dans cette technique : c'est lui qui la separe de sa mere

BETES = {"bœufs": ("bœufs", "mp", "de vache"), "chevaux": ("chevaux", "mp", "de jument"), "rennes": ("rennes", "mp", "de renne"), "chèvres": ("chèvres", "fp", "de chèvre"), "bêtes": ("bêtes", "fp", "")}

# ----------------------------------------------------------------------------------------------------------------------
# LES FACONS : une table par sorte, un gabarit par famille (2026-12-29 : « Paniers pour fondre le metal » ne disait pas ce que les gens font)
# ----------------------------------------------------------------------------------------------------------------------
# PLACES[sorte][hote] = (le nom, la phrase) : le lieu, l'objet ou le travail, et {x}, ce que le moyen y ajoute (DIRE). « | » dans le nom : le meme,
# plus court. {f} : {x} accorde au feminin ; {y} : « avec des lames polies » ; {b} : les betes d'ici. Un dernier geste qui se dit autrement a sa
# ligne : {geste: (le nom, la phrase), "": les autres}.
PLACES = {
    "piece": {
        "trappe": ("Trappes à pointes {de}", "Au fond de la trappe, on plante des pointes {de}"), "pilotis": ("Pilotis taillés {x}", "On taille les pilotis {y}"),
        "ecorcher": ("Peaux raclées {x}", "On racle les peaux {y}"), "evider": ("Coffres creusés {x}", "On creuse les coffres {y}"), "charbon": ("Bois coupé {x}", "On coupe le bois du charbon {y}"),
        "coudre": {"": ("Peaux cousues à l'aiguille {de}", "On coud les peaux avec une aiguille {de}")}, "tourner": ("Roues taillées {x}", "On taille les roues {y}"), "coque": ("Pirogue creusée {x}", "On creuse la pirogue {y}"),
        "border": ("Planches coupées {x}", "On coupe les planches du bateau {y}"), "rigole": ("Rigoles creusées {x}", "On creuse les rigoles {y}"), "bruler_champ": ("Forêt abattue {x}", "On abat les arbres {y} avant de les brûler"),
        "labourer": {"": ("Houe à {n}", "On ouvre la terre {y}"), "emmancher": ("Houe à manche", "On ouvre la terre avec une houe à manche")}, "pieux": ("Pieux taillés {x}", "On taille les pieux {y}"),
        "fosse": ("Fossé creusé {x}", "On creuse le fossé {y}"), "enfouir": ("Caves creusées {x}", "On creuse des caves pour les vivres {y}"), "charpente": ("Poutres taillées {x}", "On taille les poutres {y}"),
        "ajuster": ("Pierres taillées {x}", "On taille les pierres des murs {y}"), "marquer": ("Marques gravées {x}", "On grave les marques {y}"), "lentille": ("Verre taillé {x}", "On taille le verre {y}"),
        "pecher": {"": ("Poisson ouvert {x}", "On ouvre et on vide le poisson {y}"), "os_pointe": ("Harpons et hameçons d'os", "On prend le poisson avec des pointes d'os")},
        "elever": ("Fourrage coupé {x}", "On coupe l'herbe des bêtes {y}"), "accorder": ("Lames polies en cadeau", "On offre une belle lame polie pour sceller l'accord"),
    },
    "fil": {
        "emmancher": ("Manches liés {x}", "On lie la lame à son manche {y}"), "coudre": {"": ("Peaux cousues {x}", "On coud les peaux {y}"), "tresser": ("Peaux lacées à la corde", "On lace les peaux avec une corde fine")},
        "outre": {"": ("Outres cousues {x}", "On coud les outres {y}"), "tresser": ("Outres lacées à la corde", "On lace les outres avec une corde fine")},
        "secher": {"": ("Vivres pendus à des {n}", "On pend les vivres à des {n} pour les sécher"), "nouer": ("Vivres séchés sur des filets", "On étale les vivres sur des filets pour les sécher")},
        "atteler": ("Attelage en {c}", "On attelle les bêtes avec de la {c}"), "treuil": ("Treuil à {c}", "On enroule de la {c} sur le treuil"), "brandon": ("Torches liées {x}", "On lie les torches {y}"),
        "plier": ("Arcs à {c}", "On tend les arcs avec de la {c}"), "radeau": ("Radeau lié à la {c}", "On lie les troncs du radeau avec de la {c}"), "coracle": {"": ("Barque cousue {x}", "On coud les peaux de la barque {y}"), "tresser": ("Barque lacée à la corde", "On lace les peaux de la barque avec une corde fine")},
        "trainer": {"": ("Traîneau tiré à la {c}", "On tire le traîneau avec de la {c}"), "nouer": ("Charge du traîneau sous un filet", "On tient la charge du traîneau sous un filet")},
        "bater": {"": ("Sacoches liées à la {c}", "On attache les sacoches avec de la {c}"), "nouer": ("Charge des bêtes sous un filet", "On tient la charge des bêtes sous un filet")},
        "apprivoiser": {"": ("Jeunes bêtes tenues en laisse", "On garde les jeunes bêtes en laisse"), "tresser": ("Jeunes bêtes prises à la corde", "On attrape les jeunes bêtes à la corde"), "nouer": ("Jeunes bêtes prises au filet", "On attrape les jeunes bêtes au filet")},
        "hamecon": ("Hameçon au bout d'une {c}|Hameçon et sa ligne", "On attache l'hameçon au bout d'une {c}"), "nasse": ("Nasses liées à la {c}", "On lie les nasses avec de la {c}"),
        "claies": {"": ("Barrage lié à la {c}", "On lie le barrage à poissons avec de la {c}"), "nouer": ("Filets tendus sur le barrage", "On tend des filets en travers du barrage à poissons")},
        "balancier": ("Balancier lié à la {c}", "On lie le balancier à la pirogue avec de la {c}"), "enfiler": ("Coquillages sur une {c}|Coquillages enfilés", "On enfile les coquillages sur une {c}"),
        "pecher": {"": ("Lignes de pêche en {c}", "On pêche aussi à la ligne, avec de la {c}"), "nouer": ("Filets jetés dans l'eau", "On jette des filets, et l'on prend plus de poissons d'un coup")},
        "chasser": {"": ("Pièges en {c}", "On prend le gibier avec des pièges en {c}"), "nouer": ("Filets tendus pour le gibier", "On prend le gibier dans des filets")},
    },
    "metal": {
        "cercler": ("Cercles de tonneau {x}", "On serre les tonneaux dans des cercles {x}"), "engrener": ("Roues à dents {x}", "On fait les roues à dents {x}"), "vapeur": ("Chaudière {x}", "On fait la chaudière de la machine {x}"),
        "manivelle": ("Arbalète à manivelle {x}", "On fait la manivelle de l'arbalète {x}"), "border": ("Clous de bateau {x}", "On cloue les planches du bateau avec des clous {x}"), "rouler": ("Essieux {x}", "On met aux roues des essieux {x}"),
        "rail": ("Rails {x}", "On fait les rails {x}"), "monter": ("Étriers {x}", "On pose les pieds dans des étriers {x}"), "mesurer": ("Règles graduées {x}", "On mesure avec des règles {x}"),
        "imprimer": ("Lettres d'imprimerie {x}", "On imprime avec des lettres {x}"), "solder": ("Service payé {x}", "On paie ceux qui servent avec des objets {x}"), "ambre": ("Fil électrique {x}", "L'électricité passe dans un fil {x}"),
        "moteur": ("Moteur électrique {x}", "On fait les pièces du moteur électrique {x}"), "fil_parlant": ("Fil de téléphone {x}", "La voix passe dans un fil {x}"), "portance": ("Hélices {x} pour voler", "On fait les hélices de la machine volante {x}"),
        "froid": ("Machine à froid {x}", "On fait les tuyaux de la machine à froid {x}"), "cultiver": ("Outils des champs {x}", "On travaille les champs avec des outils {x}"), "vetir": ("Boucles d'habit {x}", "On ferme les habits avec des boucles {x}"),
        "batir": ("Clous de charpente {x}", "On cloue les maisons avec des clous {x}"), "frapper": ("Armes {x}", "On se bat avec des armes {x}"), "proteger": ("Casques {x}", "On se couvre la tête avec des casques {x}"),
        "echanger": ("Objets {x} à échanger", "On échange aussi des objets {x}"), "croire": ("Objets sacrés {x}", "On prie avec des objets sacrés {x}"),
    },
    "peau": {
        "souffler": ("Soufflet {x}", "Un soufflet {x} donne plus d'air au feu"), "atteler": ("Harnais {x}", "On attelle les bêtes avec un harnais {x}"), "bater": ("Sacoches {x}", "On charge les bêtes avec des sacoches {x}"), "monter": ("Selles {x}", "On monte à cheval sur une selle {x}"),
        "ecrire": ("Rouleaux {x} pour écrire", "On écrit sur des rouleaux {x}"), "vetir": ("Couvertures {x}", "On a chaud sous des couvertures {x}"), "frapper": ("Boucliers {x}", "On se bat derrière des boucliers {x}"), "proteger": ("Cuirasses {x}", "On se défend sous des cuirasses {x}"),
    },
    "toile": {
        "aile": ("Moulin à vent à ailes de {n}", "Le vent pousse des ailes de {n}"), "greer": ("Voile en {n}", "Le vent pousse une voile en {n}"), "ecrire": ("Rouleaux de {n} pour écrire", "On écrit sur des rouleaux de {n}"), "portance": ("Ailes de {n} pour voler", "On vole avec des ailes de {n}"),
        "echanger": ("{N} à échanger", "On échange aussi {un}"), "croire": ("Habits de prêtre en {n}", "Les prêtres prient dans des habits en {n}"),
    },
    "ouvrage": {
        "tisser": ("Atelier de toile {x}", "On tisse à l'abri, dans un atelier {x}"), "four": {"": ("Four {x}", "On bâtit le four {x}"), "fosse": ("Four creusé dans la terre", "On creuse le four dans la terre")},
        "secher": ("Séchoir {x}", "On sèche les vivres dans un séchoir {x}"), "pale": {"": ("Moulin à eau {x}", "On bâtit le moulin à eau {x}"), "pieux": ("Moulin à eau sur pieux", "On pose le moulin à eau sur des pieux")},
        "contrepoids": {"": ("Catapulte à cadre {x}", "On monte la catapulte sur un cadre {x}"), "pieux": ("Catapulte calée par des pieux", "On cale la catapulte avec des pieux")},
        "aplanir": {"": ("Routes pavées {x}", "On couvre la route {x}"), "pieux": ("Passerelles sur pieux", "On passe les marais sur des passerelles"), "fosse": ("Routes bordées de fossés", "L'eau de la route s'en va dans des fossés"),
                    "dresser": ("Routes pavées de pierre", "On couvre la route de pierres plates"), "briques": ("Routes pavées de briques", "On couvre la route de briques"), "charpente": ("Ponts de bois", "On passe les rivières sur des ponts de bois"),
                    "ajuster": ("Ponts de pierre", "On passe les rivières sur des ponts de pierre"), "vouter": ("Ponts à voûte", "On passe les rivières sur de grands ponts à voûte")},
        "barrer": {"": ("Digue {f}", "On bâtit la digue {f}"), "pieux": ("Digue de pieux", "On retient l'eau derrière des pieux serrés")},
        "parquer": {"": ("Enclos {x}", "On garde les bêtes dans un enclos {x}"), "pieux": ("Enclos de pieux", "On garde les bêtes derrière des pieux"), "fosse": ("Enclos bordé d'un fossé", "Un fossé empêche les bêtes de partir"), "vouter": ("Étable à voûte", "On garde les bêtes dans une étable à voûte")},
        "peindre": {"": ("Peintures sur murs {x}", "On peint sur des murs {x}"), "pieux": ("Poteaux peints", "On peint de grands poteaux de bois"), "tente": ("Tentes peintes", "On peint les peaux et la toile des tentes"), "vouter": ("Voûtes peintes", "On peint le dessous des voûtes")},
        "feux": {"": ("Signaux du haut d'un mur {x}|Signaux du haut d'un mur", "On fait la fumée du haut d'un mur, pour qu'on la voie de loin"), "pieux": ("Signaux du haut d'une palissade", "On fait la fumée du haut d'une palissade"),
                 "charpente": ("Signaux du haut d'une plate-forme", "On fait la fumée du haut d'une plate-forme de bois"), "vouter": ("Signaux du haut d'un toit voûté", "On fait la fumée du haut d'un toit en forme de voûte")},
        "guetter_ciel": {"": ("Observatoire {x}", "On regarde les astres du haut d'un observatoire {x}"), "pieux": ("Cercle de pieux face au ciel", "On suit les astres entre des pieux plantés en cercle"), "dresser": ("Pierres levées face au ciel", "On suit les astres entre de grandes pierres levées")},
        "garder_feu": {"": ("Abri du feu {x}", "Le feu ne s'éteint jamais, dans un abri {x}"), "tente": ("Feu gardé sous la tente", "Le feu ne s'éteint jamais, sous une tente")}, "sacrer": {"": ("Palais du chef {x}", "Le chef sacré reçoit dans un palais {x}"), "tente": ("Grande tente du chef", "Le chef sacré reçoit sous une grande tente")},
        "garder": {"": ("Réserve {f}", "On garde les vivres dans une réserve {f}"), "pieux": ("Réserve sur pieux", "On garde les vivres au-dessus du sol, sur des pieux")}, "porter": {"": ("Relais de voyage {x}", "On s'arrête en chemin dans un relais {x}"), "tente": ("Haltes sous la tente", "En chemin, on dort sous la tente")},
        "retenir": ("École {f}", "On enseigne dans une école {f}"), "accorder": {"": ("Salle d'assemblée {f}", "On se réunit dans une salle {f}"), "tente": ("Assemblée sous la tente", "On se réunit sous une grande tente")}, "croire": {"": ("Sanctuaire {x}", "On prie dans un sanctuaire {x}"), "tente": ("Tente de prière", "On prie sous une grande tente")},
    },
    "charroi": {
        "roche_noire": ("Roche noire amenée {x}", "On amène la roche noire au feu {x}"), "cultiver": ("Récolte rentrée {x}", "On rentre la récolte {x}"), "elever": ("Fourrage amené {x}", "On amène à manger aux bêtes {x}"), "batir": ("Matériaux amenés {x}", "On amène le bois et la pierre {x}"),
        "frapper": {"": ("Vivres de guerre {x}", "On porte les vivres de la guerre {x}"), "rouler": ("Chariots de guerre", "On va à la guerre en chariot"), "aplanir": ("Routes pour les guerriers", "Les guerriers marchent plus vite sur une route"), "rail": ("Guerriers amenés sur rails", "On amène les guerriers sur rails")},
        "echanger": {"": ("Marchandises portées {x}", "On porte les marchandises {x}"), "bater": ("Caravanes de {b}", "Des {b} portent les marchandises au loin"), "aplanir": ("Routes de marchands", "Les marchands vont et viennent sur des routes")},
    },
    "nage": {"nasse": ("Nasses posées au large {x}|Nasses posées au large", "On va poser les nasses loin de la rive, {x}"), "lire_eau": ("Courants appris {x}|Courants appris au large", "On apprend les courants loin de la rive, {x}"),
             "pecher": ("Pêche {x}", "On pêche loin de la rive, {x}"), "frapper": ("Guerriers {x}", "On va se battre sur l'eau, {x}"), "echanger": ("Marchands {x}", "On va échanger par l'eau, {x}")},
    "vase": {
        "fondre": ("Creusets {xp}", "On fond le métal dans un pot {x}, le creuset"), "mouler": ("Moules {xp}", "On coule le métal dans un moule {x}"), "verre": ("Creuset {x} pour le verre", "On fond le sable dans un pot {x}"),
        "tanner": ("Cuir tanné dans des {n}|Cuir tanné en {n}", "On trempe les peaux avec de l'écorce dans des {n}"), "teindre": ("Étoffe teinte dans des {n}|Étoffe teinte en {n}", "On teint les étoffes dans des {n}"),
        "saler": ("Vivres salés dans des {n}|Vivres salés en {n}", "On garde les vivres dans le sel, dans des {n}"), "enfouir": ("Vivres enterrés dans des {n}|Vivres enterrés en {n}", "On enterre les vivres dans des {n}"), "cailler": ("Fromage dans des {n}|Fromage en {n}", "On fait le fromage dans des {n}"),
        "bouillir": ("Cuisine au pot {x}", "On cuit les vivres dans un pot {x}"), "engranger": ("Grain gardé dans des {n}|Grain gardé en {n}", "On garde le grain dans des {n}"), "bater": ("{N} sur le dos des bêtes", "On charge les bêtes avec des {n}"),
        "monter_eau": {"": ("Eau montée dans des {n}|Eau montée en {n}", "On monte l'eau dans des {n}"), "evider": ("Eau montée au seau de bois", "On monte l'eau dans des seaux de bois")},
        "festoyer": {"": ("Festin servi en plats {xp}", "On sert le festin dans des plats {xp}"), "panier": ("Festin servi en paniers", "On sert le festin dans des paniers"), "outre": ("Boisson du festin en outres", "On apporte à boire au festin dans des outres"), "cercler": ("Boisson du festin en tonneaux", "On apporte à boire au festin dans des tonneaux")},
        "chasser": ("Cueillette dans des {n}|Cueillette en {n}", "On rapporte la cueillette dans des {n}"), "garder": ("Vivres dans des {n}|Vivres en {n}", "On garde les vivres dans des {n}"),
        "porter": ("Voyage avec des {n}", "On porte la charge dans des {n}"), "echanger": ("Marchandises en {n}|{N} à échanger", "On porte les marchandises dans des {n}"),
    },
    "force": {
        "marteler": {"": ("Métal martelé {x}", "On bat le métal {y}"), "lever": ("Marteau à levier", "On bat le métal avec un gros marteau à levier")}, "tremper": {"": ("Fer forgé {x}", "On forge le fer {y}"), "lever": ("Fer forgé au marteau à levier", "On forge le fer avec un gros marteau à levier")},
        "fouler": ("Laine foulée {x}", "On foule la laine {y} pour faire le feutre"), "moudre": {"": ("Grain moulu {x}", "On moud le grain {y}"), "lever": ("Grain pilé au levier", "On écrase le grain avec un pilon à levier"), "atteler": ("Meule tournée par des {b}", "Des {b} font tourner la meule à grain")},
        "souffler": {"": ("Soufflet poussé {x}", "On pousse le soufflet {y}"), "lever": ("Soufflet à levier", "On pousse le soufflet avec un levier")},
        "labourer": {"": ("Labour {x}", "On laboure la terre {y}"), "lever": ("Souches arrachées au levier", "On arrache les souches et les pierres du champ avec un levier"), "atteler": ("{B} attelé{es} à la charrue", "On laboure la terre avec des {b} attelé{es}"), "regler_seul": ("Charrue automatique", "Une machine laboure la terre toute seule")},
        "ajuster": ("Pierres déplacées {x}", "On met les pierres des murs en place {y}"), "batir": ("Poutres levées {x}", "On lève les poutres des maisons {y}"),
    },
    "tour": {
        "polir": {"": ("Lames polies {x}", "On polit les lames {y}"), "tourner": ("Lames polies à la meule", "On polit les lames sur une meule qui tourne")}, "aiguiser": {"": ("Métal aiguisé {x}", "On aiguise le métal {y}"), "tourner": ("Métal aiguisé à la meule", "On aiguise le métal sur une meule qui tourne")},
        "filer": {"": ("Fil fait {x}", "On file {y}"), "tourner": ("Fil fait au rouet", "On file avec un rouet : une roue tord le fil")}, "tisser": {"": ("Toile tissée {x}", "On tisse la toile {y}"), "tourner": ("Toile tissée au métier à roue", "On tisse sur un métier qu'une roue fait marcher")},
        "souffler": ("Soufflet {a}", "On fait marcher le soufflet {y}"), "treuil": ("Treuil {a}", "On enroule la corde du treuil {y}"), "imprimer": ("Presse {af}", "On fait marcher la presse {y}"),
        "monter_tour": {"": ("Pots tournés {x}", "On fait tourner les pots {y}"), "tourner": ("Tour du potier", "Le potier forme les jarres sur une roue qui tourne")}, "moudre": {"": ("Grain moulu {x}", "On moud le grain {y}"), "tourner": ("Meule à grain qui tourne", "On écrase le grain sous une meule qui tourne")},
        "rouler": {"": ("Chariot {a}", "On fait avancer le chariot {y}"), "tourner": ("Roues sous le chariot", "On met la charge sur des roues, au lieu de la traîner")}, "monter_eau": {"": ("Eau montée {x}", "On monte l'eau {y}"), "tourner": ("Roue pour monter l'eau", "Une roue monte les pots pleins d'eau")},
        "lentille": {"": ("Verre taillé {x}", "On taille le verre {y}"), "tourner": ("Verre taillé à la meule", "On taille le verre sur une meule qui tourne")},
    },
    "chaud": {
        "cuire": ("Jarres cuites {x}", "On cuit les jarres {x}"), "briques": {"": ("Briques cuites {x}", "On cuit les briques {x}"), "*soleil": ("Briques séchées au soleil", "On laisse sécher les briques au soleil")},
        "garder": {"": ("Vivres fumés {x}", "On fume les vivres {x}"), "*soleil": ("Vivres séchés au soleil", "On laisse sécher les vivres au soleil"), "four": ("Vivres séchés au four", "On sèche les vivres dans un four doux")},
        "vetir": {"": ("Foyer {x}", "On se chauffe {x}"), "four": ("Foyer fermé comme un four", "On se chauffe près d'un foyer fermé, qui garde la chaleur")}, "batir": {"": ("Maison chauffée {x}", "On chauffe la maison {x}"), "four": ("Maison chauffée par un four", "On chauffe la maison avec un four")},
        "croire": {"": ("Prières devant le feu", "On prie devant un grand feu"), "*soleil": ("Culte du soleil", "On prie le soleil à son lever"), "four": ("Offrandes cuites au four", "On cuit au four ce que l'on offre au ciel"), "charbon": ("Offrandes brûlées au charbon", "On brûle les offrandes sur du charbon de bois")},
    },
    "bete": {
        "chasser": {"": ("Chasse avec des chiens", "On chasse avec des chiens, qui suivent la trace du gibier"), "suivre": ("Chasse au bord des troupeaux", "On suit les troupeaux sauvages pour chasser de plus près"),
                    "choisir": ("Chasse avec des chiens de race", "On garde les meilleurs petits des chiens de chasse"), "monter": ("Chasse à cheval", "On poursuit le gibier à cheval")},
        "frapper": {"": ("Bêtes de guerre", "On emmène des bêtes à la guerre"), "monter": ("Cavalerie", "On se bat à cheval")},
        "croire": {"": ("Sacrifice de {b}", "On offre des {b} au ciel"), "suivre": ("Sacrifice de gibier", "On offre au ciel une part de la chasse"), "choisir": ("Sacrifice des plus belles bêtes", "On offre au ciel les plus belles bêtes"), "monter": ("Fêtes sacrées à cheval", "On va à cheval aux fêtes sacrées")},
        "fouler": {"": ("Laine foulée par les bêtes", "On fait marcher les bêtes sur la laine pour faire le feutre"), "monter": ("Feutre roulé derrière un cheval", "Un cavalier traîne le rouleau de laine jusqu'à ce qu'il durcisse")},
        "fumer_terre": {"": ("Champ engraissé par des {b}", "On laisse des {b} sur le champ : leur fumier nourrit la terre"), "parquer": ("Fumier de l'enclos mis aux champs", "On porte au champ le fumier de l'enclos")},
    },
    "piege": {
        "pecher": {"hamecon": ("Pêche à la ligne et à l'hameçon", "On pêche aussi à la ligne, avec un hameçon"), "nasse": ("Nasses laissées près de la rive", "On laisse des nasses dans l'eau : le poisson s'y prend seul"),
                   "claies": ("Barrage en travers de la rivière", "Un barrage retient le poisson dans le courant"), "appater": ("Appâts pour le poisson", "On attire le poisson avec des appâts")},
        "chasser": {"collet": ("Collets sur les pistes", "On tend des collets là où passe le petit gibier"), "trappe": ("Trappes sur les pistes", "On creuse des trappes là où passe le gros gibier"),
                    "appater": ("Appâts pour le gibier", "On attire le gibier avec des appâts")},
    },
    "vivres": {
        "appater": ("Appâts en {x}", "On attire les bêtes avec des appâts en {x}"),
        "part_due": ("Part commune payée en {x}", "Chacun paie sa part en {x}"), "solder": ("Service payé en {x}", "On paie ceux qui servent en {x}"),
        "adopter": ("Étranger nourri de {x}", "On accueille l'étranger et on le nourrit de {x}"), "confrerie": ("Confrères nourris de {x}", "La confrérie nourrit les siens de {x}"),
    },
    "pousse": {"affourager": {
        "": ("Bêtes nourries à la paille", "On donne aux bêtes la paille des champs"), "arroser": ("Foin du pré arrosé", "On donne aux bêtes le foin d'un pré que l'on arrose"), "fumer_terre": ("Foin du pré engraissé", "On donne aux bêtes le foin d'un pré nourri au fumier"),
        "reposer": ("Bêtes sur le champ au repos", "On laisse les bêtes manger l'herbe du champ au repos")}},
    "flot": {
        "pale": {"": ("Moulin à eau derrière une digue", "La digue garde l'eau qui pousse la roue du moulin"), "rigole": ("Moulin à eau au bout d'une rigole", "Une rigole mène l'eau jusqu'à la roue du moulin")},
        "arroser": {"": ("Champ irrigué par des rigoles", "Des rigoles mènent l'eau au champ"), "barrer": ("Champ irrigué grâce à une digue", "Une digue garde l'eau pour les champs"), "monter_eau": ("Champ arrosé au seau", "On monte l'eau au seau pour arroser le champ")},
        "proteger": {"": ("Douves derrière une digue", "Une digue garde les douves pleines d'eau"), "rigole": ("Douves remplies par une rigole", "Une rigole mène l'eau dans les douves")},
    },
    "elan": {"proteger": ("Défense aux {n}", "On se défend de loin avec des {n}")},
    "siege": {"frapper": ("Catapultes contre les murs", "On jette de gros rochers contre les murs de l'ennemi"), "proteger": ("Catapultes derrière les murs", "On jette de gros rochers sur ceux qui attaquent")},
    "lumiere": {
        "mesurer": ("Instruments de mesure en verre", "On mesure mieux à travers un verre"), "calculer": ("Machine à calculer à lampes", "La machine calcule avec des lampes de verre"), "capter": ("Panneaux solaires sous verre", "Une plaque de verre couvre le panneau solaire"),
        "batir": ("Fenêtres en verre", "On met du verre aux fenêtres"), "retenir": ("École aux fenêtres de verre", "On lit et on écrit à la lumière d'une fenêtre de verre"),
    },
    "ambre": {
        "calculer": {"": ("Machine à calculer électrique", "L'électricité fait marcher la machine à calculer"), "capter": ("Machine à calculer solaire", "Un panneau solaire fait marcher la machine à calculer")},
        "batir": {"": ("Maisons éclairées à l'électricité", "On éclaire les maisons à l'électricité"), "capter": ("Panneaux solaires sur les maisons", "Les maisons tirent leur électricité du soleil")},
        "retenir": {"": ("École éclairée à l'électricité", "On étudie le soir à la lumière électrique"), "capter": ("Panneaux solaires sur l'école", "L'école tire son électricité du soleil")},
        "croire": {"": ("Temple éclairé à l'électricité", "On prie à la lumière électrique"), "capter": ("Panneaux solaires sur le temple", "Le temple tire son électricité du soleil")},
    },
}
# CE QUE {x} DIT, par sorte et dernier geste ; « | » : le meme, plus court. Les autres sortes (la lame, le metal, le vase...) se lisent dans la chaine (_mots).
DIRE = {
    "force": {"*bras": "à bras", "lever": "au levier", "atteler": "par des {b}", "corvee": "à plusieurs", "treuil": "au treuil", "regler_seul": "par une machine"},
    "tour": {"tourner": "à la roue", "pale": "au moulin à eau", "aile": "au moulin à vent", "engrener": "avec un engrenage", "vapeur": "à la machine à vapeur|à la vapeur", "moteur": "au moteur électrique|au moteur"},
    "chaud": {"*feu": "au feu", "*soleil": "au soleil", "four": "au four", "charbon": "au charbon de bois", "souffler": "au feu du soufflet", "roche_noire": "à la roche noire"},
    "charroi": {"trainer": "en traîneau", "bater": "à dos de {b1}", "rouler": "en chariot", "aplanir": "par la route", "rail": "sur rails"},
    "ouvrage": {"pilotis": "sur pilotis", "pieux": "entouré{e} de pieux", "fosse": "entouré{e} d'un fossé", "terre_crue": "en terre", "tente": "sous la tente", "dresser": "en pierre", "charpente": "en bois", "briques": "en briques", "ajuster": "en pierre taillée", "vouter": "à voûte"},
    "vivres": {"secher": "vivres séchés", "saler": "vivres salés", "enfouir": "vivres de réserve|vivres gardés", "cailler": "fromage", "bouillir": "repas chauds", "moudre": "farine", "engranger": "grain", "froid": "vivres froids", "vivier": "poisson du vivier"},
    "peau": {"ecorcher": "de peau", "tanner": "de cuir"},
    "fil": {"tresser": "à la corde", "nouer": "au filet", "filer": "au fil {laine}"},
}
AVEC = {  # le meme, dans une phrase
    "lever": "avec un levier", "atteler": "avec des {b}", "treuil": "avec un treuil", "regler_seul": "avec une machine", "tourner": "avec une roue", "pale": "avec un moulin à eau", "aile": "avec un moulin à vent",
    "vapeur": "avec une machine à vapeur", "moteur": "avec un moteur électrique",
}
# Ce qui tourne pousse une chose, au lieu de la faire : {a} : « Soufflet poussé par un moulin à eau ».
POUSSE = {"tourner": "à roue", "pale": "poussé{e} par un moulin à eau", "aile": "poussé{e} par un moulin à vent", "engrener": "à engrenage", "vapeur": "à vapeur", "moteur": "à moteur"}
# UN TRAVAIL FAIT TOUS ENSEMBLE : (le travail, son genre, les gens, on ...), puis COMMENT ON S'ENTEND : « Garde à tour de rôle ».
ENSEMBLE = {
    "ramer": ("Équipage", "m", "de rameurs", "rame"), "aplanir": ("Travail des routes", "m", "chargées des routes", "fait les routes"), "barrer": ("Travail à la digue", "m", "chargées de la digue", "bâtit la digue"), "fosse": ("Travail au fossé", "m", "du fossé", "creuse le fossé"),
    "dresser": ("Levée des pierres", "f", "de bâtisseurs", "dresse les pierres"), "chasser": ("Grande chasse", "f", "de chasseurs", "chasse"), "cultiver": ("Travail des champs", "m", "de paysans", "cultive"), "elever": ("Garde des bêtes", "f", "de bergers", "garde les bêtes"),
    "frapper": ("Service de guerre", "m", "de guerriers", "va à la guerre"), "proteger": ("Garde", "f", "de gardes", "monte la garde"), "retenir": ("Enseignement", "m", "de conteurs", "enseigne"),
    "claies": ("Pêche au barrage", "f", "de pêcheurs", "pêche au barrage"), "vivier": ("Garde du vivier", "f", "chargées du vivier", "garde le vivier"),
}
ENTENTE = {
    "jurer": ("{T} sous serment", "après avoir prêté serment"), "chanter": ("{T} en chantant", "en chantant tous ensemble"), "festoyer": ("{T}, puis festin", ", puis vient un grand festin"), "donner_betes": ("{T} payé{e} en bêtes", ", et l'on reçoit des bêtes"),
    "rassembler": ("{T} en commun", "tous ensemble, après une réunion"), "garder_feu": ("{T} autour du feu", "autour d'un feu que l'on garde allumé"), "ranger": ("{T} par groupes", "par groupes, chacun avec son chef"), "part_due": ("{T} obligatoire", " : chacun doit sa part"),
    "peser": ("{T} payé{e} en métal", ", et l'on est payé en métal pesé"), "tirer_sort": ("{T} à tour de rôle", "à tour de rôle"), "loi": ("{T} réglé{e} par la loi", "selon une loi, la même pour tous"), "adopter": ("{T} avec des étrangers|{T} avec l'étranger", "avec des étrangers que l'on a adoptés"),
    "juger": ("{T} selon les anciens", "en écoutant le conseil des anciens"), "heriter": ("Familles {gens}", "de parent à enfant, dans les mêmes familles"), "sacrer": ("{T} au nom du ciel", "pour un chef qui parle au nom du ciel"),
    "confrerie": ("Confrérie {gens}", "entre gens du même métier"), "solder": ("{T} payé{e} en vivres", ", et l'on est payé en vivres"), "voter": ("{T} décidé{e} ensemble", "après en avoir décidé tous ensemble"),
}
_ENTENTE_ICI = {
    ("ramer", "chanter"): "Chants des rameurs", ("ramer", "ranger"): "Équipages avec leurs chefs", ("aplanir", "confrerie"): "Confrérie des routes", ("barrer", "confrerie"): "Confrérie de la digue", ("elever", "donner_betes"): "Bergers payés en bêtes", ("chasser", "garder_feu"): ("Chasse décidée autour du feu", "On décide de la chasse le soir, autour du feu"), ("cultiver", "adopter"): "Champs partagés avec des étrangers", ("cultiver", "heriter"): "Champs hérités de parent à enfant",
    ("cultiver", "sacrer"): "Champs du chef sacré", ("frapper", "chanter"): "Chants de guerre", ("frapper", "festoyer"): "Festins de guerriers", ("frapper", "ranger"): "Troupes avec leurs chefs", ("frapper", "sacrer"): "Guerre au nom du ciel",
    ("proteger", "sacrer"): "Garde du chef sacré", ("retenir", "festoyer"): ("Récits contés au festin", "On raconte le passé pendant le festin"), ("retenir", "heriter"): "Savoir de parent à enfant", ("retenir", "confrerie"): ("Secrets de confrérie", "Ceux du même métier se passent leur savoir"),
}
# CE QUE L'ON RETIENT, et comment on le retient : « Mémoire des dettes », « Compte des pesées », « Registre des lois ».
TRACE = {
    "reciter": ("Mémoire {des}", "On apprend {les} par cœur"), "marquer": ("Marques gravées pour {les}|Marques pour {les}", "On grave des marques pour se souvenir {des}"), "peindre": ("Peintures {des}", "On peint des images pour se souvenir {des}"),
    "cordelettes": ("Cordes à nœuds pour {les}|Nœuds pour {les}", "On fait des nœuds sur une corde pour tenir le compte {des}"), "feux": ("Fumée vue de loin", "On se prévient de loin par la fumée"), "guetter_ciel": ("Lecture du ciel", "On suit les astres pour choisir le bon moment"),
    "lire_eau": ("Lecture des courants", "On suit les vents et les courants"), "enfiler": ("Colliers pour {les}|Colliers de mémoire", "On enfile des coquillages pour se souvenir {des}"),
    "compter": ("Compte {des}", "On tient le compte {des}"), "sceller": ("{Chose} sous sceau", "Un sceau d'argile montre que personne n'y a touché"), "ecrire": ("Registre {des}", "On tient par écrit le registre {des}"),
    "mesurer": ("Mesure {des}", "On mesure {les} toujours de la même façon"), "imprimer": ("Registre imprimé {des}", "On imprime le registre {des}, et chacun peut le lire"), "fil_parlant": ("Nouvelles par téléphone", "On se parle de loin par téléphone"),
    "lentille": ("Longue-vue", "On voit de plus loin avec une lentille de verre"), "calculer": ("Machine qui compte {les}|Machine pour {les}", "Une machine fait le compte {des}"),
}
_CIEL_CAP = "On suit les étoiles pour garder la bonne direction"
RETENU = {  # {hote: (ce que l'on retient, {geste: son nom ici, ou (nom, phrase)})}
    "engranger": ("le grain", {"sceller": "Grenier scellé", "lentille": ("Grain trié à la loupe", "On trie les plus beaux grains sous une lentille de verre")}), "garder": ("les réserves", {"sceller": "Sceaux sur les jarres"}),
    "part_due": ("les parts dues", {"mesurer": ("Part de chacun mesurée", "On mesure la part de chacun toujours de la même façon"), "sceller": "Part de chacun en jarres scellées"}), "peser": ("les pesées", {"mesurer": ("Poids tous de même mesure", "On pèse avec des poids qui sont partout les mêmes"), "lentille": ("Métal pesé et vu à la loupe", "On regarde le métal de près avant de le peser")}),
    "echanger": ("les dettes", {"enfiler": ("Dettes payées en coquillages", "On paie ce que l'on doit avec des colliers de coquillages"), "peindre": ("Enseignes peintes de marchands", "Une enseigne peinte dit ce que chacun échange"), "sceller": "Marchandises sous sceau", "mesurer": ("Mesure des marchandises", "On mesure les marchandises toujours de la même façon"),
                                "fil_parlant": ("Commandes par téléphone", "On commande les marchandises par téléphone"), "lentille": ("Marchandises vues à la loupe", "On regarde les marchandises de près avant d'échanger")}),
    "accorder": ("les promesses", {"fil_parlant": ("Accords par téléphone", "On se met d'accord de loin, par téléphone")}),
    "loi": ("les lois", {"sceller": ("Lois sous sceau", "Un sceau d'argile montre que la loi vient bien du chef"), "marquer": ("Lois gravées dans la pierre", "On grave les lois là où chacun peut les voir"), "peindre": ("Lois peintes sur un mur", "On peint les lois là où chacun peut les voir"), "compter": ("Compte des amendes", "On compte ce que doit celui qui ne suit pas la loi"),
                         "mesurer": ("Mesures fixées par la loi", "La loi dit la bonne mesure, la même pour tous"), "imprimer": ("Lois imprimées pour tous", "On imprime les lois, et chacun peut les lire")}),
    "juger": ("les jugements", {}), "heriter": ("les lignées", {"peindre": ("Peintures des ancêtres", "On peint les ancêtres pour savoir qui hérite"), "compter": ("Compte des ancêtres", "On compte les ancêtres pour savoir qui hérite"), "sceller": ("Sceau de famille", "Un sceau d'argile dit à quelle famille est chaque chose")}),
    "sacrer": ("les chefs sacrés", {"marquer": ("Noms gravés des chefs sacrés", "On grave dans la pierre le nom des chefs sacrés"), "guetter_ciel": ("Chef sacré selon les astres", "Les astres disent quel jour sacrer le chef"), "sceller": ("Sceau du chef sacré", "Un sceau d'argile montre que l'ordre vient bien du chef")}), "voter": ("les votes", {"fil_parlant": ("Votes par téléphone", "On vote de loin, par téléphone")}),
    "confrerie": ("les confrères", {"reciter": ("Règles de la confrérie par cœur", "Chaque confrère apprend les règles par cœur"), "marquer": ("Marque de la confrérie", "Les confrères gravent leur marque sur ce qu'ils font"), "compter": ("Caisse commune de la confrérie", "On compte ce que chacun donne à la confrérie"), "calculer": ("Caisse comptée par une machine", "Une machine compte ce que chacun donne à la confrérie"), "peindre": ("Enseigne peinte de la confrérie", "Une enseigne peinte montre qui est de la confrérie"), "sceller": ("Sceau de la confrérie", "Un sceau d'argile dit qui a fait la chose"), "fil_parlant": ("Entraide par téléphone", "Ceux du même métier s'appellent quand il faut de l'aide")}),
    "ranger": ("les ordres", {"sceller": ("Ordres sous sceau", "Un sceau d'argile montre que l'ordre vient bien du chef"), "cordelettes": ("Groupes comptés à la corde à nœuds", "Un nœud par personne : chaque chef sait combien sont les siens"), "compter": ("Compte de chaque groupe", "Chaque chef compte les gens de son groupe"), "fil_parlant": ("Ordres par téléphone", "Les chefs donnent leurs ordres par téléphone")}),
    "corvee": ("le travail dû", {}), "choisir": ("les portées", {"marquer": ("Marques sur les meilleures bêtes", "On marque les bêtes dont on veut garder les petits"), "peindre": ("Peintures des plus belles bêtes", "On peint les plus belles bêtes pour savoir quoi choisir")}),
    "bon_jour": ("les saisons", {"compter": ("Compte des jours de l'année", "On compte les jours pour savoir quand semer"), "cordelettes": ("Jours comptés à la corde à nœuds", "On fait un nœud par jour pour savoir quand semer"), "ecrire": ("Calendrier écrit", "On écrit quand semer et quand récolter"), "imprimer": ("Calendrier imprimé", "On imprime le calendrier, et chacun a le sien"), "mesurer": ("Ombre mesurée selon la saison", "On mesure l'ombre d'un bâton pour savoir quand semer"), "calculer": ("Calendrier calculé à la machine", "Une machine calcule quand semer"), "guetter_ciel": ("Semailles selon le ciel", "On suit les astres pour savoir quand semer"), "lentille": ("Astres suivis à la longue-vue", "On suit les astres à la longue-vue pour savoir quand semer")}),
    "gouverner": ("les rives", {"lire_eau": ("Cap tenu d'après les courants", "On suit les vents et les courants pour trouver son chemin"), "marquer": ("Repères gravés le long des rives", "Des pierres gravées sur la rive montrent où l'on est"), "peindre": ("Carte peinte des rives", "On peint les rives sur une carte pour trouver son chemin"), "cordelettes": ("Vitesse mesurée à la corde à nœuds", "On laisse filer une corde à nœuds pour connaître la vitesse"), "feux": ("Fumée pour guider les bateaux", "Un feu sur la rive montre où aller"),
                                "guetter_ciel": ("Cap tenu d'après les étoiles", _CIEL_CAP), "compter": ("Compte des jours de mer", "On compte les jours pour savoir où l'on est"), "ecrire": ("Journal de bord", "On écrit chaque jour la route du bateau"),
                                "mesurer": ("Mesure du cap", "On mesure la direction du bateau"), "imprimer": ("Cartes imprimées des rives", "On imprime les cartes des rives, et chaque bateau possède la sienne"), "lentille": ("Cap tenu à la longue-vue", "On voit la rive de plus loin à la longue-vue"),
                                "calculer": ("Cap calculé à la machine", "Une machine calcule la direction du bateau")}),
    "vouter": ("la voûte", {"reciter": ("Règles de la voûte par cœur", "Les bâtisseurs savent par cœur comment fermer une voûte"), "marquer": ("Marques gravées sur les pierres", "Une marque sur chaque pierre dit où elle va"), "peindre": ("Voûte dessinée à l'avance", "On dessine la voûte avant de la bâtir"),
                            "cordelettes": ("Voûte tracée à la corde à nœuds", "Une corde à nœuds donne la bonne forme à la voûte"), "compter": ("Compte des pierres de la voûte", "On compte les pierres avant de bâtir la voûte"), "ecrire": ("Plans écrits de la voûte", "On écrit les plans avant de bâtir la voûte"),
                            "mesurer": ("Voûte mesurée avant de bâtir", "On mesure la voûte avant de la bâtir"), "imprimer": ("Plans imprimés de la voûte", "On imprime les plans, et chaque bâtisseur a les siens"), "calculer": ("Voûte calculée à la machine", "Une machine calcule la forme de la voûte")}),
    "rassembler": ("les réunions", {"compter": ("Compte de ceux qui viennent", "On compte ceux qui viennent à la réunion"), "cordelettes": ("Nœuds jusqu'au jour de la réunion", "On défait un nœud par jour, et l'on vient tous le même jour"), "reciter": ("Mémoire de ce qui est décidé", "On apprend par cœur ce que la réunion a décidé"), "marquer": ("Décisions gravées", "On grave ce que la réunion a décidé"), "ecrire": ("Décisions écrites", "On écrit ce que la réunion a décidé"), "imprimer": ("Décisions imprimées", "On imprime ce que la réunion a décidé, et chacun peut le lire"), "peindre": ("Place décorée de peintures", "On peint les murs autour de la place"), "feux": ("Fumée pour appeler à l'assemblée", "La fumée dit de loin que l'on se réunit"), "guetter_ciel": ("Assemblée à la pleine lune", "On suit la lune pour savoir quand se réunir"),
                                    "fil_parlant": ("Réunions par téléphone", "On se réunit de loin, par téléphone")}),
    "regler_seul": ("la machine", {"ecrire": ("Ordres écrits pour la machine", "La machine suit des ordres écrits"), "imprimer": ("Ordres imprimés pour la machine", "La machine suit des ordres imprimés sur des cartes"), "mesurer": ("Machine réglée par ses mesures", "La machine mesure son travail et se corrige"),
                                   "compter": ("Machine qui compte ses tours", "La machine compte ses tours et s'arrête seule"), "fil_parlant": ("Machine réglée par téléphone", "On règle la machine de loin, par téléphone"), "lentille": ("Machine qui voit par une lentille", "La machine voit son travail et se corrige"),
                                   "calculer": ("Machine réglée par le calcul", "Une machine à calculer règle l'autre machine")}),
    "chasser": ("les pistes du gibier", {"reciter": ("Mémoire des pistes du gibier", "On apprend par cœur où le gibier passe"), "marquer": ("Marques sur les pistes du gibier", "Des marques sur les arbres montrent où le gibier passe"), "peindre": ("Peintures du gibier", "On peint le gibier pour apprendre à le reconnaître"), "compter": ("Partage compté du gibier", "On compte le gibier pour que chacun ait sa part"), "imprimer": ("Cartes imprimées des pistes", "On imprime des cartes qui disent où le gibier passe"), "feux": ("Fumée pour appeler les chasseurs", "La fumée dit de loin où est le gibier"), "guetter_ciel": ("Chasse selon le ciel", "Le ciel dit quand le gibier passe"), "lentille": ("Gibier vu à la longue-vue", "On voit le gibier de plus loin")}),
    "pecher": ("les coins de pêche", {"lire_eau": ("Pêche selon les courants", "Les vents et les courants disent où le poisson passe"), "reciter": ("Mémoire des coins de pêche", "On apprend par cœur où le poisson vient"), "marquer": ("Marques gravées aux coins de pêche", "Une pierre gravée montre où le poisson vient"), "peindre": ("Poissons peints pour les reconnaître", "On peint les poissons pour apprendre à les reconnaître"), "compter": ("Partage compté du poisson", "On compte les poissons pour que chacun ait sa part"), "imprimer": ("Cartes imprimées des coins de pêche", "On imprime des cartes qui disent où le poisson vient"), "guetter_ciel": ("Pêche selon la lune", "La lune dit quand le poisson vient")}),
    "porter": ("les chemins", {"lire_eau": ("Voyage selon les vents", "On part quand les vents et les courants sont bons"), "cordelettes": ("Nœuds pour les jours de marche", "Un nœud par jour de marche : on sait combien dure le chemin"), "sceller": ("Messages sous sceau", "Un sceau d'argile montre que personne n'a lu le message"), "mesurer": ("Distances mesurées des chemins", "On mesure les chemins, et l'on sait combien de vivres emporter"), "marquer": ("Bornes gravées sur les chemins", "Des pierres gravées montrent le chemin"), "peindre": ("Signes peints sur les chemins", "Des signes peints montrent le chemin"), "feux": ("Fumée pour guider les voyageurs", "La fumée montre de loin où aller"),
                               "guetter_ciel": ("Marche d'après les étoiles", _CIEL_CAP), "compter": ("Compte des jours de marche", "On sait combien de jours dure chaque chemin"), "imprimer": ("Cartes imprimées des chemins", "On imprime les cartes, et chaque voyageur possède la sienne"),
                               "fil_parlant": ("Voyageurs guidés par téléphone", "On demande son chemin par téléphone"), "lentille": ("Chemin vu à la longue-vue", "On voit le chemin de plus loin"), "calculer": ("Chemin calculé à la machine", "Une machine calcule le chemin le plus court")}),
    "frapper": ("les guerriers", {"reciter": ("Récits des vieilles batailles", "On raconte les batailles passées pour apprendre à se battre"), "marquer": ("Armes marquées par chacun", "Chaque guerrier grave sa marque sur ses armes"), "peindre": ("Peintures de guerre", "Les guerriers se peignent pour se reconnaître"), "feux": ("Fumée pour appeler les guerriers", "La fumée appelle de loin au combat"), "sceller": ("Ordres de guerre sous sceau", "Un sceau d'argile montre que l'ordre vient bien du chef"),
                                  "fil_parlant": ("Ordres de guerre par téléphone", "On donne de loin les ordres au combat"), "lentille": ("Ennemi vu à la longue-vue", "On voit l'ennemi venir de plus loin")}),
    "proteger": ("les tours de garde", {"feux": ("Fumée pour donner l'alarme", "La fumée dit de loin que l'ennemi vient"), "fil_parlant": ("Alarme par téléphone", "On donne l'alarme par téléphone"), "lentille": ("Garde à la longue-vue", "Les gardes voient l'ennemi de plus loin")}),
    "croire": ("les offrandes", {"peindre": ("Peintures du lieu sacré", "On peint les murs du lieu de prière"), "guetter_ciel": ("Prières selon les astres", "Les astres disent quand prier"), "imprimer": ("Prières imprimées", "On imprime les prières, et chacun peut les lire"),
                                 "lentille": ("Astres vus à la longue-vue", "On regarde les astres à la longue-vue avant de prier")}),
}
assert not {h for x in PLACES.values() for h in x} - set(MOTS) - set(MOTS_USAGES) and not (set(ENTENTE) | set(TRACE)) - set(MOTS)
# LA SUITE D'UNE PHRASE : « ..., puis on les garde dans un enclos ». Rien ici : la phrase de MOTS.
PUIS = {
    "parquer": "les garde en enclos", "affourager": "les nourrit au foin", "apprivoiser": "apprivoise leurs petits", "choisir": "garde les plus beaux petits", "monter": "monte dessus",
    "bater": "les charge de sacoches", "atteler": "les attelle", "emmancher": "lui met un manche", "polir": "la polit", "denteler": "lui fait des dents", "lancer": "la lance",
    "plier": "la tire à l'arc", "tanner": "les tanne à l'écorce", "coudre": "les coud", "teindre": "teint l'étoffe", "cuire": "les cuit au feu", "donner_betes": "s'en donne entre familles",
    "appater": "y met un appât", "balancier": "lui met un flotteur", "nasse": "le pose dans l'eau", "vivier": "les garde vivants dans un vivier",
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


def _haut(mot: str) -> str:
    return mot[:1].upper() + mot[1:]


def _joint(tete: str, plus: str) -> str:
    """Coller un complement ; « = » : il fait le nom entier ; « | » dans le nom : la place de ce qui se dit des betes (« Bœufs| à sacoches »)."""
    if plus[:1] == "=":
        return plus[1:]
    p = ("" if plus[:1] == "," else " ") + plus
    return tete.replace("|", p) if plus == "de race" and "|" in tete else tete.replace("|", "") + p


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


def _dit(texte: str, genre: str, mat, ch=()) -> str:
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
    return x.replace("{e}", "e" if genre in ("f", "fp", "F") else "").replace("{s}", "s" if genre.endswith("p") else "")


def _place(s, hote: str, sorte: str) -> tuple:
    """Ce que ce peuple met dans cette place (la chaine, ou ())."""
    f = s.facons.get(hote, {}).get(sorte) if s else None
    return (f.chaine if f.part >= 0.5 or not f.avant else f.avant) if f else ()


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
        fl = f"{',' if fin and ch[-1] in ('lamer', 'allonger', 'manivelle') else ' à'} {longues}flèches {fini + 's' if fini else de}"
        if len(ch) and GESTES[ch[-1]].prend == ("elan",):  # l'arc lui-meme a change : on le dit d'abord
            return [arc + pour + fin + fl, arc + fin + fl, arc + pour + fin, arc + fin], "f" if arc == "Arbalète" else "m", dit | {"plier", "lamer", "allonger", "manivelle"}
        if usage == "pecher":  # « La pêche : Arc à flèches d'obsidienne », le meme nom que celui de la chasse (le sixieme joueur neuf)
            return [arc + pour + fl, arc + pour + fl.replace("longues ", ""), arc + pour + fin], "m", dit | {"plier", "lamer", "allonger", "manivelle"}
        return [arc + pour + fl, arc + fl, arc + pour + fl.replace("longues ", ""), arc + fl.replace("longues ", ""), arc + pour + fin], "m", dit | {"plier", "lamer", "allonger", "manivelle"}
    nom = ("Harpon lancé" if usage == "pecher" else ("Long javelot" if "emmancher" in ch else "Javelot") + pour)
    if "propulser" in ch:
        return [f"{nom} à crochet et pointe {de}", f"{nom} à crochet", f"{nom} à crochet".replace("Long j", "J")], "m", dit | {"propulser"}
    pointe = f"pointe {fini or de}"
    return [f"{nom} à {pointe}", f"{nom} {_lame(ch, mat, bool(pour))}", nom], "m", dit


def _tete_bete(usage: str, ch: tuple, mat):
    b, g, _lait = _betes(mat, ch)
    l, porte = ch[-1], usage == "porter"
    if l == "monter":
        return [("Voyage" if porte else "Bergers") + (f" sur {b} de race" if "choisir" in ch else " à cheval")], "m" if porte else "mp", {l, "choisir"}
    b = _haut(b) + ((" porteurs" if g == "mp" else " porteuses") if porte else "")
    if l == "parquer":
        return [b + " bien gardé{e}s".replace("{e}", "e" if g == "fp" else "")] if porte else [f"Enclos à {b[:1].lower()}{b[1:]}"], g if porte else "m", {l}
    plus = [_dit(x, g, mat, ch) for x in PLUS["bete"].get(l, (MOTS[l].bref,))]
    return [b] if porte and l == "apprivoiser" else [f"{b}| {x}" if l == "affourager" else f"{b} {x}" for x in plus], g, {l}


def _tete_pousse(usage: str, ch: tuple, mat, s):
    if ch[-1] != "labourer":
        return None
    f, p = _place(s, "labourer", "force"), _place(s, "labourer", "piece")
    if "atteler" in f:
        return ["Charrue à " + _betes(mat)[0]], "f", {"labourer"}
    for l, x in (*_MACHINES.items(), ("corvee", "tirée à plusieurs")):
        if l in f:
            return ["Charrue " + x], "f", {"labourer"}
    return [f"Labour à la houe {_lame(p, mat)}" if p else "Labour à la houe", "Labour à la houe"], "m", {"labourer"}


# CE QUE L'ON GARDE : {le geste qui l'a fait : ((nom, genre) nu, sale, cuit au pot, sale et cuit, en farine, farine et sel, farine cuite, farine cuite et salee)}.
_VIVRES = {
    "vivier": (("Vivier à poissons", "m"),) * 8,
    "secher": (("Vivres séchés", "mp"), ("Vivres séchés et salés", "mp"), ("Soupe de vivres séchés", "f"), ("Soupe de vivres salés", "f"), ("Farine de grain séché", "f"), ("Farine et vivres salés", "f"), ("Galettes de grain séché", "fp"), ("Galettes salées de grain séché", "fp")),
    "enfouir": (("Vivres enterrés", "mp"), ("Vivres salés et enterrés", "mp"), ("Soupe de vivres enterrés", "f"), ("Soupe salée, vivres enterrés", "f"), ("Farine de grain enterré", "f"), ("Farine et sel enterrés", "f"), ("Galettes de grain enterré", "fp"), ("Galettes salées, grain enterré", "fp")),
    "engranger": (("Grenier", "m"), ("Grenier et vivres salés", "m"), ("Bouillie du grenier", "f"), ("Bouillie salée du grenier", "f"), ("Farine du grenier", "f"), ("Farine et sel du grenier", "f"), ("Galettes du grenier", "fp"), ("Galettes salées du grenier", "fp")),
    "cailler": (("Fromage", "m"), ("Fromage salé", "m"), ("Fromage cuit", "m"), ("Fromage salé et cuit", "m"), ("Fromage râpé", "m"), ("Fromage salé et râpé", "m"), ("Galettes au fromage", "fp"), ("Galettes au fromage salé", "fp")),
    "": (("Vivres de réserve", "mp"), ("Vivres salés", "mp"), ("Plats cuits d'avance", "mp"), ("Plats salés cuits d'avance", "mp"), ("Farine de réserve", "f"), ("Farine et sel de réserve", "f"), ("Galettes de réserve", "fp"), ("Galettes salées de réserve", "fp")),
}


def _tete_vivres(usage: str, ch: tuple, mat, s):
    base = next((x for x in reversed(ch) if x in _VIVRES), "")
    if ch[-1] not in ("saler", "bouillir", "moudre", base):
        return None
    nom, g = _VIVRES[base][("saler" in ch) + 2 * ("bouillir" in ch) + 4 * ("moudre" in ch)]
    dit = {base, "saler", "bouillir", "moudre", "apprivoiser", "parquer", "affourager", "monter"}
    if ch[-1] == "engranger" and "sceller" in _place(s, "engranger", "signe"):
        nom = "Grenier scellé"
    if base == "cailler" and _betes(mat, ch)[2]:
        lait = _betes(mat, ch)[2]
        return [f"{nom} {lait}", nom] if "choisir" not in ch else [f"{nom} {lait} de race", f"{nom} {lait}", nom], g, dit | {"choisir"}
    return [nom], g, dit


def _tete_vase(usage: str, ch: tuple, mat):
    if "sceller" in ch:
        return None
    nom, fini = _vase(ch)
    g = "m" if nom in ("tonneaux", "paniers", "coffres") else "f"
    court = _haut(_UN_VASE[nom])
    e = "e" if g == "f" else ""
    fini = {"cuites": "cuit" + e, "faites au tour": f"fait{e} au tour", "étanches": "étanche"}.get(fini, fini)
    return [f"{court} {fini} à vivres".replace("  ", " "), f"{court} à vivres"], g, set(ch[1:])


_UN_VASE = {"tonneaux": "tonneau", "paniers": "panier", "outres": "outre", "coffres": "coffre", "jarres": "jarre"}


def _etoffe(ch: tuple) -> str:
    x = "de feutre" if "fouler" in ch else "de toile" if "tisser" in ch else "de cuir" if "tanner" in ch else "de peau"
    if "coudre" in ch:
        x += " cousue" if x.endswith(("peau", "toile")) else " cousu"
    return x


def _tete_etoffe(usage: str, ch: tuple, mat):
    noms = {"vetir": ("Manteau", "m"), "proteger": ("Cuirasse", "f")}
    nom, g = noms.get(usage, ("Étoffe", "f"))
    teint = (" teint" + ("e" if g == "f" else "")) if "teindre" in ch else ""
    return [f"{nom} {_etoffe(ch)}{teint}"], g, {"ecorcher", "tanner", "coudre", "fouler", "tisser", "teindre"}


def _tete_piege(usage: str, ch: tuple, mat):
    """Ce qui prend tout seul : « Hameçon de bronze et appât », « Nasses de pêche »."""
    appat = [" avec appât", ""] if "appater" in ch else [""]
    if "hamecon" in ch:
        de = "de " + _metal(mat, ch) if "aiguiser" in ch else "d'os"
        noms, g = [f"Ligne et hameçon {de}", "Ligne à hameçon"], "f"
    elif "nasse" in ch:
        noms, g = ["Nasses de pêche", "Nasses"], "fp"
    elif "claies" in ch:
        noms, g = ["Barrage à poissons"], "m"
    elif "trappe" in ch:
        noms, g = ["Trappes à gibier", "Trappes"], "fp"
    else:
        noms, g = ["Collets de chasse", "Collets"], "mp"
    return [n + a for a in appat for n in noms], g, {"collet", "trappe", "hamecon", "nasse", "claies", "appater", "os_pointe", "aiguiser", "pieux", "panier", "fosse"}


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
    agres = [x for l, x in (("greer", "à voile"), ("balancier", "à balancier"), ("ramer", "à rames"), ("gouverner", "à gouvernail")) if l in ch]
    if ch[-1] in ("balancier", "ramer", "gouverner") and len(agres) > 1:
        agres = [PLUS["nage"][ch[-1]][0]] + [x for x in agres if x != PLUS["nage"][ch[-1]][0]]
    fins = ([" " + agres[0] + " et " + agres[1], " " + agres[0]] if len(agres) > 1 else [" " + agres[0]]) if agres else [""]
    return [nom + pour + d + f for d in (de, "") for f in fins], g, {"radeau", "coracle", "coque", "balancier", "border", "greer", "ramer", "gouverner"}


# Une machine tire mieux que des bras : {geste: ce que l'on ajoute au chariot, a la charrue}.
_MACHINES = {"regler_seul": "automatique", "moteur": "à moteur", "vapeur": "à vapeur"}


def _tete_charroi(usage: str, ch: tuple, mat):
    b = _betes(mat, ch)[0]
    tire = next((x for l, x in _MACHINES.items() if l in ch), "") or ("à " + b if "bater" in ch or "atteler" in ch else "à treuil" if "treuil" in ch else "tiré à plusieurs" if "corvee" in ch else "à bras")
    l, dit = ch[-1], {"trainer", "bater", "atteler", "treuil", "corvee", "rouler", *_MACHINES}
    if "rail" in ch:
        tire = tire.replace("tiré ", "tirés ").replace("que", "ques") if tire not in ("à bras", "à treuil") else ""
        return [f"Wagons {tire} sur rails".replace("  ", " "), "Wagons sur rails"], "mp", dit | {"rail", "aplanir"}
    if l == "aplanir":
        quoi = ("chariots " + tire if tire.startswith("à ") and tire not in ("à bras", "à treuil") else "chariots") if "rouler" in ch else b if "bater" in ch else "traîneaux"
        return [f"Route pour {quoi}|", f"Route pour {quoi.split(' ')[0]}"], "f", dit | {"aplanir"}
    if "rouler" in ch:
        return ["Chariot " + tire + "|"], "m", dit
    if "bater" in ch:
        return [_haut(b) + "| à sacoches"], _betes(mat, ch)[1], dit
    return ["Traîneau " + tire + "|"], "m", dit


def _tete_metal(usage: str, ch: tuple, mat):
    fini = " martelé" if ch[-1] == "marteler" else " moulé" if "mouler" in ch and "tremper" not in ch else ""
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
        return [_dit(x, g, mat, ch) for x in noms], g, {l}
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
    elif sorte == "piege":
        x = _tete_piege(usage, ch, mat)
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
    nom = _haut(_dit(m.chose, m.genre, mat, ch))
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
    ici = PLUS_USAGE.get((usage, l))
    if ici is not None and (not ici or GESTES[l].rend == sorte):
        return ici
    if (dernier, l) in PLUS_APRES:
        return PLUS_APRES[dernier, l]
    if APRES.get(dernier) == (l,):  # cela va de soi : une brique est en terre
        return ()
    if sorte == "vivres" and (GESTES[l].rend == "ouvrage" and "engranger" not in ch or GESTES[l].rend == "chaud" and "secher" not in ch):
        return ()
    return PLUS.get(sorte, {}).get(l, ())


def _support(ch: tuple, s) -> str:
    """Sur quoi l'on ecrit, ici."""
    if ch[-1] != "ecrire":
        return ""
    for q, x in (("peau", "sur peau"), ("toile", "sur toile"), ("vase", "sur argile")):
        if _place(s, "ecrire", q):
            return x
    return ""


def _court(nom: str, large: int) -> str:
    """Le meme nom, coupe avant un mot qui attend une suite (« Pirogue de pêche à gouvernail » : « Pirogue de pêche »)."""
    mots = nom.split(" ")
    if len(nom) > large:
        while len(mots) > 1 and (len(" ".join(mots)) > large or mots[-1] in _ATTEND):
            mots.pop()
    return " ".join(mots).rstrip(",")


def _tient(noms, plus, genre, mat, ch) -> str:
    """Le premier nom avec complement qui tient dans la ligne."""
    sorte = rend(ch)
    for p in plus:
        p = _dit(p, genre, mat, ch)
        for nom in noms[-1:] if sorte in ("accord", "signe") else noms:  # « Comptes écrits », pas « Comptes du peuple écrits »
            if p in nom or "chef" in p and "hef" in nom or p == "de race" and sorte == "charroi" and "|" not in nom:  # « Bateau à voile à voile », « Route pour chariots de race »
                continue
            x = _joint(nom, "et " + p if sorte == "nage" and p[:2] == "à " and " à " in nom else p)
            if len(x) <= LARGE:
                return x
    return ""


def _nus(noms) -> str:
    noms = [x.replace("|", "") for x in noms]
    return next((x for x in noms if len(x) <= LARGE), "") or _court(noms[-1], LARGE)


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


# CE QUE L'ON SAIT AU PREMIER JOUR n'est pas ce que l'on fera plus tard (le joueur neuf : « Champ seme » chez 80 nomades, et « Savoir semer » a faire).
AU_DEBUT = {("cultiver", ("*sol", "semer")): "Graines semées près du camp"}


def technique(t: Technique, s=None, matieres=None) -> str:
    """LE NOM D'UNE TECHNIQUE, 30 caracteres au plus : « Charrue à bœufs et fumier » ; celui de sa naissance, si elle en a un (arbre.nommer)."""
    if t.nom:
        return t.nom
    t = _ouvre(t)
    ch = t.chaine
    if t.ne <= 0 and (t.usage, ch) in AU_DEBUT:
        return AU_DEBUT[t.usage, ch]
    noms, g, dit = _tete(t.usage, ch, s, matieres)
    for l in _ordre(t):
        if l not in dit:
            x = _tient(noms, _complements(t.usage, ch, l), g, matieres, ch)
            if x:
                return x
    sur = _support(ch, s)
    return sur and _tient(noms, (sur,), g, matieres, ch) or _nus(noms)


# ----------------------------------------------------------------------------------------------------------------------
# UNE LISTE : jamais deux fois le meme nom
# ----------------------------------------------------------------------------------------------------------------------

_NOUVEAU = {"m": "Nouveau", "f": "Nouvelle", "mp": "Nouveaux", "fp": "Nouvelles"}


def _separe(t: Technique, nu: Technique, s, mat, an=None):
    """Les noms qui disent en quoi t n'est pas les autres, du meilleur au dernier recours, sans fin. nu : celle qui garde le nom tout court."""
    ch, sorte = t.chaine, rend(t.chaine)
    noms, g, _dit_ = _tete(t.usage, ch, s, mat)
    ordre = [l for l in _ordre(t) if _complements(t.usage, ch, l)]

    def bref(l):
        return _BREF_ICI.get((t.usage, l), MOTS[l].bref)
    # Ce qu'il a, et pas les autres ; deux choses a la fois ; puis ce que les autres ont, et pas lui.
    siens = [l for l in ordre if l not in nu.chaine]
    for l in siens + [l for l in ordre if l not in siens]:
        yield _tient(noms, _complements(t.usage, ch, l), g, mat, ch)
    if sorte in ("accord", "signe", "pousse"):
        for i, a in enumerate(ordre):
            for b in ordre[i + 1:]:
                for x in (noms[-1], _haut(bref(ch[-1]))):
                    yield f"{x}, {bref(a)} et {bref(b)}"
    for l in nu.chaine[1:]:
        if l not in ch and GESTES[l].rend == sorte != "signe" and _complements(t.usage, ch + (l,), l) and l != nu.chaine[-1]:
            yield _tient(noms[-1:], ("sans " + bref(l),), g, mat, ch)
    if "corvee" in ch and (sorte != "vivres" or ch[-1] == "engranger"):
        yield from (_tient(noms, _OUVRIERS[l], g, mat, ch) for l in _ordre(t) if l in _OUVRIERS)
    # Rien qui se dise en un mot : l'annee ou elle est nee, puis son rang.
    noms = [x.replace("|", "") for x in (technique(t, s, mat), *noms)]
    # « Nouvelle lecture de l'eau », comme on dit un pont neuf : « Lecture de l'eau de l'an 25 » sonnait faux a trois joueurs neufs (2026-12-30).
    if t.ne > 0 and g in _NOUVEAU:
        yield from (f"{'Nouvel' if g == 'm' and x[0].casefold() in 'aeiouéèêâîô' else _NOUVEAU[g]} {x[0].lower()}{x[1:]}" for x in dict.fromkeys(noms) if " et " not in x and "," not in x)
    if an is not None and t.ne > 0:
        jour = f" de l'an {an(t.ne)}"
        yield from (x + jour for x in dict.fromkeys(noms + [_court(noms[-1], LARGE - len(jour))]))
    for k in count(2):
        rang = f", {k}e {_RANG.get(ch[-1]) or _RANG.get(sorte, 'modèle')}"
        for x in dict.fromkeys(noms + [_court(noms[-1], LARGE - len(rang))]):
            yield x + rang


def _cle(nom: str) -> frozenset:
    """Deux noms faits des memes mots se lisent comme un seul."""
    return frozenset(nom.casefold().replace(",", " ").replace("'", " ").split())


def distingue(techniques: list, s=None, matieres=None, an=None) -> list:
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
            noms[i] = x = next(x for x in _separe(t, nu, s, matieres, an) if x and len(x) <= LARGE and _cle(x) not in pris)
            pris.add(_cle(x))
    return noms


# ----------------------------------------------------------------------------------------------------------------------
# LE NOM ET LA PHRASE D'UNE FACON
# ----------------------------------------------------------------------------------------------------------------------

_BETE1 = {"bœufs": "bœuf", "chevaux": "cheval", "rennes": "renne", "chèvres": "chèvre", "bêtes": "bête"}


def _des(les: str) -> str:
    """« les dettes » : « des dettes » ; « le grain » : « du grain »."""
    return "du " + les[3:] if les.startswith("le ") else "des " + les[4:] if les.startswith("les ") else "de " + les


def _vase(ch: tuple) -> tuple:
    """Le nom, au pluriel, et ce qu'il a de plus : (« jarres », « cuites »)."""
    nom = "tonneaux" if "cercler" in ch else next((n for l, n in (("panier", "paniers"), ("outre", "outres"), ("evider", "coffres")) if l in ch), "jarres")
    fini = next((x for l, x in (("monter_tour", "faites au tour"), ("enduire", "étanches"), ("cuire", "cuites")) if l in ch), "")
    return nom, fini or {"jarres": "d'argile", "outres": "de peau", "coffres": "de bois"}.get(nom, "")


def _mots(sorte: str, ch: tuple, mat) -> dict:
    """LES MOTS DU MOYEN, pour les cases des gabarits : {case: [du plus precis au plus court]}."""
    l = ch[-1]
    b, gb, _lait = _betes(mat, ch)
    out = {"b": [b], "B": [_haut(b)], "b1": [_BETE1[b]], "es": ["es" if gb == "fp" else "s"]}
    x = DIRE.get(sorte, {}).get(l, "").replace("{b}", b).replace("{b1}", _BETE1[b]).split("|")
    if sorte == "piece":
        dur = (mat or {}).get("dur", (0, "pierre"))[1]
        de = _de(_metal(mat, ch).replace(" trempé", "")) if "aiguiser" in ch else "d'os" if "os_pointe" in ch else _de(dur)
        n = ["outils à manche"] if l == "emmancher" else ["pointes d'os"] if "os_pointe" in ch else [f"lames {de}"] if l in ("tailler", "aiguiser") else ["lames à dents" if l == "denteler" else "lames polies"]
        out.update(de=[de], n=n, x=["aux " + n[0], "à l'" + dur if _voyelle(dur) else "aux lames"], y=["avec des " + n[0]])
        return out
    if sorte == "metal":
        nu = _metal(mat, ch).replace(" trempé", "")
        x = [f"en {nu} {'martelé' if l == 'marteler' else 'moulé'}"] * (l in ("marteler", "mouler")) + ["en " + nu]
    elif sorte == "vase":
        n, fini = _vase(ch)
        pot = "de bois" if "evider" in ch else {"cuites": "d'argile cuite", "faites au tour": "fait{e}{s} au tour", "étanches": "étanche{s}"}.get(fini, "d'argile")
        out.update(n=[f"{n} {fini}".strip(), n], xp=[pot.replace("{e}", "").replace("{s}", "s")])
        x = [pot.replace("{e}", "").replace("{s}", "")]
    elif sorte == "fil":
        n = {"tresser": "corde", "nouer": "filet"}.get(l, "fil " + _laine(mat))
        out.update(n=[n.replace("corde", "cordes").replace("filet", "filets").replace("fil ", "fils ")], c=["corde tressée" if l == "tresser" else "corde fine" if _laine(mat).endswith("laine") else "corde " + _laine(mat)], y=["avec " + {"corde": "de la corde", "filet": "des filets"}.get(n, "du " + n)])
        x = [y.replace("{laine}", _laine(mat)) for y in x]
    elif sorte == "toile":
        n = _etoffe(ch)[3:]
        teint = "e" if n.startswith(("toile", "peau")) else ""
        n += f" teint{teint}" if "teindre" in ch else ""
        out.update(n=[n], un=[("de la " if teint else "du ") + n])
    elif sorte == "nage":
        noms, _g, _dit_ = _tete_nage("", ch, mat)
        x = ["en " + n[0].lower() + n[1:] for n in noms]
    elif sorte == "elan":
        out["n"] = [MOTS[l].chose]
    elif sorte == "tour":
        a = POUSSE.get(l, "")
        out.update(a=[a.replace("{e}", "")], af=[a.replace("{e}", "e")])
    if l in AVEC and "y" not in out:
        out["y"] = [AVEC[l].replace("{b}", b)]
    out.setdefault("x", [y.replace("{e}", "") for y in x])
    out.setdefault("y", out["x"])
    out.setdefault("f", [y.replace("{e}", "e") for y in x])
    for n in [n for n in ("n",) if n in out]:
        out["N"] = [_haut(y) for y in out[n]]
    return out


def _remplit(gabarits: str, mots: dict, large: int) -> str:
    """Le premier gabarit rempli qui tient dans la ligne : les mots precis d'abord, puis les courts."""
    x = ""
    for i in range(max(map(len, mots.values()), default=1)):
        for g in gabarits.split("|"):
            x = g
            for case, lot in mots.items():
                x = x.replace("{" + case + "}", lot[min(i, len(lot) - 1)])
            if len(x) <= large:
                return x
    return x[:large].rsplit(" ", 1)[0]


def _gabarits(f: Facon) -> tuple:
    """(le nom a remplir, la phrase a remplir) de cette facon, d'apres sa place et son dernier geste."""
    l, hote = f.chaine[-1], f.hote
    if f.sorte == "accord" and hote in ENSEMBLE and l in ENTENTE:
        travail, genre, gens, fait = ENSEMBLE[hote]
        nom, comment = ENTENTE[l]
        nom = _ENTENTE_ICI.get((hote, l)) or nom.replace("{T}", travail).replace("{e}", "e" if genre == "f" else "").replace("{gens}", gens)
        return nom if isinstance(nom, tuple) else (nom, f"On {fait}{'' if comment[0] in ', ' else ' '}{comment}")
    if f.sorte == "signe" and hote in RETENU and l in TRACE:
        les, ici = RETENU[hote]
        x = ici.get(l, TRACE[l])
        x = (x, TRACE[l][1]) if isinstance(x, str) else x
        return tuple(y.replace("{les}", les).replace("{des}", _des(les)).replace("{Chose}", _haut(les.split("'")[-1] if "'" in les else les.split(" ", 1)[1])) for y in x)
    x = PLACES.get(f.sorte, {}).get(hote)
    if isinstance(x, dict):
        x = x.get(l, x.get(""))
    return x


def _nom_facon(f: Facon, mat) -> str:
    x = _gabarits(f)
    m = MOTS[f.chaine[-1]] if f.chaine[-1] in MOTS else None
    if x is None:  # une place neuve, sans sa ligne dans PLACES (test_noms la reclame)
        return _remplit("{x} pour {y}|{x}", {"x": [_haut(_dit(m.chose, m.genre, mat, f.chaine)) if m else _haut(MOTS_SOURCES[f.chaine[0]][0])], "y": [MOTS_USAGES[f.hote][1] if f.hote in USAGES else _dit(MOTS[f.hote].inf, "m", mat, f.chaine)]}, LARGE_FACON)
    return _remplit(x[0], _mots(f.sorte, f.chaine, mat), LARGE_FACON)


def _phrase_facon(f: Facon, mat) -> str:
    x = _gabarits(f)
    if x is None:
        return _haut(_on(MOTS_USAGES[f.hote][0] if f.hote in USAGES else _dit(MOTS[f.hote].on, "m", mat, f.chaine)))
    return _remplit(x[1], _mots(f.sorte, f.chaine, mat), LARGE_EFFET)


def facon(f: Facon, matieres=None) -> str:
    """LE NOM D'UNE FACON, 36 caracteres au plus : « Bœufs attelés à la charrue » ; celui de sa naissance, si elle en a un."""
    if f.nom:
        return f.nom
    f = _ouvre(f)
    x = _nom_facon(f, matieres)
    return x + ", en mieux" if f.avant and len(x) + 10 <= LARGE_FACON and x == _nom_facon(_avant(f), matieres) else x


def _avant(f: Facon) -> Facon:
    y = copy(f)
    y.chaine, y.avant = f.avant, ()
    return y


# ----------------------------------------------------------------------------------------------------------------------
# LES PHRASES
# ----------------------------------------------------------------------------------------------------------------------


def _laine(mat) -> str:
    return _de((mat or {}).get("laine", (0, "laine"))[1])


def _on(texte: str) -> str:
    """« on laboure », mais « chacun paie »."""
    return texte if texte.startswith(("chacun ", "chaque ")) else "on " + texte


def _premiere(*phrases) -> str:
    return next((x for x in phrases if x and len(x) <= LARGE_EFFET), "") or phrases[-1][:LARGE_EFFET].rsplit(" ", 1)[0]


@lru_cache(maxsize=4096)
def _sert_a(hote: str, usage: str) -> str:
    """A QUOI SERT ICI UN GESTE D'AILLEURS (« Peaux raclées » chez les pecheurs : le joueur neuf, 2026-12-29) : « à faire la barque ». Le plus court
    chemin, dans les regles, de ce que ce geste donne a ce que ce metier prend ; rien : il est chez lui, ou rien n'y mene."""
    u = USAGES.get(usage)
    if u is None or hote not in GESTES or hote == "monter" or GESTES[hote].rend in u.prend:
        return ""
    if GESTES[hote].rend in u.places:
        return _a(MOTS_USAGES[usage][4][5:])
    voie, vus = [(hote, "")], {hote}
    while voie:
        suite = []
        for l, premier in voie:
            q = GESTES[l].rend
            for x, g in sorted(GESTES.items(), key=lambda y: -(1.0 if q in y[1].prend else y[1].places.get(q, 0.0))):
                if x in vus or not (q in g.prend or q in g.places) or l in PAS_AU_BOUT.get((x, q), ()):
                    continue
                if g.rend in u.prend or g.rend in u.places:
                    return _a(MOTS[premier or x].inf)
                vus.add(x)
                suite.append((x, premier or x))
        voie = suite
    return ""


def _a(mot: str) -> str:
    """« à faire la barque », « au festin », « à la corvée », « aux champs »."""
    return "au " + mot[3:] if mot.startswith("le ") else "aux " + mot[4:] if mot.startswith("les ") else "à " + mot


def _effet_facon(f: Facon, mat) -> str:
    """« On cuit les jarres au four ; avant : jarres cuites au feu » : le meme mot que sur la ligne d'avant."""
    nu, ici = _phrase_facon(f, mat), _sert_a(f.hote, f.usage)
    ici = f" ; cela sert {ici}" if ici else ""
    x = _premiere(nu + ici, nu)
    if not f.avant:
        return x
    vieux = _nom_facon(_avant(f), mat)
    if vieux != _nom_facon(f, mat):
        return _premiere(f"{x} ; avant : {vieux[:1].lower()}{vieux[1:]}", x)
    neuf = f.quoi if f.quoi in f.chaine[1:] and f.quoi not in f.avant else next((l for l in f.chaine[1:] if l not in f.avant), "")
    return _premiere(f"{x} ; et maintenant, {_on(_dit(MOTS[neuf].on, 'm', mat, f.chaine))}" if neuf else "", f"{nu}, et c'est moins de peine{ici}", f"{nu}, et c'est moins de peine", x)


_SAISONS = ("reposer", "bruler_champ", "labourer", "fumer_terre", "trier", "semer", "bon_jour", "planter", "arroser")  # l'annee du paysan


# « Pour garder le savoir, on suit les vents et les courants » : aucun rapport (le septieme joueur neuf). Ici, le savoir est ce que l'on transmet.
_S_ENSEIGNE = {"lire_eau": "Les anciens apprennent aux jeunes à lire les vents et les courants", "guetter_ciel": "Les anciens apprennent aux jeunes à lire le ciel"}


def _effet_technique(t: Technique, mat) -> str:
    ch, sorte = t.chaine, rend(t.chaine)
    fait, pour = MOTS_USAGES[t.usage][:2]
    b = ch[-1]

    def dire(l):
        return _on(_dit(MOTS[l].on, "m", mat, ch))
    if t.usage == "retenir" and b in _S_ENSEIGNE:
        return _S_ENSEIGNE[b]
    if t.d_ou == "moins" and t.quoi in MOTS and t.quoi not in ch and GESTES[t.quoi].rend == sorte:
        return _premiere(f"Pour {pour}, {dire(b)}, sans {_dit(MOTS[t.quoi].inf, 'm', mat, ch)} : moins de peine", f"Pour {pour}, {dire(b)}, avec moins de peine")
    # La phrase dit la meme chose que le nom : le geste neuf s'il s'entend dans le nom, sinon le plus remarquable.
    ordre = [l for l in _ordre(t) if l not in ("semer", "suivre") or len(ch) == 3]
    if "coque" in ch:  # d'ou l'idee est venue, pas ce que l'on fait : « on assemble des troncs en radeau, on creuse une pirogue, puis on rame » (le sixieme joueur neuf)
        ordre = [l for l in ordre if ch.index(l) >= ch.index("coque")]
    memes = {sorte, "bete"} if sorte == "vivres" or b == "bater" else {sorte}
    parle = [l for l in ordre if GESTES[l].rend in memes or GESTES[l].rend != "bete" and _complements(t.usage, ch, l)]
    phrases = []
    if b == "moudre" and (feu := next((l for l in ("four", "charbon", "souffler") if l in ch), "")):
        # La farine d'abord, le four ensuite : « on enferme le feu dans un four, puis on moud le grain » mettait les gestes a l'envers (le sixieme joueur neuf).
        phrases = [f"Pour {pour}, on moud le grain, puis on cuit les galettes {DIRE['chaud'][feu]}"]
    # Toute la suite des gestes quand elle tient, dans l'ordre ou on les fait (le joueur neuf, 2026-12-29 : « Calendrier, labour et fumier : la
    # phrase dit ni labour ni fumier »). Sans « Pour cultiver » s'il le faut : le metier se lit deja a cote.
    for k in range(min(4, len(parle)), 1, -1):
        suivis = sorted(parle[:k], key=ch.index) + [b]
        if sorte == "pousse":  # aux champs, dans l'ordre ou on les fait (« on sème du grain et on brûle le bois du champ » : le cinquieme joueur neuf)
            suivis = [l for l in sorted(suivis, key=lambda l: _SAISONS.index(l) if l in _SAISONS else -1) if l != "semer" or "bon_jour" not in suivis]
        dits = [dire(suivis[0])]
        for avant, l in zip(suivis, suivis[1:]):
            dits.append(_on(PUIS[l]) if l in PUIS and l != "monter" and GESTES[avant].rend in GESTES[l].prend else dire(l))
        texte = f"{', '.join(dits[:-1])}{' et ' if sorte == 'pousse' else ', puis '}{dits[-1]}"
        phrases += [f"Pour {pour}, {texte}", _haut(texte)]
    for a in parle + [l for l in ordre if l not in parle and GESTES[l].rend in GESTES[b].prend]:
        suite = PUIS.get(b) if GESTES[a].rend in GESTES[b].prend and a != "monter" else None
        lien = "et" if sorte == "pousse" else "puis"
        if sorte == "pousse" and a in _SAISONS and b in _SAISONS:
            if {a, b} == {"semer", "bon_jour"}:
                continue
            x, y = sorted((a, b), key=_SAISONS.index)
            phrases.append(f"Pour {pour}, {dire(x)} et {dire(y)}")
            continue
        phrases.append(f"Pour {pour}, {dire(a)}{' ' if lien == 'et' else ', '}{lien} {_on(suite) if suite else dire(b)}")
    return _premiere(*phrases, f"Pour {pour}, {dire(b)}", _haut(dire(b)))


# Une generation : ce qu'elle a de plus. Le deuxieme jeu de mots sert aux choses qui ne se portent pas (un semis, une loi).
_TRAITS = {
    "puissant": (("plus fort", "plus forte"), ("plus fort", "plus forte"), "On en tire plus qu'avant."),
    "leger": (("plus léger", "plus légère"), ("plus rapide", "plus rapide"), "Il fatigue moins, et l'on s'en sert plus longtemps."),
    "simple": (("plus simple", "plus simple"), ("plus simple", "plus simple"), "Il faut moins de monde pour le faire."),
    "precis": (("plus soigné", "plus soignée"), ("plus soigné", "plus soignée"), "Ce soin ouvre la porte à d'autres inventions."),
}
_NE_SE_PORTE_PAS = {"accord", "signe", "bete", "pousse", "vivres", "chaud", "flot", "force"}


_AU_FEMININ = {"semer", "arroser", "ecrire", "imprimer"}  # l'article ne le dit pas, et la chose qu'ils donnent est au masculin


def generation(x: Generation, toutes=(), chaine=()) -> str:
    """« L'arc plus fort, 3e génération » ; « encore plus fort », si une d'avant (toutes) l'avait deja rendu plus fort. chaine : la chose que l'on a
    refaite. « Pirogue de pêche : meilleure l'an 3, le radeau plus léger » (deux joueurs neufs) : une pirogue n'est plus un radeau, c'est elle qui l'est."""
    reste = pieces(("", *(g for l in plat(chaine)[1:] for g in l.split("+")))) if chaine else [x.geste]
    l = x.geste if x.geste in reste else next((y for y in reste if y in MOTS and GESTES[y].rend == GESTES[x.geste].rend), x.geste)
    mot = MOTS[l]
    fem = mot.savoir.startswith("la ") or l in _AU_FEMININ or mot.savoir.startswith("l'") and mot.genre[:1] in "fF"
    adj = _TRAITS[x.trait][rend((x.geste,)) in _NE_SE_PORTE_PAS][fem]
    if mot.savoir.startswith("les "):
        adj += "s"
    if any(y.trait == x.trait and y.gen < x.gen for y in toutes):
        adj = "encore " + adj
    return f"{_haut(mot.savoir)} {adj}, {x.gen}e génération"


def effet(x, matieres=None) -> str:
    """Une phrase : ce que les gens font autrement."""
    if getattr(x, "dit", ""):
        return x.dit
    if isinstance(x, Generation):
        return _TRAITS[x.trait][2].rstrip(".")
    if isinstance(x, Specialite):
        m = _restes(x.geste.split("+"))
        return f"Des gens ne vivent plus que de cela : {', puis '.join(_on(_dit(MOTS[l].on, 'm', matieres, (l,))) for l in m[-2:])}"
    x = _ouvre(x)
    s = _effet_facon(x, matieres) if isinstance(x, Facon) else _effet_technique(x, matieres)
    if x.usage == "croire":  # « Pour prier, on s'en donne entre familles » (le huitieme joueur neuf) : au ciel
        s = s.replace("on s'en donne entre familles", "on en offre au ciel").replace("on se donne des bêtes entre familles", "on offre des bêtes au ciel")
    return s


def _maitres(savoir: str) -> str:
    """« le labour » : « du labour »."""
    for a, b in (("le ", "du "), ("les ", "des ")):
        if savoir.startswith(a):
            return b + savoir[len(a):]
    return "de " + savoir


def specialite(x) -> str:
    """« Les maîtres du labour et du fumier » : le nom d'un geste neuf dit d'ou il vient."""
    m = _restes((x if isinstance(x, str) else x.geste).split("+"))
    return f"Les maîtres {_maitres(MOTS[m[0]].savoir)}" + (f" et {_maitres(MOTS[m[-1]].savoir)}" if len(m) > 1 else "")


def _restes(m: list) -> list:
    """« Les maîtres du radeau et du balancier », que plus personne n'assemble en radeau (le septieme joueur neuf) : ce qui reste dans la chose faite."""
    return pieces(("", *m)) or m


def geste(l: str) -> str:
    """Le savoir-faire, avec son article : « le labour »."""
    return specialite(l).replace("Les m", "les m") if "+" in l else MOTS[l].savoir


def fait(l: str) -> str:
    """« On assemble une charpente » : le geste, en une phrase qui se tient seule (« On la dresse au-dessus de l'eau » : quoi ?)."""
    return _haut(_on(_dit(MOTS[l].on, "m", None, (l,))))


# CE QU'UNE TERRE DONNE : (« vos gens n'ont plus de bois », ou en trouver). Les cles sont celles de Tribe.terre (arbre.DONNE, arbre.RESSOURCE).
_UN_LIEU = "une terre qui en porte (la carte des ressources)"
DE_LA_TERRE = {
    "bois": ("de bois", "une forêt, une colline ou une vallée"), "eau": ("de rivière", "une vallée, une plaine ou une forêt"), "eau_vive": ("d'eau vive", "une colline, une montagne ou une vallée"),
    "rive": ("de rive", "une côte, une vallée ou un marais"), "herbe": ("d'herbe", "une plaine, une steppe ou une vallée"), "terre": ("de terre à semer", "une plaine, une vallée ou une forêt"),
    "vent": ("de vent", "une plaine, une steppe ou une côte"), "gibier": ("de gibier", "une forêt, une plaine ou une steppe"), "sable": ("de sable", "une côte ou un désert"),
    "fer": ("de pierre de fer", "une colline, une montagne ou un marais"), "roche_noire": ("de roche noire", "une colline"), "sel": ("de sel", "une côte, ou une terre qui en porte"),
    "argile": ("d'argile", _UN_LIEU), "chevres": ("de chèvres", _UN_LIEU), "aurochs": ("d'aurochs", _UN_LIEU), "chevaux": ("de chevaux", _UN_LIEU), "rennes": ("de rennes", _UN_LIEU),
    "ocre": ("d'ocre", _UN_LIEU), "cuivre": ("de cuivre", _UN_LIEU), "etain": ("d'étain", _UN_LIEU), "silex": ("de silex", _UN_LIEU), "obsidienne": ("d'obsidienne", _UN_LIEU),
    "cereales": ("de céréales sauvages", _UN_LIEU), "racines": ("de racines à manger", _UN_LIEU),
}


def grandeur(g: str) -> str:
    return MOTS_GRANDEURS[g]
