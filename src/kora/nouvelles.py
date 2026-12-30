"""LES NOUVELLES : ce qui vient a l'ecran, ce qui reste au Journal (2026-12-20).

Le joueur : « les pop up et interface de description prennent trop de place...
on dirait un site couvert de pub tellement c'est surchargé ». Chaque ligne du
journal devenait une dalle sur la carte : la saison (que la barre dit), une
carte a decider (que la colonne montre), la faim (deja une alerte), un depot
que le joueur venait de faire.

UNE CHOSE, UN ENDROIT : RULES dit, pour chaque ligne que la partie ecrit au
journal, si elle passe par l'ecran (ECRAN, GRAVE) ou reste au JOURNAL seul, et
pourquoi. Le Journal garde TOUT, mot pour mot : rien ne se perd.

Une nouvelle passe par l'ecran quand elle dit un EVENEMENT qu'on ne voit
nulle part ailleurs : un combat fini, un clan parti, une paix, un savoir. Elle
reste au Journal quand un autre endroit le dit deja (la barre, une alerte, une
carte, un repere sur la carte, un medaillon), quand le joueur vient de le
faire lui-meme, ou quand elle revient tous les mois.

Une ligne que RULES ne connait pas passe par l'ecran (mieux vaut la voir) ;
tests/test_ecran_leger.py lit tout le code et refuse une ligne sans decision.
N'importe pas pygame (l'ecran : partie.Play, render.Renderer.draw_toasts).
"""

from __future__ import annotations

import re

JOURNAL = "journal"
ECRAN = "ecran"
# A l'ecran, et elle y reste quand d'autres arrivent (partie.keep_toasts).
GRAVE = "grave"

# (ce que la ligne contient, la decision, ou on le voit deja / pourquoi). La
# premiere regle qui reconnait la ligne decide : le particulier d'abord.
RULES: tuple = (
    # --- le temps, les vivres, la faim -------------------------------------------------
    (r"^(Le printemps|L'été|L'automne|L'hiver|Printemps|Été|Automne|Hiver)\b.* commence", JOURNAL, "la barre dit la saison"),
    (r"^La fièvre est passée", JOURNAL, "ils reviennent comme prévu ; le nombre d'habitants"),
    (r"^Année (maigre|terrible) ", ECRAN, "une fois l'an, quand elle s'annonce ; ensuite la saison de la barre la dit (« Printemps sec »)"),
    (r"n'est plus isolé : vos terres le rejoignent", JOURNAL, "la carte le montre : vos terres vont jusqu'à lui"),
    (r"^Les .* gagnent du terrain : ", JOURNAL, "la carte le montre ; une fois en cinq ans par voisin"),
    (r"^Famine : ", JOURNAL, "l'alerte de la bande (la faim tue) et sa fiche"),
    (r"^Le grenier .* est vide : vos clans proches", ECRAN, "une fois par famine : pourquoi les vivres des clans baissent"),
    (r"^(Disette : |Risque : )", JOURNAL, "l'alerte de la bande ; un médaillon dans la barre"),
    (r"^La (disette s'aggrave|faim : )", JOURNAL, "l'alerte et le médaillon de la crise"),
    (r"pas de semences, les champs restent vides", GRAVE, "rien d'autre ne le dit avant la récolte"),
    (r" : (semailles|récolte de) ", JOURNAL, "chaque année ; l'écran du village"),
    (r"^Rationnement : |^On mange les semences|^Le grenier du chef nourrit", JOURNAL, "ce que vous venez de décider"),
    (r"^Le village a perdu : ", ECRAN, "une perte de guerre"),
    (r"^La grande chasse rapporte|^La révolte est matée", ECRAN, "le résultat de votre décision"),
    # --- les campements, les caches ------------------------------------------------------
    (r"a été pillée par les ", GRAVE, "une réserve perdue"),
    (r"établit un campement|proches? vien(t|nent) vous rejoindre", ECRAN, "la réponse à votre geste : le repère est caché sous la bande, les autres partent au loin"),
    (r"^(Campement|Cache) (levé|abandonné)|campement oublié", JOURNAL, "ce que vous venez de faire ; le repère sur la carte"),
    (r" (met|reprend) .* vivres | verse .* vivres au grenier ", JOURNAL, "ce que vous venez de faire ; la fiche (la jauge du clan, le grenier du village)"),
    # --- vos bandes, vos clans, vos chefs ------------------------------------------------
    (r"^Des familles du pays ont rejoint ", JOURNAL, "la bulle de la bande ou du village : les familles à portée, ce qu'il en vient par an"),
    (r" se scinde : ", ECRAN, "la réponse à votre geste (S coupe aussi un village)"),
    (r"^Bandes réunies|^Troupes réunies|(rejoint|rejoignent) (la bande|le clan|la troupe|les )?.* (personnes|guerriers) ;", JOURNAL, "ce que vous venez de faire ; les jetons sur la carte"),
    (r"votre chef, est mort", GRAVE, "votre peuple change de chef"),
    (r"chef de clan, est mort|mène désormais (son clan|la tribu)|est désigné héritier|est honoré", JOURNAL, "la fiche et l'écran Tribu ; ce que vous venez de choisir"),
    (r"n'écoute plus guère le village|veut fonder son village, mais", JOURNAL, "l'alerte du clan qui veut partir"),
    (r"prend la route du village|prend la route de .* pour y vivre|promet de venir les voir", JOURNAL, "ce que vous venez de choisir ; sa marche sur la carte"),
    (r"prend son indépendance|s'en va et fonde|quitte les .* et vous rejoint|des vôtres, rejoint|rejoint les |Faute de place pour fonder", GRAVE, "un clan de plus ou de moins"),
    (r"s'installe au village et y gouverne", ECRAN, "votre chef change de place"),
    (r"^Des enfants de .* épousent", JOURNAL, "les relations, écran Peuples"),
    (r"Trop longtemps loin de|n'a plus aucun village où rentrer|n'a plus que .* de vivres, et", GRAVE, "une troupe se perd"),
    (r"lève (une troupe|\S+ )|rejoignent la troupe|La troupe (rentre|est dissoute)|guerriers rentrent à|rééquipe ses compagnies", JOURNAL, "ce que vous venez de faire ; le jeton de la troupe"),
    # --- les villages, les chantiers -----------------------------------------------------
    (r" : chantier de ", JOURNAL, "ce que vous venez de faire ; l'écran du village"),
    (r"la palissade est debout|achevée?s?\.$|, niveau \d+\.$|le grand monument s'élève", ECRAN, "un chantier fini : le suivant se choisit"),
    (r"^Le village de .* est fondé|est abandonné\.$|^L'âge des villages commence", ECRAN, "un village de plus ou de moins"),
    (r"n'est plus que ruines", GRAVE, "un village perdu"),
    (r" est agité : ", JOURNAL, "l'alerte du village agité"),
    (r"^Tour de guet de ", GRAVE, "un ennemi arrive"),
    (r"s'installe à .* (personnes|personne)\)", ECRAN, "des gens de plus dans un village"),
    # --- la chefferie ----------------------------------------------------------------------
    (r"^Grande fête : |ont mangé à votre table|vous ont invités à leur grande fête", JOURNAL, "ce que vous venez de décider ; les relations"),
    (r"^(Le tribut des|Tribut des|Tribut vers)", JOURNAL, "chaque mois ; l'écran Pays"),
    (r"ost arrive|^L'ost : |a rejoint l'ost", JOURNAL, "la troupe sur la carte"),
    (r"^But de guerre atteint", JOURNAL, "la ligne d'à côté : « ils deviennent vos tributaires »"),
    (r"tributaires|^La révolte (l'emporte|éclate)|fait sécession|se révoltent : ils ne paient plus", GRAVE, "qui vous obéit change"),
    (r"^La famille .* quitte|a désormais son propre chef|est devenu le chef des chefs", ECRAN, "qui vous obéit change"),
    # --- la guerre ---------------------------------------------------------------------------
    (r"déclarent la guerre aux", JOURNAL, "l'alerte de la guerre, tant que vous n'avez pas répondu"),
    (r" assiègent |ravagent toujours|sont ravagés depuis", JOURNAL, "l'alerte du siège ; le repère sur la carte"),
    (r"^Le siège de .* est levé|^Le ravage des champs de .* a cessé", ECRAN, "une menace finie"),
    (r"ouvre ses portes|emmène(nt)? le troupeau|^Les .* ravagent les champs", GRAVE, "un village perdu ou pillé"),
    (r"^Votre troupe ravage les champs|^Une (razzia|troupe) part ", JOURNAL, "ce que vous venez d'ordonner"),
    (r"^Bataille contre les |^Des .* se regroupent|^Une .* a été détruite|^Un raid a été aperçu", JOURNAL, "la bataille et les jetons sur la carte"),
    (r"^Votre .* a été détruite|^Raid |^Accrochage |pillent |est pillé|a pillé la route", GRAVE, "un combat qui vous touche, fini"),
    (r"^Repli terminé|^Pas de guerre déclarée", ECRAN, "votre bande attend un ordre"),
    (r"appelle l'ost", ECRAN, "votre troupe part sans vous"),
    (r"rejetez le joug|^Vous affranchissez", JOURNAL, "ce que vous venez de faire"),
    (r"vous affranchissent|^La guerre avec les .* s'(achève|éteint)", GRAVE, "une guerre finie"),
    # --- les autres peuples ------------------------------------------------------------------
    (r"ont été aperçus|vivent près des vôtres|ont un nouveau chef|^Chez les |se fondent (en eux|dans les)|droit sur leur succession|^Un motif de guerre", JOURNAL, "la carte, l'écran Peuples"),
    (r"^Premier contact avec", ECRAN, "un peuple de plus à qui parler"),
    (r"ont trahi leur parole|^Vous avez trahi|rompent leur pacte", GRAVE, "un allié de moins"),
    (r"se dénouera dans un an", JOURNAL, "l'écran Peuples"),
    (r"s'est dénouée|prend fin\.$|la confédération|^Confédération avec|^Vos confédérés", ECRAN, "un pacte change"),
    (r"vous offrent .* (vivres|sicles)|ont répondu à votre proposition|^Un mariage lie", ECRAN, "un geste d'un autre peuple"),
    (r"ouvrent une route", ECRAN, "un échange qui commence"),
    (r"^Commerce du mois|achète .* vivres de grain", JOURNAL, "chaque mois ; l'écran Commerce"),
    (r"vous achètent .* vivres de grain", ECRAN, "rare : des vivres quittent votre grenier, contre des sicles"),
    # --- les savoirs, les nombres, l'argent ---------------------------------------------------
    # L'arbre qui pousse tout seul (arbre._dire) : ce qui change un metier se dit ; le reste, la barre du haut (la derniere invention) et l'arbre.
    (r" l'emporte\. | : vos gens reviennent à : |, vos gens se rabattent sur : ", ECRAN, "tout un métier change de façon de faire ; un clic ouvre l'arbre"),
    (r"^Vos gens reprennent : ", ECRAN, "la terre donne de nouveau : des métiers repartent d'un coup"),
    (r"^Vos savoirs poussent maintenant tout seuls", ECRAN, "une seule fois : une partie d'avant s'ouvre avec l'arbre ; un clic l'ouvre"),
    (r"^Vos gens ont changé de vie", ECRAN, "deux fois par an au plus : ce qui s'en va avec l'ancienne vie ; un clic ouvre l'arbre"),
    (r"^Vos gens n'ont (plus|pas vu) ", ECRAN, "une terre quittée ne donne plus : des métiers y perdent, et l'on peut y retourner"),
    (r"^Des maîtres apparaissent : ", ECRAN, "des gens ne font plus que cela : moins d'une fois par an ; un clic ouvre l'arbre"),
    (r"^Vos gens (le font assez bien, maintenant|savent faire) : ", ECRAN, "ce que « Ce qui approche » annonçait est arrivé : un bâtiment, un métier, un geste de plus"),
    (r"^Vos gens ne vivent plus comme avant : |^Vos gens vivent depuis des années ainsi : |^Votre peuple entre dans un autre âge : ", ECRAN, "rare : une voie prise ou quittée, un âge qui s'ouvre ; un clic ouvre l'arbre"),
    (r"^[^:.]+ : [^:.]+ devient [^:.]+\.$", JOURNAL, "la même chose sous un nom neuf ; sa fiche dit l'ancien (« d'abord : »)"),
    (r"^Invention : |, \w+e génération\.", JOURNAL, "la barre du haut dit la dernière invention ; l'arbre les montre toutes"),
    (r"^Nouveau savoir : ", ECRAN, "une seule nouvelle, courte ; un clic ouvre l'arbre"),
    (r"s'arrête : il faut d'abord connaître", ECRAN, "la recherche s'est arrêtée"),
    (r"^Le sort (vous|ne vous)|^On raconte qu'au loin|ont découvert le grand tournant|^Vous prenez ", JOURNAL, "l'arbre des savoirs"),
    (r"grand tournant", ECRAN, "un âge s'ouvre"),
    (r"bonus de départ s'éteignent", ECRAN, "vos nombres changent"),
    (r"^Vos nombres (attendent|se comptent)|^Réforme des nombres", JOURNAL, "l'onglet Pays qui attend ; ce que vous venez de choisir"),
    (r"^Vos calculateurs ont trouvé|^Valeurs d'échange", ECRAN, "un savoir-faire de plus"),
    (r"^Le trésor est vide", GRAVE, "ce qui s'arrête faute d'argent"),
    (r"^Les plus vieux racontent|^La fête des morts|^Le conseil des clans", JOURNAL, "ce que vous venez de décider"),
    (r"^Les éclaireurs sont revenus", ECRAN, "le résultat de votre décision"),
    # --- les cartes a decider --------------------------------------------------------------------
    (r" : plus rien à décider", ECRAN, "une carte s'en va de la colonne"),
    (r"^À décider : |^Dernière semaine pour décider : ", JOURNAL, "la carte, dans la colonne de gauche"),
    (r"^Décidé d'office ", GRAVE, "un choix fait sans vous"),
    # --- les grandes situations --------------------------------------------------------------------
    (r"^Une (crise|conjoncture) commence : ", GRAVE, "son médaillon ne dit pas encore ce que c'est"),
    (r"^La crise est surmontée : |n'a pas été surmontée à temps| : c'est fini\.$", ECRAN, "la crise finie ; le Journal garde ce qu'elle laisse"),
    (r"^(La disette laisse|Le mal |La terre est vide|Le pays est resté|La rouille a usé|La moitié des bêtes|La surproduction|Vos marchés)", JOURNAL, "le médaillon de la crise, sa fenêtre"),
    (r"^(Le grand passage|Fin du rassemblement|Les grands travaux|La route du sel|La vallée a trouvé|Le grand hiver est fini|Les marchés reprennent)", ECRAN, "une grande affaire finie"),
)
_RULES = tuple((re.compile(pattern), verdict, why) for pattern, verdict, why in RULES)


def rule_of(text: str):
    """(la decision, pourquoi) de la premiere regle qui reconnait cette ligne
    du journal, ou None (une ligne que RULES ne connait pas)."""
    for pattern, verdict, why in _RULES:
        if pattern.search(text):
            return verdict, why
    return None


def verdict(text: str) -> str:
    """ECRAN, GRAVE ou JOURNAL (une ligne inconnue : ECRAN)."""
    got = rule_of(text)
    return got[0] if got is not None else ECRAN


def on_screen(text: str) -> bool:
    return verdict(text) != JOURNAL


def grave(text: str) -> bool:
    return verdict(text) == GRAVE


# UN SAVOIR APPRIS : UNE SEULE NOUVELLE, COURTE. Le journal dit « Nouveau
# savoir : Cueillette. +10 % de cueillette... » ; l'ecran « Savoir appris :
# Cueillette. », le reste dans la bulle, l'arbre d'un clic.
LEARNED = "Nouveau savoir : "
LEARNED_HEAD = "Savoir appris : "
# Ce qui a ete fait d'office, et tout de suite apres, ce qui en est sorti : la
# meme nouvelle (partie.Play : le resultat va dans sa bulle).
OUVERTURE = "Vos savoirs poussent maintenant tout seuls"  # une partie d'avant l'arbre (arbre.presenter)
OFFICE = "Décidé d'office "

_STOP = re.compile(r"(?<=[.!?])\s+(?=[A-ZÀÉÈÊÎÔÛÇ0-9+\-–−])")


def forms(text: str) -> list[str]:
    """DEUX LIGNES AU PLUS : les formes d'une nouvelle, de la plus longue a la plus
    courte ; l'ecran prend la premiere qui tient (render.draw_toasts), la
    ligne entiere reste dans la bulle. La phrase entiere ; sa premiere phrase ;
    puis sans ce qui suit « : », « ; », une parenthese ou une virgule."""
    text = " ".join(str(text).split())
    if text.startswith(LEARNED):
        return [_STOP.split(LEARNED_HEAD + text[len(LEARNED):], maxsplit=1)[0]]
    office = re.match(r"Décidé d'office \((.+?)\) : (.+)$", text)
    if office is not None:
        # CE QUI A ETE CHOISI se lit toujours (2026-12-20, joue : « Décidé
        # d'office (Une famille errante). » ne disait pas quoi).
        title, label = office.groups()
        label = _STOP.split(label, maxsplit=1)[0]
        return [text, f"D'office ({title}) : {label}", f"D'office : {label}"]
    out = [text]
    first = _STOP.split(text, maxsplit=1)[0]
    if first != text:
        out.append(first)
    body = out[-1]
    while True:
        bare = body.rstrip(" .!?")
        cut = max(bare.rfind(mark) for mark in (" ; ", " (", ", ", " : "))
        if cut < 12:
            return out
        body = bare[:cut].rstrip(" ,;:") + "."
        out.append(body)


def office_forms(result: str) -> list[str]:
    """Ce qui est sorti d'un choix fait d'office (la ligne d'apres) : il dit le
    choix ET avec qui (2026-12-20, le testeur 2 de la 0.37 : « D'office :
    Accepter l'alliance. » ne disait pas de quel peuple)."""
    return [f"D'office : {form}" for form in forms(result)[:2]]


def action(text: str) -> str | None:
    """Ce qu'un clic sur cette nouvelle ouvre (partie_ecrans : les actions des
    alertes), None : il montre le lieu, s'il y en a un."""
    if text.startswith((LEARNED, "Vos gens le font assez bien, maintenant : ", "Vos gens savent faire : ", OUVERTURE, "Des maîtres apparaissent : ", "Vos gens ne vivent plus comme avant : ", "Vos gens vivent depuis des années ainsi : ", "Votre peuple entre dans un autre âge : ")) or "grand tournant" in text or " l'emporte. " in text:
        return "tab_savoirs"
    return None


def table() -> list[tuple[str, str, str]]:
    """(le motif, la decision, pourquoi) : le tableau de la spec du 2026-12-20
    en est tire."""
    return [(pattern, verdict_, why) for pattern, verdict_, why in RULES]
