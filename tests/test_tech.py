"""Savoirs : l'arbre tient debout, chaque effet affiche agit vraiment."""

from src.kora import learning, tech, villages
from src.kora.clock import Clock
from src.kora.path import astar
from src.kora.persist import load_game, save_game
from src.kora.sim import _restore, collect_food, new_game, snapshot, update_exhaustion, update_prestige
from src.kora.battle import band_force, side_force
from src.kora.bands import can_split, split_band, stock_max
from src.kora.gamestate import GameState
from src.kora.types import Band, Season, Terrain, Tribe
from src.kora.vision import recompute_vision
from src.kora.world import food_production, make_filled_world, offset_to_axial


def _tribe(known=(), is_player=True, tid=1):
    return Tribe(tid, "t", 20, is_player, knowledge=set(tech.START_KNOWLEDGE) | set(known))


def _state(terrain=Terrain.PLAINE, known=(), pop=40, stock=100.0, week=1, size=(20, 14)):
    world = make_filled_world(size[0], size[1], terrain)
    clock = Clock()
    clock.week = week
    world.fill_season(clock.season())
    band = Band(1, 1, offset_to_axial(size[0] // 2, size[1] // 2), pop, stock)
    st = GameState(world=world, clock=clock, tribes={1: _tribe(known)}, bands={1: band})
    return st, band


# --- l'arbre ---------------------------------------------------------------


def test_the_tree_is_sound():
    names = set()
    for t in tech.TECHS.values():
        assert t.name not in names
        names.add(t.name)
        assert t.about
        assert tech.effect_lines(t), f"{t.id} ne dit pas ce qu'il fait"
        assert 0 <= t.branch < len(tech.branches_of(t))
        for pid in t.prereqs:
            assert pid in tech.TECHS
            assert tech.TECHS[pid].tier < t.tier
            # Un savoir tire n'est jamais le prerequis d'un savoir sur : pas
            # d'impasse (P2) quand il ne vient pas.
            assert t.drawn or not tech.TECHS[pid].drawn, (t.id, pid)
        if t.tier == 0:
            assert not t.prereqs and t.id in tech.START_KNOWLEDGE
        else:
            assert t.prereqs and t.conds
        # Les grands tournants : sur leur rangee, jamais tires.
        assert t.turning == (t.tier in tech.TURNING_TIERS), t.id
        assert not (t.turning and t.drawn), t.id
        assert not t.group or t.group in tech.GROUPS
    for tier in range(1, 4):
        assert sum(1 for t in tech.TECHS.values() if t.tier == tier) >= 4
    places = [(t.tier, t.branch, t.slot) for t in tech.TECHS.values()]
    assert len(places) == len(set(places))


def test_everyone_starts_with_fire_and_tools_ai_with_its_speciality():
    st = new_game(make_filled_world(40, 24, Terrain.VALLEE, wrap_x=True))
    assert st.tribes[1].knowledge == {"feu", "outils"}
    assert {"epieu", "troupeau"} <= st.tribes[2].knowledge and st.tribes[2].troupeau
    assert "cueillette" in st.tribes[3].knowledge
    assert {"peche", "pirogue"} <= st.tribes[4].knowledge and st.tribes[4].cabotage
    for tribe in st.tribes.values():
        assert tribe.learning is None


def test_effect_text_is_drawn_from_the_numbers():
    lines = tech.effect_lines(tech.TECHS["epieu"])
    assert any("Force au combat : +10 %" in line for line in lines)
    assert any("Plaine, steppe et savane : +10 % de nourriture" in line for line in lines)
    portage = " ".join(tech.effect_lines(tech.TECHS["portage"]))
    assert "forêt : 4 lieues/semaine (au départ 3)" in portage
    assert "Déjà pris en compte" in tech.effect_lines(tech.TECHS["feu"])[0]


# --- disponible, apprentissage -------------------------------------------------


def test_status_goes_locked_waiting_available_learning_known():
    st, band = _state()
    tribe = st.tribes[1]
    assert learning.status(st, 1, "arc") == "verrouille"
    assert learning.status(st, 1, "epieu") == "attente"  # jamais vecu la plaine
    tribe.practice["plaine"] = 6
    assert learning.status(st, 1, "epieu") == "disponible"
    assert learning.choose(st, 1, "epieu")
    assert learning.status(st, 1, "epieu") == "en_cours"
    for _ in range(40):
        learning.update_learning(st)
    assert learning.status(st, 1, "epieu") == "connu"
    assert learning.status(st, 1, "arc") == "attente"


def test_cannot_choose_what_is_not_available():
    st, _band = _state()
    assert not learning.choose(st, 1, "arc")
    assert not learning.choose(st, 1, "inconnu")
    assert st.tribes[1].learning is None


def test_more_people_learn_faster_and_progress_is_kept_when_switching():
    small, _ = _state(pop=20)
    big, _ = _state(pop=200)
    assert learning.learn_rate(big, 1) > learning.learn_rate(small, 1)
    st, _band = _state(pop=40)
    tribe = st.tribes[1]
    tribe.practice.update({"plaine": 6, "foret": 8, "hivers": 1})
    learning.choose(st, 1, "epieu")
    learning.update_learning(st)
    learning.update_learning(st)
    kept = tribe.progress["epieu"]
    learning.choose(st, 1, "fumage")
    learning.update_learning(st)
    assert tribe.progress["epieu"] == kept
    assert tribe.progress["fumage"] > 0


def test_practice_counts_terrains_and_winters():
    st, band = _state(terrain=Terrain.FORET, week=45)
    st.world.fill_season(Season.HIVER)
    learning.update_practice(st)
    learning.update_practice(st)
    assert st.tribes[1].practice["foret"] == 2
    assert st.tribes[1].practice["hiver"] == 2
    st.clock.week = 52
    st.clock.advance_week()
    update_prestige(st)
    assert st.tribes[1].practice["hivers"] == 1


# --- chaque effet --------------------------------------------------------------


def test_food_knowledge_raises_what_the_band_gathers():
    for known, terrain in ((("cueillette",), Terrain.FORET), (("semis",), Terrain.VALLEE), (("epieu",), Terrain.PLAINE)):
        plain, band = _state(terrain=terrain, pop=20, stock=0)
        wise, wise_band = _state(terrain=terrain, known=known, pop=20, stock=0)
        collect_food(plain)
        collect_food(wise)
        assert wise_band.stock > band.stock, known


def test_fishing_makes_shore_water_feed():
    world = make_filled_world(12, 12, Terrain.EAU)
    for col in range(12):
        world._terrains[6][col] = Terrain.COTE
    water = offset_to_axial(5, 5)
    base = food_production(world, water, Season.ETE, bonus=tech.bonuses_of(("feu", "outils")))
    fished = food_production(world, water, Season.ETE, bonus=tech.bonuses_of(("peche",)))
    assert base == 0.0
    assert fished > 0.0
    deep = offset_to_axial(5, 1)
    assert food_production(world, deep, Season.ETE, bonus=tech.bonuses_of(("peche",))) == 0.0


def test_smoking_and_pottery_raise_the_stock_limit():
    st, band = _state()
    base = stock_max(band, st)
    st.tribes[1].knowledge.add("fumage")
    assert stock_max(band, st) == base + 4 * band.population
    st.tribes[1].knowledge.add("poterie")
    assert stock_max(band, st) == base + 10 * band.population


def test_hides_cut_winter_famine_and_help_on_hills():
    bare, bare_band = _state(terrain=Terrain.COLLINE, pop=40, stock=0, week=45)
    warm, warm_band = _state(terrain=Terrain.COLLINE, known=("peaux",), pop=40, stock=0, week=45)
    for st in (bare, warm):
        st.world.fill_season(Season.HIVER)
    collect_food(bare)
    collect_food(warm)
    assert warm_band.population > bare_band.population
    h = bare_band.position
    assert food_production(warm.world, h, Season.HIVER, bonus=tech.bonuses_of(("peaux",))) > food_production(
        bare.world, h, Season.HIVER
    )


def test_bows_and_spears_make_bands_stronger():
    st, band = _state()
    weak = band_force(st, band)
    st.tribes[1].knowledge.update(("epieu", "arc"))
    assert band_force(st, band) > weak * 1.25


def test_snowshoes_make_forest_walks_shorter():
    world = make_filled_world(30, 8, Terrain.FORET)
    start, goal = offset_to_axial(2, 4), offset_to_axial(20, 4)
    base = tech.move_costs(_tribe())
    quick = tech.move_costs(_tribe(("portage",)))
    assert quick[Terrain.FORET] < base[Terrain.FORET]
    from src.kora.path import travel_weeks

    slow_path = astar(world, start, goal, costs=base)
    fast_path = astar(world, start, goal, costs=quick)
    assert travel_weeks(world, start, fast_path, costs=quick) < travel_weeks(world, start, slow_path, costs=base)


def test_lookouts_see_farther_and_help_from_farther():
    st, band = _state(size=(60, 40))
    recompute_vision(st)
    seen = len(st.vision.visible)
    st.tribes[1].knowledge.update(("guetteurs",))
    recompute_vision(st)
    assert len(st.vision.visible) > seen
    ally = Band(2, 1, offset_to_axial(30 + 3, 20), 30, 0)
    st.bands[2] = ally
    band.position = offset_to_axial(30, 20)
    with_help = side_force(st, band)
    st.tribes[1].knowledge.discard("guetteurs")
    assert side_force(st, band) < with_help


def test_sowing_lets_camp_land_recover_faster():
    st, band = _state(terrain=Terrain.VALLEE)
    far = offset_to_axial(2, 2)
    near = band.position
    for h in (far, near):
        st.world.set_exhaustion(h, 0.5)
    st.last_pressure = {}
    st.tribes[1].knowledge.update(("semis", "sedentarite"))
    update_exhaustion(st)
    assert st.world.exhaustion(near) > st.world.exhaustion(far)


def test_tales_raise_births_and_winter_prestige():
    st, band = _state(known=("conte",), pop=100, stock=1000)
    base, base_band = _state(pop=100, stock=1000)
    # Les naissances attendues (2026-12-21) : les vraies se tirent au hasard de
    # la partie, douze mois ne departagent plus deux bandes.
    assert villages.births_due(st, band) > 1.03 * villages.births_due(base, base_band) > 0
    st.clock.week = 52
    st.clock.advance_week()
    update_prestige(st)
    assert st.tribes[1].prestige == 26


def test_chiefdom_allows_more_bands():
    st, band = _state(pop=2000)
    while can_split(st, max(st.bands.values(), key=lambda b: b.population).id):
        split_band(st, max(st.bands.values(), key=lambda b: b.population).id)
    assert len(st.bands) == 8
    st.tribes[1].knowledge.add("chefferie")
    assert can_split(st, max(st.bands.values(), key=lambda b: b.population).id)


# --- sauvegarde, repli d'un tick rate ------------------------------------------


def test_knowledge_is_saved_and_old_saves_get_fire_and_tools(tmp_path):
    world = make_filled_world(30, 16, Terrain.PLAINE, wrap_x=True)
    st = new_game(world)
    tribe = st.tribes[1]
    tribe.knowledge.add("epieu")
    tribe.learning = "fumage"
    tribe.progress["fumage"] = 7.5
    tribe.practice["plaine"] = 12
    path = tmp_path / "kora.json"
    save_game(st, path, {})
    loaded, _ = load_game(path, world)
    lt = loaded.tribes[1]
    assert lt.knowledge == {"feu", "outils", "epieu"}
    assert lt.learning == "fumage" and lt.progress["fumage"] == 7.5 and lt.practice["plaine"] == 12
    import json

    data = json.loads(path.read_text(encoding="utf-8"))
    for raw in data["tribes"]:
        for key in ("knowledge", "learning", "progress", "practice"):
            raw.pop(key)
    path.write_text(json.dumps(data), encoding="utf-8")
    old, _ = load_game(path, world)
    assert old.tribes[1].knowledge == {"feu", "outils"}
    assert {"peche", "pirogue"} <= old.tribes[4].knowledge


def test_a_failed_tick_rolls_knowledge_back():
    st, _band = _state()
    saved = snapshot(st)
    st.tribes[1].knowledge.add("arc")
    st.tribes[1].progress["arc"] = 3.0
    st.tribes[1].practice["foret"] = 9
    _restore(st, saved)
    assert "arc" not in st.tribes[1].knowledge
    assert "arc" not in st.tribes[1].progress
    assert "foret" not in st.tribes[1].practice


def test_effect_numbers_are_those_of_the_people_not_of_the_start():
    """"Bandes : jusqu'a 12 (au lieu de 8)" : le 8 est le chiffre du peuple
    aujourd'hui, pas celui du depart ; pareil pour le prestige d'hiver."""
    tribe = Tribe(1, "Kora", 20, True, knowledge={"feu", "outils", "conte", "peintures"})
    tech.invalidate()
    chef = " ".join(tech.lines_for(tribe, tech.TECHS["chefferie"]))
    assert f"jusqu'à {tech.bonuses(tribe).max_bands + 4} (aujourd'hui {tech.bonuses(tribe).max_bands})" in chef
    # Recits (+2) et peintures (+2) : l'hiver sans famine rapporte +8 aujourd'hui.
    rites = " ".join(tech.lines_for(tribe, tech.TECHS["ancetres"]))
    assert "aujourd'hui +8 / -4" in rites
    # Un savoir deja connu : "sans lui".
    conte = " ".join(tech.lines_for(tribe, tech.TECHS["conte"]))
    assert "+8 sans famine" in conte and "sans lui +6" in conte


def test_the_tech_card_shows_what_is_missing_first():
    """Premieres semailles avait trois conditions ; la troisieme (la
    ressource), coupee en bas d'une colonne trop courte, ne se voyait pas.
    Ce qui manque passe d'abord (avec sa ligne d'aide), le reste ensuite."""
    from src.kora.render_tech import missing_first

    need = [
        ("Il faut avoir vécu :", "section"),
        ("  120 personnes  (130/120)", "ok"),
        ("  4 hivers  (5/4)", "ok"),
        ("  près de céréales  (0/20)", "manque"),
        ("  Où les trouver : la carte des Ressources (touche R)", "info"),
    ]
    rows = missing_first(need)
    assert rows[0] == ("Il manque :", "section")
    assert rows[1][1] == "manque" and rows[2][1] == "info", "l'aide suit sa condition"
    assert ("Déjà là :", "section") in rows and rows[-1][0].strip().startswith("4 hivers")
    assert missing_first([("  ok", "ok")]) == [("  ok", "ok")]


def test_missing_lines_name_the_missing_resource():
    from test_approach import _state

    st = _state()
    st.tribes[3].knowledge.discard("semis")
    tech.invalidate()
    missing = learning.missing_lines(st, 3, "semis")
    assert any("céréales" in line for line in missing), missing
    lines = learning.detail_lines(st, 3, "semis")
    i = next(i for i, (t, k) in enumerate(lines) if "céréales" in t)
    assert "carte des Ressources" in lines[i + 1][0]


def test_points_never_unlock_a_tech_without_its_prerequisites():
    """Des points sur un savoir (un peuple absorbe, un evenement) ne
    remplacent pas ses prerequis : verrouille, on ne peut pas le choisir,
    et un apprentissage en cours sans eux s'arrete ; les points restent."""
    from test_approach import _state

    st = _state()
    tribe = st.tribes[3]
    tid = next(t for t, x in tech.TECHS.items() if x.prereqs and t not in tribe.knowledge and not x.turning and not x.drawn)
    for p in tech.TECHS[tid].prereqs:
        tribe.knowledge.discard(p)
    tech.invalidate()
    tribe.progress[tid] = tech.TECHS[tid].cost * 0.5
    assert learning.status(st, 3, tid) == "verrouille"
    assert not learning.choose(st, 3, tid)
    assert tid not in learning.available(st, 3)
    tribe.learning = tid  # une vieille partie
    assert learning.status(st, 3, tid) == "verrouille"
    before = tribe.progress[tid]
    learning.update_learning(st)
    assert tribe.learning != tid and tribe.progress[tid] == before, X
    assert learning.kept_points(st, 3, tid) == int(before)
    assert any("gardés" in text for text, _k in learning.detail_lines(st, 3, tid))
