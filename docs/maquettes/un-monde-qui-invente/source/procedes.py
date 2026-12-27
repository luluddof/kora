"""LES TRANSFORMATIONS D'ATELIER (2026-12-26) : ce qu'une matiere devient quand on la travaille.

Une ligne = id | geste | entrees « selecteur kilos ; ... » pour UN kilo produit | niveau d'atelier demande |
sortie | heures de travail par kilo | le signe que l'on remarque | gestes de tous les jours ou il arrive par hasard | source.
Plusieurs lignes peuvent donner la meme matiere : cout_matieres garde la moins chere que l'on sache faire ICI.
FEU = n'importe quel combustible ordinaire ; le prix choisit (bois, tourbe, bouse, houille).
Niveaux : chaleur en degres ; air 0 (feu etouffe) a 3 (feu souffle) ; coulee en kilos ; force en kilowatts.
"""
from base import Procede

FEU = "famille:combustible,energie>12"

_T = """
brique_crue|mouler la boue, sécher au soleil|argile 1.1||brique_crue|.004|la boue du mur garde la forme du panier|macon,cultiver,potier|cent briques par jour et par homme
brique_cuite|cuire la brique en tas|brique_crue 1.1;FEU .3|chaleur=850|brique_cuite|.004|le mur qui a brûlé ne fond plus sous la pluie|macon,potier,cuisiner|0,2 a 0,4 kg de bois au kilo
terre_cuite|cuire l'argile au feu|argile 1.2;FEU 1|chaleur=650|terre_cuite|.1|la terre du foyer est devenue dure|cuisiner,potier,offrir_au_feu|un kilo de bois par kilo de pot
terre_vernie|recuire sous la cendre|terre_cuite 1;potasse .08;sable .05;FEU .8|chaleur=950 finesse=1|terre_vernie|.05|là où la cendre est tombée, le pot brille et ne boit plus|potier,verrier|ordre de grandeur
gres_cuit|cuire plus fort et plus long|argile 1.3;FEU 2|chaleur=1200|gres_cuit|.12|le pot resté au plus chaud sonne comme une cloche|potier,fondre|ordre de grandeur
terre_refractaire|cuire la terre blanche|kaolin 1.3;FEU 1.5|chaleur=1100|terre_refractaire|.05|ce pot-là ne s'affaisse pas dans le grand feu|potier,fondre|ordre de grandeur
porcelaine|broyer, laver, cuire à blanc|kaolin 1.2;famille:pierre,durete>5.5 .3;FEU 4|chaleur=1300 finesse=3|porcelaine|.5|la terre blanche laisse passer le jour|potier,chercher_l_immortalite|ordre de grandeur
platre|griller la pierre tendre, mouiller|gypse 1.25;FEU .15|chaleur=150|platre|.01|la pierre du foyer, en poudre et mouillée, redevient dure|cuisiner,macon|ordre de grandeur
chaux|cuire la pierre blanche|calcaire 1.85;FEU 1.2|chaleur=900|chaux|.01|la pierre du four fume quand la pluie la touche|macon,potier,fondre|un four de campagne : un a deux kilos de bois
chaux_de_marbre|brûler le marbre|marbre 1.85;FEU 1.2|chaleur=900|chaux|.02|la vieille statue tombée au feu est devenue blanche et molle|macon,offrir_au_feu|ordre de grandeur
chaux_de_coquilles|brûler les coquilles|coquille 1.85;FEU 1.2|chaleur=900|chaux|.01|le tas de coquilles brûlé fait une pâte blanche qui durcit|pecher,cuisiner,macon|coraux et coquilles des îles
eau_de_chaux|éteindre la chaux dans l'eau|chaux .05;eau 1||eau_de_chaux|.005|l'eau de chaux laisse le mur blanc|macon,tanner|
mortier|mêler chaux et sable|chaux .2;sable .8||mortier|.005|le sable collé à la chaux ne se détache plus|macon|un pour quatre
beton_de_cendre|mêler chaux, cendre de volcan et cailloux|chaux .12;cendre_volcanique .3;famille:pierre,compression>50 .5||beton_de_cendre|.004|ce mortier-là durcit même sous l'eau|macon,naviguer|recette romaine, simplifiee
beton_de_brique|mêler chaux, brique pilée et cailloux|chaux .15;brique_cuite .3;famille:pierre,compression>50 .5|finesse=1|beton_de_cendre|.006|la brique pilée fait un mortier qui boit moins|macon,potier|
ciment|cuire ensemble pierre blanche et argile, broyer|calcaire 1.3;argile .3;FEU 1|chaleur=1400 finesse=3 mesure=2|ciment|.01|le morceau trop cuit, pilé, prend plus dur que les autres|macon|
verre|fondre le sable au natron|sable .7;natron .3;calcaire .1;FEU 5|chaleur=1050|verre|.2|une goutte claire a coulé dans la cendre|potier,fondre,offrir_au_feu|un kilo de verre : bien des kilos de bois
verre_a_la_cendre|fondre le sable au sel de cendre|sable .6;potasse .35;calcaire .1;FEU 6|chaleur=1150|verre|.2|le sable et la cendre ont pris en une croûte verte|verrier,potier,fondre|
verre_d_algues|fondre le sable à la cendre d'algues|sable .65;soude .5;FEU 6|chaleur=1100|verre|.25|sur la grève, le feu d'algues laisse du verre|naviguer,pecher,verrier|
verre_clair|choisir un sable blanc, refondre|verre .9;sable .2;FEU 6|chaleur=1200 purete=3 finesse=2|verre_clair|.5|le sable lavé donne un verre sans vert|verrier|
sel_au_soleil|laisser sécher la flaque|saumure 6||sel|.03|la flaque de la grève laisse une croûte blanche|pecher,saler,naviguer|marais salants
sel_au_feu|bouillir l'eau de mer enrichie|eau_de_mer 20;FEU 5|chaleur=100|sel|.1|la marmite oubliée est blanche au fond|cuisiner,saler,pecher|l'eau passee sur le sable sale demande deux fois moins de feu
sel_de_source|bouillir l'eau salée du puits|saumure 6;FEU 3|chaleur=100|sel|.08|les bêtes lèchent la pierre autour de la source|elever,saler,chasser|
potasse|laver la cendre, faire sécher l'eau|cendre 8;eau 20;FEU 3||potasse|.3|l'eau de cendre glisse entre les doigts et laisse un sel|cuisiner,teindre,nettoyer_l_etable|
charbon_de_bois|étouffer le feu sous la terre|bois_sec 5|chaleur=400|charbon_de_bois|.06|le bois du feu étouffé reste noir, léger, et brûle sans fumée|cuisiner,charbonner,forger|rendement un cinquieme
charbon_de_broussaille|étouffer le feu sous la terre|broussaille 6|chaleur=400|charbon_de_bois|.1|le feu de racines couvert de sable reste noir|charbonner,cuisiner,elever|deserts et steppes : acacia, saxaoul
coke|étouffer la houille|houille 1.6|chaleur=900|coke|.01|la houille étouffée ne sent plus et chauffe mieux|charbonner,brasser,fondre|
poix|faire suer le bois gras|pin 6;FEU .5|chaleur=400|poix|.3|le bois gras pleure noir au bord du feu|charbonner,naviguer,charpenter|
encre|mêler suie et colle|bois_sec 2;colle .3;eau .5||encre|.5|la suie de la lampe noircit les doigts et ne part pas|teindre,compter,cuisiner|
cuivre_de_pierre_verte|chauffer la pierre verte au charbon|malachite 3.5;charbon_de_bois 10|chaleur=1100|cuivre|1.5|une perle rouge brille au fond du four|potier,fondre,offrir_au_feu|dix a vingt kilos de charbon dans les petits fours
cuivre_de_pierre_doree|griller la pierre dorée, puis la fondre|chalcopyrite 8;FEU 15;charbon_de_bois 10|chaleur=1200 air=1.5 coulee=5 mesure=1|cuivre|1|la pierre dorée grillée plusieurs fois finit par rougir|fondre,miner|
etain|chauffer le galet noir au charbon|cassiterite 1.6;charbon_de_bois 4|chaleur=1000|etain|.8|un métal blanc coule du galet noir|fondre,potier|
plomb|griller la pierre grise|galene 1.4;FEU 2|chaleur=800|plomb|.2|des gouttes lourdes sous le foyer|cuisiner,fondre,miner|fond au feu de bois
argent|souffler longtemps sur le plomb fondu|plomb 300;FEU 250|chaleur=950 air=1.5 purete=1.5|argent|80|le plomb s'en va en croûte, il reste un grain blanc|fondre,compter|quelques grammes d'argent par kilo de plomb
bronze|fondre ensemble cuivre et étain|cuivre .92;etain .1;charbon_de_bois 1.5|chaleur=1050 coulee=1|bronze|.5|le cuivre mêlé d'étain coule mieux et sort plus dur|fondre,forger|dix pour cent d'etain
laiton|cuire le cuivre dans la pierre à laiton|cuivre .75;calamine .8;charbon_de_bois 2|chaleur=950 mesure=1|laiton|.6|avec cette pierre, le cuivre devient jaune comme l'or|fondre,chercher_l_immortalite|
zinc|chauffer en pot fermé, refroidir la vapeur|calamine 4;charbon_de_bois 5;terre_refractaire .5|chaleur=1100 purete=3.5|zinc|1|une fumée blanche se pose en métal sous le couvercle|fondre,chercher_l_immortalite|
fer_du_marais|chauffer sans fondre, battre l'éponge|limonite 6;charbon_de_bois 14|chaleur=1200 air=0.9|fer_doux|6|une éponge lourde reste au fond et s'aplatit sous le marteau|fondre,forger,potier|essais de fours : 9 a 14 kilos de charbon par kilo de loupe
fer_de_la_pierre_rouge|chauffer sans fondre, battre l'éponge|hematite 4.5;charbon_de_bois 12|chaleur=1200 air=0.9|fer_doux|5|une éponge lourde reste au fond et s'aplatit sous le marteau|fondre,forger,potier|
fonte|souffler si fort que le fer coule|hematite 2.2;charbon_de_bois 4;calcaire .3|chaleur=1400 air=2.3 coulee=100 force=.7|fonte|.3|le fer a coulé comme de l'eau, puis il casse comme du verre|fondre|haut fourneau au bois : 3 a 6 kilos de charbon
fonte_du_marais|souffler si fort que le fer coule|limonite 2.9;charbon_de_bois 5.5|chaleur=1400 air=2.3 coulee=100 force=.7|fonte|.3|le fer a coulé comme de l'eau, puis il casse comme du verre|fondre|
fonte_au_coke|charger un four très haut|hematite 2.3;coke 2;calcaire .5|chaleur=1500 air=2.8 coulee=500 force=5|fonte|.08|le charbon de houille porte plus de pierre sans s'écraser|fondre|
fer_affine|refondre la fonte dans le vent|fonte 1.35;charbon_de_bois 1.5|chaleur=1300 air=2.3|fer_doux|1|la fonte fondue deux fois redevient souple|forger,fondre|
fer_brasse|brasser la fonte loin du charbon|fonte 1.1;houille 1.5|chaleur=1400 coulee=100 force=2 mesure=2|fer_doux|.4|la fonte que l'on remue s'épaissit en pâte|fondre|
acier_long_feu|enfermer le fer dans le charbon, une semaine|fer_doux 1.05;charbon_de_bois 3|chaleur=950 mesure=1|acier|4|la lame oubliée dans la braise coupe mieux|forger|
acier_du_melange|cuire ensemble fer et fonte|fer_doux .75;fonte .35;charbon_de_bois 2|chaleur=1300 air=2|acier|1.5|le fer trempé dans la fonte durcit sans casser|forger,fondre|
acier_souffle|souffler l'air dans la fonte liquide|fonte 1.15;coke .1|chaleur=1600 air=3 coulee=1000 force=100 mesure=3|acier|.02|le vent qui traverse la fonte la chauffe au lieu de la refroidir|fondre|
acier_fin|fondre l'acier en pot fermé|fer_doux 1.1;charbon_de_bois 6;terre_refractaire .4|chaleur=1450 coulee=1 mesure=2|acier_fin|6|le petit lingot du pot montre des ondes quand on le polit|forger,fondre|
fil_au_fuseau|tordre à la main|famille:fibre,souplesse>.84 1.1||fil|140|la touffe roulée sur la cuisse devient un fil|tisser,corder,elever|dix kilometres au kilo, 60 a 80 metres par heure
fil_a_la_roue|tordre à la roue|famille:fibre,souplesse>.84 1.1|precision=1 assemblage=1.5|fil|40|la roue du potier tord le brin toute seule|tisser,potier|
fil_a_la_machine|étirer et tordre cent fils à la fois|famille:fibre,souplesse>.84 1.1|precision=3 force=2 assemblage=3|fil|1.5|une seule roue mène dix broches|tisser|
toile_a_la_main|croiser les fils tendus|fil 1.05||toile|30|le panier tressé, mais en fil|tisser|un dixieme a un cinquieme de metre carre par heure
toile_a_pedales|lever les fils au pied|fil 1.05|assemblage=2 precision=1|toile|10|le pied tire, les deux mains lancent|tisser|
toile_a_la_machine|lancer la navette par la roue|fil 1.05|precision=3 force=2 assemblage=3|toile|1|la roue lève, pousse et frappe|tisser|
feutre|fouler la laine mouillée|laine 1.2;eau 2||feutre|4|la laine mouillée sous la selle ne se défait plus|elever,tanner|
corde|tordre plusieurs brins à l'envers|famille:fibre,traction>250 1.1||corde|1|deux brins tordus à l'envers se tiennent seuls|corder,tisser,pecher|
corde_d_herbe|tresser l'herbe|paille 1.4||corde_d_herbe|.3|une poignée d'herbe tordue porte un enfant|corder,elever|
cuir_a_l_ecorce|tremper avec l'écorce de chêne|peau_brute 1.7;chene 2||cuir|2|la peau oubliée dans la mare aux écorces n'a pas pourri|tanner,chasser,elever|des mois d'attente, peu de travail
cuir_a_la_graisse|graisser, étirer, fumer|peau_brute 1.5;graisse .3||cuir|4|la peau graissée et fumée reste souple|tanner,fumer_viande,chasser|
cuir_a_l_alun|frotter de sel et d'alun|peau_brute 1.5;alun .2;sel .1||cuir|2|la roche qui resserre la bouche resserre aussi la peau|tanner,teindre|
parchemin|épiler à la chaux, tendre, racler|peau_brute 2.5;chaux .3||parchemin|8|la peau tendue sur le cadre sèche plate et blanche|tanner|
colle|bouillir les peaux|peau_brute 2.5;FEU 1||colle|.5|la soupe de peaux colle aux doigts, puis durcit|cuisiner,tanner|
colle_d_os|bouillir les os|os 5;FEU 3||colle|.8|le bouillon d'os prend en gelée|cuisiner|
savon|bouillir graisse et sel de cendre|graisse .8;potasse .3;FEU .3||savon|.3|la graisse tombée dans la cendre lave les mains|cuisiner,offrir_au_feu,nettoyer_l_etable|
savon_a_l_huile|bouillir huile et natron|huile .8;natron .3;FEU .3||savon|.3|l'huile et le natron font une pâte qui mousse|cuisiner,teindre|
caoutchouc|fumer le lait de l'arbre|latex 3;FEU 1||caoutchouc|1.5|le lait de l'arbre, fumé, rebondit|fumer_viande,jouer_de_la_musique,cultiver|
papier_d_ecorce|battre l'écorce, étaler sur un tamis|ecorce_battue 1.2;potasse .05;eau 20|finesse=1|papier|2|la bouillie d'écorce sèche en feuille sur la natte|tisser,teindre,nettoyer_l_etable|
papier_de_chiffon|battre les vieilles toiles, étaler|famille:fibre,souplesse>.84 1.3;eau 20|finesse=2|papier|3|la charpie noyée dans la cuve fait une feuille|tisser,teindre|
papier_au_moulin|battre au marteau d'eau|famille:fibre,souplesse>.84 1.3;eau 20|finesse=2 force=1.5 assemblage=2|papier|1|le marteau à drap fait aussi la pâte à papier|tisser,teindre|
papier_de_bois|râper le bois à la machine|pin 2.2;eau 20;FEU 1.5|finesse=4 force=30 precision=3|papier|.05|le nid de guêpes est du papier de bois|charpenter,observer_le_ciel|
farine_a_la_main|frotter sur la pierre|grain 1.1||farine|.9|la pierre creusée garde une poudre blanche|cuisiner|un kilo par heure au plus
farine_a_la_meule|tourner la meule|grain 1.1|assemblage=1|farine|.4|la pierre qui tourne ne s'arrête jamais pour revenir|cuisiner,potier|
farine_au_moulin|laisser tourner l'eau ou la bête|grain 1.1|force=1 assemblage=2|farine|.02|la meule tourne sans personne|cuisiner|
pain|cuire la pâte|farine .72;FEU .6|chaleur=200|pain|.05|la bouillie tombée sur la pierre chaude a levé|cuisiner,brasser|
viande_sechee|couper mince, laisser au vent|viande 3.2||viande_sechee|.4|la viande oubliée au vent est dure et bonne|chasser,cuisiner|
viande_fumee|pendre au-dessus du feu|viande 3;bois_sec 2||viande_sechee|.25|celle qui pendait dans la fumée n'a pas de mouches|fumer_viande,cuisiner|
viande_salee|frotter de sel, mettre en pot|viande 1.3;sel .2||viande_salee|.05|la bête prise dans la mare salée est restée bonne|saler,chasser|
poisson_sale|ouvrir, coucher dans le sel|poisson 1.4;sel .25||poisson_sale|.05|le poisson de la flaque salée se garde|pecher,saler|
poisson_sec|pendre au vent froid|poisson 4.5||poisson_sec|.15|le poisson du séchoir sonne comme du bois|pecher|
fromage|laisser prendre le lait, égoutter|lait 9||fromage|.3|le lait porté dans la panse du veau a pris|elever,cuisiner|
vin|laisser travailler le jus|fruit 1.4||vin|.06|le jus oublié bouillonne sans feu|cuisiner,brasser,offrir_au_feu|
vinaigre|laisser le vin ouvert|vin 1.1||vinaigre|.01|le vin laissé ouvert est aigre, et les légumes s'y gardent|brasser,cuisiner|
sucre|écraser la canne, cuire le jus|canne 12;FEU 5|chaleur=110|sucre|.5|le jus trop cuit fait des grains au fond|cuisiner,brasser|
fruit_sec|laisser sécher au soleil|fruit 4||fruit_sec|.1|les fruits du toit sont secs et doux|cuisiner,cultiver|
huile|piler, bouillir, écumer|graine_huile 4.5||huile|1|une peau dorée flotte sur la bouillie de graines|cuisiner,cultiver|
huile_au_pressoir|presser la pâte de graines|graine_huile 3.3|assemblage=2|huile|.15|le panier sous la poutre rend plus que la main|cuisiner,charpenter|
huile_de_poisson|bouillir le poisson gras|poisson 10;FEU 2||huile|.3|l'huile monte sur la soupe de poisson|pecher,cuisiner|
"""


def _paires(s, sep):
    """« argile 1.2;FEU .3 » -> (("argile", 1.2), ("famille:combustible,...", 0.3))"""
    out = []
    for x in s.split(sep) if s else ():
        k, v = x.rsplit(" ", 1) if sep == ";" else x.split("=")
        out.append((FEU if k == "FEU" else k, float(v)))
    return tuple(out)


def _lire(texte):
    out = []
    for ligne in texte.strip().splitlines():
        i, geste, entree, demande, sortie, h, signe, voisins, src = ligne.split("|")
        out.append(Procede(i, geste, _paires(entree, ";"), dict(_paires(demande, " ")), sortie, float(h), signe, tuple(voisins.split(",")), src or "ordre de grandeur"))
    return out


PROCEDES = _lire(_T)
