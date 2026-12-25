"""Les promesses tenues et les bords de l'ecran (2026-12-08, cinquieme tour :
un testeur qui ne connait pas le code a rejoue l'assemblage).

  - « Partir vers le soleil (la bande part vers un hiver plus court) » : la
    bande du chef marchait 5 semaines, et la-bas l'hiver durait 12 semaines
    comme au depart, et nourrissait moins (18 morts). Le but tient maintenant
    la promesse (un hiver plus court qui nourrit mieux, a portee de marche),
    la carte et la nouvelle disent ou, et sans lieu qui la tienne, le choix
    le dit. La meme famille : chaque choix qui promet une marche
    (« la bande part (6 à 12 lieues) », le nouveau clan qui part au loin,
    « Les bandes saines s'éloignent ») la tient, ou le dit ;
  - une carte qui touche une de vos bandes la nomme (il y en avait deux, seul
    « Voir » disait laquelle) ;
  - les bords : la vue rendue apres Tribu, les nouvelles jamais sous un
    panneau, le tutoriel qui n'avance qu'au clic, sans double clic qui saute
    une etape, sa croix qui oublie ; les accents ; une etape du chemin qui se
    decoche le dit.
Chaque test est verifie sur ce que le joueur voit ou vit (la partie jouee
semaine apres semaine, l'ecran dessine)."""

import os

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import bands, events, partie_carte, points, sim, theme
from src.kora.types import Terrain, stay_order
from src.kora.world import axial_to_offset, local_winter_weeks, make_filled_world, offset_to_axial
from test_arbre_et_textes_coupes import _event
from test_corrections_testeur import _frames, _play

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple


# --- partir vers le soleil -----------------------------------------------------------------


def _tall_world():
    """Un monde haut comme le sien (768 rangees : l'hiver ne raccourcit que
    d'une semaine toutes les 25 a 50 rangees, par paliers), de la plaine au
    sud, une vallee plus riche vers l'equateur a partir de la rangee 527."""
    world = make_filled_world(48, 768, Terrain.PLAINE, wrap_x=True)
    for row in range(528):
        for col in range(48):
            world._terrains[row][col] = Terrain.VALLEE
    return world


def _put(st, band, col, row):
    band.position = offset_to_axial(col, row)
    band.fu, band.fv = points.center(band.position)
    band.path = []


def _autumn(st, week=37):
    while st.clock.week != week:
        st.clock.advance_week()


def test_a_clan_on_a_card_is_called_a_clan():
    """Joue le 2026-12-10 (tour 7, la partie du testeur) : la carte d'un clan
    disait "la bande part au nord-ouest" (events._said : bands.unit_word)."""
    st, play = _play(world=_tall_world(), size=(1536, 864))
    chief = st.bands[partie_carte.first_player_band(st)]
    clan = st.bands[bands.split_band(st, chief.id)]
    _put(st, clan, 20, 550)
    _autumn(st)
    inst = _event(st, "hiver_rude", clan.id)
    opts = events.options_for(st, inst)
    assert any(d.startswith("le clan part au nord") for d in opts[1]["details"]), opts[1]["details"]
    assert not any("la bande" in d for d in opts[1]["details"]), opts[1]["details"]


def test_the_sun_leads_to_a_shorter_winter_that_feeds_better():
    """Le cas du testeur : une bande au milieu d'un palier de 12 semaines
    (l'ancien but, 20 rangees vers l'equateur, y laissait 12 semaines).
    Elle part, marche, arrive : la fiche dit un hiver plus court, et il la
    nourrit mieux ; la carte et la nouvelle avaient dit ou."""
    st, play = _play(world=_tall_world(), size=(1536, 864))
    band = st.bands[partie_carte.first_player_band(st)]
    _put(st, band, 20, 550)
    _autumn(st)
    here_weeks = local_winter_weeks(st.world, band.position)
    here_food = bands.forecast(st, band)["winter"]
    assert here_weeks == 12
    inst = _event(st, "hiver_rude", band.id)
    opts = events.options_for(st, inst)
    assert not opts[1]["blocked"], opts[1]
    # Sixieme tour (2026-12-09, le joueur : des donnees, pas des paves) : le
    # cap et les semaines de marche, l'hiver la-bas contre ici ; la phrase
    # entiere dans la bulle.
    walk, winter = opts[1]["chips"][0], opts[1]["chips"][1]
    assert walk.cap == 2 and walk[0].startswith("marche ") and walk[0].endswith(" sem."), walk  # 2 : le nord (points.heading8)
    # Tour 8 bis : l'hiver plus court se dit en mots, vert, sans pointe.
    assert winter.icon == "hiver" and winter[0].startswith("hiver plus court : ") and winter[0].endswith(" (ici 12)"), winter
    assert winter[1] == "gain" and winter.arrow is None, winter
    assert any(d.startswith("la bande part au nord") for d in opts[1]["details"]), opts[1]["details"]
    events.choose(st, inst.uid, 1)
    dest = band.order.target_hex
    assert band.path and dest is not None, "la bande ne part pas"
    news = [e for e in st.log.entries if "l'hiver y dure" in e.text]
    assert news and news[-1].hex == dest, "la nouvelle ne dit pas où, ou n'y mène pas"
    promised = int(news[-1].text.split("l'hiver y dure ")[1].split(" semaine")[0])
    assert promised < here_weeks, news[-1].text
    # Elle marche, comme dans la partie (le temps qui tourne).
    st.clock.paused = False
    for _ in range(12):
        if not band.path:
            break
        sim.tick(st)
    assert not band.path, "la marche promise ne finit pas"
    info = sim.band_summary(st, band.id)
    assert info["winter_weeks"] == promised < here_weeks, (info["winter_weeks"], promised)
    assert bands.forecast(st, band)["winter"] > here_food, "l'hiver de la-bas ne nourrit pas mieux"


def test_the_sun_says_so_when_no_land_keeps_the_promise():
    """Pres de l'equateur (l'hiver le plus court du monde) : aucun lieu ne
    tient la promesse ; le choix le dit, ne se fait jamais d'office, et
    l'appliquer quand meme ne fait rien partir."""
    st, play = _play(world=_tall_world(), size=(1536, 864))
    band = st.bands[partie_carte.first_player_band(st)]
    _put(st, band, 20, 384)
    _autumn(st)
    inst = _event(st, "hiver_rude", band.id)
    opts = events.options_for(st, inst)
    assert opts[1]["blocked"] == (
        "Sans effet aujourd'hui : aucune terre à l'hiver plus court et plus nourricier à moins de 8 semaines de marche."
    ), opts[1]
    assert events.default_index(st, inst) != 1
    assert events.choose(st, inst.uid, 1).startswith("Sans effet"), "le choix bloque s'est fait"
    assert not band.path


def test_a_card_about_one_of_your_bands_names_it():
    """« Un hiver terrible s'annonce » ne disait pas quelle bande ; il y en
    avait deux. La carte nomme la bande, par son chef (dessinee) ; depuis le
    sixieme tour, en donnees : « La bande du chef Ilta · 47 » (le jeton du
    peuple, la couronne, l'icone des gens)."""
    st, play = _play(size=(1536, 864))
    band = st.bands[partie_carte.first_player_band(st)]
    band.population = max(band.population, 60)
    assert bands.split_band(st, band.id) is not None
    inst = _event(st, "hiver_rude", band.id)
    line = events.who_line(st, inst)
    assert line == f"La bande du chef {band.leader.name} · {band.population}", line
    play.ui["event_open"] = inst.uid
    _frames(play, 2)
    assert play.renderer.event_hits["modal"]["box"][3] > 0
    # Une seule bande : rien a dire.
    inst.band_id = band.id
    for b in list(st.bands.values()):
        if b.tribe_id == st.viewer and b.id != band.id:
            b.population = 0
    assert events.who_line(st, inst) == ""


# --- la meme famille : chaque marche promise --------------------------------------------------


def _hilly_world():
    """De la plaine coupee d'eau : des lieux tires sans chemin."""
    world = make_filled_world(40, 40, Terrain.PLAINE, wrap_x=True)
    for row in range(40):
        for col in range(40):
            if (col // 3) % 3 == 2 or (row // 4) % 3 == 2:
                world._terrains[row][col] = Terrain.EAU
    return world


FAR_PROMISES = (
    ("loups", 2, 6, 12),
    ("loups_reviennent", 2, 8, 14),
    ("fievre", 2, 6, 12),
    ("orage", 0, 5, 9),
)


@pytest.mark.parametrize("event_id, option, lo, hi", FAR_PROMISES)
def test_a_promised_walk_goes_as_far_as_said_or_says_it_cannot(event_id, option, lo, hi):
    """« la bande part (6 à 12 lieues) » : le lieu est a cette distance (celle
    de la fiche) et un chemin y mene ; sinon la pastille le dit. Sur des
    terres coupees d'eau, partout ou la bande peut etre."""
    st, play = _play(world=_hilly_world(), size=(1280, 720))
    band = st.bands[partie_carte.first_player_band(st)]
    ev = events.EVENTS[event_id]
    opt = ev.options[option]
    assert any(e[0] == "goto_far" and tuple(e[1:]) == (lo, hi) for e in opt.effects), opt.effects
    kept = said = 0
    for col in range(0, 40, 5):
        for row in range(0, 40, 5):
            if st.world._terrains[row][col] is Terrain.EAU:
                continue
            _put(st, band, col, row)
            band.order = stay_order()
            inst = _event(st, event_id, band.id)
            chips = events.summary_chips(st, inst, opt)
            void = events.void_reason(st, inst, ("goto_far", lo, hi))
            events.resolve(st, inst, option)
            st.events.pending = [p for p in st.events.pending if p.uid != inst.uid]
            if void:
                assert void == f"aucun lieu praticable à {lo} à {hi} lieues"
                assert any("sans effet : aucun lieu praticable" in c for c, _t in chips), chips
                assert not band.path
                said += 1
                continue
            assert band.path, f"la bande ne part pas ({col}, {row})"
            dest = band.order.target_hex
            assert lo <= points.lieux(st.world, band, dest) <= hi, (col, row, points.lieux(st.world, band, dest))
            kept += 1
            band.path = []
    assert kept > 0


def test_the_far_clan_leaves_as_said_or_the_card_says_it_stays_near():
    """« Les envoyer explorer au loin » : le nouveau clan part a 20 a 30
    lieues, ou la carte dit qu'il restera pres."""
    st, play = _play(size=(1280, 720))
    band = st.bands[partie_carte.first_player_band(st)]
    band.population = max(band.population, 60)
    inst = _event(st, "jeunes_partent", band.id)
    ev = events.EVENTS[inst.event_id]
    index = next(i for i, o in enumerate(ev.options) if any(e[0] == "split" and len(e) == 3 for e in o.effects))
    lo, hi = next(e[1:] for e in ev.options[index].effects if e[0] == "split")
    before = set(st.bands)
    short = events.short_reason(st, inst, ("split", lo, hi))
    events.choose(st, inst.uid, index)
    child = next(st.bands[b] for b in st.bands if b not in before)
    if short:
        assert short.endswith("le clan restera près")
        assert not child.path
    else:
        assert child.path, "le nouveau clan ne part pas"
        assert lo <= points.lieux(st.world, child, child.order.target_hex) <= hi


def test_the_healthy_bands_flee_the_sickness_when_a_path_exists(monkeypatch):
    """« Les bandes saines s'éloignent du lieu du mal » : le lieu le plus
    loin du mal etait parfois sans chemin (une eau), et la bande restait en
    silence ; le suivant qui a un chemin est pris (l'action jouee, sur des
    terres coupees d'eau, partout ou la bande peut etre)."""
    from types import SimpleNamespace
    from src.kora import situations
    st, play = _play(world=_hilly_world(), size=(1280, 720))
    band = st.bands[partie_carte.first_player_band(st)]
    monkeypatch.setattr(situations, "zone_bands", lambda state, inst, tid, village=True: [band])
    spec = situations.MalQuiCourt()
    costs = bands.costs_of(st, band.tribe_id)
    moved = could = 0
    for col in range(0, 40, 5):
        for row in range(0, 40, 5):
            if st.world._terrains[row][col] is Terrain.EAU:
                continue
            _put(st, band, col, row)
            band.order = stay_order()
            center = offset_to_axial(col + 2, row)
            spots = situations._away_all(st, band.position, center, 8)
            if not any(bands.astar(st.world, band.position, s, max_cost=600, max_nodes=300, costs=costs) for s in spots[:4]):
                continue
            could += 1
            spec.act(st, SimpleNamespace(center=center, uid=1), st.viewer, "fuir")
            moved += bool(band.path)
    assert could and moved == could, (moved, could)


# --- les bords quand un panneau est ouvert -----------------------------------------------------


def _meets(a, b):
    return a[0] < b[0] + b[2] and b[0] < a[0] + a[2] and a[1] < b[1] + b[3] and b[1] < a[1] + a[3]


@pytest.mark.parametrize("panel", ["tribu", "journal"])
def test_the_news_never_sit_under_an_open_panel(panel):
    """« Avec Tribu ou Journal ouvert, les nouvelles sont poussées sur la
    carte et coupées sous le panneau » : une nouvelle venue juste avant la
    pause restait a mi-glissement (son age s'arrete en pause), passee sous le
    bord du panneau. Elles ont leur place : jamais sur le panneau ni sur la
    fiche de la bande, entieres une fois arrivees, meme en pause."""
    st, play = _play(size=(1536, 864))
    pygame.mouse.set_pos((300, 300))
    play.side_panel = panel
    _frames(play, 5)
    st.clock.paused = True
    play.toasts.append({"text": "La bande se scinde : 20 et 20.", "age": 0.0, "seq": -1, "hex": None, "combat": False, "kind": "survie"})
    play.toasts.append({"text": "Le printemps commence à l'équateur ; il gagne les pôles semaine après semaine.",
                        "age": 0.0, "seq": -2, "hex": None, "combat": False, "kind": "saison"})
    box = play.renderer.side_hits["box"]
    for n in (1, 3, 60):
        _frames(play, n)
        card = (play.renderer.band_hits or {}).get("box")
        rects = [r for r, _t, _l in play.renderer.toast_rects]
        assert len(rects) == 2, rects
        for r in rects:
            assert not _meets(r, box), (panel, r, box)
            assert not (card and card[2] and _meets(r, card)), (r, card)
            assert r[0] >= 0 and r[0] + r[2] <= 1536 - 60, r
    # Arrivees, en pause : entieres (la dalle a la largeur de son texte).
    for (x, y, w, h), toast, lines in play.renderer.toast_rects:
        assert w >= max(theme.font("petit").size(line)[0] for line in lines), (w, lines)


def test_the_news_wait_while_a_panel_takes_the_screen():
    """Savoirs (l'arbre) ou Peuples ouvert prennent l'ecran : les nouvelles
    passaient hors de l'ecran (a gauche, x negatif) et s'en allaient sans
    avoir ete vues. Elles attendent, et viennent a la fermeture. (Un peuple
    connu : sans aucun, Peuples est une petite fenetre contre les onglets,
    qui ne prend pas l'ecran ; 2026-12-10, septieme tour.)"""
    from src.kora import diplo
    st, play = _play(size=(1536, 864))
    diplo.make_contact(st, st.viewer, next(t for t in st.tribes if t != st.viewer), quiet=True)
    pygame.mouse.set_pos((300, 300))
    for panel in ("savoirs", "peuples"):
        play.side_panel = panel
        _frames(play, 3)
        toast = {"text": f"Une nouvelle pendant {panel}.", "age": 0.0, "seq": -1, "hex": None, "combat": False}
        play.toasts.append(toast)
        _frames(play, 600, dt=1 / 60)
        assert not play.renderer.toast_rects, play.renderer.toast_rects
        assert any(t is toast for t in play.toasts), "partie sans avoir été vue"
        play.side_panel = None
        _frames(play, 30)
        shown = [r for r, t, _l in play.renderer.toast_rects if t is toast]
        assert shown and shown[0][0] >= 0, shown
        play.toasts[:] = []


def _band_xy(play, band):
    from src.kora.globe import view_params
    from src.kora.layout import HUD_HEIGHT, band_screen_positions
    cx, cy, f, d = view_params(play.zoom, *play.screen.get_size(), HUD_HEIGHT)
    return band_screen_positions(play.state, *play.cam(), cx, cy, f, d)[band.id][:2]


def test_closing_tribe_gives_back_the_view_or_keeps_the_players():
    """« Après avoir fermé Tribu, la vue reste décalée et la moitié droite de
    l'écran est noire » (des terres jamais vues, que la vue d'avant ne
    montrait pas). Puis, au testeur du 2026-12-10 : « ouvrir Tribu ou le
    Journal déplace la carte ». Depuis le tour 7, la camera ne bouge jamais
    seule (la liste des mouvements permis : partie_ecrans) : ouvrir Tribu
    laisse la bande la ou elle etait a l'ecran, le fermer aussi, et rien ne
    se decale. Si le joueur a deplace la carte entre-temps, sa vue reste la
    sienne."""
    from test_tutoriel_gestes import _drag
    st, play = _play(size=(1536, 864))
    band = st.bands[partie_carte.first_player_band(st)]
    play.selected = band.id
    _frames(play, 5)
    before = _band_xy(play, band)
    play.side_panel = "tribu"
    _frames(play, 90)
    moved = _band_xy(play, band)
    assert abs(moved[0] - before[0]) + abs(moved[1] - before[1]) < 3, ("ouvrir Tribu ne bouge pas la carte", before, moved)
    play.side_panel = None
    _frames(play, 90)
    after = _band_xy(play, band)
    assert abs(after[0] - before[0]) + abs(after[1] - before[1]) < 3, (before, after)
    # Tribu, puis le journal, puis ferme : la vue d'avant le premier.
    play.side_panel = "tribu"
    _frames(play, 90)
    play.side_panel = "journal"
    _frames(play, 90)
    play.side_panel = None
    _frames(play, 90)
    after = _band_xy(play, band)
    assert abs(after[0] - before[0]) + abs(after[1] - before[1]) < 3, (before, after)
    # Le joueur glisse la carte, Tribu ouvert : fermer ne la lui reprend pas.
    play.side_panel = "tribu"
    _frames(play, 90)
    _drag(play, (400, 300), (300, 360), 1)
    play.spin = None
    _frames(play, 30)
    his = _band_xy(play, band)
    play.side_panel = None
    _frames(play, 90)
    kept = _band_xy(play, band)
    assert abs(kept[0] - his[0]) + abs(kept[1] - his[1]) < 3, (his, kept)


# --- le tutoriel : le joueur avance, un double clic ne saute rien ----------------------------


def _guided(step, size=(1536, 864)):
    from test_arbre_et_textes_coupes import _guided as guided
    return guided(step, size)


def _click_rect(play, rect):
    from test_corrections_testeur import _click
    _click(play, (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2))


def test_after_a_gesture_the_tutorial_waits_for_next():
    """« L'étape 4 affiche "C'est fait !" avec un bouton Suivant, puis passe
    seule à l'étape 5 environ 2 s après, sans clic. » Le geste fait, la fiche
    le dit et attend le clic du joueur, si longtemps qu'il lise."""
    from src.kora import tutoriel
    st, play = _guided("temps")
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_SPACE, mod=0, unicode=" ", scancode=0))
    for _ in range(600):
        _frames(play, 1, dt=0.05)
        if tutoriel.doing(play.ui) == "fait":
            break
    assert tutoriel.doing(play.ui) == "fait"
    _frames(play, 200, dt=0.05)
    assert tutoriel.current(play.ui).key == "temps" and tutoriel.doing(play.ui) == "fait"
    _click_rect(play, play.renderer.tuto_hits["next"])
    assert tutoriel.current(play.ui).key == "manger"


def test_a_double_click_on_next_never_skips_a_gesture():
    """« "Passer" vient se placer exactement où était "Suivant" à l'étape
    d'avant : un double-clic saute une étape. » Chaque etape, son Suivant
    clique deux fois : une etape qui demande un geste ne passe pas. ET UN
    CLIC DE PLUS AU MEME ENDROIT, PLUS TARD, NON PLUS (2026-12-13, la
    non-regression de la 0.36.0 : le joueur clique Suivant, puis reclique
    au meme endroit 1 a 20 s plus tard, par l'habitude des etapes a lire ;
    « Passer », venu a cette place, sautait « Vos gens » puis « Marcher »).
    Suivant reste a sa place, eteint jusqu'au geste fait ; Passer est un
    autre bouton, au milieu, et lui seul saute le geste."""
    from src.kora import theme, tutoriel
    for i in range(len(tutoriel.STEPS) - 2):
        if tutoriel.STEPS[i + 1].done is None:
            continue
        st, play = _guided(tutoriel.STEPS[i].key)
        if tutoriel.STEPS[i].done is not None:
            play.ui["tuto"]["done"] = True
        _frames(play, 2)
        rect = play.renderer.tuto_hits["next"]
        _click_rect(play, rect)
        assert play.ui["tuto"]["step"] == i + 1, tutoriel.STEPS[i].key
        _click_rect(play, rect)
        assert play.ui["tuto"]["step"] == i + 1, f"un double clic à {tutoriel.STEPS[i].key} saute {tutoriel.STEPS[i + 1].key}"
        # Deux secondes plus tard, la souris au meme endroit : Suivant attend
        # le geste (eteint), et le dit a la souris.
        play.now += 2.0
        _click_rect(play, rect)
        assert play.ui["tuto"]["step"] == i + 1, f"un clic de plus à la place de Suivant saute {tutoriel.STEPS[i + 1].key}"
        assert tuple(play.renderer.tuto_hits["next"]) == tuple(rect), "Suivant à sa place"
        assert theme.mouse_note_shown(), "le clic sur Suivant éteint dit ce qu'il attend"
        skip = play.renderer.tuto_hits.get("skip")
        assert skip is not None and not theme.overlap(skip, rect), ("Passer, ailleurs que Suivant", skip, rect)
        # Passer, lui, saute le geste.
        play.now += 1.0
        _click_rect(play, skip)
        assert play.ui["tuto"]["step"] == i + 2


@pytest.mark.parametrize("size", ((1280, 720), (1536, 864), (1920, 1080)))
def test_the_tutorial_card_never_covers_the_tree(size):
    """« Dans les Savoirs, la boîte du tutoriel couvre le bas gauche de
    l'arbre » (la toile bornee ne pouvait pas en sortir de dessous) : la
    fiche a sa colonne, a gauche de la toile, et ne couvre ni la toile ni la
    fiche du savoir."""
    from src.kora import theme as th
    st, play = _guided("savoirs", size)
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_t, mod=0, unicode="t", scancode=0))
    _frames(play, 8, dt=0.1)
    card = play.renderer.tuto_hits["box"]
    tech = play.renderer.side_hits["tech"]
    for what in ("view", "detail", "current", "strip"):
        assert th.overlap(card, tech[what]) == 0, (size, what, card, tech[what])
    assert card[1] + card[3] <= size[1]
    # Le tutoriel ferme, la toile reprend sa place.
    width = tech["view"][2]
    close = play.renderer.tuto_hits["close"]
    _click_rect(play, close)
    _click_rect(play, close)
    _frames(play, 2)
    assert play.renderer.side_hits["tech"]["view"][2] > width


def test_the_close_question_waits_for_its_answer_or_drops_at_another_gesture():
    """Cinquieme tour : « "Fermer le tutoriel ? Cliquez encore sur la croix"
    reste affiché après d'autres actions. » La question tombe au premier
    autre geste. Sixieme tour (2026-12-09), le testeur, 15 a 40 secondes
    entre deux gestes : « la question disparaît avant 6 s, et un second clic
    après ce délai la repose au lieu de fermer ». Elle n'a plus de temps :
    40 secondes plus tard, la souris qui a bouge, elle est la, et le second
    clic ferme."""
    from src.kora import tutoriel
    st, play = _guided("manger")
    close = play.renderer.tuto_hits["close"]
    _click_rect(play, close)
    assert tutoriel.closing(play.ui)
    pygame.mouse.set_pos((900, 300))
    play._on_event(pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1, flipped=False, precise_x=0.0, precise_y=1.0))
    _frames(play, 2)
    assert not tutoriel.closing(play.ui), "la molette ailleurs : la question tombe"
    _click_rect(play, close)
    assert tutoriel.is_open(play.ui) and tutoriel.closing(play.ui), "un clic plus tard redemande"
    play._on_event(pygame.event.Event(pygame.KEYDOWN, key=pygame.K_LSHIFT, mod=0, unicode="", scancode=0))
    _frames(play, 2)
    assert not tutoriel.closing(play.ui), "une touche : la question tombe"
    _click_rect(play, close)
    pygame.mouse.set_pos((900, 300))
    play._on_event(pygame.event.Event(pygame.MOUSEMOTION, pos=(900, 300), rel=(5, 5), buttons=(0, 0, 0)))
    _frames(play, 40 * 60)
    assert tutoriel.closing(play.ui), "40 secondes plus tard, la souris bougee : la question attend encore"
    shown = render_tutoriel_text(play)
    assert "F1 rouvrira le tutoriel" in shown, shown
    _click_rect(play, close)
    assert not tutoriel.is_open(play.ui), "le second clic, quand qu'il vienne, ferme"


# --- les accents : ce que l'outil ne savait pas trancher -----------------------------------


def _accents_tool():
    import importlib.util
    import pathlib
    path = pathlib.Path(__file__).resolve().parents[1] / "tools" / "accents.py"
    spec = importlib.util.spec_from_file_location("accents_outil", path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_no_shown_word_lacks_an_accent_the_game_writes_elsewhere(tmp_path):
    """« Campement leve » : tools/accents.py ne change que les mots qu'il
    sait trancher, et « leve » (lève ou levé ?) passait sans bruit. Un mot
    sans accent que le jeu ecrit ailleurs avec un accent est un suspect ;
    il n'y en a aucun (et l'outil le voit : « leve » a cote de « levé »)."""
    import pathlib
    from src.kora import francais
    tool = _accents_tool()
    src = pathlib.Path(events.__file__).parent
    files = [p for p in sorted(src.glob("*.py")) if p.name not in ("francais.py", "globe_gpu.py", "reel_gl.py", "nappe_gl.py")]
    assert tool.suspects(files) == [], tool.suspects(files)[:10]
    # Les mots fautifs en morceaux : tools/accents.py, passe sur les tests,
    # ne doit pas les corriger ici.
    leve, a, rodent = "le" + "ve", "a", "ro" + "dent"
    probe = tmp_path / "essai.py"
    probe.write_text(f'x = "Campement {leve}."\ny = "Le campement est levé ce matin."\n', encoding="utf-8")
    assert [s[2] for s in tool.suspects([probe])] == [leve]
    # La meme racine : « rôde » ici, « rodent » la-bas.
    probe.write_text(f'x = "Les loups {rodent} la nuit."\ny = "Le loup rôde autour du feu."\n', encoding="utf-8")
    assert [s[2] for s in tool.suspects([probe])] == [rodent]
    # Les journaux des anciennes parties (francais.convert, au chargement).
    assert francais.convert(f"Campement {leve} : sa réserve reste en cache.") == "Campement levé : sa réserve reste en cache."
    assert francais.convert("On chasse les loups " + a + " coups de pierres.") == "On chasse les loups à coups de pierres."
    assert francais.convert(f"Les loups {rodent}") == "Les loups rôdent"


# --- une etape du chemin qui se decoche le dit ------------------------------------------------


def test_a_path_step_that_comes_undone_says_why():
    """« La fuite devant l'orage décoche l'étape 3 du chemin ("Un campement
    sur une terre à cultiver") sans le dire. » Un campement se leve quand sa
    bande le quitte : l'etape dit qu'elle est a refaire, pourquoi et quand,
    sous son titre et dans une nouvelle."""
    from src.kora import objectifs, sites
    st, play = _play(size=(1536, 864))
    st.tribes[st.viewer].knowledge.add("huttes")
    band = st.bands[partie_carte.first_player_band(st)]
    camp = sites.make_camp(st, band.id)
    assert camp is not None
    play.state.__dict__.pop("_objectifs", None)
    _frames(play, 3)
    assert objectifs.chemin(st)["steps"][2]["done"]
    # La bande part (la fuite devant l'orage) : le campement se leve.
    col, row = axial_to_offset(band.position)
    _put(st, band, (col + 12) % st.world.width, row)
    sim.tick(st)
    _frames(play, 3)
    step = objectifs.chemin(st)["steps"][2]
    assert not step["done"] and step.get("lost"), step
    # Sixieme tour : la colonne en quelques mots, la date dans la bulle.
    assert step["lost"][0] == "campement levé" and "semaine" in step["lost"][1], step["lost"]
    said = [t["text"] for t in play.toasts if "est à refaire" in t["text"]]
    assert said and "étape 3" in said[0] and "levé" in said[0], [t["text"] for t in play.toasts]
    # Une fois dite, elle ne revient pas ; l'etape refaite, la ligne s'en va.
    _frames(play, 3)
    assert len([t for t in play.toasts if "est à refaire" in t["text"]]) == 1
    camp = sites.make_camp(st, band.id)
    assert camp is not None
    play.state.__dict__.pop("_objectifs", None)
    _frames(play, 3)
    step = objectifs.chemin(st)["steps"][2]
    assert step["done"] and not step.get("lost")
    # Le joueur leve le camp lui-meme (« Lever le camp », joue : l'etape
    # disait « tombé en ruine ») : elle dit que c'est lui.
    sites.abandon(st, camp.id)
    play.state.__dict__.pop("_objectifs", None)
    _frames(play, 3)
    step = objectifs.chemin(st)["steps"][2]
    assert not step["done"] and step["lost"][0] == "vous avez levé le camp", step
    said = [t["text"] for t in play.toasts if "est à refaire" in t["text"]]
    assert len(said) == 2 and "Vous avez levé" in said[-1] and "ruine" not in said[-1], said


# --- glisser l'arbre sans le repeindre ----------------------------------------------------------


def test_dragging_the_tree_does_not_repaint_it_every_frame():
    """« En glissant lentement, 31 images sur 175 dépassent 50 ms » : la
    camera etait dans la cle de la toile, chaque image d'un glisser la
    repeignait. La toile deborde de la vue ; glisser la pose decalee, et ce
    qu'elle a ecrit (les noms des cartes) suit, au pixel pres."""
    from src.kora import render_tech
    from test_arbre_et_textes_coupes import _tree
    from test_tutoriel_gestes import _send
    st, play = _tree((1536, 864))
    _frames(play, 3)
    painted = []
    real = render_tech._paint

    def paint(*a, **k):
        painted.append(1)
        return real(*a, **k)

    cam0 = tuple(play.renderer.side_hits["tech"]["cam"])
    render_tech._paint = paint
    try:
        view = play.renderer.side_hits["tech"]["view"]
        a = (view[0] + view[2] // 2 + 150, view[1] + view[3] // 2)
        _send(play, pygame.event.Event(pygame.MOUSEBUTTONDOWN, pos=a, button=1))
        steps = 0
        for k in range(1, 61):
            at = (a[0] - 5 * k, a[1] - k // 3)
            pygame.mouse.set_pos(at)
            _send(play, pygame.event.Event(pygame.MOUSEMOTION, pos=at, rel=(-5, 0), buttons=(1, 0, 0)))
            steps += 1
        _send(play, pygame.event.Event(pygame.MOUSEBUTTONUP, pos=at, button=1))
    finally:
        render_tech._paint = real
    lay = play.renderer.side_hits["tech"]
    assert abs(lay["cam"][0] - cam0[0]) * lay["cam"][2] > 150, (cam0, lay["cam"])

    assert len(painted) <= 2, f"{len(painted)} toiles peintes pour {steps} images de glisser"
    # Les noms ecrits suivent les cartes (la toile posee au bon endroit).
    for tid, (_fh, _parts, rect) in lay["names"].items():
        x, y, w, h = lay["nodes"][tid]
        assert abs(rect[0] - x) <= 1 and abs(rect[1] - y) <= 1, (tid, rect, lay["nodes"][tid])
    # Ce que l'ecran montre : la meme image qu'une toile peinte a neuf a cet
    # endroit (aux lueurs qui respirent pres).
    vx, vy, vw, vh = lay["view"]
    shifted = play.screen.subsurface((vx, vy, vw, vh)).copy()
    render_tech.forget()
    _frames(play, 1)
    fresh = play.screen.subsurface((vx, vy, vw, vh)).copy()
    differ = total = 0
    for px in range(0, vw, 7):
        for py in range(0, vh, 7):
            a, b = shifted.get_at((px, py)), fresh.get_at((px, py))
            total += 1
            differ += max(abs(a[0] - b[0]), abs(a[1] - b[1]), abs(a[2] - b[2])) > 40
    assert differ / total < 0.03, (differ, total)


def render_tutoriel_text(play) -> str:
    """Ce que la fiche du tutoriel ecrit sous son texte (la question, le
    geste, « C'est fait »)."""
    from src.kora import render_tutoriel
    return render_tutoriel.todo_text(play.ui)
