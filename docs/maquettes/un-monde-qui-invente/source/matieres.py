"""LES MATIERES (2026-12-26) : ce que la terre donne, et ce que l'on en fait.

Une ligne = une matiere : id | nom | famille | marques de terre ou on la trouve brute | heures pour un kilo |
densite traction compression module ressort choc durete souplesse | autres proprietes | source.
Sans marque : il faut la FAIRE (procedes.py). « heures » compte le travail pour l'avoir au village, prete a servir.
Les nombres sont des ordres de grandeur de manuel (bois secs, metaux recuits, terres courantes).

Les bois, metaux, fibres et peaux gardent les valeurs sur lesquelles schemas_guerre.py est regle.
Absents expres (hors sujet, voir matiere/RAPPORT.txt) : salpetre, soufre, vitriol, feu_liquide, alcool_fort.
Les trois poudres n'ont que des effets en nombres ; leurs marques de terre sont abstraites.
"""
from base import Matiere

TERRES = {
    "foret_froide": "la forêt de résineux et de bouleaux, aux hivers longs",
    "foret_temperee": "la forêt de chênes et de frênes",
    "foret_chaude": "la forêt chaude et humide",
    "steppe": "l'herbe sans arbres",
    "plaine": "la terre profonde que l'on sème",
    "riviere": "l'eau douce qui coule",
    "marais": "la terre noyée",
    "montagne": "les hauteurs, la neige l'été",
    "desert": "le sable et les cailloux, presque sans pluie",
    "cote": "le bord de la mer",
    "cote_seche": "la grève au soleil fort, sans pluie l'été, ou un lac salé",
    "volcan": "les pentes d'un volcan : pierre noire, verre noir, cendre grise",
    "troupeaux": "des bêtes que l'on garde",
    "gibier": "des bêtes que l'on chasse",
    "bambou": "les bois de bambou",
    "palmeraie": "les palmiers",
    "osier": "les saules et l'osier au bord de l'eau",
    "papyrus": "le marais chaud où pousse le papyrus",
    "cotonnier": "le pays chaud où pousse le coton",
    "murier": "les mûriers et leurs vers à soie",
    "hevea": "l'arbre au lait qui rebondit",
    "canne": "la canne à sucre",
    "oleagineux": "les oliviers, le sésame, le lin à graines",
    "calcaire": "la pierre blanche qui se taille",
    "marbre": "la pierre qui se polit",
    "granit": "la roche dure qui affleure",
    "silex": "les rognons de silex",
    "ardoise": "la pierre qui se fend en feuilles",
    "cristal": "les filons de cristal de roche et de mica",
    "gypse": "la pierre à plâtre",
    "kaolin": "la terre blanche",
    "natron": "le lac qui laisse une croûte lavante",
    "alun": "la roche au sel qui resserre la bouche",
    "sel": "le sel dans la terre",
    "houille": "la pierre noire qui brûle",
    "tourbe": "la terre de marais qui brûle",
    "petrole": "l'huile et la poix qui suintent du sol",
    "cuivre_natif": "du cuivre déjà rouge dans la roche",
    "gisement_cuivre": "les pierres vertes et dorées",
    "gisement_etain": "les galets noirs et lourds",
    "gisement_plomb": "la pierre grise qui brille en cubes",
    "gisement_zinc": "la pierre qui jaunit le cuivre",
    "gisement_fer": "la pierre rouge et lourde",
    "gisement_or": "le sable aux paillettes",
    "gisement_mercure": "la pierre vermillon",
    "pierre_d_aimant": "la pierre qui tire le fer",
    "pays_a_poudre": "ce pays peut avoir la poudre qui brûle",
    "pays_a_poudre_vive": "ce pays peut avoir la poudre qui pousse",
    "pays_a_poudre_en_grains": "ce pays peut avoir la poudre qui brise",
}

_C = ("densite", "traction", "compression", "module", "ressort", "choc", "durete", "souplesse")
_BOIS = "tient_chaud=200 energie=16 lisse=.4"  # bois debite et sec, manuels du bois
_T = f"""
if|if|bois|foret_temperee,montagne|.3|670 105 52 10 900 15 2.5 .25|{_BOIS}|
chene|chêne|bois|foret_temperee|.08|720 97 50 12 420 14 2.8 .1|{_BOIS}|
pin|pin|bois|foret_froide,montagne,foret_temperee|.05|510 85 44 11 450 9 1.8 .1|{_BOIS}|
bouleau|bouleau|bois|foret_froide|.06|640 110 54 14 560 14 2.2 .15|{_BOIS}|
frene|frêne|bois|foret_temperee|.1|680 103 51 12 520 20 2.6 .2|{_BOIS}|
bambou|bambou|bois|bambou|.03|700 170 60 17 780 35 2.5 .35|tient_chaud=180 energie=16 lisse=.6 etanche=.8 creux=1|la tige est deja un tube
palmier|palmier|bois|palmeraie|.05|550 60 35 8 330 12 1.8 .2|{_BOIS}|
ebene|ébène|bois|foret_chaude|.6|1100 160 90 17 520 12 3.5 .05|{_BOIS}|
teck|teck|bois|foret_chaude|.12|640 100 58 12 470 11 2.5 .1|{_BOIS} etanche=.5|
osier|osier|bois|osier,riviere|.08|450 70 25 7 420 15 1.5 .8|{_BOIS}|se tresse
saule|saule|bois|riviere,osier|.1|430 60 30 8 380 14 1.6 .3|{_BOIS}|saule et peuplier : le bois du bord de l'eau, meme en steppe
roseau|roseau|bois|marais,riviere,papyrus|.03|290 60 12 6 300 6 1.2 .7|tient_chaud=150 energie=15 lisse=.3 creux=1|creux et leger
silex|silex|pierre|silex|.2|2600 60 400 80 0 .03 7 0|tient_chaud=400|
obsidienne|obsidienne|pierre|volcan|.2|2400 45 300 70 0 .01 5.5 0|tient_chaud=600 clair=.1 lisse=.3|verre naturel
granit|granit|pierre|granit,montagne|.12|2700 12 180 55 0 .08 6.5 0|tient_chaud=500 lisse=.5|
calcaire|calcaire|pierre|calcaire|.05|2300 5 60 35 0 .04 3 0|tient_chaud=600 lisse=.6|
gres|grès|pierre|montagne,desert,riviere|.06|2300 5 80 20 0 .05 6 0|tient_chaud=1500 lisse=.4|roche de quartz : l'ouvrage des hauts fourneaux
basalte|basalte|pierre|volcan|.12|2950 14 250 75 0 .09 6 0|tient_chaud=1000 lisse=.4|poreux et mordant : la meilleure meule
marbre|marbre|pierre|marbre|.15|2700 10 100 55 0 .04 3 0|tient_chaud=600 lisse=.9|
ardoise|ardoise|pierre|ardoise|.08|2750 40 120 80 0 .06 3.5 0|tient_chaud=500 lisse=.8 etanche=.9|se fend en feuilles
cristal|cristal de roche|pierre|cristal|60|2650 50 1100 80 0 .02 7 0|tient_chaud=1000 clair=.95 lisse=.5|rare en gros morceaux
mica|mica|pierre|cristal|8|2850 120 200 170 0 .1 2.5 .3|tient_chaud=700 clair=.6 lisse=.6|feuilles claires qui tiennent au feu
argile|argile|terre|plaine,riviere,marais,montagne,steppe,foret_froide,foret_temperee,foret_chaude|.005|1800 .1 .5 .05 0 .01 1 .6|tient_chaud=1150 etanche=.6 lisse=.7|humide, elle se modele ; cuve de four, elle cuit en servant
kaolin|terre blanche|terre|kaolin|.03|1700 .1 .5 .05 0 .01 1 .5|tient_chaud=1500 lisse=.7|
terre_damee|terre damée|terre|plaine,steppe,riviere,desert,cote,foret_temperee,foret_chaude,foret_froide|.002|1950 .2 2.5 .5 0 .01 1.5 0|tient_chaud=1050|
sable|sable|terre|desert,cote,riviere|.004|1600 0 0 0 0 0 7 0|fusion=1700 tient_chaud=1400|
gypse|gypse|terre|gypse|.03|2300 4 20 35 0 .02 2 0|tient_chaud=120 lisse=.6|
cendre_volcanique|cendre de volcan|terre|volcan|.01|1000 0 .5 0 0 0 5 0|tient_chaud=900|
brique_crue|brique crue|terre|||1700 .2 2 .3 0 .01 1.5 0|tient_chaud=1100|
brique_cuite|brique cuite|terre|||1800 1.5 15 10 0 .02 3.5 0|tient_chaud=1100 etanche=.3|
terre_cuite|terre cuite|terre|||1850 8 30 15 0 .02 3.5 0|tient_chaud=1000 etanche=.4 lisse=.5|poreuse
terre_vernie|terre vernie|terre|||1950 10 40 20 0 .02 5 0|tient_chaud=950 etanche=1 lisse=.6|
terre_refractaire|terre à creuset|terre|||2000 6 40 25 0 .03 5 0|tient_chaud=1600 etanche=.6|
gres_cuit|grès cuit|terre|||2250 25 200 55 0 .03 6 0|tient_chaud=1150 etanche=1 lisse=.6|pot vitrifie
porcelaine|porcelaine|terre|||2400 45 450 70 0 .04 6.5 0|tient_chaud=1250 etanche=1 lisse=.9 clair=.15|
platre|plâtre|terre|||1100 2 8 5 0 .01 2 0|tient_chaud=150 lisse=.9|fond a la pluie
chaux|chaux|terre|||900 0 0 0 0 0 2 0|tient_chaud=1500 lisse=.7|
mortier|mortier de chaux|terre|||1700 .3 2.5 3 0 .01 3 0|tient_chaud=500 lisse=.7|
beton_de_cendre|béton de cendre|terre|||1900 .8 10 8 0 .02 4 0|tient_chaud=400 etanche=.6|durcit sous l'eau
ciment|ciment|terre|||2300 2.5 30 28 0 .03 5 0|tient_chaud=400 etanche=.7|
cuivre|cuivre|metal|cuivre_natif|40|8930 300 300 120 35 300 3 .35|fusion=1085 tient_chaud=500 conduit=1 lisse=.6 etanche=1|natif : a piquer dans la roche
etain|étain|metal|||7290 15 15 45 1 60 1.5 .5|fusion=232 tient_chaud=100 conduit=.15 lisse=.8 etanche=1|
plomb|plomb|metal|||11340 15 15 16 .4 60 1.5 .6|fusion=327 tient_chaud=120 conduit=.08 lisse=.7 etanche=1|
zinc|zinc|metal|||7140 110 110 100 8 15 2.5 .2|fusion=420 tient_chaud=150 conduit=.28 etanche=1|
or|or|metal|gisement_or|5000|19300 120 120 78 4 200 2.5 .7|fusion=1064 tient_chaud=500 conduit=.75 lisse=.8 etanche=1|lavage du sable : pres d'un gramme par jour
argent|argent|metal|||10490 170 170 83 12 150 2.6 .5|fusion=962 tient_chaud=450 conduit=1 lisse=.9 etanche=1|
bronze|bronze|metal|||8780 450 450 110 70 80 3.8 .15|fusion=950 tient_chaud=400 conduit=.15 lisse=.8 etanche=1|dix pour cent d'etain
laiton|laiton|metal|||8500 400 400 105 90 90 3.5 .25|fusion=930 tient_chaud=350 conduit=.28 lisse=.8 etanche=1|
fer_doux|fer|metal|||7750 330 330 195 25 200 4 .25|fusion=1530 tient_chaud=600 conduit=.17 aimant=.3 lisse=.5 etanche=1|
acier|acier|metal|||7800 800 800 205 130 60 6 .15|fusion=1480 tient_chaud=500 conduit=.1 aimant=.7 lisse=.6 etanche=1|
acier_fin|acier fin|metal|||7820 1200 1200 207 300 70 6.7 .2|fusion=1450 tient_chaud=450 conduit=.1 aimant=.9 lisse=.7 etanche=1|
fonte|fonte|metal|||7200 150 700 110 12 8 6 0|fusion=1180 tient_chaud=650 conduit=.02 aimant=.2 etanche=1|se casse net
mercure|vif-argent|metal|gisement_mercure|60|13530 0 0 0 0 0 0 1|conduit=.02 etanche=0|metal qui coule
malachite|pierre verte|minerai|gisement_cuivre|.4|3900 5 50 0 0 .02 3.7 0||minerai trie a la main
chalcopyrite|pierre dorée|minerai|gisement_cuivre|.2|4200 5 50 0 0 .02 3.7 0||le gros des gisements, difficile
cassiterite|galet noir|minerai|gisement_etain|3|7000 5 100 0 0 .02 6.5 0||lave dans le lit des rivieres
galene|pierre grise en cubes|minerai|gisement_plomb|.3|7500 2 20 0 0 .01 2.5 0||
calamine|pierre à laiton|minerai|gisement_zinc|.4|4000 3 40 0 0 .02 4.5 0||
hematite|pierre rouge|minerai|gisement_fer|.15|5200 5 100 0 0 .02 6 0||
limonite|fer des marais|minerai|marais,foret_froide,gisement_fer|.25|3800 1 10 0 0 .01 4.5 0||tres repandu
cinabre|vermillon|minerai|gisement_mercure|8|8100 1 10 0 0 .01 2.3 0|lisse=.3|couleur
aimant|pierre d'aimant|minerai|pierre_d_aimant|5|5200 10 100 0 0 .03 6 0|aimant=1|
lin|lin|fibre|plaine,riviere|3|1480 700 0 55 600 5 0 .9|tient_chaud=150|roui, peigne
chanvre|chanvre|fibre|plaine,steppe,foret_temperee|2.5|1480 600 0 50 500 5 0 .85|tient_chaud=150|
ortie|ortie|fibre|foret_temperee,foret_froide,riviere|6|1500 550 0 45 500 5 0 .85|tient_chaud=150|
coton|coton|fibre|cotonnier|1.5|1520 400 0 8 900 5 0 1|tient_chaud=150|egrene a la main
laine|laine|fibre|troupeaux|1|1310 170 0 3 900 5 0 1|tient_chaud=130|
soie|soie|fibre|murier|40|1340 550 0 12 2500 20 0 1|tient_chaud=140 lisse=.6|
sisal|fibre de feuille|fibre|desert,foret_chaude,palmeraie|1.5|1450 450 0 15 400 5 0 .6|tient_chaud=130|sisal, palmier, coco
tendon|tendon|fibre|troupeaux,gibier|6|1100 120 0 1.2 2500 30 0 .7||
crin|crin|fibre|troupeaux|3|1300 200 0 5 1200 10 0 .8||
paille|paille|fibre|plaine,steppe,marais|.02|110 40 .1 2 50 1 0 .6|tient_chaud=120 energie=14|chaume, herbe, jonc
fil|fil|fibre|||1450 350 0 20 600 5 0 .84|tient_chaud=140|dix kilometres au kilo
toile|toile|fibre|||900 60 0 2 400 15 0 .8|tient_chaud=140 lisse=.7 clair=.15|deux cents grammes au metre carre
feutre|feutre|fibre|||250 3 .3 .1 100 20 0 .7|tient_chaud=130|
corde|corde|fibre|||900 250 0 5 300 40 0 .65|tient_chaud=130|la corde perd la moitie de la force du fil
corde_d_herbe|corde d'herbe|fibre|||600 60 0 1 100 15 0 .55|tient_chaud=100|
peau_brute|peau crue|peau|troupeaux,gibier|.8|1200 60 0 1.5 300 25 2 .4|tient_chaud=80 etanche=.7 clair=.15|se raidit en sechant
boyau|boyau|peau|troupeaux,gibier|5|1250 230 0 3 1800 20 0 .9|etanche=.9 clair=.3|
cuir|cuir|peau|||950 25 10 .15 400 20 1.5 .8|tient_chaud=110 etanche=.8 lisse=.5|
parchemin|parchemin|peau|||1300 60 0 3 200 10 1.5 .5|tient_chaud=100 lisse=.95 clair=.3|
corne|corne|corne|troupeaux,gibier|2|1280 120 130 2.5 1500 25 2.5 .2|tient_chaud=120 etanche=1 clair=.35 lisse=.6|
os|os|corne|troupeaux,gibier|.5|1950 140 170 18 250 2 3.5 0|tient_chaud=200 lisse=.6|
coquille|coquille|corne|cote,cote_seche|.15|2700 60 200 50 0 .4 3.5 0|tient_chaud=600 lisse=.7|coraux et grands coquillages compris
ivoire|ivoire|corne|foret_chaude|25|1850 100 150 12 300 3 2.8 0|tient_chaud=150 lisse=.95|
sel|sel|sel|sel|.15|2160 1 20 0 0 0 2 0|garde=5000|
natron|natron|sel|natron|.1|2200 1 10 0 0 0 1.5 0||
alun|alun|sel|alun|.8|1700 1 10 0 0 0 2 0||
soude|cendre d'algues|sel|cote,cote_seche|.6|1000 0 0 0 0 0 1 0||
potasse|sel de cendre|sel|||2000 0 0 0 0 0 1 0||
cendre|cendre|sel|foret_froide,foret_temperee,foret_chaude,plaine,steppe,montagne,desert,cote|.05|600 0 0 0 0 0 1 0|tient_chaud=1000|du foyer
bois_sec|bois à brûler|combustible|foret_froide,foret_temperee,foret_chaude,palmeraie,osier|.08|550 60 35 9 300 8 1.5 .1|energie=15|un homme en coupe cent kilos par jour
broussaille|broussaille|combustible|steppe,desert,montagne,cote,plaine|.25|200 10 2 2 50 2 1 .5|energie=14|ramassee brin a brin
bouse|bouse sèche|combustible|troupeaux|.12|500 0 .5 0 0 .1 .5 0|energie=13|
tourbe|tourbe|combustible|tourbe|.12|600 0 .5 0 0 .1 .5 0|energie=14|
houille|houille|combustible|houille|.2|1300 1 15 3 0 .02 2.5 0|energie=27|
petrole|huile de pierre|combustible|petrole|.4|850 0 0 0 0 0 0 1|energie=43 etanche=0|puisee au suintement
bitume|bitume|combustible|petrole|.15|1050 1 1 0 0 5 .5 .7|energie=38 etanche=1 fusion=90|
resine|résine|combustible|foret_froide,montagne|2|1070 5 20 2 0 .1 2 .1|energie=38 etanche=.9 fusion=100 clair=.2|
graisse|suif|combustible|troupeaux,gibier|1.2|900 0 0 0 0 0 0 .8|energie=39 mange=37 garde=20 fusion=45 etanche=.6|
cire|cire|combustible|foret_temperee,foret_chaude,plaine|12|960 1 1 .2 0 .5 .5 .6|energie=42 fusion=63 etanche=1 lisse=.7|
charbon_de_bois|charbon de bois|combustible|||250 0 2 0 0 .02 1 0|energie=29 tient_chaud=2000|
coke|charbon cuit|combustible|||900 1 15 0 0 .05 3 0|energie=28 tient_chaud=2000|porte le poids du minerai
poix|poix|combustible|||1080 2 5 .5 0 1 1 .4|energie=37 etanche=1 fusion=80|
poudre_lente|poudre qui brûle|poudre|pays_a_poudre|3|900 0 0 0 0 0 0 0|energie=2 gaz=.1|effet seul : brule fort
poudre_vive|poudre qui pousse|poudre|pays_a_poudre_vive|8|950 0 0 0 0 0 0 0|energie=2.5 gaz=.45|effet seul : pousse
poudre_en_grains|poudre en grains|poudre|pays_a_poudre_en_grains|14|1000 0 0 0 0 0 0 0|energie=2.8 gaz=.75|effet seul : brise
eau|eau|liquide|riviere,marais,plaine,montagne,foret_froide,foret_temperee,foret_chaude,palmeraie|.001|1000 0 0 2 0 0 0 1||
eau_de_mer|eau de mer|liquide|cote,cote_seche|.001|1025 0 0 2 0 0 0 1||trente-cinq grammes de sel au litre
saumure|eau très salée|liquide|cote_seche,sel|.002|1150 0 0 2 0 0 0 1||flaque au soleil, ou source salee
glace|glace|liquide|montagne,foret_froide|.02|917 1 5 9 0 .001 1.5 0|clair=.7 etanche=1 tient_chaud=0|
huile|huile|liquide|||920 0 0 0 0 0 0 1|energie=37 mange=37 garde=52|
vin|vin|liquide|||990 0 0 0 0 0 0 1|mange=3 garde=52|
vinaigre|vinaigre|liquide|||1010 0 0 0 0 0 0 1|garde=200|
eau_de_chaux|lait de chaux|liquide|||1030 0 0 0 0 0 0 1|lisse=.6|blanchit les murs, epile les peaux
grain|grain|aliment|plaine,riviere,foret_temperee|.5|750 0 0 0 0 0 1 0|mange=14 garde=60 energie=15|semis et moisson compris
racine|racine|aliment|foret_chaude,montagne,foret_temperee|.25|650 0 0 0 0 0 1 .1|mange=3.8 garde=12|
fruit|fruit|aliment|foret_temperee,foret_chaude,palmeraie,oleagineux|.3|600 0 0 0 0 0 .5 .5|mange=2.5 garde=2|
graine_huile|graine à huile|aliment|oleagineux,plaine|.6|600 0 0 0 0 0 1 0|mange=22 garde=30 energie=22|
canne|canne à sucre|aliment|canne|.05|1000 0 0 0 0 0 1 .3|mange=2 garde=.5|
viande|viande|aliment|troupeaux,gibier|2|1050 0 0 0 0 0 0 .8|mange=8 garde=.4|
poisson|poisson|aliment|cote,riviere|.8|1050 0 0 0 0 0 0 .8|mange=5 garde=.2|
lait|lait|aliment|troupeaux|.3|1030 0 0 0 0 0 0 1|mange=2.8 garde=.2|
miel|miel|aliment|foret_temperee,foret_chaude,plaine|4|1420 0 0 0 0 0 0 1|mange=12.7 garde=1000|
farine|farine|aliment|||550 0 0 0 0 0 0 0|mange=14.5 garde=8|
pain|pain|aliment|||350 0 0 0 0 0 .5 .3|mange=10.5 garde=1|
viande_sechee|viande séchée|aliment|||900 0 0 0 0 0 1 .3|mange=17 garde=52|
viande_salee|viande salée|aliment|||1100 0 0 0 0 0 0 .5|mange=10 garde=45|
poisson_sale|poisson salé|aliment|||1100 0 0 0 0 0 0 .5|mange=7 garde=40|
poisson_sec|poisson sec|aliment|||400 0 0 0 0 0 1 .1|mange=14 garde=100|
fromage|fromage|aliment|||1080 0 0 0 0 0 .5 .3|mange=15 garde=30|
fruit_sec|fruit sec|aliment|||700 0 0 0 0 0 .5 .5|mange=11 garde=50|
sucre|sucre|aliment|||1590 1 5 0 0 0 2 0|mange=17 garde=1000|
verre|verre|verre|||2500 40 900 70 0 .01 5.5 0|fusion=1000 tient_chaud=450 clair=.6 etanche=1|verdatre, bulles
verre_clair|verre clair|verre|||2500 50 1000 70 0 .01 5.5 0|fusion=1050 tient_chaud=450 clair=.95 etanche=1|
papier|papier|papier|||800 40 0 3 300 5 0 .9|tient_chaud=120 lisse=1 clair=.3 energie=16|
ecorce_battue|écorce battue|papier|foret_chaude,murier|6|450 15 0 1 150 5 0 .85|tient_chaud=120 lisse=.7 energie=15|
papyrus|papyrus|papier|papyrus|4|600 30 0 2 200 3 0 .6|tient_chaud=120 lisse=.85 energie=15|
latex|lait d'arbre|autre|hevea|.8|950 0 0 0 0 0 0 1||
caoutchouc|gomme|autre|||930 15 0 .002 2500 60 0 1|tient_chaud=60 etanche=1 energie=40|colle a la chaleur, durcit au froid
colle|colle|autre|||1200 30 60 3 0 1 2 .1|etanche=.4|craint l'eau
encre|encre|autre|||1000 0 0 0 0 0 0 1||noir de fumee et colle
savon|savon|autre|||1000 0 1 0 0 0 .5 .5||
encens|encens|autre|desert|3|1000 1 5 0 0 .1 1 .1|energie=25|
"""


def _lire(texte):
    out = []
    for ligne in texte.strip().splitlines():
        i, nom, fam, brute, h, nums, plus, src = ligne.split("|")
        props = {k: float(x) for k, x in zip(_C, nums.split()) if float(x)}
        props |= {k: float(x) for k, x in (mot.split("=") for mot in plus.split()) if float(x)}
        out.append(Matiere(i, nom, fam, props, tuple(brute.split(",")) if brute else (), float(h or 1.0), src or "ordre de grandeur, manuels"))
    return out


MATIERES = _lire(_T)
