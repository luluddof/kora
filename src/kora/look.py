"""LES COULEURS DE LA CARTE (presentation, sans pygame) : un sol selon sa
saison (season_color : neige, feuilles, herbes seches), et LA COULEUR DES
PAYS.

country_color : la couleur d'un peuple sur la carte - un tributaire prend
une nuance de son grand suzerain (VASSAL_TURN, VASSAL_LIFT), un
confedere celle du fondateur (CONFED_TURN), un peuple libre la sienne ; on
passe TOUJOURS par elle (jamais peoples.color_of). realm_of / members_of /
great_realms : la carte des Suzerains ; seen_color : un lieu du brouillard
tel qu'on l'a vu ; turning_color : la carte des grands tournants. Les liens
entre peuples sont gardes en cache (_ties_key). Deux pays voisins ont des
couleurs qui se distinguent (note_neighbors, _apart).
"""

import functools
import math

from src.kora import chiefdom, confed, diplo, turning
from src.kora.peoples import color_of
from src.kora.types import Season, Terrain

BIOME_COLORS = {
    Terrain.PLAINE: (186, 196, 120),
    Terrain.VALLEE: (88, 142, 92),
    Terrain.STEPPE: (210, 190, 120),
    Terrain.FORET: (46, 100, 56),
    Terrain.COLLINE: (140, 130, 90),
    Terrain.MONTAGNE: (110, 110, 115),
    Terrain.SOMMET: (230, 230, 235),
    Terrain.EAU: (40, 80, 140),
    Terrain.COTE: (210, 190, 130),
    Terrain.DESERT: (214, 176, 96),
    Terrain.TOUNDRA: (152, 160, 138),
    Terrain.GLACE: (236, 242, 248),
    Terrain.MARAIS: (88, 122, 98),
    Terrain.JUNGLE: (26, 84, 42),
    Terrain.SAVANE: (204, 176, 98),
}

_SNOW = (235, 240, 245)
_ICE = (180, 210, 230)
_SPRING_GREEN = (70, 150, 80)
_SUMMER_GOLD = (230, 190, 70)
_SUMMER_SAND = (230, 140, 60)
_AUTUMN_LEAF = (160, 90, 40)
_AUTUMN_GOLD = (200, 140, 60)


def _mix(a: tuple[int, int, int], b: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def _scale(color: tuple[int, int, int], r: float, g: float, b: float) -> tuple[int, int, int]:
    return (
        min(255, int(color[0] * r)),
        min(255, int(color[1] * g)),
        min(255, int(color[2] * b)),
    )


def season_color(terrain: Terrain, season: Season) -> tuple[int, int, int]:
    base = BIOME_COLORS[terrain]
    if season is Season.HIVER:
        if terrain is Terrain.EAU:
            return _mix(base, _ICE, 0.35)
        if terrain in (Terrain.SOMMET, Terrain.GLACE):
            return (245, 246, 250)
        if terrain is Terrain.JUNGLE:
            return _scale(base, 0.95, 1.0, 0.95)
        if terrain is Terrain.SAVANE:
            # La saison seche : l'herbe jaunit, pas de neige.
            return _mix(base, (196, 150, 80), 0.3)
        snow = {
            Terrain.TOUNDRA: 0.75,
            Terrain.MARAIS: 0.35,
            Terrain.MONTAGNE: 0.55,
            Terrain.COLLINE: 0.45,
            Terrain.PLAINE: 0.42,
            Terrain.STEPPE: 0.38,
            Terrain.FORET: 0.40,
            Terrain.COTE: 0.35,
            Terrain.VALLEE: 0.32,
            Terrain.DESERT: 0.18,
        }.get(terrain, 0.40)
        return _mix(base, _SNOW, snow)
    if season is Season.PRINTEMPS:
        if terrain in (Terrain.VALLEE, Terrain.FORET, Terrain.PLAINE, Terrain.MARAIS):
            return _mix(base, _SPRING_GREEN, 0.18)
        if terrain is Terrain.TOUNDRA:
            return _mix(base, (130, 150, 120), 0.25)
        if terrain is Terrain.SAVANE:
            return _mix(base, (150, 170, 80), 0.25)
        if terrain is Terrain.STEPPE:
            return _mix(base, _SPRING_GREEN, 0.08)
        if terrain is Terrain.EAU:
            return _mix(base, (60, 110, 160), 0.10)
        return base
    if season is Season.ETE:
        if terrain is Terrain.STEPPE:
            return _mix(base, _SUMMER_GOLD, 0.28)
        if terrain is Terrain.PLAINE:
            return _mix(base, (200, 190, 80), 0.18)
        if terrain is Terrain.DESERT:
            return _mix(base, _SUMMER_SAND, 0.22)
        if terrain is Terrain.TOUNDRA:
            return _mix(base, (120, 150, 90), 0.3)
        if terrain is Terrain.SAVANE:
            return _mix(base, (170, 175, 80), 0.18)
        if terrain is Terrain.FORET:
            return _scale(base, 0.92, 1.05, 0.85)
        if terrain is Terrain.EAU:
            return _mix(base, (30, 90, 160), 0.12)
        return base
    if terrain is Terrain.FORET:
        return _mix(base, _AUTUMN_LEAF, 0.45)
    if terrain is Terrain.VALLEE:
        return _mix(base, (140, 110, 50), 0.25)
    if terrain is Terrain.STEPPE:
        return _mix(base, _AUTUMN_GOLD, 0.30)
    if terrain is Terrain.PLAINE:
        return _mix(base, (190, 150, 70), 0.22)
    if terrain is Terrain.COTE:
        return _mix(base, (180, 140, 80), 0.15)
    if terrain is Terrain.TOUNDRA:
        return _mix(base, (150, 100, 60), 0.3)
    if terrain is Terrain.MARAIS:
        return _mix(base, (130, 110, 60), 0.25)
    return base


# --- la couleur des pays (tributaires, confederations) ----------------------------------
# Un tributaire prend une nuance de la couleur de son grand suzerain ;
# un confedere, une nuance de celle du fondateur : la carte montre des pays.
# Libre, chacun reprend sa couleur a lui (tribe.color ne change jamais).
VASSAL_TURN = 24.0   # un tributaire : la teinte de son suzerain, tournee vers la sienne
VASSAL_LIFT = 0.09   # (en degres, au plus), et un peu de sa clarte
CONFED_TURN = 32.0
CONFED_LIFT = 0.09

_COUNTRY_CACHE: dict = {}


def _ties_key(state) -> tuple:
    out = []
    for k, ps in state.diplo.pacts.items():
        for p in ps:
            if p.kind in ("vassal", "confederation"):
                out.append((k, p.kind, p.payer, p.since))
    return (id(state), len(state.tribes), tuple(sorted(out)))


def ties_key(state) -> tuple:
    """Les liens entre les peuples (qui est tributaire ou confedere de qui)."""
    return _ties_key(state)[2]


def _countries(state) -> dict:
    """{"color": peuple -> couleur affichee, "realm": peuple -> pays (son
    grand suzerain, ou le fondateur de sa confederation), "members": pays ->
    ses peuples} ; recalcule quand un lien change."""
    near, sight = state.__dict__.get("_voisins") or (frozenset(), frozenset())
    key = (*_ties_key(state), near, sight)
    hit = _COUNTRY_CACHE.get("key")
    if hit == key:
        return _COUNTRY_CACHE["value"]
    groups = confed.groups(state)
    realm: dict[int, int] = {}
    for tid in state.tribes:
        root = chiefdom.top_lord(state, tid)
        if root in groups:
            root = confed.leader(state, root)
        realm[tid] = root
    members: dict[int, list] = {}
    for tid, root in realm.items():
        members.setdefault(root, []).append(tid)
    color: dict[int, tuple] = {}

    def between(pairs) -> set:
        return {tuple(sorted((realm[a], realm[b]))) for a, b in pairs if a in realm and b in realm and realm[a] != realm[b]}

    heads = _apart(
        {root: color_of(state.tribes.get(root)) for root in members},
        between(near),
        realm.get(getattr(state, "viewer", None)),
        state.__dict__.setdefault("_couleurs", {}),
        between(sight),
    )
    beside: dict[int, set] = {}
    for a, b in near | sight:
        if a in realm and b in realm and realm[a] != realm[b]:
            beside.setdefault(a, set()).add(realm[b])
            beside.setdefault(b, set()).add(realm[a])
    shades = state.__dict__.setdefault("_nuances", {})
    for tid, root in realm.items():
        own = color_of(state.tribes[tid])
        if root == tid:
            color[tid] = heads[tid]
            continue
        base = heads[root]
        turn, lift = (VASSAL_TURN, VASSAL_LIFT) if chiefdom.overlord_of(state, tid) else (CONFED_TURN, CONFED_LIFT)
        others = [_painted(heads[r]) for r in sorted(beside.get(tid, ()))]
        was = shades.get(tid)
        if was is None or was[0] != (base, own, turn) or min((math.dist(_painted(was[1]), o) for o in others), default=1.0) < HOLD:
            shades[tid] = was = (base, own, turn), _kin(base, own, turn, lift, others)
        color[tid] = was[1]
    value = {"color": color, "heads": heads, "realm": realm, "members": {r: sorted(m) for r, m in members.items()}}
    _COUNTRY_CACHE["key"] = key
    _COUNTRY_CACHE["value"] = value
    return value


# DEUX VOISINS NE SE CONFONDENT PAS (2026-12-22 : les peuples nes d'un meme
# peuple ont des couleurs cousines, quatre villages violets se touchaient et la
# bande qu'ils partagent ne se lisait pas). Entre deux pays voisins (nappe.py
# les trouve : note_neighbors), un ecart d'au moins APART (la distance d'OKLab :
# teinte et clarte telles que l'oeil les voit) ; le plus jeune bouge, d'aussi
# peu que possible, celui du joueur jamais. Et deux pays qu'on voit ensemble
# sans qu'ils se touchent (nappe.SIGHT), d'au moins SIGHTED (2026-12-25 : cinq
# villages cousins autour du joueur, ecartes de lui, etaient tous violets).
APART = 0.15
SIGHTED = 0.10
HOLD = 0.08         # une couleur deja montree reste, sauf plus proche que cela d'un pays vu avec
PALE = 0.6          # la clarte compte moins que la teinte (le sol dessous la change)
SHORT = 100.0       # ce que coute un ecart trop court
_TURNS = (0, 18, -18, 36, -36, 54, -54, 75, -75, 100, -100, 130, -130, 160)
_LIFTS = (0.0, 0.07, -0.07, 0.14, -0.14, 0.21, 0.28)


def note_neighbors(state, pairs, sight=frozenset()) -> None:
    """Les peuples voisins que la carte montre (jamais un voisinage que le
    joueur ne voit pas), et ceux qu'on voit ensemble a l'ecran. Une paire vue
    le reste : une couleur ne change que pour un voisin nouveau."""
    was, seen = state.__dict__.get("_voisins") or (frozenset(), frozenset())
    if not (pairs <= was and sight <= seen):
        state.__dict__["_voisins"] = was | pairs, seen | sight


def _oklab(rgb) -> tuple:
    r, g, b = ((v / 255.0) ** 2.2 for v in rgb)
    l_ = (0.4122 * r + 0.5363 * g + 0.0815 * b) ** (1 / 3)
    m_ = (0.2119 * r + 0.6807 * g + 0.1074 * b) ** (1 / 3)
    s_ = (0.0883 * r + 0.2817 * g + 0.6300 * b) ** (1 / 3)
    return (0.2105 * l_ + 0.7936 * m_ - 0.0041 * s_, 1.9780 * l_ - 2.4286 * m_ + 0.4506 * s_, 0.0259 * l_ + 0.7828 * m_ - 0.8087 * s_)


def _rgb(lab) -> tuple:
    light, a, b = lab
    l_, m_, s_ = (light + 0.3963 * a + 0.2158 * b) ** 3, (light - 0.1056 * a - 0.0639 * b) ** 3, (light - 0.0895 * a - 1.2915 * b) ** 3
    lin = (4.0767 * l_ - 3.3077 * m_ + 0.2310 * s_, -1.2684 * l_ + 2.6098 * m_ - 0.3413 * s_, -0.0042 * l_ - 0.7034 * m_ + 1.7076 * s_)
    return tuple(int(round(255.0 * max(0.0, min(1.0, v)) ** (1 / 2.2))) for v in lin)


def _painted(rgb) -> tuple:
    """Une couleur telle que la nappe la peint (une sombre s'eclaircit :
    nappe_gl.PAINT), en OKLab, la clarte comptee PALE."""
    k = min(2.2, max(1.0, 0.74 * 255.0 / max(1.0, *rgb)))
    light, a, b = _oklab(tuple(min(255.0, v * k) for v in rgb))
    return PALE * light, a, b


# LE SOL TEL QU'IL SE PEINT (l'herbe, l'herbe seche, l'automne, la foret) : un
# pays dont la couleur s'en approche a moins de SEEN ne se voit pas (2026-12-25 :
# un suzerain bleu, ecarte de ses voisins, etait devenu couleur de paille).
GROUNDS = ((122, 132, 62), (168, 150, 80), (150, 122, 66), (64, 84, 44))
SEEN = 0.16


@functools.lru_cache(maxsize=1024)
def _lost(rgb) -> float:
    """Combien il manque a cette couleur pour se detacher du sol (0 : rien)."""
    shown = _painted(rgb)
    return max(0.0, SEEN - min(math.dist(shown, (PALE * light, a, b)) for light, a, b in map(_oklab, GROUNDS)))


def _kin(base, own, turn: float, lift: float, others=()) -> tuple:
    """La couleur d'un peuple d'un pays : celle de la tete du pays (base), un
    peu tournee vers la sienne (own), ou de l'autre cote si le sol l'avale ou
    si elle se confond avec un autre pays vu avec lui (others, telles que
    peintes ; 2026-12-25 : un tributaire avait pris le saumon d'un voisin).
    Jamais un melange des deux : un bleu et un orange melanges font un gris,
    qui se perd dans l'herbe (2026-12-25)."""
    light, a, b = _oklab(base)
    light2, a2, b2 = _oklab(own)
    hue, vivid = math.atan2(b, a), max(0.10, math.hypot(a, b))
    gap = math.degrees((math.atan2(b2, a2) - hue + math.pi) % (2 * math.pi) - math.pi) if math.hypot(a2, b2) > 0.02 else 0.0
    near = math.copysign(min(turn, abs(gap)), gap)
    up = 1.0 if light2 >= light else -1.0
    best = None
    for k, (deg, step) in enumerate(((near, up), (near, -up), (-near, up), (-near, -up))):
        h = hue + math.radians(deg)
        new = _rgb((max(0.45, min(0.86, light + step * lift)), vivid * math.cos(h), vivid * math.sin(h)))
        cost = SHORT * (_lost(new) + max(0.0, SIGHTED - min((math.dist(_painted(new), o) for o in others), default=1.0))) + 0.5 * k
        if best is None or cost < best[0]:
            best = cost, new
    return best[1]


@functools.lru_cache(maxsize=1024)
def _shades(rgb) -> tuple:
    """Les couleurs ou une couleur peut aller : (elle, telle que peinte, ce
    que coute d'y aller). Un jaune-vert ou un vert se perdrait dans l'herbe,
    un bleu se lirait comme de l'eau."""
    light, a, b = _oklab(rgb)
    hue, vivid = math.atan2(b, a), max(0.09, math.hypot(a, b))
    out = []
    for turn in _TURNS:
        h = hue + math.radians(turn)
        deg = math.degrees(h) % 360.0
        wild = 3.0 if 78.0 < deg < 150.0 or 205.0 < deg < 275.0 else 0.0
        for lift in _LIFTS:
            new = _rgb((max(0.42, min(0.88, light + lift)), vivid * math.cos(h), vivid * math.sin(h)))
            out.append((new, _painted(new), abs(turn) / 40.0 + abs(lift) / 0.14 + wild + 60.0 * _lost(new)))
    return tuple(out)


def _apart(colors: dict, pairs, fixed, kept: dict | None = None, sight=frozenset()) -> dict:
    """Les memes couleurs, ecartees entre voisins (fixed, le joueur : la
    sienne ne bouge pas, et personne ne la prend, meme de loin : « est-ce a
    moi ? »). Le moins de changement, le plus d'ecart (un ecart un peu court
    coute, il n'est pas interdit).
    kept : {pays: (sa couleur, celle qu'on montrait)}, tenu a jour. UN PEUPLE
    GARDE SA COULEUR (2026-12-25 : un testeur a cru les Rail conquis, ils
    passaient du rouge au bleu pour un voisin d'un voisin) : ceux qu'on montrait
    deja se placent d'abord, et n'en changent que si deux pays vus ensemble se
    confondent vraiment (HOLD) ; les nouveaux s'ecartent d'eux.
    sight : ceux qu'on voit ensemble sans qu'ils se touchent (SIGHTED)."""
    kept = {} if kept is None else kept
    out = dict(colors)
    near: dict = {}
    if fixed in colors:
        pairs = pairs | {tuple(sorted((fixed, t))) for t in colors if t != fixed}
    for a, b in sorted(pairs | sight):
        need = APART if (a, b) in pairs else SIGHTED
        near.setdefault(a, []).append((b, need))
        near.setdefault(b, []).append((a, need))

    def short(shown, others) -> float:
        """Ce qui manque a cette couleur pour s'ecarter de toutes les autres."""
        return max((need - math.dist(shown, o) for o, need in others), default=0.0)

    placed: dict = {}
    old = {t for t in near if t != fixed and t in kept and kept[t][0] == colors[t]}
    for t in sorted(near, key=lambda t: (t != fixed, t not in old, t)):
        others = [(placed[n], need) for n, need in near[t] if n in placed]
        shown = _painted(colors[t])
        if t in old:
            again = _painted(kept[t][1])
            if short(again, [(o, HOLD) for o, _need in others]) <= 0.0:
                out[t], placed[t] = kept[t][1], again
                continue
        if t == fixed or short(shown, others) <= 0.0:
            placed[t] = shown
            continue
        # Il bouge : loin aussi des voisins qui gardent la leur, sinon ils
        # bougeraient a leur tour.
        others += [(_painted(kept[n][1]), need) for n, need in near[t] if n not in placed and n in old]
        out[t], placed[t], _cost = min(
            _shades(tuple(colors[t])),
            key=lambda s: s[2] + SHORT * max(0.0, short(s[1], others)),
        )
    for t in near:
        kept[t] = colors[t], out[t]
    return out


def country_color(state, tid) -> tuple:
    """La couleur d'un peuple sur la carte (celle de son pays)."""
    if tid not in state.tribes:
            return color_of(None)
    return _countries(state)["color"].get(tid) or (128, 128, 128)


def realm_of(state, tid) -> int:
    return _countries(state)["realm"].get(tid, tid)


def great_realms(state) -> list[tuple[int, list]]:
    """Les pays de plusieurs peuples (un suzerain et ses tributaires, une
    confederation), du plus grand au plus petit : (pays, ses peuples)."""
    out = [(root, m) for root, m in _countries(state)["members"].items() if len(m) > 1]
    out.sort(key=lambda x: (-len(x[1]), x[0]))
    return out


def members_of(state, tid) -> list:
    """Les peuples du pays de tid (lui seul s'il n'a ni suzerain, ni
    tributaire, ni confederes)."""
    c = _countries(state)
    return c["members"].get(c["realm"].get(tid, tid), [tid])


def seen_color(state, tid, lord) -> tuple:
    """La couleur d'un lieu tel qu'on l'a vu (memory.py) : son peuple, en
    nuance de son suzerain d'alors s'il en avait un."""
    heads = _countries(state)["heads"]   # (ecartees de leurs voisines, comme sur la carte)
    own = heads.get(tid) or color_of(state.tribes.get(tid))
    if not lord or lord not in state.tribes:
        return own
    base = heads.get(lord) or color_of(state.tribes[lord])
    return _kin(base, own, VASSAL_TURN, VASSAL_LIFT)


# La carte des grands tournants (turning.py) : sombre ou il n'est pas arrive,
# ocre a mesure qu'il arrive, or la ou il est adopte, blanc dore au berceau ;
# gris : les peuples qu'on ne connait pas.
TURN_NONE = (66, 58, 50)
TURN_HERE = (214, 150, 70)
TURN_ADOPTED = (246, 210, 118)
TURN_CRADLE = (255, 244, 206)
TURN_UNKNOWN = (92, 90, 88)


def turning_color(state, tid: int, turn: str) -> tuple:
    tribe = state.tribes.get(tid)
    if tribe is None:
        return TURN_UNKNOWN
    if tid != state.viewer and tid not in diplo.contacts_of(state, state.viewer):
        return TURN_UNKNOWN
    place = turning.birthplace(state, turn)
    if place is not None and place[0] == tid:
        return TURN_CRADLE
    if turn in tribe.knowledge:
        return TURN_ADOPTED
    p = turning.presence(tribe, turn) / 100.0
    return _mix(TURN_NONE, TURN_HERE, p)
