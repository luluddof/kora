"""Le francais avec ses accents (charte graphique, section 3).

convert(texte) remet les accents d'un texte ecrit sans : un dictionnaire de
mots sans ambiguite (MOTS), des tournures pour les mots a double sens
(PHRASES : cote/côté, ou/où...), la regle du « à », puis des corrections
(APRES). tools/accents.py s'en est servi pour les textes du code ; la
sauvegarde s'en sert pour les journaux des anciennes parties.

L'ACCORD ET L'ELISION (2026-12-02, le testeur : « Famine : 1 morts », « 1
peuples l'ont adopté », « Clan de Urraur », « -0.5 sem. ») : un texte qui
porte un nombre ou un nom les fabrique ici, jamais a la main.
  nombre(n, "mort") : "1 mort", "3 morts", "0 mort" (zero et un : au
    singulier) ; pluriel(mot) : la regle (-s, -x, -aux), le premier groupe
    d'un nom compose seulement ("lieu de collecte" -> "lieux de collecte").
  de(nom), le(nom) : "d'Urraur", "de Kora", "l'Ilta" : l'elision devant
    une voyelle ou un h (muet : les noms du jeu).
  lieues(d), a_lieues(d) : "3 lieues", "à 1 lieue", "ici" / "sur place" (0).
  decimal(x) : "0,5" (la virgule francaise), signe(x) : "+0,5", "-0,5".
"""

import re

MOTS = """
abandonne=abandonné abandonnee=abandonnée achete=acheté achetent=achètent achevee=achevée affichee=affichée
affames=affamés age=âge agite=agité alle=allé allie=allié allies=alliés ancetres=ancêtres
aneantie=anéantie aneantis=anéantis annee=année annees=années apaise=apaisé apercu=aperçu apercus=aperçus
apparait=apparaît armee=armée armees=armées arriere=arrière attaques=attaqués
bati=bâti batiment=bâtiment batiments=bâtiments batir=bâtir batisseurs=bâtisseurs beni=béni betes=bêtes
blesse=blessé blesses=blessés boeufs=bœufs brule=brûle brules=brûlés ca=ça cachee=cachée cedera=cédera
celebre=célèbre celebrer=célébrer celebres=célèbres cereales=céréales chevres=chèvres coeur=cœur
contrecoeur=contrecœur comparees=comparées complete=complète confederation=confédération connait=connaît
connaitre=connaître coute=coûte coutent=coûtent creation=création croit=croît croutes=croûtes
debordent=débordent debrouilleront=débrouilleront debut=début decide=décidé decider=décider decidera=décidera
declinez=déclinez decouverte=découverte decouvrent=découvrent decus=déçus defaire=défaire defend=défend
defense=défense defenseur=défenseur defier=défier defricher=défricher degats=dégâts deja=déjà dela=delà
depart=départ deplacer=déplacer deposer=déposer derniere=dernière dernieres=dernières deroute=déroute
desert=désert desertent=désertent desherbe=désherbe designe=désigné designer=désigner desordre=désordre
desormais=désormais detache=détache detacher=détacher detail=détail detroits=détroits detruite=détruite
differentes=différentes differents=différents dispersee=dispersée divisees=divisées dompte=dompté dores=dorés
dressee=dressée dressees=dressées duree=durée ecartee=écartée echange=échange echangent=échangent
echanger=échanger echangeront=échangeront echanges=échanges echap=échap echappe=échappe echappee=échappée
eclaireurs=éclaireurs ecoute=écoute ecouter=écouter ecran=écran ecrire=écrire ecrivez=écrivez effacee=effacée
eleve=élève emportes=emportés encercles=encerclés enterres=enterrés entree=entrée envoyes=envoyés
epaules=épaules epieu=épieu epieux=épieux epis=épis epousent=épousent epuise=épuisé epuisees=épuisées
epuisement=épuisement epuisent=épuisent equipe=équipe equipes=équipes etabli=établi etale=étale
etalent=étalent ete=été etendue=étendue etes=êtes etoffes=étoffes etoile=étoile etrange=étrange
etranger=étranger etrangere=étrangère etrangers=étrangers etre=être evenement=événement eventres=éventrés
fache=fâché fecond=fécond fermee=fermée fertilite=fertilité fete=fête fidele=fidèle fievre=fièvre
fievres=fièvres filee=filée fleches=flèches foret=forêt forets=forêts fumee=fumée fumes=fumés freres=frères
funerailles=funérailles gate=gâte gatent=gâtent gelent=gèlent genereux=généreux gerer=gérer gue=gué
guere=guère gueri=guéri guerison=guérison hebergee=hébergée heberger=héberger heritier=héritier
honore=honoré hote=hôte humidite=humidité idee=idée independance=indépendance interieure=intérieure
isole=isolé jachere=jachère jalonnes=jalonnés lancees=lancées legendaire=légendaire levee=levée
levees=levées libere=libéré liberer=libérer lisiere=lisière lumiere=lumière maitriser=maîtriser marie=marié
massacres=massacrés mefiants=méfiants melee=mêlée meme=même memes=mêmes mene=mène menera=mènera
menerait=mènerait menes=menés metier=métier metiers=métiers moitie=moitié neolithique=néolithique nes=nés
obeiront=obéiront obeit=obéit ocean=océan ornee=ornée pale=pâle partagee=partagée
peche=pêche pecheurs=pêcheurs percants=perçants pieges=pièges pille=pillé pillee=pillée prepare=prépare
preparer=préparer pres=près present=présent presents=présents pret=prêt prets=prêts prevoyants=prévoyants
prive=privé premiere=première premieres=premières prosperes=prospères qualite=qualité reussi=réussi
reussissent=réussissent rase=rasé recemment=récemment recent=récent recente=récente recents=récents
recits=récits recolte=récolte recoltes=récoltes reconnait=reconnaît recopiee=recopiée recue=reçue recus=reçus
redoutes=redoutés reequipe=rééquipe reequiper=rééquiper refusee=refusée regler=régler reguliers=réguliers
renomme=renommé renommee=renommée rentree=rentrée reperes=repères repondu=répondu reponse=réponse
reputation=réputation reseau=réseau reserve=réserve reserves=réserves reuni=réuni reunies=réunies
reunir=réunir reunissent=réunissent riviere=rivière role=rôle arrete=arrête arretent=arrêtent
eloigne=éloigne eloignent=éloignent emancipent=émancipent emanciperont=émanciperont etait=était
eteignent=éteignent eteint=éteint etendre=étendre sacre=sacré salee=salée sante=santé
sauvegardee=sauvegardée scellee=scellée sechage=séchage sechee=séchée seches=sèches seche=sèche
separation=séparation sepultures=sépultures societe=société stabilite=stabilité succede=succède
succedera=succédera sureleve=surélevé sureleves=surélevés tannees=tannées tete=tête termine=terminé
tirees=tirées tissee=tissée tisses=tissés tot=tôt traineaux=traîneaux traitre=traître traitres=traîtres
traversees=traversées tres=très tresses=tressés treve=trêve unite=unité unites=unités vallee=vallée
vallees=vallées vecu=vécu vecues=vécues verifiez=vérifiez verrouille=verrouillé vetements=vêtements
voila=voilà portee=portée accepte=accepté hiver=hiver epineux=épineux oeuvre=œuvre hospitalite=hospitalité elan=élan
arrivee=arrivée deposer=déposer decouvert=découvert eleves=élevés eleveurs=éleveurs ecoutent=écoutent
evenements=événements etat=état etats=états equilibre=équilibre periode=période region=région
regions=régions numero=numéro general=général generale=générale precedent=précédent prochaines=prochaines
levent=lèvent ramenent=ramènent rodent=rôdent
""".split()
MOTS = dict(item.split("=", 1) for item in MOTS)
# Des mots francais aussi SANS accent (« chasse » et « chassé », « reste »
# et « resté ») : tools/accents.py ne les tient pas pour suspects quand le
# jeu ecrit ailleurs leur forme accentuee (« leve », lui, n'est pas un mot :
# un suspect). Un mot ajoute ici doit etre juste dans les deux formes.
HOMOGRAPHES = set("""
des votre chasse chasses garde gardes reste marche arrive cache porte portes donne parle mange monte touche touches
ravage commence ferme gagne charge charges tombe attaque change montre tue quitte laisse traverse refuse emporte
fonde trouve cesse propose tourne comptes use fosses double tranche chauffe serre creuse plantes vise adopte taches
tire oblige fume vole voile sur mur cote bat train sauve annonce repousse isole oublie saute aiguise apprivoise noue
lance engraisse moule foule sale enterre trempe mesure coupe apporte groupes grave jure imprime fixe laboure soigne allume ajoute
passe compte taille pousse calcule plante forge tanne lie trie borde arrose
""".split())
# Tournures : (motif sur mots ASCII, remplacement), avant le dictionnaire.
PHRASES = [
    (r": repousse\.", ": repoussé."),
    (r"\bmise de cote\b", "mise de côté"), (r"\bmises de cote\b", "mises de côté"), (r"\bde leur cote\b", "de leur côté"),
    (r"\bd'un cote\b", "d'un côté"), (r"\bde l'autre cote\b", "de l'autre côté"), (r"\ba cote de\b", "à côté de"),
    (r"\bcote a cote\b", "côte à côte"), (r"\bde cote\b", "de côté"), (r"\b([Cc])ote\b", r"\1ôte"),
    (r"\bbon marche\b", "bon marché"), (r"\bMARCHE DU\b", "MARCHÉ DU"), (r"\bdes deux marches\b", "des deux marchés"),
    (r"\bPoisson seche\b", "Poisson séché"), (r"\bpoisson seche\b", "poisson séché"),
    (r"\bou l'on\b", "où l'on"), (r"\bLa ou\b", "Là où"), (r"\bla ou\b", "là où"), (r"\bd'ou\b", "d'où"),
    (r"\bD'ou\b", "D'où"), (r"\bpar ou\b", "par où"), (r"\bou elle est\b", "où elle est"), (r"\bet ou les\b", "et où les"),
    (r"\bplace ou les\b", "place où les"), (r"\babris ou potiers\b", "abris où potiers"), (r"\bjusqu'ou\b", "jusqu'où"),
    (r"\b([Dd])es (le|la|les|que|qu')\b", r"\1ès \2"), (r"\bvous etes\b", "vous êtes"), (r"\bVous etes\b", "Vous êtes"),
    (r"\bPeuple fixe\b", "Peuple fixé"), (r"\bpeuple fixe\b", "peuple fixé"), (r"\bpeuples fixes\b", "peuples fixés"),
    (r"\bdecide d'office\b", "décidé d'office"), (r"\bDecide d'office\b", "Décidé d'office"),
    (r"\b(avez|ai|a|ont|avons) (deja|déjà) propose\b", r"\1 déjà proposé"), (r"\bramene a\b", "ramené à"),
    (r"\by a \{", "y a {"),
    # Les mots a double sens que le dictionnaire ne pouvait pas trancher
    # (2026-12-08, cinquieme tour, le testeur : « Campement leve ») : leur
    # tournure (tools/accents.py --dry montre les autres : suspects).
    (r"\b([Cc])ampement leve\b", r"\1ampement levé"), (r"\bleve (des|une|un|ses) (guerriers|troupes?|hommes)\b", r"lève \1 \2"),
    (r"\bOrdre refuse\b", "Ordre refusé"), (r"\bRefuse par\b", "Refusé par"), (r"\b([Dd])(eja|éjà) propose\b", r"\1éjà proposé"),
    (r"\bfonde en l'an\b", "fondé en l'an"),
]
# « a » devient « à » devant ces mots (article, nombre, possessif...) ou
# apres ces mots (jusqu', grace, face...) ; devant un infinitif aussi.
A_AVANT = set("""la l' l un une deux trois quatre cinq six sept huit neuf dix chaque son sa ses leur leurs vos votre nos notre
ce cet cette ces moins peu pied portee portée cote côté mi chacun chacune quelques plusieurs eux elle lui toi moi nous vous
tous toutes droite gauche l'est l'ouest l'abri l'aube terre bord peine part vie jamais nouveau temps coups
""".split())
A_APRES = set("jusqu grace grâce face quant pret prêt prets prêts prete prête apte".split())
A_VERBE = set("y il elle on qui ce cela ça ca chacun personne rien".split())
# Apres coup : les « à » qui etaient des verbes.
APRES = [
    (r"\bpeuple à son\b", "peuple a son"), (r"\bgroupe à son\b", "groupe a son"),
    (r"\bà une idée\b", "a une idée"), (r"\bà un nom\b", "a un nom"), (r"\bclan à son chef\b", "clan a son chef"),
    (r"\bà tout emporte\b", "a tout emporté"), (r"\bà tout pris\b", "a tout pris"), (r"\ba tourne\b", "a tourné"),
    (r"([lL]\\?')honoré\b", r"\1honore"),
    (r"\b([Oo])n isolé", r"\1n isole"), (r"\bRentrer libéré", "Rentrer libère"), (r"\bse marié\b", "se marie"),
    (r"\bmène par\b", "mené par"), (r"\b(s\\?')épuisé", r"\1épuise"), (r"\best tombe\b", "est tombé"),
    (r"\bété trouve\b", "été trouvé"),
]
NOT_INF = set("pierre guerre terre frere frère autre notre votre leur hiver lever premier dernier cuir peur".split())
WORD = re.compile(r"[A-Za-zÀ-ÿœŒ]+")


def case_like(src: str, dst: str) -> str:
    if src.isupper() and len(src) > 1:
        return dst.upper()
    if src[0].isupper():
        return dst[0].upper() + dst[1:]
    return dst


def convert(text: str, after: str = "") -> str:
    """after : ce qui suit le morceau dans le code (le « { » d'une f-string)."""
    for pat, rep in PHRASES:
        text = re.sub(pat, rep, text)
    # Les mots.
    out = []
    pos = 0
    words = list(WORD.finditer(text))
    for i, m in enumerate(words):
        w = m.group(0)
        out.append(text[pos:m.start()])
        low = w.lower()
        new = w
        # Pas apres une barre oblique inverse (\n, \t) : ce n'est pas un mot.
        if m.start() > 0 and text[m.start() - 1] == "\\":
            new = w
        elif low in MOTS:
            new = case_like(w, MOTS[low])
        elif w in ("a", "A"):
            prev = words[i - 1].group(0).lower() if i > 0 else ""
            nxt = words[i + 1].group(0).lower() if i + 1 < len(words) else ""
            between = text[m.end():words[i + 1].start()] if i + 1 < len(words) else ""
            nxt_full = (nxt + "'") if between.startswith("'") else nxt
            gap_prev = text[words[i - 1].end():m.start()] if i > 0 else ""
            num = re.match(r"\s*[\d{]", text[m.end():] + after)
            if prev in A_VERBE:
                new = w
            elif w == "A" and (i == 0 or gap_prev.strip().endswith((".", ":", "!", "?", "·", "("))):
                # En tete de phrase, « A » est presque toujours la preposition.
                new = "À"
            elif prev in A_APRES and gap_prev in ("'", "' "):
                new = "à"
            elif nxt in A_AVANT or nxt_full in A_AVANT or num:
                new = "à"
            elif len(nxt) > 3 and nxt.endswith(("er", "ir", "re")) and nxt not in NOT_INF and between == " ":
                new = "à"
        out.append(new)
        pos = m.end()
    out.append(text[pos:])
    text = "".join(out)
    for pat, rep in APRES:
        text = re.sub(pat, rep, text)
    return text


def needs(text: str) -> bool:
    """Un texte d'avant les accents (que de l'ASCII)."""
    return text.isascii()


# --- l'accord, l'elision, les nombres (2026-12-02) -------------------------------------

VOYELLES = set("aeiouyàâäéèêëîïôöùûüÿœæh")
# Les mots qui arretent l'accord d'un nom compose : "lieu de collecte".
_LIENS = {"de", "d'", "du", "des", "à", "au", "aux", "en", "par", "pour", "sur", "sans", "contre", "sous"}
_AL_S = {"bal", "carnaval", "chacal", "festival", "récital", "régal", "val"}
_X_S = {"landau", "sarrau", "bleu", "pneu", "émeu"}
_OU_X = {"bijou", "caillou", "chou", "genou", "hibou", "joujou", "pou"}
_IRREG = {"œil": "yeux", "ciel": "cieux", "travail": "travaux", "bail": "baux", "corail": "coraux", "émail": "émaux", "vitrail": "vitraux"}


def _pluriel_mot(mot: str) -> str:
    low = mot.lower()
    if not low or not low[-1].isalpha():
        return mot
    if low in _IRREG:
        return case_like(mot, _IRREG[low])
    if low.endswith(("s", "x", "z")):
        return mot
    if low.endswith("al") and low not in _AL_S:
        return mot[:-2] + "aux"
    if low.endswith(("eau", "au", "eu")) and low not in _X_S:
        return mot + "x"
    if low in _OU_X:
        return mot + "x"
    return mot + "s"


def pluriel(mot: str) -> str:
    """Le pluriel d'un nom (et de ses adjectifs) : "village frère" ->
    "villages frères", "lieu de collecte" -> "lieux de collecte",
    "sem." -> "sem." (une abreviation ne change pas)."""
    if mot.endswith("."):
        return mot
    out, accorde = [], True
    for w in mot.split(" "):
        if w.lower() in _LIENS or "'" in w:
            accorde = False
        out.append(_pluriel_mot(w) if accorde else w)
    return " ".join(out)


def nombre(n, mot: str, plur: str | None = None) -> str:
    """ "1 mort", "3 morts", "0 mort" : un nombre et son nom accorde (zero et
    un au singulier, comme le veut l'usage). plur : un pluriel irregulier."""
    shown = decimal(n) if isinstance(n, float) else n
    return f"{shown} {accorde(n, mot, plur)}"


def accorde(n, mot: str, plur: str | None = None) -> str:
    """Le nom seul, accorde a n : accorde(3, "mort") -> "morts". n peut etre
    un texte deja ecrit ("1,5")."""
    if isinstance(n, str):
        try:
            n = float(n.replace(",", ".").replace(" ", "").replace(" ", "").lstrip("+~≈"))
        except ValueError:
            return plur or pluriel(mot)
    return (plur or pluriel(mot)) if abs(n) >= 2 else mot


def elide(mot: str) -> bool:
    """Le mot commence par une voyelle ou un h (muet : les noms du jeu)."""
    return bool(mot) and mot[0].lower() in VOYELLES


def de(nom: str) -> str:
    """ "de Kora", "d'Urraur", "d'Ilta" """
    return f"d'{nom}" if elide(nom) else f"de {nom}"


def que(mot: str) -> str:
    """ "que Kora", "qu'Ilta" """
    return f"qu'{mot}" if elide(mot) else f"que {mot}"


def le(nom: str, feminin: bool = False) -> str:
    """ "le clan", "la bande", "l'ost" """
    return f"l'{nom}" if elide(nom) else f"{'la' if feminin else 'le'} {nom}"


def de_le(groupe: str) -> str:
    """ "du clan", "de la bande", "de l'ost" (groupe : "le clan"...)."""
    if groupe.startswith("le "):
        return "du " + groupe[3:]
    if groupe.startswith("les "):
        return "des " + groupe[4:]
    return "de " + groupe


def du_peuple(nom: str) -> str:
    """« du peuple Utopie » : le nom d'un peuple apres un nom commun, juste
    quel que soit ce nom (2026-12-21, le troisieme testeur : « Les villages
    des Utopie » ; « des Kora » se lit, « des Utopie » non)."""
    return f"du peuple {nom}"


def maj(texte: str) -> str:
    """La premiere lettre en majuscule : "le clan" -> "Le clan"."""
    return texte[:1].upper() + texte[1:]


def lieues(d: int, zero: str = "ici") -> str:
    """Une distance : "1 lieue", "3 lieues" ; 0 : `zero` ("ici")."""
    return zero if d == 0 else nombre(d, "lieue")


def a_lieues(d: int, zero: str = "sur place") -> str:
    """ "à 1 lieue", "à 3 lieues" ; 0 : `zero` ("sur place")."""
    return zero if d == 0 else "à " + nombre(d, "lieue")


# Les huit caps (points.heading8 : 0 l'est, 2 le nord...), en mots.
CAPS = ("à l'est", "au nord-est", "au nord", "au nord-ouest", "à l'ouest", "au sud-ouest", "au sud", "au sud-est")


def au_cap(k: int | None) -> str:
    """ "au nord-est", "à l'ouest" ; rien (None) : ""."""
    return "" if k is None else CAPS[k % 8]


def environ(n, mot: str | None = None, plur: str | None = None) -> str:
    """UNE ESTIMATION EN MOTS : "environ 3", "environ 4 semaines" (2026-12-03,
    le testeur : "~3" se lisait "-3" a la taille des fiches ; le tilde
    ressemble a un signe moins). Jamais "~" devant un nombre affiche."""
    if mot is None:
        return f"environ {decimal(n) if isinstance(n, float) else n}"
    return f"environ {nombre(n, mot, plur)}"


def decimal(x: float, chiffres: int = 1) -> str:
    """Un nombre a virgule a la francaise : 0.5 -> "0,5" ; 2.0 -> "2"."""
    text = f"{x:.{chiffres}f}"
    if "." in text:
        text = text.rstrip("0").rstrip(".")
    if text in ("-0", ""):
        text = "0"
    return text.replace(".", ",")


def signe(x: float, chiffres: int = 1) -> str:
    """Avec son signe : "+0,5", "-1,2", "0"."""
    text = decimal(x, chiffres)
    return text if text.startswith("-") or text == "0" else "+" + text


# --- la relecture d'une phrase faite (le journal, les fiches) ------------------------------
# Les phrases du jeu se fabriquent avec des noms et des nombres ("Le clan de
# {nom}", "{n} morts") : relire() repasse derriere, pour les cas que la
# phrase n'a pas prevus. Elle ne touche qu'a deux choses sures :
#   - "de"/"que" devant un NOM PROPRE (majuscule) qui commence par une voyelle
#     ou un h : "de Urraur" -> "d'Urraur", "que Ilta" -> "qu'Ilta" ;
#   - un nom de la liste PLURIELS juste apres 0 ou 1 (un nombre seul, pas
#     "2,1" ni "10") : "1 morts" -> "1 mort", "0 lieues" -> "0 lieue".
_ELIDE = re.compile(r"\b([DdQq]u?)e ([AEIOUYÂÀÉÈÊÎÏÔÛH][^\W\d_]*)")
#   - "de le clan" -> "du clan", "a le clan" -> "au clan" : un nom fait (events.names :
#     "le clan d'Urraur") pose apres "de" ou "a" (2026-12-03, le testeur : "Les chasseurs
#     de le clan d'Urraur"). Seulement devant les noms que le jeu fabrique : "de le
#     faire" reste juste.
_CONTRACT = re.compile(r"\b([Dd]e|[Àà]) le (clan|chef|village|grenier|peuple)\b")
_CONTRACTED = {"de": "du", "De": "Du", "à": "au", "À": "Au"}

PLURIELS = {
    "morts": "mort", "personnes": "personne", "lieues": "lieue", "lieux": "lieu",
    "semaines": "semaine", "peuples": "peuple", "anciens": "ancien", "guerriers": "guerrier",
    "hommes": "homme", "blessés": "blessé", "bandes": "bande", "villages": "village",
    "clans": "clan", "troupes": "troupe", "enfants": "enfant", "femmes": "femme",
    "chasseurs": "chasseur", "ans": "an", "années": "année", "jours": "jour",
    "naissances": "naissance", "captifs": "captif", "prisonniers": "prisonnier",
    "bêtes": "bête", "têtes": "tête", "porteurs": "porteur", "familles": "famille",
    "âmes": "âme", "bouches": "bouche", "savoirs": "savoir",
    "déserteurs": "déserteur", "fuyards": "fuyard",
    "nouveau-nés": "nouveau-né", "lieux de collecte": "lieu de collecte",
    "chevaux": "cheval", "bœufs": "bœuf", "moutons": "mouton", "chèvres": "chèvre",
    "pièces": "pièce", "sacs": "sac", "charges": "charge", "voyages": "voyage",
    "routes": "route", "chemins": "chemin", "sites": "site", "fiefs": "fief",
    "tributaires": "tributaire", "alliés": "allié", "ennemis": "ennemi",
    "soldats": "soldat", "cavaliers": "cavalier", "archers": "archer",
    "victimes": "victime", "disparus": "disparu", "réfugiés": "réfugié",
    "hivers": "hiver", "étés": "été", "saisons": "saison", "récoltes": "récolte",
}
_PLUR_WORDS = "|".join(sorted((re.escape(w) for w in PLURIELS), key=len, reverse=True))
_ONE_PLURAL = re.compile(r"(?<![\d,.])([-+]?[01]) (" + _PLUR_WORDS + r")\b")


# Les phrases au verbe accorde, telles que les anciennes versions les
# ecrivaient (les journaux des parties sauvees les gardent).
_ONE_VERB = (
    (re.compile(r"(?<![\d,.])1 ne sont pas revenus"), "un ne revient pas"),
    (re.compile(r"(?<![\d,.])1 chasseurs ne reviennent pas"), "un chasseur ne revient pas"),
    (re.compile(r"(?<![\d,.])1 peuples l'ont adopté"), "1 peuple l'a adopté"),
    (re.compile(r"(?<![\d,.])1 personnes partent"), "1 personne part"),
    (re.compile(r"(?<![\d,.])1 personnes s'en vont"), "1 personne s'en va"),
)


def relire(texte: str) -> str:
    """Repasse sur une phrase faite : l'elision devant un nom propre et
    l'accord apres 0 ou 1 (voir plus haut). Une phrase juste ne change pas."""
    if not texte:
        return texte
    out = _ELIDE.sub(lambda m: f"{m.group(1)[0]}{'u' if m.group(1)[0] in 'Qq' else ''}'{m.group(2)}", texte)
    out = _CONTRACT.sub(lambda m: f"{_CONTRACTED[m.group(1)]} {m.group(2)}", out)
    for pat, good in _ONE_VERB:
        out = pat.sub(lambda m, g=good: g[:1].upper() + g[1:] if m.start() == 0 or out[max(0, m.start() - 2):m.start()] in (". ", "! ", "? ") else g, out)
    return _ONE_PLURAL.sub(lambda m: f"{m.group(1)} {PLURIELS[m.group(2)]}", out)
