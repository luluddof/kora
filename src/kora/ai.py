"""L'IA DES PEUPLES : ce que chaque bande, village et troupe d'un peuple
de l'IA decide (decide_ai, appele a la fin de chaque semaine par sim).

Chaque bande decide une semaine sur quatre, en decale selon son id
((tick_count + id) % 4 : un test d'IA choisit son tick et son id en
consequence). Pendant les decisions, rien ne bouge : grille de voisinage et
forces calculees une fois (state.band_grid, state.force_memo) et relations
gelees (diplo.frozen_relations). Les bandes du joueur lui obeissent, sauf un
clan indocile qui vit sa vie (sans raider).

Une bande nomade : fonder un village la ou c'est fertile (et pres des
rivieres), partir chercher une terre (un clan emancipe : find_new_land,
_settler, _go_settle_steps ; VILLAGE_SPACING), camper si elle est bien nourrie,
vider les caches, se regrouper, se scinder (AI_SPLIT_POP), chercher la
meilleure collecte (_pick_hex), raider (ai_war.py : jamais un combat perdu
d'avance). Un village (_village_ai) : batir au printemps sur le surplus
(batiments.ai_choice : ce qui loge, puis les niveaux d'AI_PLAN), jamais
sans marge de vivres (AI_FOOD_MARGIN :
villages.food_low, le creux avant la recolte), lever une troupe si une menace ou une proie est la
(AI_THREAT), appeler l'ost. Une troupe (_army_ai) : defendre, raider en
guerre, assieger (_besiege), ravager les champs d'un village qu'elle ne
peut pas prendre (_ravage, ravage.py), rentrer avant la faim
(ai_war.short_of_food). Un village dont on ravage les champs SORT s'il
battrait la troupe en terrain ouvert (AI_SORTIE_EDGE).
L'IA ne triche pas sur les stocks ni la nourriture ; elle voit toutes les
positions (pas de brouillard). Ses choix envers les autres peuples suivent
l'approche de son chef (approach.factor). N'importe pas pygame.
"""

import copy

from src.kora import points
from src.kora.ai_war import (
    AI_RAID_EDGE,
    advance_plans,
    force_at,
    fair_game,
    go_to_war,
    plan_raid,
    recheck_hunts,
    short_of_food,
    start_plan,
    unsafe_spots,
    wins,
)
from src.kora import annees, approach, chiefdom, chiefs, diplo, goods, influence, ost, places, ravage, siege, sites, situations, systems, villages
from src.kora.peoples import culture_of
from src.kora.battle import band_force, band_quality, defense_force
from src.kora.bands import (
    bands_near,
    bonus_of,
    build_band_grid,
    can_split,
    costs_of,
    forage_hexes,
    forecast_steps,
    is_shielded,
    set_goto,
    set_goto_steps,
    set_march_to_band,
    split_band,
)
from src.kora.gamestate import GameState
from src.kora.path import astar_steps
from src.kora.types import Band, OrderKind, Terrain, stay_order
from src.kora.world import MOVE_COST, SEASONS_BY_CODE, food_production
from src.kora import troupes
from src.kora import batiments
from src.kora import guerre

AI_SPLIT_POP = 30
AI_REFINE = 16
AI_SPLIT_AWAY = 6
# Rassasiee, une IA prestigieuse ne raide qu'une decision sur trois ou quatre.
AI_RAID_WHIM = 0.3
AI_CONTENT = 1.15


def _herd(band: Band, state: GameState) -> bool:
    tribe = state.tribes.get(band.tribe_id)
    return bool(tribe and tribe.troupeau)


def _stock_weeks(band: Band) -> float:
    return band.stock / max(1, band.population)


def _forage_total(state: GameState, band: Band) -> float:
    herd = _herd(band, state)
    know = bonus_of(state, band.tribe_id)
    return annees.wild(state, band.position) * sum(
        food_production(state.world, h, state.world.hex_season(h), herd=herd, bonus=know)
        for h in forage_hexes(state, band)
    )


def _local_yield(state: GameState, band: Band) -> float:
    hexes = forage_hexes(state, band)
    if not hexes:
        return 0.0
    herd = _herd(band, state)
    know = bonus_of(state, band.tribe_id)
    return annees.wild(state, band.position) * sum(
        food_production(state.world, h, state.world.hex_season(h), herd=herd, bonus=know)
        for h in hexes
    ) / len(hexes)


def _pick_hex(
    state: GameState,
    band: Band,
    radius: int,
    prefer=None,
    avoid=None,
    min_dist: int = 0,
):
    return systems.drive(_pick_hex_steps(state, band, radius, prefer, avoid, min_dist))


# Les cases regardees par morceau (_pick_hex_steps), les candidats affines.
PICK_PER_PIECE = 96
REFINE_PER_PIECE = 4


def _pick_hex_steps(
    state: GameState,
    band: Band,
    radius: int,
    prefer=None,
    avoid=None,
    min_dist: int = 0,
):
    """_pick_hex en morceaux (ai._decide_steps) : PICK_PER_PIECE cases
    regardees, puis REFINE_PER_PIECE candidats affines par morceau (jusqu'a
    24 ms d'une traite sur une partie de l'an 48) ; sa valeur est la case
    choisie. Le hasard est tire a la fin, comme d'une traite."""
    avoid = avoid or set()
    tribe = state.tribes.get(band.tribe_id)
    water_ok = bool(tribe and tribe.cabotage)
    herd = _herd(band, state)
    know = bonus_of(state, band.tribe_id)
    world = state.world
    terrains = world._terrains
    seasons = world._hex_season
    scored: list[tuple[float, object]] = []
    around, dists = world.hexes_and_distances(band.position, radius)
    # Ne pas finir sa marche a cote d'une bande plus forte : ce serait un
    # combat perdu d'avance (accrochage).
    danger = unsafe_spots(state, band, radius)
    foreign_villages = [
        s.hex
        for s in state.sites.values()
        if s.kind == "village" and s.tribe_id != band.tribe_id and points.lieux(world, s, band) <= radius + FOREIGN_VILLAGE_ROOM
    ]
    # Grand rayon : un hex sur deux (sur trois au-dela de 15) suffit,
    # l'affinage regarde les voisins.
    stride = 3 if radius > 15 else 2 if radius > 12 else 1
    for i in range(0, len(around), stride):
        if i and i % (PICK_PER_PIECE * stride) == 0:
            yield
        h = around[i]
        if h in avoid or h == band.position:
            continue
        row = h.r
        col = h.q + (row - (row & 1)) // 2
        terrain = terrains[row][col]
        if MOVE_COST.get(terrain) is None and not (
            water_ok and world.inshore_at(col, row)
        ):
            continue
        if min_dist and dists[i] < min_dist:
            continue
        if danger and any(world.distance(h, spot) <= 2 for spot in danger):
            continue
        if foreign_villages and any(world.distance(h, v) < FOREIGN_VILLAGE_ROOM for v in foreign_villages):
            # Au pied du village d'un autre peuple : ses champs, pas les notres.
            continue
        season = SEASONS_BY_CODE[seasons[row][col]]
        if prefer is not None and terrain not in prefer:
            val = food_production(world, h, season, herd=herd, bonus=know) - 0.01
        else:
            val = food_production(world, h, season, herd=herd, bonus=know)
            if prefer is not None and terrain in prefer:
                val += 0.5
        scored.append((val, h))
    if not scored:
        return None
    scored.sort(key=lambda it: it[0], reverse=True)
    # Affiner les meilleurs candidats avec la vraie collecte (rayon 2),
    # moins la part prise par les bandes deja proches.
    refined: list[tuple[float, object]] = []
    for n, (val, h) in enumerate(scored[:AI_REFINE]):
        if n % REFINE_PER_PIECE == 0:
            yield
        liking = val - food_production(
            state.world, h, state.world.hex_season(h), herd=herd, bonus=know
        )
        refined.append((_site_food(state, band, h, herd, know) + liking * 4 + _pays_bonus(state, band, h), h))
    refined.sort(key=lambda it: it[0], reverse=True)
    best = refined[0][0]
    pool = [h for val, h in refined[:6] if val >= best - 2.0]
    return state.rng.choice(pool)


# CAMPER POUR SON PAYS (influence.py) : a nourriture presque egale, une bande
# de l'IA prefere le bord de ses terres (ou un clan installe les etend, relie
# aux siens) et evite d'aller vivre chez un autre peuple.
AI_BORD = 1.5
AI_CHEZ_EUX = 3.0


def _pays_bonus(state: GameState, band: Band, h) -> float:
    here = influence.parts_au_point(state.world, points.center(h))
    mine = here.get(band.tribe_id, 0.0)
    if any(v > mine and v >= influence.ZONE_MIN for v in here.values()):
        return -AI_CHEZ_EUX
    return AI_BORD if influence.ZONE_MIN / 2 <= mine < influence.CORE_MIN else 0.0


def _site_food(state: GameState, band: Band, h, herd: bool, know=None) -> float:
    # L'annee de ce lieu (annees) : on quitte un pays maigre pour un pays
    # qui donne.
    food = annees.wild(state, h) * sum(
        food_production(state.world, x, state.world.hex_season(x), herd=herd, bonus=know)
        for x in state.world.hexes_in_radius(h, 2)
    )
    for other in bands_near(state, h, 4):
        if other.id == band.id:
            continue
        food -= other.population * 0.5
    return food


def _should_split(state: GameState, band: Band, weeks: float) -> bool:
    # Meme regle que le joueur (can_split), plus de la prudence :
    # bande grande, pas affamee, et pas juste avant l'hiver.
    if band.population < AI_SPLIT_POP or weeks < 2:
        return False
    if _settler(state, band):
        # Un clan parti fonder son peuple ne s'emiette pas avant d'avoir son
        # village (il faut 20 personnes pour le fonder).
        return False
    if sites.of_tribe(state, band.tribe_id, "village"):
        # Un peuple fixe : ses clans nomades ne se divisent plus ; ils
        # s'eloignent et fondent leur peuple (chiefs, independance).
        return False
    if state.clock.weeks_until_winter() < 10:
        return False
    return can_split(state, band.id)


# FUIR UNE MAUVAISE ANNEE (annees) : une bande nomade que son pays ne nourrit
# plus, et qui a moins de AI_FLEE_WEEKS semaines de vivres, part vers la region
# la plus proche ou l'annee est meilleure, a AI_FLEE_LOOK lieues au plus.
AI_FLEE_WEEKS = 8
AI_FLEE_LOOK = 48


def _flee_year_steps(state: GameState, band: Band, weeks: float):
    """Rend True si la bande est partie (en morceaux : la recherche du
    chemin)."""
    if weeks >= AI_FLEE_WEEKS or band.path or not annees.bad(state, band.position):
        return False
    if _forage_total(state, band) >= band.population * AI_CONTENT:
        return False
    found = annees.better(state, band.position, AI_FLEE_LOOK)
    if found is None:
        return False
    herd, know = _herd(band, state), bonus_of(state, band.tribe_id)
    world = state.world
    spots = [h for h in world.hexes_in_radius(found[0], 4)[::3] if MOVE_COST.get(world.terrain(h)) is not None]
    yield
    if not spots:
        return False
    goal = max(spots, key=lambda h: (_site_food(state, band, h, herd, know), h.q, h.r))
    yield
    yield from set_goto_steps(state, band.id, goal, max_nodes=3000, max_cost=2000)
    return bool(band.path)


def _camp_care(state: GameState, band: Band, weeks: float) -> bool:
    """Campements de l'IA : en poser un a l'automne la ou l'on mange bien,
    y revenir avant l'hiver, y laisser le surplus, y puiser en disette.
    Rend True si la bande a recu un ordre de marche."""
    know = bonus_of(state, band.tribe_id)
    if know.camps <= 0:
        return False
    here = sites.camp_at(state, band)
    # Un campement se leve quand on part : l'IA n'y laisse plus ses vivres,
    # elle y reprend ce qui reste.
    if here is not None and weeks < 3 and here.store >= 1:
        sites.withdraw(state, band.id)
    autumn = state.clock.weeks_until_winter() <= 10 and state.clock.week < 40
    mine = sites.of_tribe(state, band.tribe_id, "camp")
    if (
        here is None
        and autumn
        and len(mine) < know.camps
        and _forage_total(state, band) >= band.population * 0.9
        and all(points.lieux(state.world, s, band) > 12 for s in mine)
        and not sites.camp_block(state, band.id)
    ):
        sites.make_camp(state, band.id)
        return False
    if here is None and autumn and state.clock.weeks_until_winter() <= 6 and weeks < 8:
        near = [s for s in mine if points.lieux(state.world, s, band) <= 25]
        if near:
            goal = min(near, key=lambda s: points.lieux(state.world, s, band))
            set_goto(state, band.id, goal.hex, max_nodes=400, max_cost=800)
            return bool(band.path)
    return False


# L'ordre des chantiers d'un village IA : batiments.ai_choice (AI_PLAN).
AI_ARMY_WHIM = 0.15
AI_ARMY_POP = 60
# Un voisin menacant : une bande sans pacte au moins aussi forte que la
# moitie des combattants du village (sans ses murs).
AI_THREAT = 0.5
AI_THREAT_RANGE = 8
AI_ARMY_REACH = 16
# En guerre declaree, la troupe va chercher l'ennemi plus loin.
AI_WAR_REACH = 28
AI_WAR_RAID_WEEKS = 9
AI_BUILD_RESERVE = 12
AI_HOUSE_RESERVE = 4
# La marge (semaines de vivres a la prochaine recolte) qu'un village IA veut
# garder avant de batir ou de lever une troupe de son plein gre.
AI_FOOD_MARGIN = 4.0


def _threat(state: GameState, band: Band, radius: int):
    """Bande etrangere sans pacte la plus forte a `radius` cases."""
    worst, worst_f = None, 0.0
    for foe in bands_near(state, band.position, radius):
        if foe.tribe_id == band.tribe_id or guerre.at_peace(state, foe.tribe_id, band.tribe_id):
            continue
        if is_shielded(state, foe):
            continue
        f = band_force(state, foe)
        if f > worst_f:
            worst, worst_f = foe, f
    return worst, worst_f


# Un peuple qui sait semer et n'a pas encore de village (souvent un clan
# emancipe) s'installe des 20 personnes, sur une terre correcte.
AI_SETTLE_POP = 20
# Pas de village IA a moins de 10 cases d'un autre village ; une bande IA ne
# campe pas a moins de 4 cases du village d'un autre peuple.
VILLAGE_SPACING = 10
FOREIGN_VILLAGE_ROOM = 4
NEW_LAND_RADIUS = 30
# Pays plein : on cherche plus loin, puis on accepte d'etre plus pres des
# autres (jamais au pied d'un village) ; un peuple sans village depuis
# SETTLE_PATIENCE_YEARS ans se contente de CROWDED_SPACING.
NEW_LAND_FAR = 50
# Colons d'un village : une terre a fonder a COLONY_RADIUS cases au plus.
COLONY_RADIUS = 24
CROWDED_SPACING = 6
SETTLE_PATIENCE_YEARS = 1


def _villages_near(state: GameState, h, radius: int, other_than: int = 0) -> bool:
    for site in state.sites.values():
        if site.kind == "village" and site.tribe_id != other_than and points.lieux(state.world, site, h) < radius:
            return True
    return False


def _any_village_near(state: GameState, h, radius: int) -> bool:
    return any(site.kind == "village" and points.lieux(state.world, site, h) < radius for site in state.sites.values())


def find_new_land(state: GameState, band: Band):
    """Une terre ou fonder un village, loin de tout village (pour un clan qui
    part). Pays plein : on cherche plus loin, puis on se contente de moins
    de place (jamais au pied d'un village : CROWDED_SPACING)."""
    # La reponse ne depend que du POINT de la bande (_new_land mesure de
    # lui), du defrichage et de l'irrigation de son peuple (la fertilite) et
    # des villages du monde : un clan qui campe et redemande chaque mois
    # (pays plein) ne refait pas la recherche (memo de la carte, vide quand
    # un village nait ou disparait). Revue du 2026-11-27 : la cle n'avait
    # ni le point ni l'irrigation, la reponse dependait de qui demandait le
    # premier.
    return systems.drive(find_new_land_steps(state, band))


def find_new_land_steps(state: GameState, band: Band):
    """find_new_land en morceaux (l'IA : head_for_new_land_steps) : un
    morceau par paquet de cases examinees (_new_land_steps)."""
    world = state.world
    memo = getattr(world, "_lands", None)
    if memo is None:
        memo = world._lands = {}
    homes = tuple(sorted(world._index(v) for v in _village_hexes(state)))
    known = memo.get("new_land")
    if known is None or known[0] != homes:
        known = memo["new_land"] = (homes, {})
    tribe = state.tribes.get(band.tribe_id)
    key = (
        points.point_of(world, band),
        bool(bonus_of(state, band.tribe_id).clearing),
        bool(tribe and "irrigation" in tribe.knowledge),
    )
    if key in known[1]:
        return known[1][key]
    found = None
    for radius, step, spacing in (
        (NEW_LAND_RADIUS, 3, VILLAGE_SPACING + 2),
        (NEW_LAND_FAR, 6, VILLAGE_SPACING),
        (NEW_LAND_RADIUS, 3, CROWDED_SPACING),
    ):
        spot = yield from _new_land_steps(state, band, radius, spacing, step)
        if spot is not None:
            found = spot
            break
    known[1][key] = found
    return found


FOUND_GOOD = 0.6
FOUND_GOOD_HEXES = 2


def _good_count(state: GameState, tribe_id: int, h) -> int:
    """Bonnes terres (fertilite 0,6) a portee d'un village fonde ici. Ne
    depend que de la carte, du defrichage et de l'irrigation (ce que lit
    villages.fertility ; revue du 2026-11-27 : sans l'irrigation dans la cle,
    la reponse dependait du peuple qui avait demande le premier) :
    memorise."""
    world = state.world
    clearing = bool(bonus_of(state, tribe_id).clearing)
    tribe = state.tribes.get(tribe_id)
    irrigated = bool(tribe and "irrigation" in tribe.knowledge)
    memo = getattr(world, "_lands", None)
    if memo is None:
        memo = world._lands = {}
    key = ("good", world._index(h), clearing, irrigated)
    hit = memo.get(key)
    if hit is None:
        if MOVE_COST.get(world.terrain(h)) is None or villages.fertility(state, tribe_id, h) <= FOUND_GOOD:
            # On fonde sur une bonne terre : le centre d'abord (le plus souvent,
            # un seul calcul suffit a ecarter la case).
            hit = 0
        else:
            hit = sum(1 for x in world.hexes_in_radius(h, villages.FIELD_RADIUS) if villages.fertility(state, tribe_id, x) > FOUND_GOOD)
        memo[key] = hit
    return hit


def _village_hexes(state: GameState) -> list:
    return [site.hex for site in state.sites.values() if site.kind == "village"]


def good_land(state: GameState, tribe_id: int, h, spacing: int, homes: list | None = None) -> int:
    """Nombre de bonnes terres (fertilite 0,6) a portee d'un village fonde
    ici, 0 si l'on ne peut pas s'y fixer (village trop pres, trop peu de
    bonnes terres) : les memes regles que la fondation."""
    good = _good_count(state, tribe_id, h)
    if good < FOUND_GOOD_HEXES:
        return 0
    world = state.world
    homes = _village_hexes(state) if homes is None else homes
    if any(world.distance(v, h) < spacing for v in homes):
        return 0
    return good


# Les cases examinees par morceau (_new_land_steps).
LAND_PER_PIECE = 8


def _new_land(state: GameState, band: Band, radius: int, spacing: int, step: int = 3):
    return systems.drive(_new_land_steps(state, band, radius, spacing, step))


def _new_land_steps(state: GameState, band: Band, radius: int, spacing: int, step: int = 3):
    world = state.world
    # Un village plus loin que radius + spacing ne gene aucune case du disque.
    reach = radius + spacing
    homes = [v for v in _village_hexes(state) if points.lieux(world, v, band) < reach]
    best, best_v = None, -1.0
    for n, h in enumerate(world.hexes_in_radius(band.position, radius)[::step]):
        if n % LAND_PER_PIECE == LAND_PER_PIECE - 1:
            yield
        good = good_land(state, band.tribe_id, h, spacing, homes)
        if not good:
            continue
        v = good - 0.05 * points.lieux(world, band, h)
        if v > best_v:
            best, best_v = h, v
    return best


def _settler(state: GameState, band: Band) -> bool:
    """Un peuple ne d'un autre (clan emancipe, secession) qui sait semer et
    n'a pas encore de village : il n'a qu'une idee, fonder le sien."""
    tribe = state.tribes.get(band.tribe_id)
    if tribe is None or tribe.is_player or not tribe.origin or band.village or band.kind == "armee":
        return False
    if bonus_of(state, band.tribe_id).villages <= 0:
        return False
    return not sites.of_tribe(state, band.tribe_id, "village")


def settle_spacing(state: GameState, tribe) -> int:
    """Place qu'un peuple sans village demande : large la premiere annee,
    puis il se contente de CROWDED_SPACING."""
    return VILLAGE_SPACING if state.clock.year - tribe.founded < SETTLE_PATIENCE_YEARS else CROWDED_SPACING


def _go_settle_steps(state: GameState, band: Band, weeks: float):
    """Le clan parti va a sa terre, y campe et y attend la belle saison
    pour fonder son village (_try_found_village). Affame, il va d'abord
    manger. Rend True s'il suit ce plan. En morceaux (la recherche du
    chemin : head_for_new_land_steps)."""
    if not _settler(state, band) or weeks < 1.5:
        return False
    if band.path:
        return True
    tribe = state.tribes[band.tribe_id]
    if good_land(state, band.tribe_id, band.position, settle_spacing(state, tribe)):
        if sites.own_site_at(state, band) is None and not sites.camp_block(state, band.id):
            sites.make_camp(state, band.id)
        return True
    yield from head_for_new_land_steps(state, band)
    return bool(band.path)


def head_for_new_land(state: GameState, band: Band) -> None:
    systems.drive(head_for_new_land_steps(state, band))


def head_for_new_land_steps(state: GameState, band: Band):
    """head_for_new_land en morceaux : la terre (une recherche courte), puis
    le chemin (jusqu'a 6 000 lieux : path.astar_steps)."""
    spot = yield from find_new_land_steps(state, band)
    if spot is not None:
        yield
        # Une terre a 20-40 cases demande plus de 1 200 noeuds de recherche :
        # avec ce plafond le chemin echouait toujours et le clan errait des
        # annees sans jamais fonder (sa partie, an 48 : 6 clans bloques).
        yield from set_goto_steps(state, band.id, spot, max_nodes=6000, max_cost=3000)


def _settle_ai(state: GameState, band: Band) -> bool:
    """Un peuple qui sait semer et n'a pas encore de village (un clan parti,
    un petit peuple) : il campe sur une bonne terre pour s'y fixer."""
    know = bonus_of(state, band.tribe_id)
    if know.villages <= 0 or know.camps <= 0 or band.population < AI_SETTLE_POP:
        return False
    if sites.of_tribe(state, band.tribe_id, "village"):
        return False
    if state.world.hex_season(band.position).value not in ("printemps", "ete"):
        return False
    if sites.own_site_at(state, band) is not None:
        return False
    tribe = state.tribes[band.tribe_id]
    # Un peuple ne d'un autre, sans village depuis un an : moins exigeant.
    spacing = settle_spacing(state, tribe) if tribe.origin else VILLAGE_SPACING
    if band.path or _any_village_near(state, band.position, spacing):
        # En route vers sa terre, ou trop pres d'un village : pas ici.
        return False
    good = sum(1 for h in state.world.hexes_in_radius(band.position, villages.FIELD_RADIUS) if villages.fertility(state, band.tribe_id, h) > 0.6)
    if good < 2 or sites.camp_block(state, band.id):
        return False
    return sites.make_camp(state, band.id) is not None


def _village_ai(state: GameState, band: Band, weeks: float) -> None:
    """Un village IA : batit (palissade d'abord), leve une troupe s'il est
    menace ou s'il voit une proie, envoie des colons quand il deborde."""
    site = places.site_of(state, band)
    if site is not None:
        goods.ai_crafts(state, site, band, weeks)
    # L'intendant : de quoi tenir jusqu'a la recolte, au creux de l'hiver
    # compris (villages.food_low). Sans la marge, ni chantier ni troupe levee
    # de son plein gre ; se defendre d'une menace, toujours.
    margin = villages.food_low(state, site, band)[1] if site is not None else 0.0
    safe = margin >= AI_FOOD_MARGIN
    warm = state.world.hex_season(band.position).value in ("printemps", "ete")
    # Entasse, un village loge ses gens des que le grenier tient jusqu'a la
    # recolte (une hutte coute peu), et les met en file pendant un autre chantier.
    crowded = site is not None and band.population > batiments.housing(site)
    house_only = crowded and not safe and margin >= 0
    if site is not None and warm and (safe or house_only) and (places.works(site) is None or (crowded and not site.data.queue)):
        # On batit au printemps et en ete, sur le surplus : pas avec les
        # vivres de l'hiver.
        # Pendant les grands travaux, le monument passe d'abord.
        # Ce qui loge d'abord, puis les niveaux dans l'ordre (batiments.ai_choice).
        pop = max(1, band.population)
        choices = batiments.ai_choice(state, site, band)
        if places.works(site) is not None or house_only:
            choices = [b for b in choices if b in ("huttes", "maisons")]
        for bid in choices:
            # Loger les siens passe avant : une petite reserve suffit.
            reserve = AI_HOUSE_RESERVE if bid in ("huttes", "maisons") else AI_BUILD_RESERVE
            if weeks < reserve + batiments.build_cost(state, site, bid) / pop:
                continue
            if not batiments.build_block(state, band.id, bid):
                batiments.build(state, band.id, bid)
                break
    if site is not None and (site.data.ravage or site.data.siege) and weeks >= 1:
        # On ravage ses champs, on l'assiege : il sort s'il battrait la
        # troupe en terrain ouvert, sans ses murs (ravage.py).
        foes = ravage.foes_at(state, site)
        if foes and ravage.sortie_force(state, band) >= AI_SORTIE_EDGE * sum(defense_force(state, f, band.tribe_id) for f in foes):
            ravage.sortie(state, band)
    if site is not None and not troupes.army_block(state, band.id):
        foe, foe_f = _threat(state, band, AI_THREAT_RANGE)
        raise_it = foe is not None and foe_f >= AI_THREAT * band_force(state, band)
        with_ost = False
        if not raise_it and weeks >= 6 and margin >= 0 and guerre.wars_of(state, band.tribe_id):
            # En guerre declaree : une troupe contre un ennemi a portee qu'on
            # peut battre ; pour assieger un village (si l'on sait), en masse.
            # Seul, ou avec l'ost de ses tributaires.
            besieger = bonus_of(state, band.tribe_id).siege
            for prey in bands_near(state, band.position, AI_WAR_REACH):
                if guerre.declared_war(state, band.tribe_id, prey.tribe_id) and not is_shielded(state, prey):
                    size = "masse" if besieger and prey.village else "troupe"
                    if _could_take(state, band, prey, size):
                        raise_it = size
                        break
                    if _could_take(state, band, prey, size, with_ost=True):
                        raise_it, with_ost = size, True
                        break
            if not raise_it:
                # Aucun village a prendre : on ravage les champs de celui dont
                # on battrait la sortie (ravage.py), en masse, avec l'ost.
                for prey in bands_near(state, band.position, AI_RAVAGE_REACH):
                    if not prey.village or is_shielded(state, prey) or not guerre.declared_war(state, band.tribe_id, prey.tribe_id):
                        continue
                    how = _would_ravage(state, band, prey)
                    if how:
                        raise_it, with_ost = "masse", how == "ost"
                        break
        # Une mauvaise annee (annees), pas de troupe de son plein gre : les
        # bras et les vivres restent au village.
        if not raise_it and weeks >= 8 and safe and not annees.bad(state, band.position) and band.population >= AI_ARMY_POP and state.rng.random() < AI_ARMY_WHIM * approach.factor(state, band.tribe_id, "army"):
            tribe = state.tribes[band.tribe_id]
            culture = culture_of(tribe)
            if tribe.prestige >= culture.raid_prestige - 10:
                # Un village a assieger (si l'on sait) : on leve en masse.
                besieger = bonus_of(state, band.tribe_id).siege
                for prey in bands_near(state, band.position, AI_ARMY_REACH):
                    if fair_game(state, band, prey, hungry=False) and not is_shielded(state, prey):
                        size = "masse" if besieger and prey.village else "troupe"
                        if _could_take(state, band, prey, size):
                            raise_it = size
                            break
                        if _could_take(state, band, prey, size, with_ost=True):
                            raise_it, with_ost = size, True
                            break
        if raise_it:
            # La milice du village part telle qu'elle est (troupes.militia).
            share = troupes.LEVY_SHARE["masse" if raise_it == "masse" else "troupe"]
            if troupes.army_block(state, band.id, share):
                share = troupes.LEVY_SHARE["troupe"]
            army = troupes.raise_army(state, band.id, share)
            if army is not None and with_ost:
                _call_ost(state, army)
    season = state.world.hex_season(band.position)
    if band.population >= 90 and weeks >= 8 and season.value in ("printemps", "ete") and can_split(state, band.id):
        # Des colons, seulement pour fonder un autre village du peuple (s'il
        # en a le droit), sur une terre ou ils le pourront : pas des clans
        # qui erreraient.
        allowed = bonus_of(state, band.tribe_id).villages
        if len(sites.of_tribe(state, band.tribe_id, "village")) < allowed:
            homes = _village_hexes(state)
            spot = None
            best = -1.0
            for h in state.world.hexes_in_radius(band.position, COLONY_RADIUS)[::2]:
                if points.lieux(state.world, h, band) < VILLAGE_SPACING:
                    continue
                good = good_land(state, band.tribe_id, h, VILLAGE_SPACING, homes)
                v = good - 0.1 * points.lieux(state.world, h, band)
                if good and v > best:
                    spot, best = h, v
            if spot is not None:
                nid = split_band(state, band.id)
                if nid is not None:
                    set_goto(state, nid, spot, max_nodes=800, max_cost=1500)


def _try_found_village(state: GameState, band: Band) -> bool:
    """Une bande IA sur son campement, au printemps ou en ete, sur une
    bonne terre : elle s'installe."""
    first = not sites.of_tribe(state, band.tribe_id, "village")
    if bonus_of(state, band.tribe_id).villages <= 0 or band.population < (AI_SETTLE_POP if first else 25):
        return False
    if state.world.hex_season(band.position).value not in ("printemps", "ete"):
        return False
    if villages.found_block(state, band.id):
        return False
    tribe = state.tribes[band.tribe_id]
    # Un peuple ne d'un autre, toujours sans village : moins exigeant passe
    # la premiere annee (le pays se remplit de villages).
    spacing = settle_spacing(state, tribe) if first and tribe.origin else VILLAGE_SPACING
    if _any_village_near(state, band.position, spacing):
        return False
    here = sites.own_site_at(state, band)
    # Memes regles pour tous les villages (colons compris) : ils visent une
    # terre qui les remplit (good_land).
    good = sum(1 for h in state.world.hexes_in_radius(here.hex, villages.FIELD_RADIUS) if villages.fertility(state, band.tribe_id, h) > FOUND_GOOD)
    if good < FOUND_GOOD_HEXES:
        return False
    return villages.found(state, band.id, oath=villages.ai_oath(state, band.tribe_id)) is not None


def _army_ai(state: GameState, band: Band, weeks: float) -> None:
    """Une troupe IA : defendre son village, raider une proie qu'elle bat,
    sinon rentrer et redevenir villageois."""
    if band.path or band.homebound:
        return
    if ost.coming(state, band):
        # L'ost est en route : on l'attend.
        return
    home = troupes.home_of(state, band)
    if home is None:
        return
    village = places.band_of(state, home)
    at_home = points.lieux(state.world, home, band) <= troupes.ARMY_HOME
    foe, foe_f = _threat(state, village, AI_THREAT_RANGE) if village is not None else (None, 0.0)
    # Elle ne quitte sa campagne que pour une vraie menace sur son village
    # (AI_THREAT, comme pour lever).
    grave = foe is not None and village is not None and foe_f >= AI_THREAT * band_force(state, village)
    if grave and not at_home and points.lieux(state.world, home, band) > AI_THREAT_RANGE:
        # Une troupe qui ravage rend coup pour coup : elle ne rentre que si
        # elle battrait ceux qui menacent son village.
        if not band.ravage or wins(state, [band], foe, edge=AI_SORTIE_EDGE):
            ravage.stop(band)
            band.raid_route = ""
            set_goto(state, band.id, home.hex, max_nodes=500, max_cost=1000)
            return
    if band.raid_route:
        # Postee sur une route de commerce (la decision "piller_routes") :
        # elle y reste ; decisions._route_raiders la rappelle quand la faim
        # est passee ou que la route n'est plus (avant, elle etait renvoyee
        # au village des son arrivee : 17 pillages pour 37 decisions).
        return
    culture = culture_of(state.tribes[band.tribe_id])
    reach_weeks = max(6, culture.raid_weeks)
    if guerre.wars_of(state, band.tribe_id):
        reach_weeks = max(reach_weeks, AI_WAR_RAID_WEEKS)
    # Qui sait assieger s'occupe d'abord du village qu'il peut prendre
    # (c'est pour lui qu'on l'a levee) : siege, puis assaut.
    if _besiege(state, band, weeks):
        return
    if at_home and grave and foe.kind == "armee" and (home.data.ravage or home.data.siege):
        # On ravage les champs de son village, on l'assiege : elle sort si
        # elle battrait cette troupe dehors ; sinon elle garde les murs.
        if wins(state, [band], foe, edge=AI_SORTIE_EDGE):
            set_march_to_band(state, band.id, foe.id)
        return
    # Sinon, elle ravage les champs d'un village ennemi (ravage.py) ; pas
    # quand son propre village est menace (elle le garde).
    if not (at_home and grave) and _ravage(state, band, weeks):
        return
    plan = plan_raid(state, band, reach_weeks, hungry=weeks < 3)
    if plan is not None:
        # Seule, ou avec une troupe soeur, ou avec l'ost de ses tributaires.
        start_plan(state, band, plan)
        return
    if at_home and foe is not None:
        return
    # Rien a faire : la troupe est dissoute, ses hommes rentrent (a pied).
    troupes.dissolve(state, band.id)


# Le siege (siege.py) : une troupe en guerre qui sait assieger va devant un
# village ennemi a AI_SIEGE_REACH cases qu'elle prendrait une fois sa
# defense usee, et l'investit tant qu'elle a des vivres.
AI_SIEGE_REACH = 14
AI_SIEGE_FOOD_WEEKS = 3
AI_SIEGE_EDGE = 1.0


def _edge(state: GameState, band: Band, prey: Band) -> float:
    """La marge voulue : un siege affame aussi le village (ce que la force
    estimee ne compte pas) : AI_SIEGE_EDGE suffit."""
    if prey.village and bonus_of(state, band.tribe_id).siege:
        return AI_SIEGE_EDGE
    return AI_RAID_EDGE


def _sieged_defense(state: GameState, band: Band, prey: Band) -> float:
    """La defense de la proie ; un village, une fois assiege si ce peuple
    sait assieger (siege.py : la defense usee jusqu'au plancher)."""
    theirs = defense_force(state, prey, band.tribe_id)
    tribe = state.tribes.get(band.tribe_id)
    if not prey.village or tribe is None or not bonus_of(state, band.tribe_id).siege:
        return theirs
    site = places.site_of(state, prey)
    weeks = getattr(site.data, "siege", 0) if site is not None else 0
    now = siege.erosion(weeks) if weeks else 1.0
    return theirs / now * siege.erosion(10**6)


def _ost_villages(state: GameState, band: Band) -> list:
    """Les villages des tributaires a portee d'ost (ost.OST_RANGE) qui
    peuvent lever une troupe : ils viendraient a l'appel du suzerain."""
    vassals = set(chiefdom.descendants(state, band.tribe_id))
    if not vassals:
        return []
    out = []
    for site in sorted(state.sites.values(), key=lambda s: s.id):
        if site.kind != "village" or site.tribe_id not in vassals:
            continue
        if points.lieux(state.world, site, band) > ost.OST_RANGE:
            continue
        home = places.band_of(state, site)
        if home is not None and not troupes.army_block(state, home.id):
            out.append(home)
    return out


def _could_take(state: GameState, band: Band, prey: Band, size: str, with_ost: bool = False) -> bool:
    """Une levee de ce village (et l'ost de ses tributaires) battrait-elle
    cette proie ?"""
    est = troupes.levy_size(band, troupes.LEVY_SHARE[size], state) * band_quality(state, band)
    if with_ost:
        for v in _ost_villages(state, band):
            est += troupes.levy_size(v, troupes.LEVY_SHARE["troupe"], state) * band_quality(state, v)
    return est > _edge(state, band, prey) * _sieged_defense(state, band, prey)


def _call_ost(state: GameState, army: Band) -> None:
    """Le suzerain leve l'ost : chaque village tributaire a portee leve une
    troupe, qui vient se fondre dans la sienne (ost.py)."""
    for v in _ost_villages(state, army):
        troupes.raise_army(state, v.id, troupes.LEVY_SHARE["troupe"])
    ost.call(state, army.id)


def _besiege(state: GameState, band: Band, weeks: float) -> bool:
    if not siege.can_besiege(state, band) or weeks < AI_SIEGE_FOOD_WEEKS:
        return False
    # Tenir un siege : des vivres pour rester, puis rentrer (ai_war).
    if short_of_food(state, band) or weeks < troupes.weeks_home(state, band) + AI_SIEGE_FOOD_WEEKS:
        return False
    best, best_d = None, None
    for prey in bands_near(state, band.position, AI_SIEGE_REACH):
        if not prey.village or is_shielded(state, prey):
            continue
        if not siege.at_war(state, band.tribe_id, prey.tribe_id) and not fair_game(state, band, prey, hungry=False):
            continue
        # Pris une fois sa defense usee ? (sinon, rien a attendre devant)
        if force_at(state, [band], prey.position) < _edge(state, band, prey) * _sieged_defense(state, band, prey):
            continue
        d = points.lieux(state.world, band, prey)
        if best is None or d < best_d or (d == best_d and prey.id < best.id):
            best, best_d = prey, d
    if best is None:
        return False
    # Entre peuples qui ont la diplomatie : la guerre est declaree d'abord.
    go_to_war(state, band, best)
    if best_d <= siege.SIEGE_RANGE:
        # Devant le village : l'assaut des que sa defense usee le permet,
        # sinon on tient le siege.
        if force_at(state, [band], best.position) >= _edge(state, band, best) * defense_force(state, best, band.tribe_id):
            set_march_to_band(state, band.id, best.id)
            return True
        band.order = stay_order()
        band.path = []
        return True
    spot = next(
        (h for h in sorted(state.world.neighbors(best.position), key=lambda h: (points.lieux(state.world, h, band), h.q, h.r)) if state.world.passable(h)),
        None,
    )
    if spot is None:
        return False
    set_goto(state, band.id, spot, max_nodes=600, max_cost=1500)
    return bool(band.path)


# LE RAVAGE (ravage.py) : une troupe en guerre qui ne peut pas prendre un
# village se poste dans ses champs si elle y battrait sa sortie
# (AI_RAVAGE_EDGE) ; elle y reste tant qu'il y a quelque chose a ravager,
# que ses vivres tiennent et qu'aucune troupe plus forte (AI_RAVAGE_HOLD)
# n'arrive ; un village sort contre une troupe qu'il battrait dehors
# (AI_SORTIE_EDGE).
AI_RAVAGE_EDGE = 0.9
# Un village a ravager : a AI_RAVAGE_REACH cases au plus (le village qui
# leve et la troupe qui cherche regardent aussi loin l'un que l'autre).
AI_RAVAGE_REACH = 20
AI_RAVAGE_HOLD = 1.15
AI_SORTIE_EDGE = 1.0
AI_RAVAGE_WATCH = 4


def _would_ravage(state: GameState, band: Band, prey: Band) -> str:
    """Ce village leverait-il pour ravager les champs de `prey` ? "seul",
    "ost" (avec ses tributaires) ou ""."""
    site = places.site_of(state, prey)
    if site is None or not ravage.worth(state, site):
        return ""
    theirs = AI_RAVAGE_EDGE * max(1.0, ravage.sortie_force(state, prey))
    mine = ravage.field_force(state, band)
    if mine >= theirs:
        return "seul"
    for v in _ost_villages(state, band):
        mine += troupes.levy_size(v, troupes.LEVY_SHARE["troupe"], state) * band_quality(state, v)
    return "ost" if mine >= theirs else ""


def _ravage_foe(state: GameState, band: Band, prey: Band) -> bool:
    """Peut-on ravager ce village : la guerre declaree, ou (sans la
    diplomatie) un peuple qu'on raiderait."""
    a, b = band.tribe_id, prey.tribe_id
    if guerre.declared_war(state, a, b):
        return True
    return not guerre.needs_declaration(state, a, b) and fair_game(state, band, prey, hungry=False)


def _ravage(state: GameState, band: Band, weeks: float) -> bool:
    site = state.sites.get(band.ravage) if band.ravage else None
    if site is not None:
        # Elle ravage deja : tenir, ou partir.
        prey = places.band_of(state, site)
        tired = state.tick_count - band.raised > troupes.ARMY_TERM
        foe, foe_f = _threat(state, band, AI_RAVAGE_WATCH)
        stronger = foe is not None and foe.kind == "armee" and foe_f > AI_RAVAGE_HOLD * band_force(state, band)
        if prey is None or tired or stronger or weeks < 1 or short_of_food(state, band) or not ravage.worth(state, site):
            ravage.stop(band)
            return False
        return True
    best, best_d = None, None
    for prey in bands_near(state, band.position, AI_RAVAGE_REACH):
        if not prey.village or is_shielded(state, prey) or not _ravage_foe(state, band, prey):
            continue
        psite = places.site_of(state, prey)
        if psite is None or not ravage.worth(state, psite) or not ravage.dares(state, band, prey, AI_RAVAGE_EDGE):
            continue
        if short_of_food(state, band, prey.position):
            continue
        d = points.lieux(state.world, band, prey)
        if best is None or d < best_d or (d == best_d and prey.id < best.id):
            best, best_d = prey, d
    if best is None:
        return False
    go_to_war(state, band, best)
    # L'ordre est donne : le ravage commence a l'arrivee (ravage.weekly).
    return ravage.send(state, band, places.site_of(state, best), max_nodes=1200, max_cost=2500)


AI_CACHE_SEEK = 8


def _seek_cache(state: GameState, band: Band, weeks: float) -> bool:
    """Une cache d'un peuple sans pacte, a portee : on va la vider."""
    if weeks >= 16:
        return False
    best, best_d = None, AI_CACHE_SEEK + 1
    for site in state.sites.values():
        if site.kind != "cache" or site.tribe_id == band.tribe_id or site.store < 20:
            continue
        if guerre.at_peace(state, site.tribe_id, band.tribe_id) or guerre.may_start(state, band.tribe_id, site.tribe_id):
            continue
        d = points.lieux(state.world, site, band)
        if d < best_d or (d == best_d and best is not None and site.id < best.id):
            best, best_d = site, d
    if best is None or best.hex == band.position:
        return False
    set_goto(state, band.id, best.hex, max_nodes=400, max_cost=800)
    return bool(band.path)


def _regroup(state: GameState, band: Band, weeks: float) -> bool:
    """Un clan qui se detache (mais obeit encore) revient vers le chef."""
    return systems.drive(_regroup_steps(state, band, weeks))


def _regroup_steps(state: GameState, band: Band, weeks: float):
    """_regroup en morceaux (le chemin : bands.set_goto_steps)."""
    if weeks < 3 or chiefs.is_chief_band(state, band) or not chiefs.obeys(state, band):
        return False
    if band.loyalty >= 55:
        return False
    heart = chiefs.chief_band(state, band.tribe_id)
    if heart is None or points.lieux(state.world, heart, band) <= 6:
        return False
    yield from set_goto_steps(state, band.id, heart.position, max_nodes=500, max_cost=900)
    return bool(band.path)


def _unruly_steps(state: GameState, band: Band):
    """UN CLAN DU JOUEUR QUI N'OBEIT PLUS VIT SA VIE, IL NE MARCHE PAS VERS LA
    FAIM (2026-12-21, le deuxieme testeur : il quittait seul une vallee qui
    donnait 56 vivres pour 47 personnes, en plein hiver, pour un desert a 8).
    Il errait comme une petite bande de l'IA : vers la terre qui donne le plus
    AUJOURD'HUI, ou au hasard d'un meilleur sol, sans regarder l'hiver. La regle
    de ses soeurs (le plan d'hiver des bandes du joueur, situations) : la
    prevision (bands.forecast) ; il reste la ou il passe l'hiver ; sinon la
    terre la plus proche ou il le passerait ; aucune : le moindre mal, partir
    seulement s'il y meurt moins de monde qu'en restant."""
    if band.path and band.order.kind is OrderKind.MARCH_TO_BAND:
        return
    prov = yield from forecast_steps(state, band)
    if situations._passes(prov):
        if not band.path:
            band.order = stay_order()
        return
    here = band
    if band.path:
        # Sa marche le menait vers la faim : et s'il s'arretait ici ?
        here = copy.copy(band)
        here.path, here.aim_u, here.aim_v = [], -1, -1
        yield
        prov = yield from forecast_steps(state, here)
    if not situations._passes(prov):
        yield
        found = yield from situations._land_search_steps(state, here, prov)
        goal = found["hex"] if found is not None else None
        if goal is None:
            goal = yield from _pick_hex_steps(state, band, 24, culture_of(state.tribes[band.tribe_id]).prefer)
            if goal is not None:
                # La prevision de la marche elle-meme : jamais pour pire.
                spot = copy.copy(here)
                spot.path = (yield from astar_steps(
                    state.world, band.position, goal, max_cost=800, max_nodes=400, water_ok=bool(state.tribes[band.tribe_id].cabotage),
                    costs=costs_of(state, band.tribe_id),
                )) or []
                yield
                if not spot.path or (yield from forecast_steps(state, spot))["dead"] >= prov["dead"]:
                    goal = None
        if goal is not None:
            yield
            if (yield from set_goto_steps(state, band.id, goal)):
                return
    band.path = []
    band.order = stay_order()


def decide_ai(state: GameState) -> None:
    systems.drive(decide_ai_steps(state))


def decide_ai_steps(state: GameState):
    """decide_ai en morceaux : une bande a la fois (sim.TickRunner dessine
    entre deux). Les caches de la phase (band_grid, force_memo, rel_memo)
    vivent sur la partie jusqu'a la fin ; TickRunner les cache a l'ecran
    entre deux morceaux (sim.PHASE_MEMOS)."""
    # Pendant les decisions, les bandes ne bougent pas : grille de voisinage
    # et forces calculees une fois (voir bands.bands_near, battle.side_force).
    state.band_grid = build_band_grid(state)
    state.force_memo = {}
    try:
        with diplo.frozen_relations(state):
            yield from _decide_steps(state)
    finally:
        state.band_grid = None
        state.force_memo = None


def _decide_steps(state: GameState):
    # Chaque semaine, pour toutes les bandes : raids en cours et ralliements.
    recheck_hunts(state)
    advance_plans(state)
    for band in list(state.bands.values()):
        yield
        tribe = state.tribes.get(band.tribe_id)
        if tribe is None or band.population <= 0:
            continue
        # Les bandes du joueur lui obeissent, sauf un clan indocile qui
        # vit alors sa vie (sans raider : _unruly_steps).
        if tribe.is_player and chiefs.obeys(state, band):
            continue
        if band.retreating or band.intent_prey or band.ost:
            continue
        weeks = _stock_weeks(band)
        # Chaque bande decide une semaine sur quatre, en decale selon son id :
        # la charge est etalee au lieu d'un pic toutes les 4 semaines.
        if (state.tick_count + band.id) % 4 != 0:
            continue
        culture = culture_of(tribe)
        prefer = culture.prefer
        if band.village:
            if not tribe.is_player:
                _village_ai(state, band, weeks)
            continue
        if band.kind == "armee":
            if not tribe.is_player:
                _army_ai(state, band, weeks)
            continue
        if tribe.is_player:
            yield from _unruly_steps(state, band)
            continue
        if _try_found_village(state, band):
            continue
        if _settle_ai(state, band):
            continue
        if (yield from _go_settle_steps(state, band, weeks)):
            continue
        if (yield from _flee_year_steps(state, band, weeks)):
            continue
        if _camp_care(state, band, weeks):
            continue
        if _seek_cache(state, band, weeks):
            continue
        if (yield from _regroup_steps(state, band, weeks)):
            continue
        if _should_split(state, band, weeks):
            nid = split_band(state, band.id)
            if nid is not None:
                child = state.bands[nid]
                spot = yield from _pick_hex_steps(state, child, 16, prefer, min_dist=AI_SPLIT_AWAY)
                if spot is not None:
                    yield
                    yield from set_goto_steps(state, nid, spot, max_nodes=400, max_cost=800)
                weeks = _stock_weeks(band)
        if band.path and weeks >= 2:
            continue
        r_weeks = culture.raid_weeks
        # Un petit peuple ne raide par audace que s'il est tres prestigieux.
        p_thr = culture.raid_prestige + (15 if tribe.minor else 0)
        recent = set(getattr(band, "recent_goals", [])[-8:])
        if weeks < 2:
            if _forage_total(state, band) >= band.population:
                band.path = []
                band.order = stay_order()
                continue
            target = yield from _pick_hex_steps(state, band, 24, prefer)
            if target is not None:
                yield
                yield from set_goto_steps(state, band.id, target, max_nodes=400, max_cost=800)
                if band.order.target_hex is not None:
                    band.recent_goals.append(band.order.target_hex)
                    band.recent_goals = band.recent_goals[-10:]
                continue
        if state.clock.weeks_until_winter() <= 4 and weeks < 6:
            valley = yield from _pick_hex_steps(
                state, band, 24, {Terrain.VALLEE}, avoid=recent, min_dist=2
            )
            if valley is not None:
                yield
                yield from set_goto_steps(state, band.id, valley, max_nodes=400, max_cost=800)
                if band.order.target_hex is not None:
                    band.recent_goals.append(band.order.target_hex)
                    band.recent_goals = band.recent_goals[-10:]
                continue
        skip_raid = False
        if culture.shy and _local_yield(state, band) >= 0.8 and weeks >= 2:
            skip_raid = True
        hungry = weeks < 4
        # L'approche du chef (approach.py) : un conquerant raide plus, un
        # paisible bien moins.
        bold = tribe.prestige >= p_thr and state.rng.random() < AI_RAID_WHIM * approach.factor(state, tribe.id, "raid")
        if not skip_raid and (hungry or bold):
            plan = plan_raid(state, band, r_weeks, hungry=hungry)
            if plan is not None:
                start_plan(state, band, plan)
                continue
        if weeks >= 4 and _forage_total(state, band) >= band.population * AI_CONTENT:
            # Bien nourrie et bien placee : on campe au lieu d'errer.
            if not band.path:
                band.order = stay_order()
            continue
        roam_pref = culture.roam if culture.roam is not None else prefer
        roam = yield from _pick_hex_steps(
            state, band, 14, roam_pref, avoid=recent, min_dist=4
        )
        if roam is not None:
            yield
            yield from set_goto_steps(state, band.id, roam, max_nodes=400, max_cost=800)
            if band.order.target_hex is not None:
                band.recent_goals.append(band.order.target_hex)
                band.recent_goals = band.recent_goals[-10:]
            continue
        if band.path:
            continue
        band.path = []
        band.order = stay_order()
