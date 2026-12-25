"""LE GLISSEMENT (le monde sans grille, 0.27.0 ; sa demande du 2026-11-09 :
"le mouvement glisserait au lieu d'aller de case en case", et "pas forcement
en ligne droite").

A l'ecran, une unite ne saute plus d'un point a l'autre : quand sa position
change (une semaine de jeu), elle glisse le long du chemin qu'elle vient de
faire, LISSE en courbe (une spline qui passe par les points du chemin : elle
contourne comme le chemin, sans les angles de l'escalier), pendant la duree
reelle d'une semaine a la vitesse choisie (MAX_SECONDS au plus). Le chemin
dessine (Renderer.draw_path) suit la meme courbe (smooth). Depuis la 0.30.0
l'unite marche tout droit quand ca ne coute pas plus (points.py : le chemin
redresse) : le glissement suit le trajet fait (note par points.march), le chemin
dessine celui qu'elle fera (points.route).
LA SEMAINE MONTREE, ET RIEN D'AUTRE (2026-12-10, tour 6 ter ; l'agent des
nombres, sa partie de l'an 6 : Espace au milieu d'une semaine, la bande en
marche reculait de 230 px). La semaine se calcule en morceaux et l'ecran
dessine entre deux (sim.TickRunner) ; la bande avait deja bouge au milieu du
pas, et le glissement partait aussitot ; la pause defait la semaine (la
regle du sixieme tour), la bande revenait a son depart, et glissait en
arriere. Maintenant :
  - AU MILIEU D'UNE SEMAINE (held : le pas, ou l'image de la semaine finie
    qui se prend, gamestate.screen_held), rien ne s'observe : chaque unite
    reste ou la semaine montree l'avait mise (ou glisse vers elle) ;
  - LA SEMAINE MONTREE (week_shown, Play._week_done : a la fin de son
    image, d'un coup, avec la date et les nombres) lance les glissements,
    meme sans image entre deux semaines (les semaines qui se suivent a la
    vitesse 5) ;
  - EN PAUSE, LE GLISSEMENT SE FIGE (_moment) : il reprend a la relance la
    ou il s'etait arrete ; une pause venue seule a la fin d'une semaine (une
    carte, une famine) laisse finir les glissements de cette semaine
    (play_out) : la bande arrive la ou la date et la fiche la disent ;
  - UN GLISSEMENT QUI EN SUIT UN AUTRE part d'ou l'unite est dessinee (le
    reste de l'ancien, puis le nouveau) : jamais de saut en avant.
Interface seulement : la partie ne change pas, le temps de l'ecran ne
compte que pour l'image (le jeu reste deterministe). N'importe pas pygame.
"""

from __future__ import annotations

import math
import time

from src.kora import points
from src.kora.clock import WEEKS_PER_SECOND
from src.kora.types import Hex

# L'horloge de l'ecran (les tests y mettent la leur).
_clock = time.perf_counter

MAX_SECONDS = 1.2
# Au-dela de tant de cases d'un coup, ce n'est pas une marche (une partie
# chargee, une fondation) : pas de glissement.
MAX_JUMP = 14
# Points de la courbe entre deux points du chemin.
STEPS = 6


def _books(state) -> tuple:
    """(positions vues, glissements, la pause, les unites montrees) : gardes
    SUR la partie (une autre partie, meme a la meme adresse en memoire, a les
    siens). Pas un champ : rien n'est sauvegarde. La pause : {"at": le moment
    ou le glissement s'est fige}. Les unites montrees : {"ids": celles que
    la semaine montree laissait voir} (None : pas encore prises)."""
    books = state.__dict__.get("_glisse")
    if books is None:
        books = state.__dict__["_glisse"] = ({}, {}, {"at": None}, {"ids": None})
    return books


def set_pace(state, paces: dict | None) -> None:
    """LE PAS VRAI DE CHAQUE VITESSE (sim.TickRunner.pace ; Play._frame ;
    2026-12-11, tour 7, le testeur : « une marche avance par a-coups »). Une
    vitesse qui ne tient pas son pas (la vitesse 5 : 10 semaines par seconde
    voulues, 5 tenues sur une grande partie) : un glissement durait 0,1 s,
    puis l'unite attendait la semaine suivante ; il dure maintenant le temps
    vrai d'une semaine, et la marche est continue."""
    _books(state)[2]["paces"] = paces


def week_seconds(state) -> float:
    """La duree d'une semaine a l'ecran, a la vitesse choisie (meme en pause :
    ce qui glisse attend la relance) ; son pas vrai quand elle ne tient pas
    celui qu'elle veut (set_pace). Les unites et la nappe (nappe.py) glissent
    au meme pas."""
    speed = getattr(state.clock, "speed", None)
    rate = WEEKS_PER_SECOND.get(speed, 2) if speed is not None else state.clock.ticks_per_second()
    got = (_books(state)[2].get("paces") or {}).get(speed)
    if got is not None and 0 < got < rate:
        rate = got
    return min(MAX_SECONDS, 1.0 / rate) if rate > 0 else 0.4


def held(state) -> bool:
    """L'ecran dessine une semaine pas encore montree : son pas (state
    "_mid_step", sim.TickRunner) ou son image qui se prend (state
    "_screen_hold", gamestate.screen_held). Ce qu'il dessine alors est la
    semaine montree, jamais l'etat du milieu du pas."""
    d = state.__dict__
    return "_mid_step" in d or "_screen_hold" in d


def _moment(state, now: float | None = None) -> float:
    """L'heure du glissement : celle de l'ecran, figee en pause (le temps
    arrete, rien n'avance ni ne recule) ; a la relance, les glissements
    repartent d'ou ils s'etaient figes."""
    now = _clock() if now is None else now
    pause = _books(state)[2]
    if state.clock.paused:
        if pause["at"] is None:
            if now < pause.get("free", 0.0):
                # Une pause venue seule a la fin de la semaine (play_out) :
                # ses glissements vont jusqu'au bout.
                return now
            pause["at"] = now
        return pause["at"]
    pause["free"] = 0.0
    if pause["at"] is not None:
        shift = now - pause["at"]
        glides = _books(state)[1]
        for key, (curve, t0, dur) in list(glides.items()):
            glides[key] = (curve, t0 + shift, dur)
        pause["at"] = None
    return now


def hold(state) -> None:
    """L'ecran entier attend (la fiche « ca cloche », cloche.py), le temps
    marche : les glissements se figent, et repartent d'ou ils etaient a
    l'image suivante (_moment), comme apres une pause."""
    pause = _books(state)[2]
    if not state.clock.paused and pause["at"] is None:
        pause["at"] = _clock()


def _points(world, spots) -> list:
    """Les points (colonne, rangee a virgule) d'un chemin - des lieux ou des
    points fins (points.py) -, deroules autour du monde."""
    out = []
    width = world.width
    for h in spots:
        fine = points.center(h) if isinstance(h, Hex) else h
        c, r = points.to_colrow(*fine)
        if out and world.wrap_x:
            prev = out[-1][0]
            while c - prev > width / 2:
                c -= width
            while prev - c > width / 2:
                c += width
        out.append((c, float(r)))
    return out


def smooth(pts: list, steps: int = STEPS) -> list:
    """La courbe (Catmull-Rom) qui passe par les points."""
    if len(pts) < 3:
        return list(pts)
    out = []
    ext = [pts[0]] + list(pts) + [pts[-1]]
    for i in range(1, len(ext) - 2):
        p0, p1, p2, p3 = ext[i - 1], ext[i], ext[i + 1], ext[i + 2]
        for k in range(steps):
            t = k / steps
            t2, t3 = t * t, t * t * t
            out.append(tuple(
                0.5 * (2 * p1[j] + (-p0[j] + p2[j]) * t + (2 * p0[j] - 5 * p1[j] + 4 * p2[j] - p3[j]) * t2 + (-p0[j] + 3 * p1[j] - 3 * p2[j] + p3[j]) * t3)
                for j in (0, 1)
            ))
    out.append(pts[-1])
    return out


def _along(curve: list, frac: float):
    """Le point a la fraction `frac` de la longueur de la courbe."""
    lengths = [math.dist(a, b) for a, b in zip(curve, curve[1:])]
    total = sum(lengths)
    if total <= 1e-9:
        return curve[-1]
    goal = max(0.0, min(1.0, frac)) * total
    for (a, b), d in zip(zip(curve, curve[1:]), lengths):
        if goal <= d and d > 0:
            t = goal / d
            return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)
        goal -= d
    return curve[-1]


def play_out(state, now: float | None = None) -> None:
    """LE TEMPS S'ARRETE SEUL A LA FIN DE LA SEMAINE (une carte, une famine,
    le tutoriel : Play._week_done) : les glissements de la semaine montree
    vont jusqu'au bout (la bande arrive la ou la fiche et la date la
    disent), puis plus rien ne bouge. Espace, lui, fige tout de suite."""
    now = _clock() if now is None else now
    glides = _books(state)[1]
    pause = _books(state)[2]
    if pause["at"] is not None:
        return
    pause["free"] = max([now] + [t0 + dur for _curve, t0, dur in glides.values()])


def observe(state, band, now: float | None = None) -> None:
    """A chaque image entre deux semaines (et a la semaine montree :
    week_shown) : une position qui a change lance un glissement le long du
    chemin fait (le chemin d'avant, jusqu'a la nouvelle position). Au milieu
    d'une semaine (held), rien : la bande reste celle de la semaine montree."""
    if held(state):
        return
    track, glides = _books(state)[:2]
    key = band.id
    world = state.world
    pos = points.point_of(world, band)
    last = track.get(key)
    if last is not None and last[0] != pos:
        old, path = last
        if points.length(world, old, pos) <= MAX_JUMP * points.FINE:
            # Le chemin fait : les lieux passes (le chemin d'avant, moins ce
            # qui reste), jusqu'au point d'arrivee.
            # Le trajet de la semaine (points.march le note sur la bande) :
            # tout droit la ou elle a redresse son chemin ; sinon, a defaut,
            # les lieux passes du chemin d'avant.
            walked = getattr(band, "trail", None)
            if walked and len(walked) >= 2 and points.length(world, walked[0], old) <= 2 and points.length(world, walked[-1], pos) <= 2:
                trail = [old, *walked[1:-1], pos]
            else:
                now_path = tuple(band.path)
                gone = len(path) - len(now_path) if path[len(path) - len(now_path):] == now_path else 0
                trail = [old, *[h for h in path[:gone] if points.center(h) != pos], pos] if gone else [old, pos]
            # La duree d'une semaine a la vitesse choisie, meme en pause (le
            # glissement attend la relance : _moment) : son pas VRAI quand
            # elle ne tient pas celui qu'elle veut (set_pace).
            dur = week_seconds(state)
            now = _moment(state, now)
            curve = smooth(_points(world, trail))
            going = glides.get(key)
            # Le decalage qu'elle avait (des unites au meme lieu : layout,
            # note_stack ; ou ce qui en reste, un glissement en cours)
            # s'efface le long du nouveau glissement (lift) : jamais un saut.
            stacked = lift(state, band, now) if going is not None else (_books(state)[3].get("k") or {}).get(key, 0)
            if going is not None and going[2] > 0:
                # Un glissement en cours : le nouveau part d'ou l'unite est
                # dessinee (le reste de l'ancien), jamais d'un saut en avant.
                rest = _rest(going[0], (now - going[1]) / going[2])
                if rest and curve:
                    dc, dr = curve[0][0] - rest[-1][0], curve[0][1] - rest[-1][1]
                    curve = [(c + dc, r + dr) for c, r in rest[:-1]] + curve
            glides[key] = (curve, now, dur)
            _books(state)[3].setdefault("lift", {})[key] = stacked
        else:
            glides.pop(key, None)
    track[key] = (pos, tuple(band.path))
    _books(state)[3].setdefault("stack", {})[key] = (band.position, bool(band.village or band.fu < 0))


def note_stack(state, band, k: int) -> None:
    """L'unite immobile est dessinee decalee de k pas (les unites d'un meme
    lieu : layout.band_screen_positions)."""
    _books(state)[3].setdefault("k", {})[band.id] = k


def lift(state, band, now: float | None = None) -> float:
    """LE DECALAGE QUI S'EFFACE (2026-12-11, tour 8) : une unite decalee des
    autres de son lieu (note_stack) qui part glisse d'ou elle etait
    dessinee ; son decalage (en pas de decalage) s'efface le long du
    glissement, au lieu d'un saut de 20 px au depart."""
    glide = _books(state)[1].get(band.id)
    start = (_books(state)[3].get("lift") or {}).get(band.id, 0)
    if glide is None or not start:
        return 0.0
    _curve, t0, dur = glide
    frac = (_moment(state, now) - t0) / dur if dur > 0 else 1.0
    return start * max(0.0, 1.0 - frac)


def shown_stack(state, band) -> tuple:
    """(son lieu, s'empile-t-elle ?) : une unite au centre de son lieu (un
    village, une partie chargee : sans point fin) se decale des autres pour
    rester cliquable (layout.band_screen_positions). AU MILIEU D'UNE SEMAINE
    (held), ceux de la semaine montree, comme son point (2026-12-11, tour 8 ;
    le testeur A, sa partie chargee : a la premiere reprise, la bande partie
    au milieu du pas perdait son decalage, le jeton glissait de 20 px a
    l'ouest, puis revenait d'un coup a la pause)."""
    if held(state):
        hit = _books(state)[3].get("stack", {}).get(band.id)
        if hit is not None:
            return hit
    return band.position, bool(band.village or band.fu < 0)


def _rest(curve: list, frac: float) -> list:
    """Ce qui reste de la courbe a partir de la fraction `frac` (le point
    dessine, puis les suivants)."""
    if frac >= 1.0 or len(curve) < 2:
        return [curve[-1]] if curve else []
    lengths = [math.dist(a, b) for a, b in zip(curve, curve[1:])]
    goal = max(0.0, frac) * sum(lengths)
    for i, d in enumerate(lengths):
        if goal <= d and d > 0:
            a, b = curve[i], curve[i + 1]
            t = goal / d
            return [(a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t), *curve[i + 1:]]
        goal -= d
    return [curve[-1]]


def place(state, band, now: float | None = None):
    """(colonne, rangee) a virgule ou montrer l'unite, ou None (a sa
    position). Au milieu d'une semaine (held), la ou la semaine montree
    l'avait mise."""
    track, glides = _books(state)[:2]
    key = band.id
    if key in glides:
        # L'heure d'abord : a la relance, elle decale les glissements figes ;
        # lu avant, le depart d'avant la pause faisait filer le glissement
        # d'un coup a son bout (170 px, la partie pilotee du tour 6 ter).
        moment = _moment(state, now)
        curve, t0, dur = glides[key]
        frac = (moment - t0) / dur if dur > 0 else 1.0
        if frac < 1.0:
            return _along(curve, frac)
        del glides[key]
    if held(state) and key in track:
        return points.to_colrow(*track[key][0])
    return None


def spot(state, band, now: float | None = None) -> tuple:
    """((colonne, rangee) a virgule ou dessiner l'unite, immobile ?) : son
    glissement, sinon la position de la semaine montree (held), sinon la
    sienne. Immobile : rien ne glisse (les jetons d'une meme case se
    decalent alors pour rester cliquables, layout.band_screen_positions)."""
    glides = _books(state)[1]
    at = place(state, band, now)
    if at is None:
        return points.to_colrow(*points.point_of(state.world, band)), True
    return at, band.id not in glides


def shown_point(state, band) -> tuple:
    """(colonne, rangee) a virgule ou la camera va chercher l'unite (Tab, le
    repere, une ligne de Tribu, une alerte : look_band, look_band_free) :
    la ou son jeton SERA quand la camera arrive. Le temps qui tourne : au
    bout de son glissement, a la semaine montree (pas au point du milieu
    d'un pas, une semaine en avance sur le jeton). EN PAUSE, LE GLISSEMENT
    FIGE (_moment) : la ou le jeton est dessine, il n'en bougera pas
    (2026-12-11, tour 7 ; la suite, sous la charge : Espace pendant une
    marche, puis Tab, la camera allait au bout du glissement, une semaine
    de marche plus loin, et le jeton sortait de l'ecran, a 650 px du milieu
    au zoom de pres)."""
    if state.clock.paused and band.id in _books(state)[1]:
        _moment(state)
        if _books(state)[2]["at"] is not None:
            # Fige (pas une pause venue seule qui laisse finir les
            # glissements de sa semaine : play_out) : la ou il est dessine.
            at = place(state, band)
            if at is not None:
                return at
    hit = _books(state)[0].get(band.id) if held(state) else None
    return points.to_colrow(*(hit[0] if hit is not None else points.point_of(state.world, band)))


def shown_ids(state):
    """Les unites que la semaine montree laissait voir (keep_shown) ; None :
    pas encore prises."""
    return _books(state)[3]["ids"]


def keep_shown(state, ids) -> None:
    """Entre deux semaines : les unites montrees (held les garde)."""
    _books(state)[3]["ids"] = frozenset(ids)


def gliding(state) -> bool:
    """Une unite glisse encore (l'ecran doit se redessiner) ; figee en
    pause, non."""
    return bool(_books(state)[1]) and not state.clock.paused
