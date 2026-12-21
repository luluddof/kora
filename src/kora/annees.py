"""LES ANNEES D'UNE REGION : bonnes, ordinaires, maigres, terribles.

Contrat : la spec 2026-12-21 (la terre et les annees), section 1. Avec des ages
reels, un village ne risquait plus rien apres l'an 20 (25 semaines de grenier
au plus bas de l'annee) : il faut des annees qui different, qu'on voit venir,
et auxquelles on repond.

L'ANNEE D'UN LIEU va d'un printemps a l'autre, a SA saison (year_at : la ou
l'hiver dure encore, c'est toujours l'annee d'avant). Elle est BONNE,
ORDINAIRE, MAIGRE ou TERRIBLE (kind) pour toute une region : des taches de
cent a deux cents lieues, aux bords quelconques. Elle change ce que les champs
donnent (crop) et ce que la terre sauvage donne, cueillette et gibier (wild) :
les champs souffrent plus, une seule plante contre cent.

CERTAINE, SANS RIEN DANS L'ETAT : elle vient de la GRAINE de la partie
(draws.seed_of) et du numero de l'annee ; aucun tirage de state.rng ni de
story_rng ; tout en nombres entiers. Le meme monde sur chaque machine et apres
un rechargement ; une vieille partie en a aussi.

LE CHAMP (_field) : chaque annee, des centres au hasard sur la carte (_seeds),
chacun de bonne ou de mauvaise humeur, dont l'effet s'eteint a RADIUS lieues ;
la somme, plus la moitie de celle de l'annee d'avant (un peu de suite : deux
mauvaises annees de rang arrivent). Compte aux noeuds d'une grille lache, puis
entre eux en ligne droite : aucun carre ne se voit. LEVELS coupe le champ en
quatre (mesure : terrible 1 annee sur 25, maigre 1 sur 6, bonne 1 sur 6).

CONNUE DES LE PRINTEMPS, JAMAIS AVANT (ahead) : la prevision des vivres la
compte jusqu'au printemps suivant ; au-dela, une annee ordinaire. La meme
regle pour prevoir et pour faire (bands.forecast, villages.food_low,
expected_harvest ; sim.collect_food_steps, villages.harvest). La premiere annee
d'une partie n'est jamais mauvaise (FIRST_YEARS), ni terrible les deux
suivantes (SOFT_YEARS).

L'ecran la dit a UN endroit : la saison en haut a gauche (sign, sa couleur) et
sa bulle (tip_lines) ; la bulle du sol pour les autres lieux (word). Le Journal
la dit une fois (weekly, systems.WEEKLY).
N'importe pas pygame.
"""

from __future__ import annotations

import random

from src.kora import draws, francais
from src.kora.gamestate import humans, note
from src.kora.log import LogKind
from src.kora.places import site_of
from src.kora.types import Season
from src.kora.world import is_passable, offset_to_axial

TERRIBLE, MAIGRE, ORDINAIRE, BONNE = range(4)
# Ce que les champs donnent (villages.harvest, a la place du grand hasard
# d'avant), et ce que la terre sauvage donne (la cueillette et le gibier).
CROP = (0.45, 0.65, 1.0, 1.18)
WILD = (0.55, 0.70, 1.0, 1.15)
# Les premieres annees d'une partie : jamais maigres ni terribles.
FIRST_YEARS = 1
# Et jamais terribles avant celle-ci : maigre au pis (une bande de quarante
# qu'un debutant ne mene pas encore perdait un tiers des siens).
SOFT_YEARS = 3

# Le champ. Les distances se comptent en demi-lieues (un pas de colonne : 2 ;
# une rangee : la racine de 3), au carre, comme world.true_distance.
RADIUS = 100
_REACH2 = (2 * RADIUS) ** 2
_ROWS = 2 * RADIUS * 1000 // 1732 + 1
# Combien de centres couvrent un lieu, en moyenne.
COVER = 6
# Le poids de l'annee, et celui de l'annee d'avant.
NOW, BEFORE = 2, 1
# Les noeuds de la grille : tous les GRID_X (demi-lieues) et GRID_Y rangees.
GRID_X, GRID_Y = 32, 16
# Les coupures du champ, en milliemes d'un centre plein.
LEVELS = (-4300, -1870, 2260)
_CUTS = tuple(cut * _REACH2 * _REACH2 // 1000 * GRID_X * GRID_Y for cut in LEVELS)
# Les annees gardees sur le monde (celle-ci, la precedente, une de marge).
KEEP = 4

# LES SIGNES, par saison (le printemps d'abord : c'est la qu'on la voit venir).
# Une bonne annee n'adoucit pas l'hiver : le grand hiver (situations.py) peut
# venir.
SIGNS = {
    TERRIBLE: {Season.PRINTEMPS: "Printemps aride", Season.ETE: "Été brûlant", Season.AUTOMNE: "Automne vide", Season.HIVER: "Hiver affamé"},
    MAIGRE: {Season.PRINTEMPS: "Printemps sec", Season.ETE: "Été sec", Season.AUTOMNE: "Automne maigre", Season.HIVER: "Hiver maigre"},
    BONNE: {Season.PRINTEMPS: "Printemps doux", Season.ETE: "Bel été", Season.AUTOMNE: "Bel automne"},
}
WORDS = ("année terrible", "année maigre", "année ordinaire", "année généreuse")
# Jusqu'ou l'on dit (et l'on cherche) une region ou l'annee est meilleure.
LOOK = 96
_LOOK_STEP = 6
# Huit directions, en milliemes d'une lieue : (vers l'est, vers le sud en
# rangees : elles sont plus serrees que les colonnes).
_CAPS = ((1000, 0), (707, -816), (0, -1155), (-707, -816), (-1000, 0), (-707, 816), (0, 1155), (707, 816))
# Le Journal ne redit pas la meme annee (Tribe.flags).
FLAG_WEEKS = 80


# --- le champ ------------------------------------------------------------------------


def _memo(world, seed: int, year: int) -> tuple:
    """(les centres, le bruit aux noeuds, le genre des lieux) de cette annee,
    gardes sur le monde ; KEEP annees au plus."""
    box = world.__dict__.get("_annees")
    if box is None:
        box = world.__dict__["_annees"] = {}
    got = box.get((seed, year))
    if got is None:
        while len(box) >= KEEP:
            del box[next(iter(box))]
        got = box[(seed, year)] = (_seeds(world, seed, year), {}, {})
    return got


def _seeds(world, seed: int, year: int) -> dict:
    """LES CENTRES DE L'ANNEE : (colonne en demi-lieues, rangee, humeur), au
    hasard sur la carte et un peu au-dela de ses poles ; ranges par rangee de
    noeuds (seuls ceux a portee : _node les lit sans trier)."""
    dice = random.Random(f"kora-annees:{seed}:{year}")
    span = 2 * world.width
    count = COVER * world.width * (world.height + 2 * _ROWS) * 866 // (3142 * RADIUS * RADIUS)
    rows: dict = {}
    for _ in range(count):
        x = dice.randrange(span)
        v = dice.randrange(-_ROWS, world.height + _ROWS)
        mood = 1 if dice.randrange(2) else -1
        for gy in range((v - _ROWS) // GRID_Y, (v + _ROWS) // GRID_Y + 2):
            left = _REACH2 - 3 * (gy * GRID_Y - v) ** 2
            if left > 0:
                rows.setdefault(gy, []).append((x, left, mood))
    return rows


def _node(world, seed: int, year: int, gx: int, gy: int) -> int:
    """Le bruit d'une annee a un noeud de la grille."""
    rows, nodes, _kinds = _memo(world, seed, year)
    got = nodes.get((gx, gy))
    if got is None:
        half = world.width
        span = 2 * half
        at = gx * GRID_X
        got = 0
        for x, left, mood in rows.get(gy, ()):
            dx = at - x
            if world.wrap_x:
                dx = (dx + half) % span - half
            t = left - dx * dx
            if t > 0:
                got += mood * t * t
        nodes[(gx, gy)] = got
    return got


def _field(world, seed: int, year: int, col: int, row: int) -> int:
    """Le champ a ce lieu : l'annee et la moitie de celle d'avant, entre les
    quatre noeuds qui l'entourent."""
    x = 2 * col + (row & 1)
    gx, fx = divmod(x, GRID_X)
    gy, fy = divmod(row, GRID_Y)
    out = 0
    for weight, y in ((NOW, year), (BEFORE, year - 1)):
        a, b = _node(world, seed, y, gx, gy), _node(world, seed, y, gx + 1, gy)
        c, d = _node(world, seed, y, gx, gy + 1), _node(world, seed, y, gx + 1, gy + 1)
        out += weight * ((a * (GRID_X - fx) + b * fx) * (GRID_Y - fy) + (c * (GRID_X - fx) + d * fx) * fy)
    return out


def kind_in(state, h, year: int) -> int:
    """TERRIBLE, MAIGRE, ORDINAIRE ou BONNE : ce lieu, cette annee-la. La
    simulation et l'ecran ne la demandent que pour l'annee en cours (kind)."""
    world = state.world
    at = world._index(h)
    if at is None:
        return ORDINAIRE
    seed = draws.seed_of(state)
    kinds = _memo(world, seed, year)[2]
    got = kinds.get(at)
    if got is None:
        value = _field(world, seed, year, *at)
        got = kinds[at] = sum(value >= cut for cut in _CUTS)
    if got < ORDINAIRE and year <= FIRST_YEARS:
        return ORDINAIRE
    if got == TERRIBLE and year <= SOFT_YEARS:
        return MAIGRE
    return got


# --- ce que l'annee change ------------------------------------------------------------


def year_at(state, h) -> int:
    """L'ANNEE DE CE LIEU : elle commence avec SON printemps. En debut
    d'annee, la ou le printemps n'est pas arrive (loin de l'equateur), c'est
    encore celle d'avant."""
    clock = state.clock
    if clock.week <= 26 and state.world.hex_season(h) in (Season.AUTOMNE, Season.HIVER):
        return clock.year - 1
    return clock.year


def kind(state, h) -> int:
    """L'annee en cours a ce lieu : TERRIBLE, MAIGRE, ORDINAIRE ou BONNE."""
    return kind_in(state, h, year_at(state, h))


def crop(state, h) -> float:
    """Ce que l'annee fait aux champs de ce lieu."""
    return CROP[kind(state, h)]


def wild(state, h) -> float:
    """Ce que l'annee fait a la cueillette et au gibier de ce lieu."""
    return WILD[kind(state, h)]


def bad(state, h) -> bool:
    """Une annee maigre ou terrible, ici."""
    return kind(state, h) < ORDINAIRE


def dry(state, h) -> bool:
    """L'annee de CE CALENDRIER est maigre ou terrible ici, meme si son
    printemps n'est pas encore arrive : ce qui aime l'eau (une crue, la
    rouille) ne vient pas, et ne menace pas."""
    return kind_in(state, h, state.clock.year) < ORDINAIRE


def known_weeks(line, now: Season) -> int:
    """COMBIEN DE SEMAINES A VENIR L'ANNEE EST CONNUE : jusqu'au prochain
    printemps du lieu (now : sa saison ; line : ses saisons a venir,
    bands.season_line, la premiere est celle de la semaine qui vient)."""
    before = now
    for k, season in enumerate(line):
        if season is Season.PRINTEMPS and before is not Season.PRINTEMPS:
            return k
        before = season
    return len(line)


# --- ce que l'ecran en dit ------------------------------------------------------------


def sign(state, h, season: Season) -> str | None:
    """LE SIGNE DE L'ANNEE a cette saison ("Printemps sec") ; None : une annee
    ordinaire (le nom de la saison suffit)."""
    return SIGNS.get(kind(state, h), {}).get(season)


def word(state, h) -> str:
    """ "année maigre" ; "" : une annee ordinaire."""
    k = kind(state, h)
    return "" if k == ORDINAIRE else WORDS[k]


def percent(mult: float) -> str:
    """ "−35 %", "+18 %"."""
    n = round((mult - 1.0) * 100)
    return f"{'−' if n < 0 else '+'}{abs(n)} %"


def effect(state, h, fields: bool = True) -> str:
    """ "champs −35 %, cueillette −20 %" (fields : on y cultive) ; "" : une
    annee ordinaire."""
    k = kind(state, h)
    if k == ORDINAIRE:
        return ""
    return (f"champs {percent(CROP[k])}, " if fields else "") + f"cueillette {percent(WILD[k])}"


def better(state, h, most: int = LOOK) -> tuple | None:
    """LA REGION LA PLUS PROCHE OU L'ANNEE EST MEILLEURE qu'ici : (lieu,
    lieues), cherchee dans huit directions, `most` lieues au plus ; None :
    aucune (ou l'annee est deja bonne ou ordinaire)."""
    here = kind(state, h)
    if here >= ORDINAIRE:
        return None
    world = state.world
    for far in range(_LOOK_STEP, most + 1, _LOOK_STEP):
        found = None
        for spot in ring(world, h, far):
            if is_passable(world.terrain(spot)):
                k = kind(state, spot)
                if k > here and (found is None or k > found[0]):
                    found = (k, spot)
        if found is not None and found[0] >= ORDINAIRE:
            return found[1], far
    return None


def ring(world, h, far: int):
    """Les huit lieux a `far` lieues de h, ceux qui sont sur la carte."""
    at = world._index(h)
    if at is None:
        return
    for across, down in _CAPS:
        col, row = at[0] + far * across // 1000, at[1] + far * down // 1000
        if 0 <= row < world.height and (world.wrap_x or 0 <= col < world.width):
            yield offset_to_axial(col % world.width, row)


# --- LE JOURNAL (systems.WEEKLY) -------------------------------------------------------


def weekly(state) -> None:
    """UNE LIGNE AU JOURNAL quand l'annee est mauvaise la ou vit un peuple
    joue : des que son printemps y est, une fois l'an (deux si elle est
    maigre ici et terrible la ; Tribe.flags s'en souvient)."""
    for tid in humans(state):
        tribe = state.tribes.get(tid)
        if tribe is None:
            continue
        hit: dict = {}
        for band in state.bands.values():
            if band.tribe_id != tid or band.population <= 0 or band.kind == "armee":
                continue
            k = kind(state, band.position)
            if k < ORDINAIRE:
                hit.setdefault((year_at(state, band.position), k), []).append(band)
        for (year, k), bands in sorted(hit.items()):
            flag = f"annee:{year}:{k}"
            if flag in tribe.flags:
                continue
            # Un village d'abord (il ne peut pas partir), puis le plus peuple.
            band = min(bands, key=lambda b: (not b.village, -b.population, b.id))
            tribe.flags[flag] = state.tick_count + FLAG_WEEKS
            others = len(bands) - 1
            more = f" et dans {francais.nombre(others, 'autre lieu', 'autres lieux')}" if others else ""
            changes = effect(state, band.position, bool(band.village))
            text = f"{'Année terrible' if k == TERRIBLE else 'Année maigre'} {_place(state, band)}{more} : {changes}, jusqu'au prochain printemps."
            note(state, LogKind.SURVIE, text, where=band.position, to=tid)


def _place(state, band) -> str:
    """ "au village de Kora", "pour le clan d'Urraur"."""
    if band.village:
        site = site_of(state, band)
        return f"au village {francais.de(site.name)}" if site is not None and site.name else "au village"
    lead = band.leader.name if band.leader is not None else ""
    if not lead:
        return "pour une de vos bandes"
    return ("pour la bande " if state.tribes[band.tribe_id].chief_band == band.id else "pour le clan ") + francais.de(lead)
