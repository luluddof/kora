# -*- coding: utf-8 -*-
"""LA NATURE de « GRANDIR ». Six pays, trente matieres (repris de moteur2), et des EFFETS. Un effet ne dit jamais qu'il en ouvre un autre : il dit la chaleur, la force,
la finesse, la vitesse, les signes qu'il lui faut, la matiere qu'il lui faut, et quels nombres il change dans les formules des huit choses."""
_A = 'froid pluie riviere chute mer lagune vent bois terre pente pierre argile fibre gibier poisson herbe betes cuivre etain fer charbon sable sel glace graisse volcan'.split()
PAYS = {n: dict(zip(_A, v)) for n, v in {
 'fleuve sec':           (0, .5, 5, 1, 1, 1, 2, .6, 5, 0, 2, 5, 4, 1, 2, 2, 2, .8, 0, 1, 0, 4, 2, 0, .5, 0),
 'forêt à collines':     (3, 4, 3, 4, 0, 0, 1, 5, 3, 2, 4, 3, 2, 4, 2, 2, 2, 3, 2, 4, 3, 1, 1, 1, 1, 0),
 'steppe':               (3, 1, 1, 0, 0, 0, 4, .3, 2, 0, 1, 2, 1, 3, .5, 5, 3, 1, 1, 2, 0, 2, 2, 1, 1, 0),
 'archipel':             (0, 4, 1, 2, 5, 5, 4, 3, 2, 2, 2, 2, 5, .5, 5, .5, 0, 0, 0, 0, 0, 4, 3, 0, 1, 2),
 'grand nord':           (5, 1.5, 2, 1, 4, 0, 4, .6, 0, 1, 2, .5, .5, 4, 4, 1, 1, 1, 0, .5, 1, .5, 1, 5, 5, 0),
 'hautes terres sèches': (3, 1.5, 1, 4, 0, 1, 3, .8, 2, 5, 5, 2, 3, 2, .5, 3, 1, 4, 2, 1, 0, 1, 3, 2, .5, 1)}.items()}
for _P in PAYS.values():
    _P['rive'] = max(_P['riviere'], _P['mer'], _P['lagune']); _P['mouille'] = min(_P['terre'], _P['pluie'] + .5 * _P['riviere']); _P['sauvage'] = (_P['pluie'] + _P['bois'] + 1) / 2.5; _P['un'] = 3.
SURFACE = {'fleuve sec': 90000., 'forêt à collines': 120000., 'steppe': 180000., 'archipel': 60000., 'grand nord': 180000., 'hautes terres sèches': 105000.}      # km2
CONTACT = {('fleuve sec', 'hautes terres sèches'): .5, ('fleuve sec', 'archipel'): .4, ('fleuve sec', 'forêt à collines'): .3, ('forêt à collines', 'steppe'): .5,
           ('forêt à collines', 'grand nord'): .4, ('steppe', 'grand nord'): .3, ('steppe', 'hautes terres sèches'): .4, ('archipel', 'grand nord'): .2}
CONTACT.update({(b, a): k for (a, b), k in list(CONTACT.items())})
_P = 'dur souple tient feu etanche leger chaud'.split()
MATIERES = {n: (dict(zip(_P, v)), src, ch) for n, (v, src, ch) in {      # nombres ; d'ou elle vient ; chaleur qu'il faut pour l'avoir
 'silex': ((4, 0, 0, 3, 0, 0, 0), ('pierre',), 0), 'pierre': ((3, 0, 1, 3, 1, 0, 1), ('pierre',), 0), 'pierre noire': ((5, 0, 0, 2, 0, 0, 0), ('pierre', 'volcan'), 0),
 'os': ((2, 2, 2, 1, 0, 3, 0), ('gibier',), 0), 'bois': ((2, 3, 3, 0, 1, 3, 2), ('bois',), 0), 'roseau': ((1, 4, 3, 0, 1, 5, 2), ('fibre',), 0),
 'écorce': ((0, 4, 2, 0, 3, 5, 2), ('bois',), 0), 'lin': ((0, 5, 4, 0, 0, 4, 2), ('fibre',), 0), 'laine': ((0, 5, 3, 0, 0, 3, 5), ('betes',), 0),
 'tendon': ((0, 5, 5, 0, 0, 3, 0), ('gibier',), 0), 'peau': ((0, 4, 3, 0, 4, 4, 4), ('gibier',), 0), 'brai': ((0, 2, 0, 0, 5, 1, 0), ('bois',), 2),
 'terre crue': ((1, 0, 0, 3, 1, 0, 3), ('argile',), 0), 'terre cuite': ((2, 0, 0, 4, 3, 1, 1), ('argile',), 2), 'porcelaine': ((4, 0, 0, 5, 5, 1, 1), ('argile',), 5),
 'neige': ((1, 0, 0, 0, 2, 1, 3), ('glace',), 0), 'verre': ((4, 1, 0, 2, 5, 1, 1), ('sable',), 4), 'chaux': ((2, 0, 2, 3, 4, 0, 1), ('pierre',), 3),
 'cuivre': ((3, 3, 3, 3, 5, 0, 0), ('cuivre',), 3), 'bronze': ((4, 3, 4, 3, 5, 0, 0), ('cuivre', 'etain'), 4), 'fer': ((5, 3, 5, 4, 4, 0, 0), ('fer',), 5),
 'acier': ((6, 5, 6, 4, 4, 0, 0), ('fer',), 6.5), 'coquille': ((3, 0, 0, 1, 1, 1, 0), ('poisson',), 0), 'fourrure': ((0, 4, 2, 0, 2, 3, 5), ('gibier',), 0),
 'papier': ((0, 3, 1, 0, 0, 5, 0), ('fibre',), 2), 'graisse': ((0, 5, 0, 0, 4, 2, 2), ('graisse',), 0), 'herbe tressée': ((0, 4, 2, 0, 0, 4, 3), ('herbe',), 0),
 'corne': ((2, 5, 4, 0, 1, 2, 0), ('betes',), 0), 'soie de mer': ((0, 5, 5, 0, 1, 4, 1), ('mer', 'fibre'), 0), 'sel': ((1, 0, 0, 2, 0, 0, 0), ('sel',), 0)}.items()}

CHOSES = ['manger', 'avoir chaud', 'porter', 'fabriquer', 'se souvenir', "s'accorder", 'se battre', 'se faire confiance']
MA, CH, PO, FA, SO, AC, BA, CO = range(8)
CAPS = ['chaleur', 'force', 'finesse', 'vitesse', 'signes']
VAL = [200., 70., 50., 60., 25., 40., 40., 30.]                        # ce que vaut la chose bien faite, en journees par personne et par an
# qui tient l'outil : nom ; taille x ; mains fixes ; peine x ; part des gens qui le font ; apprend x ; ce qu'il faut ; se voit et se copie x
FORMES = [('chacun', 1., 0, 1., .5, 1., {}, 1.2), ('à tour de rôle', 1.6, 10, .95, .3, 1., {}, 1.), ('un maître et ses secrets', 2.5, 12, .85, .03, 1.5, {}, .4),
          ('un chef et deux cents bras', 5., 200, 1., .15, .8, {}, .8), ('une machine qui se règle seule', 12., 600, .5, .01, 1., {'finesse': 4, 'force': 4}, .6),
          ('une machine qui choisit', 40., 4000, .3, .01, 1.2, {'finesse': 6, 'force': 5, 'signes': 6}, .6)]
EXPO = [.25, .3, .3, 1., .8, .6, .8, .6]                               # combien « qui tient l'outil » compte dans chaque chose
# le pli : une phrase par facon de tenir l'outil, et les facons de tenir qu'elle freine
PHRASES = ['la terre est à qui la travaille', "nul au-dessus", "l'honneur du métier", 'obéir nourrit', "la règle vaut mieux que l'humeur", 'elle sait mieux que nous']
CONTRAIRE = [(3,), (3, 2), (4, 0), (1, 0), (2,), (0, 2)]

EFF = []; NUM = {}
class Effet:
    __slots__ = 'nom sert besoin mat mats pays donne feu F mur tags fort debut clair n'.split()
def E(nom, sert, besoin=None, mat=None, mats=None, pays=None, donne=None, feu=0., F=0, mur=8, tags='', fort=None, debut=False, clair=None):
    """sert : {chose: ('B' ou 'A', nombres, 'avec quoi')} ; B = le corps de la facon de faire, A = ce qui s'y ajoute. fort : le nombre du pays qui le rend plus ou moins bon."""
    e = Effet(); e.nom, e.sert, e.besoin, e.mat, e.mats, e.pays, e.donne, e.feu, e.F, e.mur, e.tags, e.fort, e.debut = nom, sert, besoin or {}, mat, mats, pays or {}, donne or {}, feu, F, mur, set(tags.split()), fort, debut
    e.clair = clair or nom; e.n = len(EFF); NUM[nom] = e.n; EFF.append(e)
D = dict
# nombres : manger r (gens par km2 au nombre 3 du pays, ou x) ; chaud b (besoin divise par), s (tonnes par km2, ou x) ; porter d (km, ou x) ; fabriquer p ; souvenir m ; accorder n, e, v ;
#           battre h (hommes tenus), a (armes), d (defense) ; confiance t ; j = journees par personne et par an
# ------------------------------------------------ ce que tout le monde fait au premier jour
E('la plante sauvage se cueille', {MA: ('B', D(r=.06, j=70), '')}, fort='sauvage', tags='plante', mur=3, debut=True)
E('la bête se guette et se frappe', {MA: ('B', D(r=.07, j=80), '')}, fort='gibier', tags='sauvage', mur=4, debut=True)
E('le bois brûle', {CH: ('B', D(s=300., j=12), '')}, fort='bois', tags='feu bois', mur=3, debut=True)
E('le dos porte', {PO: ('B', D(d=156., j=12), '')}, tags='sol', mur=2, debut=True)
E('la pierre éclate en lame', {FA: ('B', D(p=1., j=15), '')}, tags='pierre', mur=5, debut=True)
E('la voix répète', {SO: ('B', D(m=1., j=5), '')}, tags='voix', mur=5, debut=True)
E('le cercle se parle', {AC: ('B', D(n=6, e=.30, v=25., j=8), '')}, tags='voix', mur=4, debut=True)
E('la lance frappe', {BA: ('B', D(h=1., a=1., d=1., j=6), '')}, tags='homme', mur=4, debut=True)
E('on se fie au visage connu', {CO: ('B', D(t=150., j=3), '')}, tags='gens', mur=3, debut=True)
E('la peau garde la chaleur du corps', {CH: ('A', D(b=1.3, j=4), ''), BA: ('A', D(a=1.2, j=2), '')}, mat=('chaud', 3), mur=5, debut=True)
# ------------------------------------------------ manger : le corps
E('le filet retient', {MA: ('B', D(r=.22, j=75), '')}, mat=('souple', 3), fort='poisson', tags='eau', mur=8)
E('la graine en rend dix', {MA: ('B', D(r=1.5, j=120), '')}, pays=D(terre=1), fort='mouille', tags='champ plante', mur=12)
E("la bête douce suit l'homme", {MA: ('B', D(r=.5, j=85), '')}, pays=D(betes=1, herbe=1), fort='herbe', tags='bete', mur=10)
E('la marée remplit et vide', {MA: ('B', D(r=.9, j=85), ''), FA: ('A', D(p=1.4, j=2), '')}, pays=D(mer=3), fort='mer', tags='eau', F=10, mur=7, donne=D(force=1.2), clair="l'eau monte et descend toute seule")
E('ce qui est léger flotte', {PO: ('B', D(d=5000., j=10), ''), MA: ('A', D(r=2.4, j=12), 'eau'), BA: ('A', D(h=1.6, j=3), '')}, pays=D(rive=2), fort='rive', tags='flot', F=5, mur=9)
E("la terre posée sur l'eau verdit", {MA: ('B', D(r=2.6, j=130), '')}, pays=D(lagune=2), fort='lagune', tags='champ plante', F=10, mur=9, clair='un jardin que rien ne dessèche')
# ------------------------------------------------ manger : ce qui s'ajoute
E("l'eau descend où on la mène", {MA: ('A', D(r=3.2, j=18), 'champ'), PO: ('A', D(d=1.6, j=4), 'flot'), FA: ('A', D(p=1.2, j=2), '')}, pays=D(rive=2), fort='riviere', F=150, mur=8)
E('la bête tire', {MA: ('A', D(r=1.7, j=-10), 'champ'), PO: ('A', D(d=2.2, j=-2), 'sol'), FA: ('A', D(p=1.2, j=2), '')}, pays=D(betes=2), fort='betes', donne=D(force=1), mur=7)
E("la terre se nourrit de ce qu'on jette", {MA: ('A', D(r=1.6, j=8), 'champ')}, mur=8)
E('la pente se coupe en marches', {MA: ('A', D(r=2.2, j=16), 'plante'), BA: ('A', D(d=1.5, j=2), '')}, pays=D(pente=2), fort='pente', F=60, mur=7)
E('on garde la meilleure graine et la meilleure bête', {MA: ('A', D(r=1.4, j=3), 'champ bete plante')}, mur=14)
E('le sel et la fumée gardent', {MA: ('A', D(r=1.25, j=4), ''), BA: ('A', D(h=1.5, j=2), ''), PO: ('A', D(d=1.3, j=2), '')}, mur=5)
E('le verre laisse entrer le jour et garde le chaud', {MA: ('A', D(r=1.7, j=8), 'champ plante'), CH: ('A', D(b=1.4, j=3), '')}, mat=('etanche', 5), mats=('verre',), feu=.1, mur=8)
E("l'eau monte quand on la tire", {MA: ('A', D(r=1.8, j=8), 'champ'), FA: ('A', D(p=1.15, j=2), '')}, besoin=D(force=2, finesse=2), F=10, mur=8)
E('la pierre broyée nourrit la terre', {MA: ('A', D(r=2.2, j=4), 'champ plante bete')}, besoin=D(force=5, signes=4), F=300, feu=.2, mur=9)
# ------------------------------------------------ avoir chaud
E("l'herbe sèche et la bouse brûlent", {CH: ('B', D(s=60., j=13), '')}, pays=D(herbe=2), fort='herbe', tags='feu', mur=4, clair='le feu de ce que laissent les bêtes')
E('la graisse brûle sans fumée', {CH: ('B', D(s=45., j=10), ''), SO: ('A', D(m=1.15, j=2), '')}, pays=D(graisse=1), fort='graisse', tags='feu', mur=5)
E('la pierre noire brûle longtemps', {CH: ('B', D(s=1800., j=11), ''), FA: ('A', D(p=1.2, j=2), '')}, besoin=D(finesse=1.5), pays=D(charbon=1), fort='charbon', tags='feu fond', donne=D(chaleur=1.2), F=60, mur=7)
E('la flamme enfermée chauffe deux fois', {CH: ('A', D(b=1.9, j=3), 'feu')}, mat=('feu', 3), donne=D(chaleur=1), mur=7)
E('le mur épais garde la nuit', {CH: ('A', D(b=1.5, j=5), ''), BA: ('A', D(d=1.3, j=2), '')}, F=5, mur=7)
E('le fil se croise en étoffe', {CH: ('A', D(b=1.45, j=7), ''), CO: ('A', D(t=1.2, j=2), '')}, mat=('souple', 4), donne=D(finesse=1), mur=10)
E('la lumière fait courir le fil', {CH: ('B', D(s=9000., j=5), ''), FA: ('A', D(p=1.8, j=1), '')}, besoin=D(finesse=6, signes=5), mats=('verre', 'porcelaine'), mat=('dur', 4), tags='jour fil', donne=D(force=4), F=1500, mur=12)
# ------------------------------------------------ porter
E('la bête porte', {PO: ('B', D(d=330., j=8), ''), BA: ('A', D(h=1.4, j=2), '')}, pays=D(betes=1), fort='herbe', tags='sol', mur=6)
E('ça glisse sur le gelé', {PO: ('B', D(d=600., j=9), '')}, pays=D(glace=2), fort='glace', tags='sol', mur=6, clair='ce qui glisse se tire sans peine')
E('ce qui est rond roule', {PO: ('A', D(d=2.6, j=0), 'sol'), FA: ('A', D(p=1.2, j=2), ''), BA: ('A', D(h=1.3, j=2), '')}, besoin=D(finesse=1.5), pays=D(pente=-3), F=15, mur=8)
E('le sol dur ne se creuse pas', {PO: ('A', D(d=2.2, j=5), 'sol'), AC: ('A', D(v=60., e=.95, j=3), '')}, besoin=D(force=1.5), F=200, mur=5)
E('un dépôt attend tous les vingt kilomètres', {PO: ('A', D(d=5., j=4), 'sol'), BA: ('A', D(h=2., j=3), '')}, F=60, mur=6)
E('la corde tendue franchit le vide', {PO: ('A', D(d=2., j=3), 'sol')}, pays=D(pente=3), mat=('tient', 4), F=30, mur=6, clair='la corde tendue passe où l’on ne passe pas')
E('la toile prend le vent', {PO: ('A', D(d=4., j=1), 'flot'), FA: ('A', D(p=1.45, j=2), ''), MA: ('A', D(r=1.2, j=-4), 'champ')}, besoin=D(finesse=2), pays=D(vent=2), mat=('tient', 3), fort='vent', donne=D(force=1.7), F=20, mur=9)
E('la côte de bois fermée au brai ne prend pas l’eau', {PO: ('A', D(d=2.2, j=2), 'flot'), BA: ('A', D(h=1.4, j=2), '')}, besoin=D(finesse=1.5), mat=('etanche', 3), F=15, mur=8, clair='la coque fermée ne prend pas l’eau')
E('les étoiles ne bougent pas entre elles', {PO: ('A', D(d=1.7, j=1), 'flot sol'), SO: ('A', D(m=1.25, j=2), ''), CO: ('A', D(t=1.3, j=1), '')}, besoin=D(signes=1.4), donne=D(signes=.5), mur=9)
E('le fer porte le fer', {PO: ('A', D(d=7., j=1), 'sol')}, besoin=D(chaleur=5, force=4), mat=('tient', 5), mats=('fer', 'acier'), donne=D(vitesse=1.5), F=1500, feu=.2, mur=9)
E("l'aile porte ce qui va vite", {PO: ('B', D(d=60000., j=8), ''), BA: ('A', D(h=2.5, a=2., j=4), '')}, besoin=D(force=6, vitesse=4, finesse=5), mat=('leger', 3), tags='air', donne=D(vitesse=3), F=6000, feu=.5, mur=12)
# ------------------------------------------------ fabriquer
E('la terre molle cuit et durcit', {FA: ('B', D(p=1.5, j=14), ''), MA: ('A', D(r=1.15, j=3), '')}, besoin=D(chaleur=1.8), pays=D(argile=1), fort='argile', tags='feu terre', donne=D(chaleur=1), feu=.15, mur=9)
E('la fibre tordue tient', {FA: ('B', D(p=1.25, j=13), ''), BA: ('A', D(a=1.15, j=1), '')}, mat=('souple', 4), tags='fibre', donne=D(finesse=.5), mur=9)
E('le chaud fond la pierre à métal', {FA: ('B', D(p=2.2, j=15), '')}, mat=('tient', 3), mats=('cuivre', 'bronze'), tags='feu metal', donne=D(chaleur=1), feu=.4, F=15, mur=9)
E('le fer rouge se bat', {FA: ('B', D(p=3., j=15), '')}, besoin=D(chaleur=4.8), mat=('tient', 5), mats=('fer', 'acier'), tags='feu metal', donne=D(chaleur=1.3), feu=.7, F=20, mur=11)
E('le dur fend le tendre', {FA: ('A', D(p=1.3, j=2), ''), MA: ('A', D(r=1.35, j=-3), 'champ plante'), BA: ('A', D(a=1.5, j=2), '')}, mat=('dur', 3), mur=6)
E('le creux refait cent fois la même chose', {FA: ('A', D(p=1.6, j=0), 'feu metal'), SO: ('A', D(m=1.15, j=1), '')}, F=10, mur=8)
E('ce qui tourne devient rond', {FA: ('A', D(p=1.3, j=1), '')}, mat=('tient', 2), donne=D(finesse=1), mur=9)
E('le souffle attise', {FA: ('A', D(p=1.25, j=3), 'feu'), CH: ('A', D(b=1.15, j=3), 'feu')}, donne=D(chaleur=1), F=4, feu=.1, mur=6)
E('le bois étouffé chauffe plus', {FA: ('A', D(p=1.2, j=3), 'feu'), CH: ('A', D(b=.9, j=3), 'bois')}, pays=D(bois=1), donne=D(chaleur=1), F=6, feu=.4, mur=6)
E("l'eau qui tombe pousse", {FA: ('A', D(p=1.7, j=0), ''), MA: ('A', D(r=1.2, j=-6), 'champ')}, besoin=D(finesse=1.8), pays=D(chute=1), fort='chute', donne=D(force=2, chaleur=.6), F=30, mur=8)
E('la dent entraîne la dent', {FA: ('A', D(p=1.45, j=0), ''), SO: ('A', D(m=1.2, j=1), '')}, besoin=D(finesse=2.4), mat=('tient', 3), donne=D(finesse=1), F=15, mur=11)
E('la pièce pareille remplace la pièce', {FA: ('A', D(p=2., j=-1), ''), BA: ('A', D(a=1.3, h=1.3, j=1), '')}, besoin=D(finesse=3.6, signes=3.4), donne=D(finesse=1), F=200, mur=10)
E('le feu fait tourner', {FA: ('A', D(p=2.3, j=-2), ''), PO: ('A', D(d=5., j=0), 'sol flot'), MA: ('A', D(r=1.35, j=-15), 'champ')}, besoin=D(chaleur=4, finesse=3, force=2.5), mat=('tient', 4), mats=('bronze', 'fer', 'acier'), donne=D(force=4, vitesse=2), F=250, feu=1.2, mur=12)
E('le verre courbe grossit', {FA: ('A', D(p=1.3, j=1), ''), BA: ('A', D(a=1.25, h=1.3, j=1), ''), SO: ('A', D(m=1.2, j=1), '')}, besoin=D(finesse=3), mat=('etanche', 5), mats=('verre',), donne=D(finesse=1.4), F=20, mur=11)
E('l’aimant qui tourne pousse le fil', {FA: ('A', D(p=2.5, j=-3), ''), CH: ('A', D(b=1.3, j=-2), ''), PO: ('A', D(d=2., j=-1), 'sol')}, besoin=D(force=5, finesse=4.5), mat=('tient', 3), mats=('cuivre', 'bronze', 'fer', 'acier'), donne=D(force=4.5, vitesse=1), F=800, feu=.4, mur=13)
# ------------------------------------------------ se souvenir
E('le nœud compte', {SO: ('B', D(m=2.2, j=6), ''), CO: ('A', D(t=1.3, j=1), '')}, mat=('souple', 5), tags='signe fibre', donne=D(signes=1), mur=9)
E('le trait reste', {SO: ('B', D(m=2.2, j=6), ''), CO: ('A', D(t=1.3, j=1), '')}, tags='signe trait', donne=D(signes=1), F=4, mur=8)
E('la pierre levée rappelle', {SO: ('B', D(m=1.6, j=6), ''), CO: ('A', D(t=1.7, j=3), '')}, pays=D(pierre=1), tags='lieu', F=40, mur=6)
E('le chant tient les mots', {SO: ('A', D(m=1.4, j=1), 'voix lieu'), CO: ('A', D(t=1.4, j=1), ''), BA: ('A', D(h=1.4, j=1), 'homme')}, mur=6)
E('un signe vaut un son', {SO: ('A', D(m=1.7, j=2), 'signe'), AC: ('A', D(e=.85, j=2), '')}, besoin=D(signes=2), donne=D(signes=1), F=10, mur=9)
E('la feuille légère se plie', {SO: ('A', D(m=1.5, j=1), 'trait'), AC: ('A', D(e=.85, j=1), '')}, besoin=D(signes=1.8), mat=('leger', 5), F=15, mur=7)
E('la marque se presse mille fois', {SO: ('A', D(m=1.9, j=0), 'trait'), CO: ('A', D(t=2., j=1), ''), AC: ('A', D(e=.8, j=1), '')}, besoin=D(signes=3, finesse=2.4), mat=('leger', 5), donne=D(signes=1), F=60, mur=9)
E('la place du chiffre change sa valeur', {SO: ('A', D(m=1.5, j=0), 'signe'), FA: ('A', D(p=1.15, j=0), ''), CO: ('A', D(t=1.3, j=0), '')}, besoin=D(signes=2.6), donne=D(signes=.8), mur=9)
E('les petits apprennent ensemble', {SO: ('A', D(m=1.4, j=3), ''), CO: ('A', D(t=1.5, j=2), ''), AC: ('A', D(e=.88, j=2), '')}, besoin=D(signes=1.8), F=25, mur=8)
E('le trou dit oui ou non', {SO: ('A', D(m=2., j=0), 'signe'), FA: ('A', D(p=1.4, j=0), '')}, besoin=D(signes=3.8, finesse=3.5), donne=D(signes=1), F=100, mur=10)
E('le courant se souvient', {SO: ('B', D(m=16., j=4), ''), AC: ('B', D(n=12, e=.07, v=40000., j=7), ''), BA: ('A', D(h=4., a=1.6, j=2), '')}, besoin=D(signes=5, finesse=5.5, force=5), tags='signe fil', donne=D(signes=2), F=2500, feu=.2, mur=14)
# ------------------------------------------------ s'accorder
E('chacun a un dessus et un dessous', {AC: ('B', D(n=6, e=.20, v=25., j=9), ''), BA: ('A', D(h=1.6, j=1), '')}, tags='rang', F=5, mur=7)
E('on compte les mains levées', {AC: ('B', D(n=7, e=.23, v=25., j=10), ''), CO: ('A', D(t=1.3, j=1), '')}, tags='voix compte', mur=7)
E('le serment lie', {AC: ('A', D(e=.85, j=1), ''), CO: ('A', D(t=1.8, j=1), ''), BA: ('A', D(h=1.3, j=1), '')}, mur=5)
E('la fête rassemble', {AC: ('A', D(e=.88, j=4), 'voix rang'), CO: ('A', D(t=1.8, j=4), ''), SO: ('A', D(m=1.15, j=3), 'voix')}, mur=5)
E('la règle gravée parle à la place du chef', {AC: ('A', D(e=.65, j=2), 'rang compte'), CO: ('A', D(t=1.6, j=1), '')}, besoin=D(signes=2.8), F=25, mur=9)
E('un coureur prend le relais du coureur', {AC: ('A', D(e=.92, v=200., j=2), ''), BA: ('A', D(h=1.4, j=1), ''), CO: ('A', D(t=1.2, j=1), '')}, F=60, mur=6)
E('le feu se voit de loin', {AC: ('A', D(e=.97, v=400., j=2), ''), BA: ('A', D(h=1.6, d=1.2, j=2), '')}, F=30, mur=5)
E('la même mesure pour tous', {AC: ('A', D(e=.85, j=1), ''), FA: ('A', D(p=1.2, j=1), ''), CO: ('A', D(t=1.6, j=1), '')}, besoin=D(signes=1.8), F=10, mur=7)
E('le fil porte un battement', {AC: ('A', D(e=.78, v=40000., j=0), ''), CO: ('A', D(t=1.7, j=0), ''), BA: ('A', D(h=3., j=1), ''), PO: ('A', D(d=1.5, j=0), '')}, besoin=D(finesse=4.5, signes=4, force=3), mat=('tient', 3), mats=('cuivre', 'bronze', 'fer', 'acier'), donne=D(vitesse=1, signes=.6), F=500, mur=11)
# ------------------------------------------------ se battre
E('la corde tendue lance', {BA: ('B', D(h=1.2, a=1.5, d=1.1, j=8), ''), MA: ('A', D(r=1.5, j=-4), 'sauvage')}, mat=('souple', 3), tags='homme corde', mur=11)
E('le rang serré ne plie pas', {BA: ('B', D(h=4., a=1.3, d=1.2, j=9), '')}, tags='homme rang', F=15, mur=8)
E('la bête court plus vite que l’homme', {BA: ('B', D(h=2.4, a=1.9, d=.9, j=10), ''), AC: ('A', D(e=.95, v=70., j=2), '')}, pays=D(betes=2, herbe=3), tags='bete', F=10, mur=10)
E('le mur arrête', {BA: ('A', D(h=1.2, d=1.9, j=3), ''), CO: ('A', D(t=1.2, j=2), '')}, F=100, mur=7)
E('ce qui est tendu se relâche d’un coup', {BA: ('A', D(a=1.45, j=0), 'corde rang'), FA: ('A', D(p=1.15, j=1), '')}, besoin=D(finesse=2.6), mat=('souple', 3), donne=D(finesse=.4), F=15, mur=8)
E('la plaque roule et protège', {BA: ('B', D(h=9., a=6., d=1.5, j=9), '')}, besoin=D(force=5, finesse=4, vitesse=2.5), mat=('tient', 5), mats=('fer', 'acier'), tags='machine', F=2000, feu=.3, mur=11)
# ------------------------------------------------ se faire confiance
E('un même ancêtre', {CO: ('B', D(t=900., j=4), ''), AC: ('A', D(e=.9, j=1), 'voix')}, tags='gens sang', mur=5)
E('un même ciel au-dessus de tous', {CO: ('B', D(t=8000., j=6), ''), AC: ('A', D(e=.88, j=2), ''), SO: ('A', D(m=1.2, j=2), '')}, tags='ciel', F=30, mur=8)
E('le jeton vaut pour tous', {CO: ('B', D(t=12000., j=5), ''), PO: ('A', D(d=1.3, j=1), '')}, besoin=D(signes=1.8), mat=('dur', 3), tags='compte', F=20, mur=9)
E('chacun vaut un', {CO: ('B', D(t=50000., j=6), ''), AC: ('A', D(e=.9, j=2), 'voix compte')}, besoin=D(signes=2.8), tags='gens loi', F=20, mur=10)
E('la même loi pour l’inconnu', {CO: ('B', D(t=30000., j=5), ''), AC: ('A', D(e=.85, j=2), '')}, besoin=D(signes=2.6), tags='loi', F=60, mur=9)
E('le compte est ouvert à tous', {CO: ('B', D(t=400000., j=4), ''), SO: ('A', D(m=1.3, j=1), 'signe')}, besoin=D(signes=4.4), tags='compte', F=500, mur=11)
NE = len(EFF)
SERT = [[e.n for e in EFF if k in e.sert] for k in range(8)]; BASES = [[e.n for e in EFF if k in e.sert and e.sert[k][0] == 'B'] for k in range(8)]; AIDES = [[e.n for e in EFF if k in e.sert and e.sert[k][0] == 'A'] for k in range(8)]
AVEC = [{k: set(x[2].split()) for k, x in e.sert.items()} for e in EFF]
def va(k, b, A):
    """les morceaux vont-ils ensemble ? (le vent pousse ce qui flotte, pas un dos)"""
    T = EFF[b].tags
    for a in A:
        t = AVEC[a][k]
        if t and not (t & T): return False
    return True
if __name__ == '__main__':
    import itertools
    print(NE, 'effets ;', sum(e.debut for e in EFF), 'connus au depart'); tot = 0
    for k in range(8):
        n = sum(va(k, b, A) for b in BASES[k] for m in (0, 1, 2) for A in itertools.combinations(AIDES[k], m)); tot += n * 6; print(CHOSES[k], len(BASES[k]), 'corps', len(AIDES[k]), 'ajouts', n * 6, 'facons (sans compter la matiere)')
    print('total', tot)
