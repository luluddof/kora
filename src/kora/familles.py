"""LES FAMILLES DU PAYS : les gens qui ne sont d'aucun peuple.

Contrat : la spec 2026-12-21 (les generations), sections 1, 2 et 4. Un peuple
nourri et en paix grandit de ses naissances, et des familles de la region qui
le rejoignent. Elles ne sortent pas de nulle part : elles vivent dans des
FOYERS, et leur nombre est fini.

LES FOYERS (Reserve, l'etat sauve : GameState.familles). Un foyer est un POINT
du monde (points.py ; pas une case, pas un carre), a APART lieues ou plus des
autres, sur la meilleure terre ; son pays est tout ce qui est plus pres de lui
que d'un autre, sans passer la mer. Il porte (porte) ce que sa terre donne
(food_production, la moins bonne des belles saisons) : une personne pour
FOOD_PER_HEAD ; en tout 12 000 gens environ sur une planete. Tout est en
nombres entiers, sans numpy : la meme reserve sur chaque machine.

LE MOIS (monthly_steps ; systems.MONTHLY) :
  - chaque bande qui attire (holds : ni la faim, ni la guerre, ni trop de
    gens sous ses toits, ni un village agite) demande une part de ses gens par an
    (COME ; la moitie pour une bande nomade sans campement) aux foyers a
    REACH lieues ou moins, plus aux plus peuples ;
  - un foyer donne au plus GIVE de ses gens par an ; s'il lui en est demande
    plus, chacun recoit la meme part de ce qu'il demandait (deux passes :
    l'ordre des peuples ne compte pas) ;
  - ce qui vient s'ajoute (Band.coming, en milliemes de gens) et de JEUNES
    FAMILLES arrivent, entieres : un homme, une femme, de 0 a 4 enfants ;
  - les foyers se refont de REGROW par an, jusqu'a ce que la terre porte,
    moins les gens des peuples qui y vivent.

LES DEPARTS (leave) : qui quitte une bande sans rejoindre personne va au
foyer le plus proche. LES EVENEMENTS (come) : ceux qui arrivent en viennent.
Un etat monte a la main (les essais) n'a pas de familles (None) : rien ne
vient, et qui part s'en va.

Il ne parle aux gens d'une bande que par population.add et population.leave.
N'importe pas pygame.
"""

from __future__ import annotations

import math
import random
from dataclasses import dataclass, field

from src.kora import batiments, diplo, francais, guerre, points, population, sites, systems, villages
from src.kora.gamestate import is_human, note
from src.kora.log import LogKind
from src.kora.places import name as place_name
from src.kora.places import site_of
from src.kora.points import FINE
from src.kora.types import Season
from src.kora.world import food_production, is_passable, offset_to_axial

MONTHS = 13
# La portee : une famille va a un peuple dont elle entend parler (lieues).
REACH = 48
# Deux foyers sont a APART lieues ou plus l'un de l'autre.
APART = 32
# Une personne pour tant de vivres de la terre (la somme, sur son pays, de ce
# que donne chaque lieu par semaine) : 12 000 gens sur une planete.
FOOD_PER_HEAD = 40
# Par an, en milliemes : ce qu'un campement ou un village attire, de ses gens ;
# ce qu'attire une bande nomade, de cela ; ce qu'un foyer donne, des siens ; ce
# qui se refait, de ce que la terre porte.
COME = 120
NOMAD = 500
GIVE = 250
REGROW = 5
# Une famille : un homme, une femme, et des enfants (0 a CHILDREN, une chance
# sur deux chacun) : FAMILY gens en moyenne (l'unite que l'ecran montre).
CHILDREN = 4
FAMILY = 4
# Nourri : tant de semaines de vivres par personne (une bande : ce qu'elle
# porte et son campement ; un village : au creux d'avant la recolte), et pas de
# famine depuis tant de semaines.
FED_WEEKS = 4
FED_VILLAGE = 4
FAMINE_WEEKS = 26
# Le Journal : un groupe notable (cette part des gens du lieu, et ce nombre au
# moins), une fois par saison et par lieu au plus.
TELL_SHARE = 10
TELL_LEAST = 8
TELL_WEEKS = 13

# Ce qui retient les familles, dans les mots de l'ecran (line).
HUNGER, WAR, ROOFS, UNREST = "la faim les retient", "la guerre les retient", "les toits manquent", "le village est agité"


@dataclass
class Reserve:
    """Les foyers : leur lieu et ce que leur terre porte (u, v, porte ; fixes
    et partages), leurs gens, et ce qui se refait (en parts de personne)."""

    lieux: tuple = ()
    gens: list[int] = field(default_factory=list)
    reste: list[int] = field(default_factory=list)

    def copy(self) -> Reserve:
        return Reserve(self.lieux, list(self.gens), list(self.reste))


def copy(reserve):
    return None if reserve is None else reserve.copy()


def to_json(reserve):
    if reserve is None:
        return None
    return [[u, v, porte, g, r] for (u, v, porte), g, r in zip(reserve.lieux, reserve.gens, reserve.reste)]


def from_json(raw):
    if raw is None:
        return None
    rows = [[int(x) for x in row] for row in raw]
    return Reserve(tuple((r[0], r[1], r[2]) for r in rows), [r[3] for r in rows], [r[4] for r in rows])


# --- la terre : ce qu'elle donne, d'un seul tenant ou non ----------------------------


class _Soil:
    """La carte regardee de loin (un lieu sur `step`, dans les deux sens) : la
    nourriture de chaque lieu, et sa TERRE (0 : l'eau, la glace ; le meme
    numero : on y va a pied). Gardee sur le monde ; elle ne change pas."""

    def __init__(self, world):
        width, height = world.width, world.height
        self.step = step = max(1, min(6, math.isqrt(width * height) // 170))
        self.cols, self.rows = cols, rows = (width + step - 1) // step, (height + step - 1) // step
        self.world = world
        # Ce que donne le lieu a la moins bonne des belles saisons, en
        # milliemes (sa terre reposee : la meme reserve quelle que soit l'heure).
        food = self.food = [0] * (cols * rows)
        land = self.land = [0] * (cols * rows)
        for r in range(rows):
            for c, terrain in enumerate(world._terrains[r * step][::step]):
                if is_passable(terrain):
                    h = offset_to_axial(c * step, r * step)
                    land[r * cols + c] = -1
                    food[r * cols + c] = int(1000 * min(food_production(world, h, s, exhaustion=1.0) for s in (Season.ETE, Season.AUTOMNE)))
        wrap = world.wrap_x
        number = 0
        for start in range(cols * rows):
            if land[start] != -1:
                continue
            number += 1
            land[start] = number
            stack = [start]
            while stack:
                r, c = divmod(stack.pop(), cols)
                for nr in (r - 1, r, r + 1):
                    if nr < 0 or nr >= rows:
                        continue
                    for nc in (c - 1, c, c + 1):
                        if wrap:
                            nc %= cols
                        elif nc < 0 or nc >= cols:
                            continue
                        if land[nr * cols + nc] == -1:
                            land[nr * cols + nc] = number
                            stack.append(nr * cols + nc)

    def point(self, i: int) -> tuple[int, int]:
        r, c = divmod(i, self.cols)
        row = r * self.step
        return (2 * c * self.step + (row & 1)) * FINE, row * FINE

    def land_at(self, pt: tuple[int, int]) -> int:
        """La terre sous un point (ou la plus proche, tout pres ; 0 : la mer)."""
        r = min(self.rows - 1, max(0, (pt[1] // FINE + self.step // 2) // self.step))
        c = (pt[0] // (2 * FINE) + self.step // 2) // self.step
        for d in range(3):
            for nr in range(r - d, r + d + 1):
                if nr < 0 or nr >= self.rows:
                    continue
                for nc in range(c - d, c + d + 1):
                    if max(abs(nr - r), abs(nc - c)) != d:
                        continue
                    if self.world.wrap_x:
                        nc %= self.cols
                    elif nc < 0 or nc >= self.cols:
                        continue
                    if self.land[nr * self.cols + nc]:
                        return self.land[nr * self.cols + nc]
        return 0


def _soil(world) -> _Soil:
    soil = world.__dict__.get("_familles_sol")
    if soil is None:
        soil = world.__dict__["_familles_sol"] = _Soil(world)
    return soil


class _Near:
    """Des points ranges par carreaux de `reach` lieues : ceux qui sont a cette
    portee d'un point (la vraie distance, autour du monde). Des entiers."""

    def __init__(self, world, reach: int):
        self.span = 2 * world.width * FINE
        self.wrap = world.wrap_x
        side = 2 * reach * FINE
        self.limit = side * side
        self.across = max(1, self.span // side)
        self.down = side * 1000 // 1732 + 1
        self.boxes: dict = {}

    def add(self, pt: tuple[int, int], what) -> None:
        self.boxes.setdefault((pt[0] * self.across // self.span, pt[1] // self.down), []).append((pt[0], pt[1], what))

    def around(self, pt: tuple[int, int]) -> list:
        """[(distance au carre, ce qui est la)], sans ordre."""
        i, j = pt[0] * self.across // self.span, pt[1] // self.down
        half, span, out = self.span // 2, self.span, []
        for x in {(i + d) % self.across for d in (-1, 0, 1)}:
            for y in (j - 1, j, j + 1):
                for u, v, what in self.boxes.get((x, y), ()):
                    du, dv = u - pt[0], v - pt[1]
                    if self.wrap:
                        du = (du + half) % span - half
                    d2 = du * du + 3 * dv * dv
                    if d2 <= self.limit:
                        out.append((d2, what))
        return out


def _settle(world) -> tuple:
    """Ou sont les foyers, et ce que porte leur pays : ((u, v, porte), ...).
    La meilleure terre d'abord (a egalite : la premiere de la carte)."""
    soil = _soil(world)
    land, cols, rows, step = soil.land, soil.cols, soil.rows, soil.step
    lands = [i for i, number in enumerate(land) if number]
    # Le pays d'un foyer : au plus APART lieues autour de lui. Le regard porte
    # sur les lieux de cette fenetre (les rangees sont plus serrees).
    wide = APART // step + 1
    high = APART * 1000 // 866 // step + 1
    limit = (2 * APART * FINE) ** 2
    half, span = world.width * FINE, 2 * world.width * FINE
    # Chaque lieu : son foyer (le plus proche de sa terre), et a quelle distance.
    owner, far = [-1] * len(land), [limit + 1] * len(land)
    homes: list[tuple[int, int]] = []
    for i in sorted(lands, key=lambda i: (-soil.food[i], i)):
        if owner[i] >= 0:
            continue
        r, c = divmod(i, cols)
        u, v = soil.point(i)
        for nr in range(max(0, r - high), min(rows, r + high + 1)):
            dv = nr * step * FINE - v
            left = (nr * step & 1) * FINE - u
            for nc in range(c - wide, c + wide + 1):
                if world.wrap_x:
                    nc %= cols
                elif nc < 0 or nc >= cols:
                    continue
                j = nr * cols + nc
                if land[j] != land[i]:
                    continue
                du = 2 * nc * step * FINE + left
                if world.wrap_x:
                    du = (du + half) % span - half
                d2 = du * du + 3 * dv * dv
                if d2 < far[j]:
                    owner[j], far[j] = len(homes), d2
        homes.append((u, v))
    food = [0] * len(homes)
    for i in lands:
        food[owner[i]] += soil.food[i]
    head = FOOD_PER_HEAD * 1000
    each = soil.step * soil.step
    out = [(u, v, (f * each + head // 2) // head) for (u, v), f in zip(homes, food)]
    # Un ilot, une glace qui ne nourrit pas une famille : personne n'y vit.
    return tuple(home for home in out if home[2] >= 2)


class _Index:
    """Les foyers d'une reserve sur leur monde : ceux qui sont a portee d'un
    point. Garde sur le monde tant que les foyers sont les memes."""

    def __init__(self, world, lieux: tuple):
        self.lieux = lieux
        self.soil = _soil(world)
        self.kin = [self.soil.land_at((u, v)) for u, v, _p in lieux]
        self.boxes = _Near(world, REACH)
        for k, (u, v, _p) in enumerate(lieux):
            self.boxes.add((u, v), k)
        self.world = world
        self.memo: dict = {}

    def near(self, pt: tuple[int, int]) -> tuple:
        """Les foyers a REACH lieues ou moins, sur la meme terre."""
        got = self.memo.get(pt)
        if got is None:
            if len(self.memo) > 2000:
                self.memo.clear()
            land = self.soil.land_at(pt)
            got = self.memo[pt] = tuple(sorted(k for _d, k in self.boxes.around(pt) if not land or self.kin[k] == land))
        return got

    def nearest(self, pt: tuple[int, int]) -> int:
        """Le foyer du pays ou est ce point (le plus proche ; -1 : aucun)."""
        land = self.soil.land_at(pt)
        here = [(points.length(self.world, pt, self.lieux[k][:2]), k) for k in self.near(pt)]
        if not here:
            here = [
                (points.length(self.world, pt, (u, v)) + (0 if self.kin[k] == land else 2 * self.boxes.span), k)
                for k, (u, v, _p) in enumerate(self.lieux)
            ]
        return min(here)[1] if here else -1


def _index(state) -> _Index:
    world, lieux = state.world, state.familles.lieux
    got = world.__dict__.get("_familles")
    if got is None or (got.lieux is not lieux and got.lieux != lieux):
        got = world.__dict__["_familles"] = _Index(world, lieux)
    return got


def ready(state) -> None:
    """Pendant le chargement d'une partie : ou sont les foyers (un dixieme de
    seconde, une fois par partie), pour que rien n'accroche au premier mois."""
    if state.familles is not None:
        _index(state)


# --- la naissance de la reserve --------------------------------------------------------


def _people(state) -> list:
    """Les bandes qui vivent quelque part (une troupe est de son village)."""
    return [b for _i, b in sorted(state.bands.items()) if b.population > 0 and b.kind != "armee"]


def _load(lieux: tuple, near: tuple, pop: int, load: list) -> None:
    """Les gens d'une bande pesent sur les foyers a sa portee, selon ce que
    porte leur terre (en milliemes)."""
    total = sum(lieux[k][2] for k in near)
    if total > 0:
        for k in near:
            load[k] += pop * 1000 * lieux[k][2] // total


def create(state) -> None:
    """La reserve d'une partie neuve, ou d'une partie d'avant les familles :
    ce que la terre porte, moins les gens qui y vivent deja. Sans hasard."""
    state.familles = Reserve(_settle(state.world))
    index = _index(state)
    load = [0] * len(index.lieux)
    for band in _people(state):
        _load(index.lieux, index.near(points.point_of(state.world, band)), band.population, load)
    state.familles.gens = [max(0, porte - load[k] // 1000) for k, (_u, _v, porte) in enumerate(index.lieux)]
    state.familles.reste = [0] * len(index.lieux)


# --- qui attire, et ce qui retient -----------------------------------------------------


def at_war(state) -> set:
    """Les peuples en guerre declaree (une passe sur les pactes)."""
    out: set = set()
    for (a, b), pacts in diplo.of(state).pacts.items():
        if any(p.kind == guerre.WAR for p in pacts):
            out.add(a)
            out.add(b)
    return out


def _weeks(state, band) -> float:
    """Les semaines de vivres d'une bande : ce qu'elle porte, et la reserve de
    son campement."""
    camp = sites.camp_at(state, band)
    return (band.stock + (camp.store if camp is not None else 0.0)) / max(1, band.population)


def holds(state, band, war: set | None = None, door: bool = True) -> str:
    """CE QUI RETIENT les familles de rejoindre cette bande ("" : rien) ; la
    meme reponse pour le mois du monde et pour l'ecran. Le plus grave
    d'abord. door=False : ce qui se lit d'un coup d'oeil (chaque mois, chaque
    bande) ; le grenier au creux et la stabilite, plus longs a compter, se
    regardent quand une famille est a la porte."""
    if band.famine_in_period or state.tick_count - band.famine_tick < FAMINE_WEEKS:
        return HUNGER
    site = site_of(state, band) if band.village else None
    if site is None:
        if _weeks(state, band) < FED_WEEKS:
            return HUNGER
    elif band.stock < FED_VILLAGE * band.population or (door and villages.food_low(state, site, band)[1] < FED_VILLAGE):
        return HUNGER
    if band.retreating or state.tick_count < band.shield_until or band.tribe_id in (at_war(state) if war is None else war):
        return WAR
    if site is not None:
        if site.data.siege or site.data.ravage:
            return WAR
        if batiments.crowding(state, site, band):
            return ROOFS
        if door and villages.stability(state, site, band) < villages.UNREST:
            return UNREST
    return ""


def _wants(state, band) -> int:
    """Ce que cette bande attire en un mois, si rien ne retient les familles
    (en milliemes de gens)."""
    want = band.population * COME // MONTHS
    if not band.village and not sites.sheltered(state, band):
        want = want * NOMAD // 1000
    return want


def _shares(reserve: Reserve, near: tuple, want: int) -> list:
    """[(foyer, ce qui lui est demande)] : plus aux plus peuples."""
    total = sum(reserve.gens[k] for k in near)
    return [(k, want * reserve.gens[k] // total) for k in near if reserve.gens[k]] if total else []


def _offer(gens: int) -> int:
    """Ce qu'un foyer donne au plus en un mois (en milliemes de gens)."""
    return gens * GIVE // MONTHS


def around(state, band) -> int:
    """Les gens des familles a portee d'une bande."""
    if state.familles is None:
        return 0
    gens = state.familles.gens
    return sum(gens[k] for k in _index(state).near(points.point_of(state.world, band)))


def coming(state, band) -> float:
    """Combien de gens rejoindront cette bande en un mois, aujourd'hui (0 si
    quelque chose les retient). Pour l'ecran et la prevision des vivres
    (systems.NEWCOMERS) ; les autres peuples qui demandent aux memes foyers ne
    sont pas comptes."""
    if state.familles is None or band.kind == "armee" or band.population <= 0 or not around(state, band) or holds(state, band):
        return 0.0
    near = _index(state).near(points.point_of(state.world, band))
    return sum(min(ask, _offer(state.familles.gens[k])) for k, ask in _shares(state.familles, near, _wants(state, band))) / 1000.0


# --- le mois ---------------------------------------------------------------------------


def monthly(state) -> None:
    systems.drive(monthly_steps(state))


# Les bandes d'un morceau du mois.
PER_PIECE = 6


def monthly_steps(state):
    """Le mois des familles, en morceaux (sim._week_steps)."""
    reserve = state.familles
    if reserve is None or not reserve.lieux:
        return
    index = _index(state)
    war = at_war(state)
    load = [0] * len(index.lieux)
    asked = [0] * len(index.lieux)
    calls = []
    for n, band in enumerate(_people(state)):
        if n % PER_PIECE == PER_PIECE - 1:
            yield
        near = index.near(points.point_of(state.world, band))
        _load(index.lieux, near, band.population, load)
        # Personne a portee : inutile de chercher ce qui les retient.
        if not any(reserve.gens[k] for k in near) or holds(state, band, war, door=False):
            continue
        shares = _shares(reserve, near, _wants(state, band))
        for k, ask in shares:
            asked[k] += ask
        calls.append((band, near, shares))
    yield
    # Chacun recoit la meme part de ce qu'il demande a un foyer trop sollicite.
    offer = [_offer(g) for g in reserve.gens]
    door = []
    for band, near, shares in calls:
        got = sum(ask if asked[k] <= offer[k] else ask * offer[k] // asked[k] for k, ask in shares)
        band.coming += got
        if band.coming >= _due(band):
            door.append((_luck(state, band.id).random(), band.id, band, near))
    yield
    # Qui se sert d'abord aux derniers gens d'un foyer : au sort, chaque mois.
    for _r, _i, band, near in sorted(door, key=lambda row: row[:2]):
        if holds(state, band, war):
            # A la porte, elles voient le grenier vide ou le village agite.
            band.coming = _due(band) - 1
        else:
            _arrive(state, band, near)
    for k, (_u, _v, porte) in enumerate(index.lieux):
        if reserve.gens[k] * 1000 + load[k] < porte * 1000:
            reserve.reste[k] += porte * REGROW
            born, reserve.reste[k] = divmod(reserve.reste[k], 1000 * MONTHS)
            reserve.gens[k] += born


def _luck(state, *keys) -> random.Random:
    """Le hasard des familles : la semaine et ces cles (une chaine : le meme
    sur chaque machine), sans toucher a celui des autres systemes."""
    return random.Random("kora-familles:" + str(state.tick_count) + ":" + ":".join(str(k) for k in keys))


def _due(band) -> int:
    """Ce qui doit etre du a cette bande pour qu'une famille arrive, en
    milliemes de gens : de 0 a une famille, selon la bande. Une bande neuve part
    de zero : en moyenne elle n'a ni avance ni retard sur une vieille (scinder
    ne change rien a ce qui vient), et toutes n'accueillent pas le meme mois."""
    return band.id * 2477 % (FAMILY * 1000) + 1


def _pick(reserve: Reserve, near: tuple, luck) -> int:
    """Un foyer ou il reste une famille, au sort, plus souvent un grand ; -1."""
    total = sum(reserve.gens[k] for k in near if reserve.gens[k] >= 2)
    if not total:
        return -1
    at = luck.randrange(total)
    for k in near:
        if reserve.gens[k] >= 2:
            at -= reserve.gens[k]
            if at < 0:
                return k
    return -1


def _arrive(state, band, near: tuple) -> None:
    """Les familles qui arrivent ce mois : entieres, de leur foyer."""
    reserve, luck, came = state.familles, _luck(state, band.id, "vient"), 0
    while band.coming >= _due(band):
        k = _pick(reserve, near, luck)
        if k < 0:
            band.coming = _due(band) - 1
            break
        n = min(reserve.gens[k], 2 + sum(luck.random() < 0.5 for _ in range(CHILDREN)))
        if reserve.gens[k] - n == 1:
            # Personne ne reste seul au foyer.
            n += 1
        reserve.gens[k] -= n
        band.coming -= 1000 * n
        came += n
        _join(band, 1, 1, n - 2)
    if came:
        _tell(state, band, came)


def _join(band, men: int, women: int, children: int) -> None:
    for n, who in ((men, "hommes"), (women, "femmes"), (children, "enfants")):
        if n > 0:
            population.add(band, n, who)


def _tell(state, band, came: int) -> None:
    """Le Journal, quand un groupe notable a rejoint un lieu (rare)."""
    band.came += came
    if band.came < max(TELL_LEAST, band.population // TELL_SHARE) or state.tick_count - band.came_told < TELL_WEEKS:
        return
    # Un total de plusieurs mois : il le dit (2026-12-21, le testeur : « 19
    # personnes d'un coup » ; elles etaient venues famille par famille).
    n, band.came, months = band.came, 0, (state.tick_count - band.came_told) // 4
    since = "un an" if months >= MONTHS else f"{months} mois"
    band.came_told = state.tick_count
    if is_human(state, band.tribe_id):
        site = site_of(state, band) if band.village else None
        whom = place_name(site) if site is not None else _whose(state, band)
        note(state, LogKind.POLITIQUE, f"Des familles du pays ont rejoint {whom} : {francais.nombre(n, 'personne')} en {since}.", band.position, to=band.tribe_id)


def _whose(state, band) -> str:
    """« votre bande », « le clan de Tarn »."""
    tribe = state.tribes.get(band.tribe_id)
    if (tribe is not None and tribe.chief_band == band.id) or band.leader is None:
        return "votre bande"
    return f"le clan {francais.de(band.leader.name)}"


# --- partir, arriver -------------------------------------------------------------------


def leave(state, band, n: int) -> int:
    """n personnes quittent la bande SANS REJOINDRE PERSONNE : elles vont au
    foyer le plus proche, vivantes. Rend combien sont parties."""
    gone = population.size(population.leave(band, n))
    settle(state, band, gone)
    return gone


def camp_lost(state, band) -> None:
    """Sa bande disparait : ceux qui campaient au loin (population.camp_out)
    vont au foyer le plus proche, vivants."""
    settle(state, band, population.camp_lost(band))


def settle(state, band, n: int) -> None:
    """n personnes venues de cette bande (elles n'y sont deja plus) vont au
    foyer le plus proche."""
    if n <= 0:
        return
    reserve = state.familles
    if reserve is None:
        return
    pt = points.point_of(state.world, band)
    k = _index(state).nearest(pt)
    if k < 0:
        # Un monde sans terre ou vivre (un essai) : un foyer la ou elles sont.
        reserve.lieux += ((pt[0], pt[1], 0),)
        reserve.gens.append(0)
        reserve.reste.append(0)
        k = len(reserve.lieux) - 1
    reserve.gens[k] += n


def _from(state, band, n: int) -> tuple:
    """Les foyers d'ou n personnes peuvent venir : ceux a portee ; un etranger
    seul peut venir de plus loin."""
    near = _index(state).near(points.point_of(state.world, band))
    gens = state.familles.gens
    return near if n > 1 or any(gens[k] for k in near) else tuple(range(len(gens)))


def found(state, band, n: int) -> bool:
    """n personnes du pays peuvent-elles rejoindre cette bande ?"""
    return state.familles is None or sum(state.familles.gens[k] for k in _from(state, band, n)) >= n


def come(state, band, n: int) -> int:
    """n personnes du pays rejoignent la bande (un evenement) : des adultes des
    deux sexes, leurs enfants ; jamais plus qu'il n'y en a a portee. Rend
    combien sont venues. Sans familles (un essai) : elles viennent."""
    reserve = state.familles
    if reserve is not None:
        near = _from(state, band, n)
        n = max(0, min(n, sum(reserve.gens[k] for k in near)))
        want = n
        for k in sorted(near, key=lambda k: (-reserve.gens[k], k)):
            take = min(want, reserve.gens[k])
            reserve.gens[k] -= take
            want -= take
    if n <= 0:
        return 0
    if n == 1:
        _join(band, *((1, 0, 0) if _luck(state, band.id, "seul").random() < 0.5 else (0, 1, 0)))
    else:
        pairs = max(1, (n + 2) // 4)
        _join(band, pairs, pairs, n - 2 * pairs)
    return n


# --- ce que l'ecran dit ----------------------------------------------------------------


def count(gens: int) -> int:
    """Des gens, en familles."""
    return (gens + FAMILY - 1) // FAMILY


def here(state, h, seen: bool) -> tuple[int, bool]:
    """Les familles du pays autour d'un lieu : (combien, si on les voit). Hors
    de vue, on sait ce que la terre porte, pas qui y vit aujourd'hui. (-1 : on
    ne sait pas, la mer, un etat sans familles.)"""
    if state.familles is None or not is_passable(state.world.terrain(h)):
        return -1, seen
    pt = points.center(h)
    index = _index(state)
    k = index.nearest(pt) if index.near(pt) else -1
    if k < 0:
        return -1, seen
    return count(state.familles.gens[k] if seen else index.lieux[k][2]), seen


def line(state, band) -> str:
    """UNE LIGNE pour une bande choisie ou un village : les familles a portee,
    et ce qui les retient ou ce qu'il en vient ("" : pas de familles)."""
    if state.familles is None or band.kind == "armee" or band.population <= 0:
        return ""
    n = count(around(state, band))
    if not n:
        return "Familles du pays : plus personne aux alentours"
    why = holds(state, band)
    if not why:
        year = round(coming(state, band) * MONTHS)
        why = f"environ +{year} par an" if year else "très peu viennent"
    return f"Familles à portée : {n} · {why}"


def none_come(state, tid: int) -> str:
    """POURQUOI PERSONNE N'ARRIVE CHEZ CE PEUPLE, en quelques mots ("" : des
    familles viennent, ou il n'y en a jamais eu) : plus personne alentour, ou
    ce qui retient celles de sa plus grosse bande (holds)."""
    if state.familles is None:
        return ""
    bands = sorted((b for b in state.bands.values() if b.tribe_id == tid and b.population > 0 and b.kind != "armee"), key=lambda b: (-b.population, b.id))
    near = [b for b in bands if around(state, b)]
    if not near:
        return "plus personne aux alentours" if bands else ""
    if any(coming(state, b) > 0 for b in near):
        return ""
    return holds(state, near[0])


# --- les evenements (events.vocabulary) ------------------------------------------------


def _ev_families(state, inst, tribe, band, n) -> bool:
    return band is not None and (state.familles is None or around(state, band) >= n)


EVENT_CONDITIONS = {"familles": _ev_families}
EVENT_EFFECTS: dict = {}
EVENT_TEXTS: dict = {}
