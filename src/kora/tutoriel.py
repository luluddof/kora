"""LE TUTORIEL : les premieres minutes guidees, une fiche a la fois.

Quatorze etapes (STEPS) : chacune dit une chose du jeu, et la plupart
demandent un geste (tourner la planete, choisir sa bande, la faire marcher,
lancer le temps, ouvrir les savoirs, scinder un clan...). Le geste fait
(Step.done, lu a chaque image : guide_update), la fiche dit "C'est fait !"
et attend Suivant ; une etape sans geste a son bouton Suivant. Ce qui est
concerne s'eclaire (Step.target : un onglet, le bouton du temps, celui des
cartes).

LE SUIVANT VIENT DU JOUEUR (2026-12-08, cinquieme tour, un testeur : « Le
temps » disait « C'est fait ! » avec un bouton Suivant, puis passait seule a
« Manger » deux secondes plus tard, sans clic ; et « Passer », a la place
exacte du « Suivant » de l'etape d'avant, faisait d'un double clic un saut
d'etape). Le geste fait, la fiche attend son clic ; « Passer » (sauter un
geste) n'est jamais a la place de Suivant (render_tutoriel.tuto_layout).
La question de la croix (« Fermer le tutoriel ? ») RESTE jusqu'a ce qu'on y
reponde : le second clic sur la croix ferme, quand qu'il vienne ; elle tombe
au premier autre geste du joueur (forget_close : un clic ailleurs, une
touche, la molette ; pas la souris qui bouge). (2026-12-09, sixieme tour, le
testeur, entre deux ordres de 15 a 40 secondes : elle tombait apres 6
secondes, et son second clic la reposait au lieu de fermer ; seuls deux
clics a moins d'une seconde fermaient.)

On l'ouvre par le menu (Tutoriel : une partie neuve, guidee), ou dans toute
partie par F1 ; il reprend ou on l'avait laisse. Son etat est celui de
l'ECRAN (Play.ui["tuto"]), pas de la partie : il ne se sauve pas, ne passe
pas par commands.py et ne change rien au jeu (il lit la partie et ce que
montre l'ecran). Le dessin : render_tutoriel.py. N'importe pas pygame.

CE QUE LA FICHE FAIT OUVRIR SE REGARDE (2026-12-08, troisieme tour, un
testeur qui ne connait pas le code : "ouvrez les Savoirs" sautait aussitot a
"Scindez votre bande", impossible depuis l'arbre ; "ouvrez Peuples" sautait
de meme, et la fiche cachait le seul texte du panneau ; apres "laissez passer
deux semaines", le temps courait pendant l'etape a lire). Trois regles :
- une etape qui fait OUVRIR quelque chose (Step.look) ne passe pas seule :
  la chose ouverte, la fiche dit "C'est ouvert..." et le Suivant vient du
  joueur ; l'etape d'apres, qui se joue sur la carte, la referme
  (Step.enter : _to_map) ;
- la fiche se pose la ou elle ne cache pas ce qu'elle montre : a sa place
  habituelle, en haut a gauche, et le grand panneau lui laisse sa colonne
  (render_tutoriel.panel_aside : l'arbre, Peuples ; 2026-12-09, sixieme
  tour, le testeur : dans Peuples, elle sautait en bas a gauche, et il
  fallait la chercher) ;
- une etape a lire arrete le temps si celle d'avant l'a lance
  (Step.runs_time : "Pause : le tutoriel" dans la barre).
La croix ne ferme pas tout d'un clic : le premier le demande (F1 rouvrira
le tutoriel a cette etape), le second ferme (ask_close).

Un geste de la camera se mesure A L'ECRAN, en pixels (_turned : TURN_PIXELS,
ZOOM_RATIO ; 2026-12-02) : depuis la 0.34, le sol reste sous la souris ; de
pres, un glisser de 300 pixels ne tourne la planete que de quelques
centiemes de radian, et l'etape attendait 0,05 radian : seule la molette la
faisait passer. Chaque geste demande a une etape a son test, joue par de
vrais evenements dans la vraie boucle (tests/test_tutoriel_gestes.py).
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Callable

from src.kora.globe import camera_moved, dist_from_zoom, ground_scale, view_params
from src.kora.layout import HUD_HEIGHT

# La question de la croix (« Fermer le tutoriel ? ») n'a pas de temps : elle
# attend sa reponse (ask_close) ou un autre geste (forget_close).
# La planete a bouge (l'etape "Bienvenue") : le sol du centre de l'ecran a
# glisse de tant de pixels, ou la hauteur de la camera a change de tant
# (un cran de molette : globe.ZOOM_NOTCH, 1,4).
TURN_PIXELS = 40
ZOOM_RATIO = 1.1


@dataclass(frozen=True)
class Step:
    key: str
    title: str
    text: str
    todo: str = ""
    done: Callable | None = None
    target: str = ""
    # ce que l'ecran fait en arrivant a l'etape (choisir sa bande : on la
    # deselectionne, pour que le joueur la choisisse lui-meme)
    enter: Callable | None = None
    # Une etape qui fait OUVRIR quelque chose : le geste fait, la fiche dit
    # ce texte et attend Suivant (le joueur regarde ce qu'il a ouvert).
    look: str = ""
    # L'etape qui fait lancer le temps : une etape a lire juste apres
    # l'arrete (on ne lit pas pendant que les semaines passent).
    runs_time: bool = False


def _mine(play) -> list:
    me = play.state.viewer
    return [b for b in play.state.bands.values() if b.tribe_id == me and b.population > 0]


def _nomads(play) -> list:
    return [b for b in _mine(play) if not b.village and b.kind != "armee"]


def mark(play) -> dict:
    """Ce qu'une etape compare pour savoir si le geste est fait."""
    return {
        "yaw": play.globe_yaw,
        "pitch": play.globe_pitch,
        "roll": getattr(play, "globe_roll", 0.0),
        "zoom": play.zoom,
        "tick": _shown_week(play),
        "bands": len(_nomads(play)),
        "where": {b.id: b.position for b in _mine(play)},
        "map_mode": getattr(play.renderer, "map_mode", ""),
    }


def moved_pixels(play, m) -> float:
    """De combien de pixels le sol du centre de l'ecran a glisse depuis la
    marque (la camera de maintenant) : l'angle entre les deux axes de visee
    (globe.camera_moved ; le roulis ne deplace pas le centre)."""
    sw, sh = getattr(play, "sw", 1280), getattr(play, "sh", 720)
    _cx, _cy, focal, dist = view_params(play.zoom, sw, sh, HUD_HEIGHT)
    now = (play.globe_yaw, play.globe_pitch, getattr(play, "globe_roll", 0.0))
    return ground_scale(dist, focal) * camera_moved((m["yaw"], m["pitch"], m.get("roll", 0.0)), now)


def zoom_ratio(play, m) -> float:
    """Le rapport des hauteurs de la camera (1 : le meme zoom)."""
    h0, h1 = dist_from_zoom(m["zoom"]) - 1.0, dist_from_zoom(play.zoom) - 1.0
    return max(h0, h1) / max(1e-9, min(h0, h1))


def _turned(play, m) -> bool:
    return moved_pixels(play, m) >= TURN_PIXELS or zoom_ratio(play, m) >= ZOOM_RATIO


def _to_map(play) -> None:
    """Une etape qui se joue sur la carte, apres une etape qui a fait ouvrir
    un panneau : le panneau se ferme (le joueur l'a regarde, il a dit
    Suivant), et une bande est choisie (sa fiche, ses boutons)."""
    play.side_panel = None
    mine = _nomads(play)
    if mine and getattr(play, "selected", None) not in {b.id for b in _mine(play)}:
        play.selected = mine[0].id


def _unselect(play) -> None:
    """Choisir sa bande : on la deselectionne (le joueur la choisit lui-meme).
    La camera ne bouge pas (2026-12-10, tour 7 : « Suivant » recentrait la
    carte ; la camera ne bouge jamais seule) : loin de la vue, sa bande a son
    repere au bord de la planete, et Tab la retrouve."""
    play.selected = None


def _picked(play, m) -> bool:
    band = play.state.bands.get(play.selected) if play.selected is not None else None
    return band is not None and band.tribe_id == play.state.viewer


def _walking(play, m) -> bool:
    return any(b.path or b.position != m["where"].get(b.id, b.position) for b in _mine(play))


def _shown_week(play) -> int:
    """La derniere semaine finie ET MONTREE (Play.week_mark, que
    Play._week_done tient, entre deux semaines). Au milieu d'une semaine (son
    pas, ou son image : sim.TickRunner), tick_count a peut-etre deja avance,
    et cette semaine se defait si le temps s'arrete (TickRunner._undo). En
    multijoueur (pas de week_mark, rien ne se defait), tick_count."""
    shown = getattr(play, "week_mark", None)
    if shown is not None and getattr(play, "mp", None) is None:
        return shown
    return play.state.tick_count


def _two_weeks(play, m) -> bool:
    """Deux semaines MONTREES (_shown_week ; 2026-12-09 : le « C'est fait »
    venait au milieu de la deuxieme, sa pause (_hold_time) la defaisait, et
    l'etape disait faites deux semaines dont une seule restait). Play._week_done
    le demande aussi a la fin de chaque semaine montree (guide_update), avant
    que la suivante ne commence : meme quand la machine peine et que les
    semaines s'enchainent, l'etape se fait a la fin de la deuxieme, pas
    plus tard."""
    return _shown_week(play) >= m["tick"] + 2


def _tree_open(play, m) -> bool:
    # Au debut, aucun savoir n'est encore a sa portee (il faut du vecu) :
    # ouvrir l'arbre suffit, la fiche dit ce que chacun demande.
    return play.side_panel == "savoirs"


def _split(play, m) -> bool:
    return len(_nomads(play)) > max(1, m["bands"])


def _peoples(play, m) -> bool:
    return play.side_panel == "peuples"


def _journal(play, m) -> bool:
    return play.side_panel == "journal"


def _other_map(play, m) -> bool:
    return getattr(play.renderer, "map_mode", "") != m["map_mode"]


STEPS = (
    Step(
        "bienvenue", "Bienvenue",
        "Vous guidez un peuple qui vient de maîtriser le feu et la pierre taillée. Le monde est grand et "
        "vous en voyez peu : le reste dort dans le brouillard.",
        "Faites glisser la planète (un bouton de la souris maintenu, ou les flèches) "
        "ou zoomez vers la souris (molette).",
        _turned,
    ),
    Step(
        "bande", "Vos gens",
        "Le rond à votre couleur, c'est une bande : vos gens, leurs réserves, leur chef (la couronne). "
        "Sa fiche, en bas de l'écran, dit tout d'elle.",
        "Cliquez sur votre bande pour la choisir.",
        _picked,
        "",
        _unselect,
    ),
    Step(
        "marcher", "Marcher",
        "Une bande choisie, un clic sur la carte l'y envoie. La marche est lente : quatre lieues de plaine "
        "par semaine, moins en forêt et en montagne ; le long d'une rivière, le courant aide.",
        "Envoyez votre bande quelque part (un clic gauche sur la carte, sans glisser).",
        _walking,
    ),
    Step(
        "temps", "Le temps",
        "Le temps est arrêté. Espace le lance ou l'arrête ; les touches 1 à 5 règlent sa vitesse. "
        "Une semaine passe à chaque pas.",
        "Lancez le temps et laissez passer deux semaines.",
        _two_weeks,
        "hud:pause",
        runs_time=True,
    ),
    Step(
        "manger", "Manger",
        "La fiche de la bande montre deux jauges : ses Vivres (sa réserve : chacun en mange un par semaine) et sa Collecte "
        "(ce qu'elle trouve autour d'elle ; le trait blanc, ce qu'il lui faut). En rouge, la faim menace : "
        "une terre trop cueillie s'épuise, il faut bouger. Posez la souris sur un lieu : ce qu'il donne ; Alt : tout le détail.",
    ),
    Step(
        "hiver", "L'hiver",
        "L'hiver tue. Faites des réserves à l'automne et cherchez les vallées et le bord des rivières ; "
        "la saison avance sur la carte, elle n'arrive pas partout en même temps.",
    ),
    Step(
        "savoirs", "Les savoirs",
        "Votre peuple apprend en vivant : ce qu'il chasse, les terres qu'il traverse, les hivers qu'il "
        "passe. Un savoir s'étudie quand ses conditions sont remplies : survolez-le pour savoir ce qu'il "
        "lui faut, puis choisissez-le.",
        "Ouvrez les Savoirs (T, ou l'onglet à droite).",
        _tree_open,
        "tab:savoirs",
        look="C'est ouvert : survolez un savoir pour lire ce qu'il demande, puis Suivant.",
    ),
    Step(
        "clans", "Les clans",
        "Une bande peut se diviser : un clan part chercher sa nourriture ailleurs, plus de terres et "
        "moins de faim. Réunir (F) rassemble les bandes proches. Trop loin du chef, un clan vous échappe.",
        "Scindez votre bande (touche S, ou Scinder sur sa fiche).",
        _split,
        enter=_to_map,
    ),
    Step(
        "peuples", "Les autres peuples",
        "Vous n'êtes pas seuls. L'onglet Peuples montre ceux que vous avez rencontrés, ce qu'ils pensent "
        "de vous et pourquoi ; un clic sur un peuple, sa diplomatie.",
        "Ouvrez l'onglet Peuples (P).",
        _peoples,
        "tab:peuples",
        look="C'est ouvert : ceux que vous rencontrerez s'y inscriront. Puis Suivant.",
    ),
    Step(
        "combats", "Les combats",
        "Une de vos bandes choisie, un clic droit sur une bande étrangère l'attaque ; au survol, le "
        "rapport de force. Les combats sont durs : le vaincu perd ses vivres et se replie à pied.",
        enter=_to_map,
    ),
    Step(
        "journal", "Le journal",
        "Le journal raconte ce qui arrive ; les nouvelles passent en bas à droite et un clic y emmène la "
        "caméra. Les cartes d'événements, à gauche, attendent votre choix (E).",
        "Ouvrez le Journal (J).",
        _journal,
        "tab:journal",
        look="C'est ouvert : un clic sur une ligne y emmène la caméra. Puis Suivant.",
    ),
    Step(
        "cartes", "Les cartes",
        "Le petit bouton en bas à gauche change ce que montre la planète : le relief, l'influence de "
        "chaque peuple, les ressources, plus tard le commerce et les suzerains.",
        "Choisissez une autre carte (ce bouton, ou les touches Z et R).",
        _other_map,
        "carte",
        enter=_to_map,
    ),
    Step(
        "village", "Vers le village",
        "Après quelques années, les savoirs du néolithique (la sédentarité, les semailles) permettent de "
        "fonder un village (V, sur un campement) : un tournant. Vos clans nomades prendront alors leur "
        "indépendance, et viendront les champs, les métiers, le commerce, la guerre.",
    ),
    Step(
        "fin", "À vous",
        "Le tutoriel est fini. F1 rouvre le tutoriel ; l'écran titre le relance (Tutoriel) ; Échap ferme "
        "ce qui est ouvert, puis désélectionne la bande, puis ouvre le menu ; F5 sauvegarde (le jeu "
        "sauvegarde aussi tout seul). Bonne chasse !",
        "",
        None,
        "",
    ),
)
BY_KEY = {s.key: s for s in STEPS}


# --- l'etat de l'ecran (Play.ui["tuto"]) ----------------------------------------------


def is_open(ui) -> bool:
    return bool(ui.get("tuto", {}).get("open"))


def current(ui) -> Step | None:
    g = ui.get("tuto")
    if not g or not g.get("open"):
        return None
    return STEPS[min(g["step"], len(STEPS) - 1)]


def guide_open(play, step: int | None = None) -> None:
    """Ouvre la fiche : a l'etape donnee, sinon la ou on l'avait laissee."""
    g = play.ui.setdefault("tuto", {"step": 0})
    if step is not None:
        g["step"] = step
    g["open"] = True
    _arrive(play, g)


def _arrive(play, g) -> None:
    """Une etape commence : son action d'entree, puis ce qu'on comparera."""
    step = STEPS[min(g.get("step", 0), len(STEPS) - 1)]
    if step.enter is not None:
        step.enter(play)
    g["mark"] = mark(play)
    g["done"] = False
    g["seen"] = False
    g["closing"] = False


def guide_close(play) -> None:
    g = play.ui.get("tuto")
    if g:
        g["open"] = False
        g["closing"] = False
    # Le tutoriel ferme, la barre ne dit plus « Pause : le tutoriel » (joue
    # le 2026-12-08 : apres Terminer, elle le disait encore) ; le temps reste
    # arrete, « En pause ».
    if getattr(play, "pause_why", None) == ("tutoriel", None):
        play.pause_why = None


def ask_close(play) -> bool:
    """La croix de la fiche : le premier clic demande (la fiche dit que F1 la
    rouvrira a cette etape), le second ferme. Rend True s'il a ferme."""
    g = play.ui.get("tuto")
    if not g:
        return False
    if g.get("closing"):
        guide_close(play)
        return True
    g["closing"] = True
    return False


def closing(ui) -> bool:
    return bool((ui.get("tuto") or {}).get("closing"))


def forget_close(ui) -> None:
    """Le joueur fait autre chose (un clic ailleurs que sur la croix, une
    touche, la molette) : la question de la croix tombe."""
    g = ui.get("tuto")
    if g and g.get("closing"):
        g["closing"] = False


def guide_toggle(play) -> None:
    if is_open(play.ui):
        guide_close(play)
    else:
        guide_open(play)


def go(play, delta: int) -> None:
    """L'etape suivante (+1) ou precedente (-1) ; apres la derniere, fermer
    (et repartir du debut la prochaine fois)."""
    g = play.ui.setdefault("tuto", {"step": 0})
    before = STEPS[min(g.get("step", 0), len(STEPS) - 1)]
    nxt = g.get("step", 0) + delta
    if nxt >= len(STEPS):
        g["step"] = 0
        guide_close(play)
        return
    g["step"] = max(0, nxt)
    _arrive(play, g)
    step = STEPS[g["step"]]
    if delta > 0 and before.runs_time and step.done is None:
        _hold_time(play, by_player=True)


def _hold_time(play, by_player: bool = False) -> None:
    """Une etape a lire apres celle qui a lance le temps : il s'arrete (en
    solo), et la barre dit pourquoi (partie.PAUSE_WHY["tutoriel"]). Deja
    arrete par une carte a decider, la pause devient celle du tutoriel : la
    carte decidee relancait le temps (partie._pause_reason) pendant l'etape a
    lire (2026-12-09, joue : « Le grand troupeau » venu a la fin de « Le
    temps », decide pendant « Manger », et les semaines ont couru pendant
    « Manger » et « L'hiver », jusqu'a la famine)."""
    clock = play.state.clock
    if getattr(play, "mp", None) is not None:
        return
    why = getattr(play, "pause_why", None)
    # Arrete par une carte, ou par l'arbre ouvert (partie.Play._screen_pause :
    # le fermer relancerait le temps) : la pause devient celle du tutoriel.
    if clock.paused and not (why and why[0] in ("decision", "ecran")):
        return
    clock.paused = True
    if hasattr(play, "pause_why"):
        play.pause_why = ("tutoriel", None)
        # UN ARRET VENU SEUL COMME LES AUTRES (2026-12-12, tour 8 ter ; le
        # testeur B : « Pause : tutoriel », puis, sans un geste, son Espace
        # relancait le temps aussitot, quand celui d'apres une carte ou la
        # faim redit l'arret) : la garde, le cadre qui bat, et Espace qui
        # attend un geste (partie.STOP_TOLD). by_player : l'arret vient de son
        # clic sur Suivant (guide_step), le geste est fait : il regarde la fiche.
        arrives = getattr(play, "_stop_arrives", None)
        if arrives is not None:
            arrives()
            play.stop_acted = by_player


def guide_update(play, dt: float) -> None:
    """Chaque image : le geste de l'etape est-il fait ? Alors "C'est fait !",
    et la fiche attend Suivant (le joueur ; jamais d'elle-meme). La question
    de la croix attend sa reponse (ask_close, forget_close)."""
    g = play.ui.get("tuto")
    if not g or not g.get("open"):
        return
    step = current(play.ui)
    if g.get("done") or g.get("seen"):
        return
    if step.done is not None and step.done(play, g["mark"]):
        if step.look:
            # Ouvert : le joueur regarde, le Suivant viendra de lui.
            g["seen"] = True
        else:
            g["done"] = True
            # Les deux semaines sont passees : le temps s'arrete DES « C'est
            # fait » (joue le 2026-12-08 : pendant l'instant du « C'est
            # fait », deux semaines de plus passaient).
            nxt = g.get("step", 0) + 1
            if step.runs_time and nxt < len(STEPS) and STEPS[nxt].done is None:
                _hold_time(play)


def doing(ui) -> str:
    """Ce que la fiche montre sous le texte : "fait" (le geste est fait),
    "vu" (ce qu'elle a fait ouvrir est ouvert : Suivant), "geste" (un geste
    attendu), "lire" (le bouton Suivant)."""
    g = ui.get("tuto") or {}
    step = current(ui)
    if step is None:
        return ""
    if g.get("done"):
        return "fait"
    if g.get("seen"):
        return "vu"
    return "geste" if step.done is not None else "lire"
