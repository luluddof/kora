"""LES TERRES D'UN PAYS, DITES AU JOUEUR (terres, influence_dite, 2026-12-25 ;
un testeur qui ne connaissait pas le jeu : le nombre n'etait pas la surface du
bord, la fleche montait pendant que le pays baissait, la cause ne se voyait pas,
la bulle se taisait pres du trait) : chaque essai garde une correction."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

from types import SimpleNamespace

import pytest

from src.kora import chiefs, diplo, influence, influence_dite, nappe, persist, points, sites, terres, theme, villages
from src.kora.sim import hover_lines
from src.kora.types import Band, Person, Terrain, Tribe
from src.kora.vision import recompute_vision
from src.kora.world import offset_to_axial
from test_influence import _live, _state, _two


def _fine(st, tid=1, step=8):
    """La surface dans le bord, comptee point par point (la reference)."""
    world, n = st.world, 0
    for v in range(0, world.height * points.FINE, step):
        for u in range(0, 2 * world.width * points.FINE, 2 * step):
            who, part = influence.dominant_au_point(world, (u, v))
            if who == tid and part >= influence.ZONE_MIN and world.terrain(points.cell_of(world, u, v)) is not Terrain.EAU:
                n += 1
    return n * (step / points.FINE) ** 2 * influence.LIEUE2


def _clan(st, bid, at, gens=60, name="Nera", tid=1):
    st.bands[bid] = Band(id=bid, tribe_id=tid, position=offset_to_axial(*at), population=gens, stock=100000.0, leader=Person(90 + bid, name, -30))
    return st.bands[bid]


def _said(st):
    return influence_dite.pays(st, 1)


# --- le nombre --------------------------------------------------------------------


def test_the_number_is_the_area_inside_the_line():
    """A 3 % pres : un village seul, puis deux pays qui se touchent, puis un
    pays qui maigrit."""
    st, band = _state(village=True, gens=150, size=(44, 32), at=(20, 15))
    _live(st, 24)
    assert st.suivi[1][0][1] == pytest.approx(_fine(st), rel=0.03)
    assert terres.surface(st, 1) == pytest.approx(_fine(st), rel=0.05)
    two = _two()
    assert two.suivi[1][0][1] == pytest.approx(_fine(two), rel=0.03)
    band.population = 30
    _live(st, 10)
    assert st.suivi[1][0][1] == pytest.approx(_fine(st), rel=0.03)


def test_water_is_not_your_land():
    """Le dessin ne peint pas la mer : le nombre ne la compte pas."""
    def sea(world):
        for row in range(world.height):
            for col in range(31, world.width):
                world._terrains[row][col] = Terrain.EAU
    dry, _b = _state(village=True, gens=150)
    wet, _b = _state(village=True, gens=150, edit=sea)
    for st in (dry, wet):
        _live(st, 12)
    assert wet.suivi[1][0][1] == pytest.approx(_fine(wet), rel=0.05)
    assert wet.suivi[1][0][1] < 0.9 * dry.suivi[1][0][1]


def test_the_number_glides_with_the_map():
    """La carte met quatre semaines a rejoindre le mois neuf (nappe) : le
    nombre aussi, sans saut le jour du compte."""
    assert terres.GLISSE == nappe.MONTH_WEEKS
    st, band = _state(village=True, gens=60)
    _live(st, 16)
    band.population = 400
    _live(st, 2)
    old, new = st.suivi[1][1], st.suivi[1][0]
    assert new[1] > old[1] + 0.5
    seen = []
    for _week in range(4):
        seen.append(terres.bilan(st, 1)["surface"])
        st.tick_count += 1
    assert seen[0] == pytest.approx(old[1]) and seen[2] == pytest.approx((old[1] + new[1]) / 2) and seen == sorted(seen)


# --- la fleche ---------------------------------------------------------------------


def test_the_arrow_always_speaks_of_the_last_three_months():
    """70 puis 64 se disait « en hausse, 4 de plus en 5 mois » : la meme duree
    toujours, et l'ecart des deux nombres lus."""
    st, band = _state(village=True, gens=100)
    site = next(iter(st.sites.values()))
    read, words = [], []
    for month in range(40):
        band.population = 100 if month < 12 else 500
        if month >= 26:   # (la faim)
            band.stock = site.store = 0.0
            band.famine_tick = st.tick_count
        _live(st, 1)
        said = _said(st)
        read.append(round(terres.bilan(st, 1)["surface"]))
        words.append(said)
        if said["sens"] is None:
            assert month < 5, "au bout de quatre mois, il le dit"
            continue
        was = round(terres.bilan(st, 1)["avant"])
        if said["sens"]:
            assert said["suite"].startswith(f"{abs(read[-1] - was)} de {'plus' if read[-1] > was else 'moins'} en 3 mois"), said
        else:
            assert said["suite"] == "stable depuis 3 mois" and abs(read[-1] - was) <= 1
    assert {w["sens"] for w in words} == {None, 0, 1, -1}
    assert words[-1]["sens"] == -1 and "la faim à " in words[-1]["suite"]
    assert any("plus de gens" in w["suite"] for w in words[12:20])


# --- la cause : ce qui se voit sur la carte -------------------------------------------


def test_a_clan_that_settles_and_one_that_left_are_named():
    st, _band = _state(village=True, gens=100)
    _live(st, 24)
    clan = _clan(st, 2, (39, 20))
    _live(st, 5)
    assert "le clan de Nera s'installe" in _said(st)["suite"] and _said(st)["sens"] == 1
    _live(st, 24)
    clan.position = offset_to_axial(50, 33)   # il part tres loin
    _live(st, 7)
    rows = influence_dite.raisons(st, 1)
    assert any(v < 0 and text == "là où vivait le clan de Nera" for v, text, _k in rows), rows
    assert any(v > 0 and text == "le clan de Nera s'installe" for v, text, _k in rows), rows
    del st.bands[2]
    _live(st, 5)
    assert _said(st)["sens"] == -1 and "là où vivait le clan de Nera" in _said(st)["suite"]


def test_a_village_just_founded_is_the_reason():
    """Le clan vivait deja la : c'est le village qui agrandit le pays."""
    from test_approach import NEO

    st, band = _state(gens=80, known=NEO)
    band.leader = Person(9, "Nera", -30)
    _live(st, 24)
    sites.make_camp(st, 1)
    villages.found(st, 1)
    assert band.village
    band.stock = 100000.0
    _live(st, 6)
    name = next(iter(st.sites.values())).name
    assert _said(st)["sens"] == 1 and f"(votre nouveau village, {name})" in _said(st)["suite"], _said(st)
    _live(st, 14)
    assert "nouveau" not in _said(st)["suite"], "un an apres, il n'est plus neuf"


def test_nobody_settles_while_the_village_empties():
    """« Vos gens s'installent » quand le village tombait de 199 a 155."""
    st, band = _state(village=True, gens=200)
    _live(st, 40)
    band.population = 60
    # (Le pays met quelques mois a s'en ressentir, comme de l'eau.)
    for _ in range(4):
        _live(st, 5)
        for v, text, kind in influence_dite.raisons(st, 1):
            assert kind in ("gens", "loin") if v < 0 else kind == "foyer", (v, text)
    assert _said(st)["sens"] == -1, _said(st)


def test_what_changed_at_home_is_said_only_when_it_counts():
    """Les gens, les vivres, les champs d'un foyer (terres.pousse) : un village
    qui passe de 100 a 110 personnes ne tient pas plus de terres pour autant."""
    def home(gens, fed, fields):
        return [1, 1, "Ilsen", 0, 0, 0, -1, 1, gens, fed, fields]
    full, same = [100] * 14, [6] * 14
    st, _band = _state(village=True, gens=150)
    say = lambda f, up: influence_dite._pousse(st, f, up)[0]
    assert say(home([110] * 3 + [100] * 11, full, same), True) == "autour d'Ilsen"
    assert say(home([400] * 3 + [100] * 11, full, same), True) == "plus de gens à Ilsen"
    assert say(home([400] * 3 + [100] * 11, full, same), False) == "trop de terres pour Ilsen"
    assert say(home([100] * 14, full, [0] * 3 + [8] * 11), False) == "moins de champs à Ilsen"
    assert say(home([100] * 14, [100] * 6 + [50] * 8, same), True) == "moins faim à Ilsen"
    assert say(home([100] * 14, [70] * 3 + [100] * 11, same), False) == "peu de vivres à Ilsen"
    _live(st, 6)
    f = st.foyers[1][0]
    assert len(f[terres.GENS]) == len(f[terres.NOURRIS]) == len(f[terres.CHAMPS]) == 6
    assert f[terres.CHAMPS][0] == len(next(iter(st.sites.values())).data.fields) > 0


def test_a_neighbour_is_named_only_when_known():
    st, _band = _state(village=True, gens=100, at=(24, 20))
    _live(st, 40)
    st.tribes[2] = Tribe(2, "Mundi", 20, False, knowledge=set(st.tribes[1].knowledge))
    st.bands[2] = Band(id=2, tribe_id=2, position=offset_to_axial(28, 20), population=600, stock=100000.0)
    sites.make_camp(st, 2)
    villages.found(st, 2)
    st.bands[2].stock = 100000.0
    diplo.make_contact(st, 1, 2, quiet=True)
    _live(st, 6)
    assert "les Mundi avancent" in _said(st)["suite"]
    st.tribes[1].seen = set()
    influence_dite._known, was = (lambda state, tid: tid == 1), influence_dite._known
    try:
        assert "un peuple inconnu avance" in _said(st)["suite"]
        assert influence_dite.pays(st, 2)["taille"].startswith("environ ")
    finally:
        influence_dite._known = was


def test_a_reason_is_said_alone_only_if_it_makes_half_of_the_change():
    rows = [(5.0, "a", "neuf"), (2.0, "b", "foyer"), (1.0, "c", "foyer"), (-4.0, "d", "faim")]
    assert influence_dite.cause(rows, 4.0) == "a" and influence_dite.cause(rows, -4.0) == "d"
    even = [(2.0, "a", "neuf"), (1.9, "b", "foyer"), (1.8, "c", "foyer")]
    assert influence_dite.cause(even, 5.7) == influence_dite.ENSEMBLE["foyer"]
    assert influence_dite.cause([(2.0, "a", "neuf"), (1.9, "b", "faim"), (1.8, "c", "foyer")], 5.7) == "en plusieurs endroits"
    assert influence_dite.cause([], 3.0) == ""


# --- la bulle d'un lieu ------------------------------------------------------------------


def _ici(st, col, row, shown=None):
    h = offset_to_axial(col, row)
    return influence_dite.ici(st, h, points.center(h), shown)


def test_inside_the_line_the_bubble_always_says_something():
    st, _band = _state(village=True, gens=150)
    _live(st, 24)
    recompute_vision(st)
    world, said = st.world, 0
    for row in range(8, 33):
        for col in range(16, 45):
            h = offset_to_axial(col, row)
            part = influence.part_au_point(world, points.center(h), 1)
            lines = _ici(st, col, row)
            if part >= influence.ZONE_MIN:
                assert lines, (col, row, part)
                said += 1
            if lines and lines[0].startswith("Sur 100"):
                n = [int(w) for w in lines[0].replace(",", " ").split() if w.isdigit()][1:]
                assert sum(n) == 100 and part > influence.ZONE_MIN, lines
            elif lines:
                assert lines[0].startswith("Chez vous, tout au bord : " if part >= influence.ZONE_MIN else "Juste hors de votre pays : ")
            else:
                assert part < influence.ZONE_MIN
    assert said > 30


def test_an_empty_land_says_who_lived_there_and_that_it_forgets():
    st, _band = _state(village=True, gens=100)
    _clan(st, 2, (42, 20))
    _live(st, 24)
    recompute_vision(st)
    assert _ici(st, 42, 20)[1:] == [], "on y vit : rien de plus"
    st.bands[2].position = offset_to_axial(30, 33)
    _live(st, 4)
    lines = _ici(st, 42, 20)
    assert lines[1].startswith("Nera vivait ici : on vous y oublie"), lines
    info = {"terrain_fr": "Plaine", "food": 2.0, "visible": True, "zone": lines + ["le sol"], "zone_court": 2}
    assert hover_lines(info)[1:] == lines, "la bulle courte dit les deux"


def test_a_shared_land_explains_its_stripes_and_who_goes_forward():
    st = _two()
    recompute_vision(st)
    spot = next((c, r) for r in (20, 19, 21) for c in range(24, 34) if min(influence.parts_au_point(st.world, points.center(offset_to_axial(c, r))).get(t, 0.0) for t in (1, 2)) >= 0.15)
    lines = _ici(st, *spot)
    assert lines[0].startswith("Sur 100 personnes, ") and " les u, " in lines[0] and " vous, " in lines[0]
    assert lines[1].startswith("Rayures : terre partagée ; la limite tient en place")
    for _month in range(6):   # (la limite tremble d'un mois a l'autre : elle ne le dit pas)
        _live(st, 1)
        assert _ici(st, *spot)[1].endswith("la limite tient en place")
    for _month in range(5):
        st.bands[1].famine_tick = st.tick_count
        _live(st, 1)
    assert _ici(st, *spot)[1] == "Rayures : terre partagée ; les u avancent (vos gens ont faim)"


def test_the_bubble_reads_what_the_map_shows():
    """La carte glisse un mois vers la suivante : la bulle lit ce qui est
    montre, pas la fin du glissement."""
    shown = nappe.Nappe(48, 30)
    key = 15 * 48 + 20
    shown.at = nappe.np.array([key * nappe._SPAN + 1, key * nappe._SPAN + 2, (key + 1) * nappe._SPAN + 1], nappe.np.int64)
    shown.a = nappe.np.array([0.2, 0.0, 0.4], nappe.np.float32)
    shown.b = nappe.np.array([0.6, 0.4, 0.4], nappe.np.float32)
    shown.done = 0.25
    got = shown.autour(20, 15)
    assert got[20, 15] == pytest.approx({1: 0.3, 2: 0.1}) and got[21, 15] == pytest.approx({1: 0.4}) and len(got) == 2


# --- pourquoi, a quoi il sert, comment l'agrandir --------------------------------------


def test_the_line_answers_why_what_for_and_how():
    st, band = _state(village=True, gens=150, known=("reperes", "guetteurs"))
    _clan(st, 2, (33, 20)).loyalty = 80.0
    _live(st, 24)
    recompute_vision(st)
    st.vision.explored |= set(st.world.hexes_in_radius(band.position, 14))
    rows = [row[0] for row in influence_dite.aide(st)]
    gives = next(row for row in rows if row.startswith("Chez vous : "))
    assert "+5 de moral au combat" in gives and "de cueillette" in gives and "en défense" in gives
    # (ou aller, et a quel prix : test_conseils_du_pays)
    assert any(row.startswith(("Pour l'agrandir : envoyez Nera à ", "Pour l'agrandir : scindez Nera, une moitié à ")) and row.endswith(" · clic : le montrer") for row in rows), rows
    assert len(rows) <= theme.TIP_ROWS and rows[-1] == theme.MORE_ROW
    band.famine_tick = st.tick_count
    assert any(row[0].startswith("Pour l'agrandir : nourrissez ") for row in influence_dite.aide(st))
    # Rien d'impossible ni de mortel : une petite bande ne se scinde pas, et
    # l'on ne fonde pas sans le savoir.
    alone, _b = _state(gens=22)
    _live(alone, 4)
    assert influence_dite._agrandir(alone) == ["restez deux ans sur un bon sol (vallée, plaine) : cela compte plus que le nombre de gens"]


def test_the_reasons_add_up_to_the_number_of_the_line():
    """Une seule raison : la ligne la dit deja. Plusieurs : leur somme est
    l'ecart que le joueur vient de lire."""
    st, band = _state(village=True, gens=100)
    _live(st, 24)
    band.population = 900
    _live(st, 6)
    assert influence_dite._comptes(st) == [] and _said(st)["sens"] == 1
    clan = _clan(st, 2, (39, 20))
    _live(st, 20)
    clan.position = offset_to_axial(20, 20)
    seen = 0
    for _month in range(12):
        _live(st, 1)
        got, rows = terres.bilan(st, 1), influence_dite._comptes(st)
        if rows:
            seen += 1
            assert len(rows) >= 2 and sum(n for n, _text in rows) == round(got["surface"]) - round(got["avant"])
    assert seen > 3


@pytest.mark.parametrize("risks", ([], ["Terres partagées avec les Rail : un motif de guerre pour vous"]))
@pytest.mark.parametrize("moves", ([(6, "a"), (2, "b"), (2, "ailleurs, un peu partout")], [(9, "a"), (-4, "b"), (2, "c"), (1, "d"), (-1, "e")], [(3, "a"), (2, "b")]))
def test_what_is_read_without_alt_adds_up_too(monkeypatch, moves, risks):
    """« 10 de plus », puis +6 et +2 : les 2 d'ailleurs etaient sous Alt."""
    st, _band = _state(village=True, gens=100)
    monkeypatch.setattr(influence_dite, "_comptes", lambda state: list(moves))
    monkeypatch.setattr(influence_dite, "_risques", lambda state: list(risks))
    monkeypatch.setattr(influence_dite, "pays", lambda state, tid: {"sens": 1})
    rows = [row[0] for row in influence_dite.aide(st)]
    read = [int(row.split(" en 3 mois")[0].replace("−", "-")) for row in rows if " en 3 mois : " in row]
    assert sum(read) == sum(n for n, _text in moves) and len(rows) <= theme.TIP_ROWS
    # Stable : rien a expliquer d'office.
    monkeypatch.setattr(influence_dite, "pays", lambda state, tid: {"sens": 0})
    assert not any(" en 3 mois : " in row[0] for row in influence_dite.aide(st))


def test_the_attachment_words_say_what_the_rule_reads():
    """« Au cœur de vos terres » pour un clan sur un ilot, « Tribu tres
    etendue » pour le nombre des clans : le mot dit ce que la regle lit."""
    st, _band = _state(village=True, gens=100)
    for k in range(5):
        _clan(st, 2 + k, (10 + 9 * k, 28), gens=40, name=f"N{k}")
    _live(st, 12)
    words = {name for name, _v in chiefs.loyalty_parts(st, st.bands[2])}
    assert "Ici, on vous suit" in words and "Beaucoup de clans (6)" in words, words
    assert not any("cœur" in w or "étendue" in w for w in words)


# --- la partie --------------------------------------------------------------------------


def test_the_places_people_lived_in_are_saved_and_old_counts_are_dropped():
    st, _band = _state(village=True, gens=100)
    _clan(st, 2, (39, 20))
    _live(st, 24)
    del st.bands[2]
    _live(st, 5)
    world = st.world
    back, _view = persist.loads_game(persist.dumps_game(st), world)
    assert back.foyers == st.foyers and back.suivi == st.suivi
    assert _said(back) == _said(st)
    data = persist.game_to_json(st)
    data["suivi"] = [[1, [[96, 40.0, 1.0, 0.0, 0.0, 0.0, 0.0, 0]]]]   # (la forme d'avant)
    data.pop("foyers")
    old, _view = persist.game_from_json(data, world)
    first, now = _said(old), _said(st)
    assert (first["sens"], first["suite"]) == (None, ""), "sa flèche plus tard"
    n = [int(said["taille"].split()[0]) for said in (first, now)]
    assert abs(n[0] - n[1]) <= 1, "sa taille tout de suite (à un glissement près)"
    _live(old, 2)
    assert _said(old)["sens"] is None and _said(old)["taille"].endswith("lieues carrées")
    assert influence_dite.pays(old, 99)["taille"] == "aucune terre"


def test_a_clan_that_leaves_you_is_the_reason_not_its_new_people():
    """2026-12-25, le troisieme joueur neuf : son clan le quitte, et la ligne
    disait « les Maean avancent » ; une bande vide separait les deux pays."""
    from src.kora import population

    st, _band = _state(village=True, gens=120)
    clan = _clan(st, 2, (39, 20), gens=80)
    _live(st, 24)
    st.tribes[2] = Tribe(2, "u", 20, False, knowledge=set(st.tribes[1].knowledge))
    diplo.make_contact(st, 1, 2, quiet=True)
    influence.suivre(st, clan, 2)
    population.change_people(st, clan, 2)
    _live(st, 3)
    said = _said(st)
    assert said["sens"] == -1 and "le clan de Nera vous a quittés" in said["suite"], (said, influence_dite.raisons(st, 1))


def test_stripes_are_only_said_where_the_map_draws_them():
    """Entre deux pays, ou personne ne passe le trait, la bulle annoncait des
    rayures que la carte ne montre pas."""
    st = _two()
    recompute_vision(st)
    world = st.world
    for r in range(world.height):
        for c in range(world.width):
            h = offset_to_axial(c, r)
            parts = influence.parts_au_point(world, points.center(h))
            lines = _ici(st, c, r)
            if any("Rayures" in line for line in lines):
                assert max(parts.values()) >= influence.ZONE_MIN, (c, r, parts, lines)
    cell = {1: 0.10, 2: 0.07}
    shown = SimpleNamespace(autour=lambda col, row: {(col + dc, row + dr): cell for dc in range(-3, 4) for dr in range(-3, 4)})
    assert _ici(st, 28, 20, shown) in ([], ["Sur 100 personnes, 10 vous suivent, 7 les u, 83 ne suivent personne"])
