"""LES FENETRES DEPLACABLES (2026-12-09 ; une idee d'un ami du joueur, apres
un essai ou la fiche du tutoriel cachait la fenetre des Peuples. Le joueur :
« elles ouvrent toujours au meme endroit, mais tu peux les deplacer ; quand
elle se ferme, quand tu la rouvres, elle revient a l'endroit de depart »).

Toute fenetre posee par-dessus la carte s'attrape par sa BARRE DE TITRE et se
glisse a la souris : les panneaux (Savoirs, Tribu, Peuples et sa diplomatie,
Journal), les grands ecrans (screens.SCREENS), la carte d'evenement, la
crise, la fondation d'un village, la fiche du tutoriel, la fiche d'un combat,
le rapport et la dalle d'une bataille, LA FICHE DE LA BANDE (2026-12-20, sa
demande : « faut pouvoir deplacer » ; render_fiche.py). Pas les elements fixes
de l'ecran (la barre du haut, le rail des onglets, la colonne de gauche, les
nouvelles, le bouton des cartes), ni le menu (Echap) et les Reglages : ils
voilent tout l'ecran, le jeu arrete, il n'y a rien dessous.

LE PRINCIPE : une fenetre calcule sa mise en page a sa place de depart (comme
avant), puis place(r, cle, mise_en_page) la decale de son ecart (r.moved, que
partie.Play tient : Play.win_moves). Tout ce qui se lit dans la mise en page
decalee suit : les clics (les hits, les "box"), les bulles, le defilement,
ce qui s'ajoute en dessinant. Sans ecart, place rend la mise en page telle
quelle : a sa place de depart, une fenetre fait exactement ce qu'elle
faisait.

LES REGLES :
  - la barre de titre (BAR_H pixels du haut de la boite) s'attrape, sauf ses
    boutons (la fenetre dit, par son `hit`, ce qui est son fond) ; la fenetre
    du dessus prend la souris, jamais une fenetre cachee dessous ;
  - elle s'ouvre TOUJOURS a sa place de depart ; une fenetre qui n'est pas
    dessinee a une image est fermee : son ecart s'oublie (forget). Rien ne
    se garde d'une ouverture a l'autre, ni dans la sauvegarde. UNE SEULE
    GARDE SA PLACE (KEPT) : la fiche de la bande, qui s'ouvre et se ferme a
    chaque choix ; la place que le joueur lui donne reste, d'une bande a
    l'autre et d'une partie a l'autre (reglages.json :
    partie_ecrans.WindowDrag.card_save) ; un double clic sur son titre la
    remet a sa place de depart ;
  - elle ne sort jamais de l'ecran (bounds) : ELLE RESTE TOUTE ENTIERE dans
    l'ecran, sous la barre du haut, avec ses boutons, sa poignee et, pour une
    carte a decider, tous ses choix (2026-12-10, tour 7, le testeur : une
    carte glissee presque hors de l'ecran, ses choix disparus, le reste de
    l'ecran voile et bloque ; avant, seuls sa barre et 160 pixels de sa
    largeur restaient) ; une fenetre plus grande que l'ecran ne va pas plus
    loin qu'a sa place de depart ; elle ne passe pas sur le rail des onglets
    a droite (right_edge : on l'atteint toujours) ;
  - ce qui est sous une fenetre ne s'allume pas et ne montre pas sa bulle :
    tout ce qui se dessine lit la souris par pointer() (loin quand une
    fenetre dessinee plus tard la couvre ; la fiche de la bande, le bouton
    des cartes, les nouvelles, la colonne de gauche aussi) ;
  - une carte qui voile l'ecran (un evenement, une crise, la fondation) :
    elle seule s'attrape (le reste est inerte dessous) ;
  - le glisser ne donne aucun ordre, ne choisit rien, ne fait pas glisser la
    carte, ni a l'appui ni au relacher (partie_ecrans.WindowDrag) ;
  - le geste se voit sans phrase : une poignee de points en haut de la
    barre (grip), qui s'eclaire sous la souris ; le curseur devient la
    croix de deplacement (cursor) ;
  - CE QUI S'OUVRE SOUS UNE SOURIS IMMOBILE ATTEND QU'ELLE BOUGE (2026-12-12,
    tour 8 quater) : toute fenetre placee ici (place -> drawn), la fiche de
    la bande, le menu et les Reglages (hold_still) ; tant que la souris n'a
    pas bouge de STILL_PX pixels, pointer() la dit loin et still_click()
    avale le clic, avec une note a la souris (theme.mouse_note) ;
  - interface seulement : la simulation n'en sait rien, aucune commande.
"""

from __future__ import annotations

from contextlib import contextmanager
from dataclasses import dataclass

import pygame

from src.kora import theme
from src.kora.layout import HUD_HEIGHT
from src.kora.theme import C

# La barre de titre : les BAR_H pixels du haut de la boite (une fenetre
# plus basse la donne toute).
BAR_H = 40


def title_bar(top: int, role: str = "h1") -> int:
    """La barre d'une fenetre dont le titre descend plus bas que BAR_H :
    jusque sous son titre et son trait (2026-12-11, joue : une carte
    attrapee par le bas de son titre ne bougeait pas ; celui d'une crise
    etait tout entier sous la barre). top : le haut du titre dans la boite."""
    return max(BAR_H, top + theme.font(role).get_height() + 6)
# Les fenetres qui voilent l'ecran : ouvertes, elles seules s'attrapent.
VEILED = ("event:", "situation:", "found:")
# Celles qui gardent leur place, fermees puis rouvertes (forget).
KEPT = ("card",)
# Ce qui, dans une mise en page, n'est pas a l'ecran : la toile de l'arbre
# (ses coordonnees a elle) et sa camera.
SKIP = frozenset(("world", "cam"))


@dataclass
class Win:
    """Une fenetre ouverte, telle que dessinee a cette image."""

    key: str
    box: tuple  # a sa place (decalee)
    bar: tuple  # sa barre de titre
    start: tuple  # sa boite a sa place de depart
    off: tuple  # l'ecart applique (borne)
    hit: object  # (mx, my) -> ce que vise la souris dans la fenetre
    bg: tuple  # les reponses de hit qui sont son fond (pas un bouton)


def _rect(v) -> bool:
    return len(v) == 4 and all(isinstance(n, (int, float)) and not isinstance(n, bool) for n in v)


def shift(obj, dx: int, dy: int):
    """La mise en page decalee de (dx, dy) : chaque rectangle (x, y, w, h)
    bouge ; le reste (textes, nombres, la toile de l'arbre : SKIP) non."""
    if isinstance(obj, dict):
        return {k: (v if k in SKIP else shift(v, dx, dy)) for k, v in obj.items()}
    if isinstance(obj, (tuple, list)) and not hasattr(obj, "_fields"):
        if _rect(obj):
            return type(obj)((obj[0] + dx, obj[1] + dy, obj[2], obj[3]))
        return type(obj)(shift(v, dx, dy) for v in obj)
    return obj


def bounds(box, bar_h: int, width: int, height: int, right: int | None = None) -> tuple:
    """(dx min, dx max, dy min, dy max) : les ecarts permis a une fenetre de
    boite `box` (a sa place de depart). Elle reste toute entiere dans
    l'ecran, sous la barre du haut (ses boutons, sa poignee, les choix d'une
    carte : 2026-12-10, tour 7) ; elle ne passe pas a droite de `right` (le
    rail des onglets : right_edge ; 2026-12-09, joue : la fiche du tutoriel
    glissee a droite couvrait l'onglet Decisions) ; l'ecart nul est toujours
    permis (sa place de depart). bar_h : garde pour les appels (la barre est
    dans la boite)."""
    bx, by, bw, bh = box
    hi_x = width - bx - bw
    if right is not None:
        hi_x = min(hi_x, right - bx - bw)
    return (
        min(0, -bx),
        max(0, hi_x),
        min(0, HUD_HEIGHT - by),
        max(0, height - by - bh),
    )


def clamp(off, box, bar_h: int, width: int, height: int, right: int | None = None) -> tuple:
    lo_x, hi_x, lo_y, hi_y = bounds(box, bar_h, width, height, right)
    return (int(max(lo_x, min(hi_x, off[0]))), int(max(lo_y, min(hi_y, off[1]))))


def right_edge(r) -> int | None:
    """Le bord gauche du rail des onglets (Savoirs, Tribu, Peuples, Journal,
    Decisions : layout.side_hit, l'image d'avant), que rien ne couvre : on
    l'atteint toujours. None : pas de rail."""
    tabs = (getattr(r, "side_hits", None) or {}).get("tabs") or {}
    xs = [t[0] for t in tabs.values() if t and len(t) == 4]
    return min(xs) - 4 if xs else None


def place(r, key: str, lay: dict, hit=None, bg=("panel",), bar: int = BAR_H, only=None, ys=(), off=None) -> dict:
    """La mise en page `lay` (sa place de depart) a la place de la fenetre
    `key` : decalee de son ecart (r.moved), bornee (bounds). La fenetre est
    notee ouverte a cette image (r.windows, dans l'ordre du dessin : la
    derniere est dessus). only : les cles a decaler (le reste est fixe : le
    rail des onglets du panneau lateral) ; ys : des hauteurs seules (un
    nombre, pas un rectangle). hit (mx, my) : ce que vise la souris dans la
    fenetre ; bg : ses reponses qui sont le fond (la barre s'y attrape). off :
    l'ecart a cette image, a la place de celui qui est garde (render_fiche)."""
    box = lay["box"]
    width, height = r.screen.get_size()
    moved = getattr(r, "moved", None) or {}
    dx, dy = clamp(moved.get(key, (0, 0)) if off is None else off, box, bar, width, height, right_edge(r))
    if dx or dy:
        if only is None:
            lay = shift(lay, dx, dy)
        else:
            lay = dict(lay)
            for k in only:
                if lay.get(k) is not None:
                    lay[k] = shift(lay[k], dx, dy)
        for k in ys:
            if isinstance(lay.get(k), (int, float)):
                lay[k] = lay[k] + dy
    nb = lay["box"]
    wins = getattr(r, "windows", None)
    if wins is None:
        wins = r.windows = {}
    wins.pop(key, None)
    wins[key] = Win(key, tuple(nb), (nb[0], nb[1], nb[2], min(bar, nb[3])), tuple(box), (dx, dy), hit, tuple(bg))
    # Ouverte a l'instant sous la souris : elle attend qu'elle bouge
    # (hold_still ; 2026-12-12, tour 8 quater).
    drawn(key, nb)
    # Ce qui se dessine maintenant (cette fenetre, et ce qui suit jusqu'a la
    # prochaine) est-il sous une fenetre dessinee plus tard ? (pointer)
    _BLOCK["on"] = _later_covers(r, key, *pygame.mouse.get_pos())
    return lay


# LA SOURIS DE CE QUI SE DESSINE (2026-12-09 : la fiche du tutoriel posee
# sur l'arbre, la bulle d'un savoir cache dessous debordait autour d'elle).
# Une fenetre, et tout ce qui se dessine avant la fenetre suivante, lit la
# souris par pointer() : sous une fenetre dessinee PLUS TARD (l'ordre de
# l'image d'avant : r.windows_before), elle est loin (FAR) : rien ne s'allume
# dessous, aucune bulle ne perce. frame_start : avant la premiere fenetre,
# tout est sous toutes les fenetres.
FAR = (-10000, -10000)
_BLOCK = {"on": False}


def frame_start(r) -> None:
    """Le debut d'une image (Renderer.draw) : ce qui se dessine avant la
    premiere fenetre est sous toutes les fenetres."""
    _BLOCK["on"] = under(r, *pygame.mouse.get_pos())
    _tick()


def _later_covers(r, key: str, x: float, y: float) -> bool:
    """Une fenetre dessinee apres `key` (a l'image d'avant) est-elle sous
    ce point ? Une fenetre qui vient de s'ouvrir : non (elle s'ouvre
    dessus)."""
    wins = list((getattr(r, "windows_before", None) or {}).values())
    keys = [w.key for w in wins]
    if key not in keys:
        return False
    return any(_inside(w.box, x, y) for w in wins[keys.index(key) + 1:])


def pointer() -> tuple:
    """La souris pour ce qui se dessine maintenant : loin (FAR) si une
    fenetre dessinee plus tard la couvre (place, frame_start), ou si elle
    est dans une chose ouverte sous elle, immobile depuis (still_box)."""
    if _BLOCK["on"]:
        return FAR
    mx, my = pygame.mouse.get_pos()
    return FAR if still_box(mx, my) is not None else (mx, my)


# CE QUI S'OUVRE SOUS UNE SOURIS IMMOBILE ATTEND QU'ELLE BOUGE (2026-12-12,
# tour 8 quater ; le testeur A : une carte ouverte par la touche E, la souris
# au milieu de l'ecran : un choix allume, le clic sans bouger l'a pris ; la
# garde du matin ne valait que pour une carte ouverte SEULE). Une fenetre
# (place), la fiche de la bande qui apparait, le menu, les Reglages : ouverts
# sous la souris, ils la notent (hold_still) ; tant qu'elle n'a pas bouge de
# STILL_PX pixels, rien ne s'allume dedans (pointer : loin), aucune bulle ne
# s'ouvre (theme.hold_tips) et un clic dedans ne fait rien (still_click :
# partie.Play._on_event) ; une note, a la souris, dit de la bouger
# (theme.mouse_note). Jugee sur la POSITION, jamais sur une minuterie ni sur
# un evenement de mouvement (2026-12-12, tour 8 ter : l'outil de pilotage
# envoyait des mouvements de distance nulle). Peu importe comment elle s'est
# ouverte : seule (sa derniere semaine, la suivante d'une chaine), par une
# touche (E, T, J...), ou par un clic ailleurs qui l'ouvre sous la souris
# (l'alerte « Aucun savoir à l'étude » ouvre l'arbre par-dessus elle).
# MAIS UNE FENETRE QU'ON A EU LE TEMPS DE VOIR SE CLIQUE (2026-12-24 : l'arbre
# ouvert par T, la souris deja sur « Apprendre » ; le clic, onze secondes plus
# tard, etait refuse, et un an et demi de recherche perdu) : STILL_SEEN
# secondes a l'ecran, et la garde tombe. Ici seulement (une fenetre, un menu,
# la fiche) ; une carte ouverte seule a la sienne (Play.event_still_click).
STILL_PX = 6
STILL_SEEN = 1.0
# Une fenetre absente de l'ecran depuis tant de secondes, revenue : ouverte
# de nouveau (place).
STILL_GONE = 0.25
STILL_NOTE = "Ouverte sous la souris : bougez-la un peu pour choisir."
# Ce que la note dit quand c'est la partie entiere qui s'est ouverte sous
# elle (Play.still_start : un second clic sur « Continuer » aurait fait
# marcher la bande choisie, ou pris l'alerte dessous).
STILL_NOTES = {"start": "La partie s'est ouverte sous la souris : bougez-la un peu pour jouer."}
# cle -> [(x, y) de la souris a l'ouverture, la boite (x, y, w, h) ou None,
# l'instant de l'ouverture (_now)]
_STILL: dict = {}
# cle -> l'instant ou la fenetre a ete dessinee la derniere fois (place).
_SEEN: dict = {}


# UNE IMAGE FIGEE N'EST PAS UNE FENETRE FERMEE (2026-12-20 : un essai qui
# echouait une fois sur trois sur une machine chargee ; en jeu, le premier clic
# apres une image de plus de STILL_GONE etait avale, la fiche se croyant
# ouverte sous la souris). L'horloge des fenetres n'avance que de IMAGE_MOST
# secondes par image ; au-dela de STALL_MOST, ce n'est plus une image figee (un
# autre ecran : le menu) : le temps compte en entier.
IMAGE_MOST = 0.1
STALL_MOST = 3.0
# [l'instant vrai, celui des fenetres] au debut de l'image (frame_start).
_CLOCK = [0.0, 0.0]


def _window_clock() -> float:
    gone = pygame.time.get_ticks() / 1000.0 - _CLOCK[0]
    return _CLOCK[1] + (min(gone, IMAGE_MOST) if 0.0 <= gone <= STALL_MOST else max(0.0, gone))


def _now() -> float:
    return _window_clock()


def _tick() -> None:
    now = _window_clock()
    _CLOCK[:] = [pygame.time.get_ticks() / 1000.0, now]


def hold_still(key: str, pos=None, box=None) -> None:
    """`key` vient de s'ouvrir sous la souris (pos : ou elle etait ; box :
    ce qu'il couvre, ou None pour tout l'ecran : le menu)."""
    at = tuple(pos) if pos is not None else tuple(pygame.mouse.get_pos())
    if box is not None and not _inside(box, *at):
        return
    _STILL[key] = [at, tuple(box) if box is not None else None, _now()]
    theme.hold_tips(at, STILL_PX)


def _moved(at, x: float, y: float) -> bool:
    return abs(x - at[0]) + abs(y - at[1]) > STILL_PX


def still(key: str, pos=None) -> bool:
    """`key` attend-il encore que la souris bouge ? Elle s'est eloignee de
    plus de STILL_PX pixels du point d'ouverture, ou on a eu le temps de le
    voir (STILL_SEEN) : c'est fini, pour de bon."""
    held = _STILL.get(key)
    if held is None:
        return False
    x, y = pos if pos is not None else pygame.mouse.get_pos()
    if _moved(held[0], x, y) or _now() - held[2] > STILL_SEEN:
        _STILL.pop(key, None)
        return False
    return True


def release_still(key: str | None = None) -> None:
    """Oublier une garde (la chose s'est fermee), ou toutes (None)."""
    if key is None:
        _STILL.clear()
        _SEEN.clear()
    else:
        _STILL.pop(key, None)


def still_box(x: float, y: float) -> str | None:
    """La chose ouverte sous la souris immobile qui couvre ce point (sa
    cle), ou None. Celles que la souris a quittees sont oubliees, et les
    fenetres qui ne sont plus dessinees (fermees : STILL_GONE)."""
    mx, my = pygame.mouse.get_pos()
    now = _now()
    for key in list(_STILL):
        at, box, opened = _STILL[key]
        if _moved(at, mx, my) or now - opened > STILL_SEEN or (key in _SEEN and now - _SEEN[key] > STILL_GONE):
            _STILL.pop(key, None)
            continue
        if box is None or _inside(box, x, y):
            return key
    return None


def still_click(pos) -> bool:
    """Un clic en `pos` tombe-t-il dans une chose ouverte sous la souris
    immobile ? Oui : il ne fait rien (il n'a pas vise ce qui s'est ouvert),
    et la note, a la souris, dit de la bouger."""
    key = still_box(*pos)
    if key is None:
        return False
    theme.mouse_note(STILL_NOTES.get(key, STILL_NOTE), pos)
    return True


def drawn(key: str, box) -> None:
    """Une chose dessinee a cette image (une fenetre : place ; la fiche de
    la bande : render.Renderer.draw_band_card) : ouverte a l'instant si elle
    n'etait pas a l'ecran (STILL_GONE) ; sous la souris, elle la note
    (hold_still). Sa boite suit (une fenetre qu'on promene). Une fiche qui
    change de bande sans partir n'est pas ouverte de nouveau (Suivante se
    reclique : partie_carte.FRESH_CARD garde le double clic)."""
    now = _now()
    last = _SEEN.get(key)
    _SEEN[key] = now
    if key in _STILL:
        _STILL[key][1] = tuple(box)
        return
    if last is None or now - last > STILL_GONE:
        hold_still(key, None, box)


@contextmanager
def apart(r):
    """CE QUI SE PEINT D'AVANCE, HORS DE L'ECRAN, N'OUVRE RIEN (2026-12-20,
    joue : en pause, rien a l'etude, la bulle d'un bouton de la fiche
    s'eteignait sous la souris posee ; l'arbre peint d'avance, Play.
    warm_screens, se notait « ouvert sous la souris », et un clic au meme
    instant etait avale) : les fenetres, la garde de la souris immobile et
    les bulles sont rendues telles quelles a la fin."""
    still, seen, block = {k: list(v) for k, v in _STILL.items()}, dict(_SEEN), dict(_BLOCK)
    tips, wins = dict(theme._STILL), getattr(r, "windows", None)
    r.windows = dict(wins or {})
    try:
        yield
    finally:
        for kept, was in ((_STILL, still), (_SEEN, seen), (_BLOCK, block), (theme._STILL, tips)):
            kept.clear()
            kept.update(was)
        r.windows = wins


def is_moved(r, key: str) -> bool:
    """La fenetre `key` est-elle hors de sa place de depart ?"""
    off = (getattr(r, "moved", None) or {}).get(key)
    return bool(off) and tuple(off) != (0, 0)


def under(r, x: float, y: float) -> bool:
    """La souris est-elle sur une fenetre de l'image d'avant ? Pour ce qui
    est dessine avant les fenetres (la colonne de gauche, ses bulles) : une
    fenetre deplacee posee dessus le cache, il ne s'allume pas a travers."""
    return any(_inside(win.box, x, y) for win in (getattr(r, "windows_before", None) or {}).values())


def home(r, box):
    """La place de depart de la fenetre dessinee en `box` (cette image ou
    la precedente), sinon `box` : ce qui se range autour d'une fenetre (la
    colonne de gauche sous la fiche du tutoriel) garde sa place quand le
    joueur la promene ; il ne saute pas a chaque geste."""
    if not box:
        return box
    for wins in (getattr(r, "windows", None) or {}, getattr(r, "windows_before", None) or {}):
        for win in wins.values():
            if tuple(win.box) == tuple(box):
                return win.start
    return box


def covers(r, x: float, y: float, after: str | None = None) -> bool:
    """Une fenetre deja dessinee a cette image est-elle sous la souris ?
    (Ce qu'elle couvre ne montre pas sa bulle au travers.) after : seulement
    celles dessinees apres cette fenetre (ce qui est a elle)."""
    wins = list((getattr(r, "windows", None) or {}).values())
    keys = [w.key for w in wins]
    if after in keys:
        wins = wins[keys.index(after) + 1:]
    return any(_inside(win.box, x, y) for win in wins)


def backdrop(r, rect) -> None:
    """Le fond de nuit sous un grand ecran (theme.backdrop), a sa place de
    depart seulement : deplace, ce qu'il cachait se montre et vit (la carte
    autour de l'arbre, des Peuples, du village...). Pour la fenetre qu'on
    dessine (la derniere placee)."""
    wins = getattr(r, "windows", None) or {}
    last = next(reversed(wins.values()), None) if wins else None
    if last is None or last.off == (0, 0):
        theme.backdrop(r.screen, rect)


def _inside(rect, mx: int, my: int) -> bool:
    return rect is not None and rect[0] <= mx <= rect[0] + rect[2] and rect[1] <= my <= rect[1] + rect[3]


def _grabbable(r) -> list:
    wins = list((getattr(r, "windows", None) or {}).values())
    veiled = [w for w in wins if w.key.startswith(VEILED)]
    return veiled[-1:] if veiled else wins


def grabbable_keys(r) -> set:
    """Les fenetres qui s'attrapent (une carte qui voile : elle seule)."""
    return {w.key for w in _grabbable(r)}


def grab_at(r, mx: int, my: int):
    """La fenetre dont la barre est sous la souris (et pas un de ses
    boutons), ou None. La fenetre du dessus prend la souris : une barre
    cachee sous une autre fenetre ne s'attrape pas."""
    for win in reversed(_grabbable(r)):
        if _inside(win.box, mx, my):
            if _inside(win.bar, mx, my) and (win.hit is None or win.hit(mx, my) in win.bg):
                return win.key
            return None
    return None


def forget(r) -> None:
    """Les fenetres fermees (pas dessinees a cette image) oublient leur
    ecart : rouvertes, elles reviennent a leur place de depart."""
    moved = getattr(r, "moved", None)
    if not moved:
        return
    wins = getattr(r, "windows", None) or {}
    for key in [k for k in moved if k not in wins and k not in KEPT]:
        del moved[key]


def release(r, key: str, off) -> tuple:
    """L'ecart garde au relacher : borne (la fenetre ou on la voit)."""
    win = (getattr(r, "windows", None) or {}).get(key)
    if win is None:
        return tuple(off)
    width, height = r.screen.get_size()
    right = right_edge(r)
    off = clamp(off, win.start, win.bar[3], width, height, right)
    if key == "card":
        return _clear(r, win, off, width, height, right)
    tuto = (getattr(r, "tuto_hits", None) or {}).get("box")
    if key.startswith("panel:") and tuto and len(tuto) == 4 and tuto[2] > 0:
        # PAS SOUS LA FICHE DU TUTORIEL (2026-12-11, tour 8 bis, le testeur
        # B : Peuples posee contre la fiche du tutoriel passait dessous, son
        # titre devenu « ...PLES ») : un panneau lache sur elle se pose a
        # cote d'elle (a droite, sinon dessous), s'il y tient.
        x, y, w, h = win.start
        box = (x + off[0], y + off[1], w, h)
        if _overlap(box, tuto):
            for want in ((tuto[0] + tuto[2] + 8 - x, off[1]), (off[0], tuto[1] + tuto[3] + 8 - y)):
                got = clamp(want, win.start, win.bar[3], width, height, right)
                if not _overlap((x + got[0], y + got[1], w, h), tuto):
                    return got
    return off


def _clear(r, win, off, width: int, height: int, right) -> tuple:
    """LA FICHE DE LA BANDE NE SE PERD PAS SOUS UNE AUTRE FENETRE (2026-12-20) :
    lachee sur une fenetre ouverte (elle passerait dessous), sur le bouton des
    cartes ou sur la colonne de gauche (elle les cacherait a moitie), elle se
    pose juste a cote, du cote le plus proche ; nulle part la place (l'arbre
    couvre tout) : la ou il l'a lachee. r.card_room : sa boite avec la place
    de la ligne qui peut venir (render_fiche.plan) : elle ne viendra pas non
    plus sur ce qu'elle a a cote."""
    x, y, w, h = getattr(r, "card_room", None) or win.start
    blocks = [other.box for k, other in (getattr(r, "windows", None) or {}).items() if k != win.key]
    button = (getattr(r, "mode_hits", None) or {}).get("button")
    blocks += [button] if button else []
    blocks += [r.column_room()] if hasattr(r, "column_room") else []

    def hit(o):
        box = (x + o[0], y + o[1], w, h)
        return [b for b in blocks if _overlap(box, b)]

    if not hit(off):
        return off
    wants = []
    for b in blocks:
        wants += [(b[0] + b[2] + 8 - x, off[1]), (b[0] - 8 - w - x, off[1]), (off[0], b[1] - 8 - h - y), (off[0], b[1] + b[3] + 8 - y)]
    free = []
    for want in wants:
        got = clamp(want, win.start, win.bar[3], width, height, right)
        if not hit(got):
            free.append((abs(got[0] - off[0]) + abs(got[1] - off[1]), got))
    return min(free)[1] if free else off


def _overlap(a, b) -> bool:
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


GRIP_COLS, GRIP_ROWS, GRIP_GAP = 6, 2, 5


def grip_rect(win, width: int) -> tuple:
    """La poignee : des points au milieu de ce qu'on voit de la barre."""
    x0 = max(0, win.bar[0])
    x1 = min(width, win.bar[0] + win.bar[2])
    gw = (GRIP_COLS - 1) * GRIP_GAP + 2
    gh = (GRIP_ROWS - 1) * GRIP_GAP + 2
    return ((x0 + x1 - gw) // 2, win.bar[1] + 4, gw, gh)


def grip(surf, gx: int, gy: int, lit: bool) -> None:
    """Ses points ; sous la souris ou tenue (lit), elle s'eclaire."""
    col = C.braise if lit else theme._mix(C.cendre, C.charbon, 0.25)
    for row in range(GRIP_ROWS):
        for c in range(GRIP_COLS):
            pygame.draw.rect(surf, col, (gx + c * GRIP_GAP, gy + row * GRIP_GAP, 2, 2))


def draw_grips(r) -> None:
    """Les poignees des fenetres dessinees depuis l'appel d'avant (chacune
    juste apres sa fenetre : une fenetre posee dessus la cache). Sous la
    souris ou tenue (r.window_hot), elle s'eclaire. Une fenetre sous une
    carte qui voile l'ecran n'en a pas : elle ne s'attrape pas."""
    wins = getattr(r, "windows", None) or {}
    done = getattr(r, "_gripped", None)
    if done is None:
        done = r._gripped = set()
    width = r.screen.get_width()
    hot = getattr(r, "window_hot", None)
    for key, win in wins.items():
        if key in done:
            continue
        done.add(key)
        gx, gy, _gw, _gh = grip_rect(win, width)
        grip(r.screen, gx, gy, key == hot)


_CURSOR = {"kind": None}


def cursor(grab: bool) -> None:
    """La croix de deplacement sur une barre qui s'attrape (et pendant le
    glisser), la fleche ailleurs ; change seulement quand il le faut."""
    kind = "move" if grab else "arrow"
    if _CURSOR["kind"] == kind:
        return
    _CURSOR["kind"] = kind
    try:
        pygame.mouse.set_cursor(pygame.SYSTEM_CURSOR_SIZEALL if grab else pygame.SYSTEM_CURSOR_ARROW)
    except (pygame.error, AttributeError, TypeError):
        pass
