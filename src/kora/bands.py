"""LES BANDES ET LEURS PEUPLES : les outils que tous les systemes partagent.

Les bandes proches (grille de l'IA), un nouvel id, les reserves (stock_max),
le prestige gagne (gain_prestige), les savoirs d'un peuple (bonus_of), les
chemins (set_goto, set_march_to_band, pursuit_path : aux plafonds de
path.search_limits ; ils rendent False quand l'ordre n'est pas donne),
combien de bandes un peuple peut
avoir (max_bands_of), se scinder (split_band), se reunir (merge_bands), les
combattants d'une bande (fighters).
LES VIVRES JUSQU'AU PRINTEMPS (provisions, 2026-12-02) : les semaines a
venir d'une bande nomade rejouees avec la collecte de chaque saison LOCALE
(local_season : World.season_lag), jusqu'a la fin de son hiver ; le risque
de disette (situations) et les alertes (objectifs) la lisent : le joueur est
prevenu des l'automne, pas apres les premiers morts.
Etage 5 (tools/dependances.py) : il n'importe que plus bas ; ce que les
systemes y ajoutent passe par systems.py (systems.STOCK_WEEKS).
N'importe pas pygame.
"""

from __future__ import annotations

from src.kora import population, systems, tech, units
from src.kora import points
from src.kora.gamestate import GameState, is_human, note
from src.kora.log import LogKind
from src.kora.path import MOVE_POINTS_PER_WEEK, astar, astar_steps, search_limits
from src.kora.peoples import MINOR_BAND_CUT, civ_of, civ_villages
from src.kora.types import Band, Hex, Order, OrderKind, Season, stay_order
from src.kora.world import enter_cost_for, food_production, hex_distance_wrapped


FORAGE_RADIUS = 2
STOCK_MAX_FACTOR = 10
SPLIT_MIN_POP = 20
MAX_BANDS_PER_TRIBE = 8
GRID = 8


def build_band_grid(state: GameState) -> dict:
    grid: dict = {}
    world = state.world
    for b in state.bands.values():
        if b.population <= 0:
            continue
        idx = world._index(b.position)
        if idx is None:
            continue
        grid.setdefault((idx[0] // GRID, idx[1] // GRID), []).append(b)
    return grid


def bands_near(state: GameState, h: Hex, radius: int) -> list[Band]:
    """Bandes vivantes a `radius` cases ou moins de h (grille pendant l'IA,
    sinon parcours complet). Ordre : par id."""
    world = state.world
    grid = state.band_grid
    if grid is None:
        found = [b for b in state.bands.values() if b.population > 0 and points.lieux(world, b, h) <= radius]
        found.sort(key=lambda b: b.id)
        return found
    idx = world._index(h)
    if idx is None:
        return []
    col, row = idx
    nbx = -(-world.width // GRID)
    found = []
    # Les rangees sont plus serrees que les colonnes (racine de 3 sur 2) : un
    # cercle de `radius` lieux (arrondis), autour d'une bande dont le point
    # est a 0,58 lieu au plus du centre de sa case, s'etend sur
    # (radius + 1,08) / 0,866 rangees (revue du 2026-11-27 : la grille n'en
    # cherchait que radius, l'IA ne voyait pas le haut et le bas du cercle ;
    # le meme defaut que la vue, corrige en 0.31 : world._radius_deltas).
    rows = (2 * radius + 3) * 1000 // 1732
    for by in range((row - rows) // GRID, (row + rows) // GRID + 1):
        if by < 0 or by * GRID >= world.height:
            continue
        seen_x = set()
        for bx in range((col - radius - 1) // GRID, (col + radius + 1) // GRID + 1):
            key_x = bx % nbx if world.wrap_x else bx
            if key_x in seen_x:
                continue
            seen_x.add(key_x)
            for b in grid.get((key_x, by), ()):
                if points.lieux(world, b, h) <= radius:
                    found.append(b)
    found.sort(key=lambda b: b.id)
    return found


def new_band_id(state: GameState) -> int:
    # Jamais reutiliser l'id d'une bande morte : un ordre "marcher vers"
    # ou un marqueur de combat pourrait viser la mauvaise bande.
    nid = max(state.next_band_id, max(state.bands, default=0) + 1)
    state.next_band_id = nid + 1
    return nid


def is_shielded(state: GameState, band: Band) -> bool:
    return band.retreating or state.tick_count < band.shield_until


def _water_ok(state: GameState, tribe_id: int) -> bool:
    tribe = state.tribes.get(tribe_id)
    return bool(tribe and tribe.cabotage)


def _herd_ok(state: GameState, tribe_id: int) -> bool:
    tribe = state.tribes.get(tribe_id)
    return bool(tribe and tribe.troupeau)


def gain_prestige(state, tribe, amount: int) -> int:
    """Un peuple gagne du prestige (plafond 100) ; le bonus prestige_gain
    (le grand monument) le multiplie. Rend ce qui a ete gagne."""
    if tribe is None or amount <= 0:
        return 0
    mult = tech.bonuses(tribe).prestige_gain
    if mult != 1.0:
        amount = max(1, round(amount * mult))
    before = tribe.prestige
    tribe.prestige = min(100, tribe.prestige + amount)
    return tribe.prestige - before


def bonus_of(state: GameState, tribe_id: int) -> tech.Bonuses:
    tribe = state.tribes.get(tribe_id)
    return tech.bonuses(tribe) if tribe is not None else tech.NO_BONUS


def costs_of(state: GameState, tribe_id: int) -> dict:
    tribe = state.tribes.get(tribe_id)
    return tech.move_costs(tribe) if tribe is not None else tech.BASE_MOVE_COST


def _tribe_pop(state: GameState, tribe_id: int) -> int:
    return sum(
        b.population
        for b in state.bands.values()
        if b.tribe_id == tribe_id and b.population > 0
    )


# --- les vivres d'une campagne ----------------------------------------------------
# Une estimation rapide (sans chemin) des semaines de marche : WALK_COST
# points par case, le cout moyen d'une case de pays (plaine 10, foret 20...).
WALK_COST = 12


def weeks_between(state: GameState, a, b) -> int:
    """Semaines de marche estimees entre deux cases (au moins 0)."""
    d = state.world.distance(a, b)
    return -(-d * WALK_COST // MOVE_POINTS_PER_WEEK)


def food_weeks(band: Band) -> float:
    """Les semaines que la bande tient avec ses vivres (sans rien trouver)."""
    return band.stock / max(1, band.population)


# En campagne, on vit en partie du pays : on puise au moins CAMPAIGN_EAT de
# sa ration dans ses vivres (la marche, la troupe nombreuse, le pays deja
# fouille).
CAMPAIGN_EAT = 0.4


def campaign_weeks(state: GameState, band: Band) -> float:
    """Les semaines que la bande tient en campagne : ses vivres, plus ce
    qu'elle trouve sur le pays ou elle est (une estimation)."""
    know = bonus_of(state, band.tribe_id)
    found = sum(food_production(state.world, h, state.world.hex_season(h), bonus=know) for h in forage_hexes(state, band))
    need = max(CAMPAIGN_EAT * band.population, band.population - found)
    return band.stock / max(1.0, need)


def stock_max(band: Band, state: GameState | None = None) -> float:
    # Semaines de reserve : 10 de base, plus les savoirs (fumage, poterie) ;
    # un village a son grenier (villages.STORE_WEEKS, Greniers).
    if state is None:
        return STOCK_MAX_FACTOR * band.population
    know = bonus_of(state, band.tribe_id)
    weeks = know.stock_weeks
    # Le grenier d'un village, et ce que d'autres systemes y ajoutent
    # (systems.STOCK_WEEKS).
    weeks += systems.total(systems.STOCK_WEEKS, state, band)
    return weeks * band.population


def forage_hexes(state: GameState, band: Band) -> list[Hex]:
    # Autour du POINT de la bande (points.around), plus du centre de sa case.
    return points.around(state.world, band, FORAGE_RADIUS)


# --- les vivres jusqu'au printemps (2026-12-02) ----------------------------------
# Le testeur, partie neuve : 413 vivres a l'automne, la famine des la semaine 2
# du printemps, et "Risque : la disette" a la semaine 5, APRES les morts. Le
# risque ne regardait que la reserve du jour (moins de 2 semaines, a
# l'automne ou l'hiver du calendrier) une fois par mois ; la collecte d'hiver
# (le quart de celle de l'automne) ne se voyait qu'une fois l'hiver arrive sur
# la bande. La prevision rejoue les semaines a venir, saison locale par saison
# locale, jusqu'au printemps de la bande : au plus LEAN_HORIZON semaines.
LEAN_HORIZON = 30
# La pression d'une personne sur un lieu de collecte (sim.collect_food_steps :
# population / 19).
PRESSURE_PER = 19.0


def local_season(world, h: Hex, week: int) -> Season:
    """La saison de ce lieu a cette semaine du calendrier (1 a 52) : l'automne
    et l'hiver partent des poles, le printemps et l'ete de l'equateur
    (World.season_lag : le meme retard que la saison qui avance sur la carte)."""
    cold = world.season_lag(h, True)
    warm = world.season_lag(h, False)
    if week >= 40 + cold or week < 1 + warm:
        return Season.HIVER
    if week >= 27 + cold:
        return Season.AUTOMNE
    if week >= 14 + warm:
        return Season.ETE
    return Season.PRINTEMPS


def provisions(state: GameState, band: Band) -> dict | None:
    """Les vivres d'une bande nomade jusqu'a la fin de son hiver, si elle
    reste ou elle est (None : un village, une troupe, une bande vide).
    {"out": dans combien de semaines la reserve s'epuise (None : elle
    tient), "short": les vivres qui manqueront, "spring": dans combien de
    semaines l'hiver finit ici (None : au-dela de LEAN_HORIZON), "winter":
    la collecte d'une semaine d'hiver ici, "now": celle d'aujourd'hui,
    "need": ce que la bande mange par semaine}. La collecte est celle de la fiche (sim.band_summary : chaque
    lieu de collecte, a la saison donnee)."""
    if band.population <= 0 or band.village or band.kind == "armee":
        return None
    world = state.world
    need = float(band.population)
    herd = _herd_ok(state, band.tribe_id)
    know = bonus_of(state, band.tribe_id)
    hexes = forage_hexes(state, band)
    crowd = foragers(state, band, hexes)
    today = world.hex_season(band.position)
    found: dict = {}

    def forage(season: Season) -> float:
        # Un lieu trop cueilli s'epuise (sim.update_exhaustion : la pression
        # de la bande au-dela de deux fois ce qu'il donne, il ne donne plus
        # que la moitie) : l'hiver, presque tous ; sans cela, la prevision
        # voyait une collecte d'hiver double de la vraie.
        if season not in found:
            total = 0.0
            for h in hexes:
                press = crowd[h] / PRESSURE_PER
                full = food_production(world, h, season, herd=herd, exhaustion=1.0, bonus=know)
                # La saison d'aujourd'hui : le lieu tel qu'il est ; une autre :
                # il s'est refait, sauf s'il est trop cueilli.
                rest = world.exhaustion(h) if season is today else 1.0
                worn = 0.5 if full > 0 and press > 2.0 * full else rest
                total += food_production(world, h, season, herd=herd, exhaustion=worn, bonus=know) * need / crowd[h]
            found[season] = total
        return found[season]

    cap = stock_max(band, state)
    stock = band.stock
    week = state.clock.week
    out, short, spring, wintered = None, 0.0, None, False
    for k in range(1, LEAN_HORIZON + 1):
        season = local_season(world, band.position, (week - 1 + k) % 52 + 1)
        if k == 1 and world.hex_season(band.position) is Season.HIVER:
            # La carte fait foi pour la semaine qui vient.
            season = Season.HIVER
        if season is Season.HIVER:
            wintered = True
        elif wintered and forage(season) >= need:
            spring = k - 1
            break
        stock += forage(season) - need
        if stock < 0:
            out = k if out is None else out
            short -= stock
            stock = 0.0
        else:
            stock = min(cap, stock)
    # "now" : la collecte d'une semaine d'ici, aujourd'hui (moins que "need" :
    # la reserve fond des maintenant, l'hiver n'y est pour rien).
    return {"out": out, "short": round(short), "spring": spring, "winter": forage(Season.HIVER), "need": need, "now": forage(today)}


# L'alerte (situations : le risque de disette ; objectifs : la colonne de
# gauche) : la reserve d'une bande qui reste ou elle est s'epuise dans
# WARN_WEEKS semaines au plus (six mois : le temps de remplir la reserve, de
# changer de pays ou de scinder la bande ; a la vitesse 3, six semaines par
# seconde, l'alerte reste quatre secondes au moins avant les premiers morts,
# et elle compte les semaines a gauche), et il manquera au moins le quart
# d'une semaine de vivres (un manque plus petit ne tue personne).
WARN_WEEKS = 26


def short_now(band: Band, prov: dict) -> bool:
    """La reserve s'epuise par la collecte d'AUJOURD'HUI (un desert, un lieu
    trop cueilli, trop de bouches), pas par l'hiver qui vient : au manque
    d'aujourd'hui, elle serait vide avant la date annoncee (a deux semaines
    pres). Sinon, c'est l'hiver (le texte ne dit pas "la collecte ne nourrit
    pas" a une bande qui perd 6 vivres sur 46 a l'automne)."""
    gap = prov["need"] - prov.get("now", prov["need"])
    return gap > 0 and prov["out"] is not None and band.stock / gap <= prov["out"] + 2


def foragers(state: GameState, band: Band, hexes=None) -> dict:
    """{lieu de collecte de la bande : les gens qui y cueillent, elle
    comprise}. sim.collect_food_steps partage chaque lieu entre les bandes
    qui y cueillent, au prorata des bouches : une bande serree contre une
    autre recolte moins que ce que donne le lieu (2026-12-02 : la prevision
    et "se remet de la faim" ne voyaient pas le voisin)."""
    world = state.world
    hexes = forage_hexes(state, band) if hexes is None else hexes
    crowd = {h: float(band.population) for h in hexes}
    reach = 2 * FORAGE_RADIUS + 2
    for other in state.bands.values():
        if other.id == band.id or other.population <= 0:
            continue
        if hex_distance_wrapped(other.position, band.position, world.width, world.wrap_x) > reach:
            continue
        for h in set(forage_hexes(state, other)):
            if h in crowd:
                crowd[h] += other.population
    return crowd


def forage_now(state: GameState, band: Band) -> float:
    """La collecte d'une semaine, la ou elle est, aujourd'hui : sa part de
    chaque lieu (foragers), comme sim.collect_food_steps (sans le trait du
    chef ni les pistes du pays, de petits facteurs)."""
    if band.population <= 0:
        return 0.0
    herd = _herd_ok(state, band.tribe_id)
    know = bonus_of(state, band.tribe_id)
    world = state.world
    hexes = forage_hexes(state, band)
    crowd = foragers(state, band, hexes)
    return sum(
        food_production(world, h, world.hex_season(h), herd=herd, bonus=know) * band.population / crowd[h]
        for h in hexes
    )


def food_warning(state: GameState, band: Band) -> dict | None:
    """provisions(), si la bande va manquer de vivres (voir WARN_WEEKS) ;
    sinon None."""
    prov = provisions(state, band)
    if prov is None or prov["out"] is None or prov["out"] > WARN_WEEKS:
        return None
    if prov["short"] < 0.25 * prov["need"]:
        return None
    return prov


def set_goto(
    state: GameState,
    band_id: int,
    goal: Hex,
    max_nodes: int | None = None,
    max_cost: int | None = None,
    aim: tuple[int, int] | None = None,
    wide: bool = False,
) -> bool:
    """Un ordre de marche vers `goal` ; `aim` : le point vise dans ce lieu
    (points.py ; le clic du joueur), sinon son centre. Rend False si l'ordre
    n'est pas donne (pas de chemin, but infranchissable, bande qui ne peut
    pas partir) : l'ordre du joueur le dit (commands._goto). Sans plafond
    donne, ceux de path.search_limits (l'aire du disque explore : un ordre
    lointain se perdait sans un mot, revue du 2026-11-27) ; wide : ceux,
    plus larges, de l'ordre du joueur."""
    return systems.drive(set_goto_steps(state, band_id, goal, max_nodes, max_cost, aim, wide))


def set_goto_steps(
    state: GameState,
    band_id: int,
    goal: Hex,
    max_nodes: int | None = None,
    max_cost: int | None = None,
    aim: tuple[int, int] | None = None,
    wide: bool = False,
):
    """set_goto en morceaux (la recherche du chemin : path.astar_steps) ;
    sa valeur est celle de set_goto."""
    band = state.bands.get(band_id)
    if band is None or band.retreating or band.village or band.homebound:
        return False
    goal_c = state.world.canonicalize(goal)
    water_ok = _water_ok(state, band.tribe_id)
    costs = costs_of(state, band.tribe_id)
    if goal_c is None or enter_cost_for(state.world, goal_c, water_ok, costs) is None:
        return False
    if (
        band.order.kind is OrderKind.GOTO
        and band.order.target_hex == goal_c
        and band.path
    ):
        band.aim_u, band.aim_v = aim if aim is not None else (-1, -1)
        return True
    dist = points.lieux(state.world, band, goal_c)
    limit_cost, limit_nodes = search_limits(dist, wide)
    if max_nodes is None:
        max_nodes = limit_nodes
    if max_cost is None:
        max_cost = limit_cost
    path = yield from astar_steps(
        state.world,
        band.position,
        goal_c,
        max_cost=max_cost,
        max_nodes=max_nodes,
        water_ok=water_ok,
        costs=costs,
    )
    if path is None:
        return False
    if not path and aim is not None:
        # Deja dans ce lieu : quelques pas vers le point vise.
        path = [goal_c]
    band.order = Order(kind=OrderKind.GOTO, target_hex=goal_c)
    band.path = path
    band.aim_u, band.aim_v = aim if aim is not None else (-1, -1)
    return True


def pursuit_path(state: GameState, band: Band, target: Band) -> list | None:
    """Le chemin d'une poursuite (set_march_to_band, sim.apply_movement) :
    jusqu'au lieu de la proie, aux plafonds de path.search_limits. Deja dans
    son lieu : [ce lieu] (la marche va a son point ; revue du 2026-11-27 :
    un chemin vide arretait la poursuite pour toujours a plus de MEET).
    None : pas de chemin."""
    world = state.world
    max_cost, max_nodes = search_limits(points.lieux(world, band, target))
    path = astar(
        world,
        band.position,
        target.position,
        max_cost=max_cost,
        max_nodes=max_nodes,
        water_ok=_water_ok(state, band.tribe_id),
        costs=costs_of(state, band.tribe_id),
    )
    if path is None:
        return None
    return path or [world.canonicalize(target.position) or target.position]


def set_march_to_band(state: GameState, band_id: int, target_band_id: int) -> bool:
    """Un ordre de poursuite (ou de rejoindre une bande amie) ; False s'il
    n'est pas donne (pas de chemin)."""
    if (
        band_id not in state.bands
        or target_band_id not in state.bands
        or band_id == target_band_id
    ):
        return False
    band = state.bands[band_id]
    if band.retreating or band.village or band.homebound:
        return False
    target = state.bands[target_band_id]
    path = pursuit_path(state, band, target)
    if path is None:
        return False
    band.order = Order(kind=OrderKind.MARCH_TO_BAND, target_band_id=target_band_id)
    band.path = path
    # On vise la bande elle-meme (sim.apply_movement le refait chaque semaine).
    band.aim_u, band.aim_v = points.point_of(state.world, target)
    if target.tribe_id != band.tribe_id:
        # Choisir d'attaquer met fin au repit d'apres-combat.
        band.shield_until = 0
    return True


def tribe_band_count(state: GameState, tribe_id: int) -> int:
    # Les troupes ne comptent pas : ce sont des guerriers, pas des clans.
    return sum(
        1
        for b in state.bands.values()
        if b.tribe_id == tribe_id and b.population > 0 and b.kind != "armee"
    )


def can_split(state: GameState, band_id: int) -> bool:
    band = state.bands.get(band_id)
    if band is None or band.population < SPLIT_MIN_POP or band.retreating or band.kind == "armee":
        return False
    if welded_left(state, band):
        return False
    return tribe_band_count(state, band.tribe_id) < max_bands_of(state, band.tribe_id)


def civ_band_cap(state: GameState, civ: int) -> int:
    """Le plafond COMMUN d'une civilisation (bandes et villages de tous ses
    peuples, le joueur compris) : celui de son peuple d'origine, selon ses
    savoirs (8, 12 avec la Chefferie ; un petit peuple 4 de moins). Le
    peuple d'origine disparu : le mieux loti de ses peuples."""
    def cap_of(t) -> int:
        cut = MINOR_BAND_CUT if t.minor and not t.origin else 0
        return bonus_of(state, t.id).max_bands - cut

    alive = {b.tribe_id for b in state.bands.values() if b.population > 0}
    root = state.tribes.get(civ)
    if root is not None and root.id in alive:
        return max(1, cap_of(root))
    members = [t for t in state.tribes.values() if t.id in alive and civ_of(state, t) == civ]
    return max(1, max((cap_of(t) for t in members), default=1))


def civ_band_count(state: GameState, civ: int) -> int:
    """Bandes (clans et villages, pas les troupes) de tous les peuples d'une
    civilisation."""
    civs: dict = {}
    n = 0
    for b in state.bands.values():
        if b.population <= 0 or b.kind == "armee":
            continue
        c = civs.get(b.tribe_id)
        if c is None:
            tribe = state.tribes.get(b.tribe_id)
            c = civs[b.tribe_id] = civ_of(state, tribe) if tribe is not None else 0
        if c == civ:
            n += 1
    return n


def max_bands_of(state: GameState, tribe_id: int) -> int:
    """Bandes que ce peuple peut avoir : les siennes, plus les places libres
    de sa civilisation (plafond commun : les peuples independants d'une
    culture le partagent avec le peuple d'origine, joueur compris)."""
    tribe = state.tribes.get(tribe_id)
    own = tribe_band_count(state, tribe_id)
    if tribe is None:
        return max(1, own)
    if settler_people(state, tribe):
        # Ne d'une civilisation qui a des villages, sans village a lui : il
        # n'a qu'a fonder le sien, il ne se divise plus en tribus.
        return max(1, own)
    civ = civ_of(state, tribe)
    free = civ_band_cap(state, civ) - civ_band_count(state, civ)
    return max(1, own + max(0, free))


def settler_people(state: GameState, tribe) -> bool:
    """Un peuple ne d'un autre (clan emancipe, secession), dont la
    civilisation a des villages, et qui n'a pas encore le sien."""
    if not tribe.origin or tribe.is_player:
        return False
    if civ_villages(state, civ_of(state, tribe)) <= 0:
        return False
    return not any(s.kind == "village" and s.tribe_id == tribe.id for s in state.sites.values())


def split_band(state: GameState, band_id: int) -> int | None:
    if not can_split(state, band_id):
        return None
    band = state.bands[band_id]
    moved = band.population // 2
    stock = band.stock * moved / band.population
    nid = new_band_id(state)
    state.bands[nid] = Band(
        nid,
        band.tribe_id,
        band.position,
        moved,
        stock,
        famine_in_period=band.famine_in_period,
    )
    population.split_wounded(band, state.bands[nid], moved, band.population)
    band.population -= moved
    band.stock -= stock
    # Ce que les systemes en font (les chefs du clan : systems.BAND_SPLIT).
    for path in systems.BAND_SPLIT:
        systems.fn(path)(state, band, state.bands[nid])
    _ai_caches_changed(state)
    if is_human(state, band.tribe_id):
        note(
            state,
            LogKind.SURVIE,
            f"La bande se scinde : {band.population} et {moved}.",
            to=band.tribe_id,
        )
    return nid


def _ai_caches_changed(state: GameState) -> None:
    if state.force_memo is not None:
        state.force_memo.clear()
    if state.band_grid is not None:
        state.band_grid = build_band_grid(state)


# Un groupe reuni n'est pas soude tout de suite (moral, pas de scission).
WELD_WEEKS = 4
WELD_MIN = 10


def welded_left(state: GameState, band: Band) -> int:
    return max(0, band.welded_until - state.tick_count)


def _absorb(state: GameState, keep: Band, gone: Band) -> None:
    if keep.kind == "armee" and gone.kind == "armee":
        # Deux troupes : une seule pile de compagnies (units.py).
        units.normalize(keep)
        for type_id, men, home in units.normalize(gone):
            units.add(keep, type_id, men, home)
        keep.population -= gone.population
        keep.raised = min(keep.raised, gone.raised)
    elif keep.kind != "armee" and gone.kind != "armee" and gone.population >= WELD_MIN:
        # Reunies pour un meme raid : elles savent pourquoi, pas de temps mort.
        if not (keep.intent_prey and keep.intent_prey == gone.intent_prey):
            keep.welded_until = max(keep.welded_until, state.tick_count + WELD_WEEKS)
    population.mix(keep, gone)
    keep.population += gone.population
    keep.stock = min(stock_max(keep, state), keep.stock + gone.stock)
    keep.famine_in_period = keep.famine_in_period or gone.famine_in_period
    keep.growth_acc += gone.growth_acc
    keep.famine_tick = max(keep.famine_tick, gone.famine_tick)
    # Ce que les systemes en font (les anciens : systems.BAND_MERGE).
    for path in systems.BAND_MERGE:
        systems.fn(path)(state, keep, gone)
    del state.bands[gone.id]
    _ai_caches_changed(state)
    for b in state.bands.values():
        if b.order.kind is OrderKind.MARCH_TO_BAND and b.order.target_band_id == gone.id:
            if b.id == keep.id:
                b.order = stay_order()
                b.path = []
            else:
                b.order = Order(kind=OrderKind.MARCH_TO_BAND, target_band_id=keep.id)


# Regrouper sans compter les cases : les bandes proches se reunissent tout de
# suite, celles un peu plus loin viennent a pied (resolve_joins).
MERGE_NEAR = 2
MERGE_CALL = 5


def merge_mates(state: GameState, band: Band, radius: int = MERGE_CALL) -> list:
    """Bandes de son peuple, du meme genre (clan / troupe), qui obeissent et
    sont a `radius` cases ou moins."""
    world = state.world
    return sorted(
        (
            b
            for b in state.bands.values()
            if b.id != band.id
            and b.tribe_id == band.tribe_id
            and b.population > 0
            and not b.retreating
            and not b.homebound
            and (b.kind == "armee") == (band.kind == "armee")
            and all(systems.fn(path)(state, b) for path in systems.MERGE_ALLOWED)
            and points.lieux(world, b, band) <= radius
        ),
        key=lambda b: (points.lieux(world, b, band), b.id),
    )


def merge_bands(state: GameState, band_id: int) -> int:
    """Reunir [F] : les bandes proches rejoignent celle-ci (son chef mene) ;
    un village accueille les bandes de sa case ou d'a cote. Rend le nombre
    de bandes reunies ou en route."""
    band = state.bands.get(band_id)
    if band is None or band.retreating or band.homebound:
        return 0
    mates = merge_mates(state, band)
    keep = band
    # Sur son village (ou juste a cote), c'est le village qui accueille.
    home = next((b for b in mates if b.village and points.lieux(state.world, b, band) <= 1), None)
    if home is not None and not band.village:
        keep = home
        mates = [b for b in mates if b is not home] + [band]
    elif not band.village:
        # Loin de la case, un village ne vient pas : on ne le compte pas.
        mates = [b for b in mates if not b.village]
    near = [m for m in mates if m.village == 0 and points.lieux(state.world, m, keep) <= MERGE_NEAR]
    if keep is not band and band not in near:
        near.append(band)
    far = [m for m in mates if m not in near and not m.village]
    names = [m.leader.name for m in near if m.leader is not None]
    for mate in near:
        _absorb(state, keep, mate)
    for mate in far:
        set_march_to_band(state, mate.id, keep.id)
    walking = [m for m in far if m.order.kind is OrderKind.MARCH_TO_BAND]
    if is_human(state, keep.tribe_id):
        if near:
            note(state, LogKind.SURVIE, merge_text(keep, names), to=keep.tribe_id)
        if walking:
            n = len(walking)
            note(state, LogKind.SURVIE, f"{n} bande{'s' if n > 1 else ''} proche{'s' if n > 1 else ''} vien{'nent' if n > 1 else 't'} vous rejoindre.", keep.position, to=keep.tribe_id)
    return len(near) + len(walking)


def merge_text(band: Band, names: list) -> str:
    lead = band.leader.name if band.leader is not None else "la bande"
    if band.kind == "armee":
        return f"Troupes réunies sous {lead} : {band.population} guerriers."
    if not names:
        return f"Bandes réunies : {band.population} personnes."
    who = ", ".join(names)
    return f"Bandes réunies sous {lead} : {band.population} personnes ; {who} rejoint les anciens du clan."


# Un clan se bat avec ses adultes valides, pas avec ses familles ; une
# troupe (villages.py) se bat tout entiere.
CLAN_SHARE = 0.4


def is_army(band: Band) -> bool:
    return band.kind == "armee"


def fighters(band: Band) -> float:
    """Ceux qui se battent : les hommes valides d'un clan (population.py),
    toute une troupe sauf ses blesses."""
    return population.men_force(band)
