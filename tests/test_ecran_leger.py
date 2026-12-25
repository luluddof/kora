"""Un ecran leger (2026-12-20). Le joueur : « les pop up et interface de
description prennent trop de place, on s'y perd un peu niveau visuel, on
dirait un site couvert de pub tellement c'est surchargé ».

  - la carte d'abord : ce que l'interface couvre, mesure sur l'image
    (tools/carte_couverte.py) ;
  - une chose, un endroit : chaque ligne du journal a une decision (l'ecran ou
    le Journal seul, nouvelles.py) ; « rien à l'étude » ne se dit que par le
    bouton de la barre ; les vivres, par l'alerte ;
  - court, puis le detail si on le demande : la bulle du sol (deux ou trois
    lignes, la souris posee ; tout, Alt tenu), les bulles (theme.TIP_ROWS) ;
  - ce qu'il regle reste regle : le chemin plie.

Chaque test juge ce qui est DESSINE, ou la regle qui le decide."""

import ast
import os
import re
import sys
from pathlib import Path
from types import SimpleNamespace

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "tools"))

import carte_couverte
from src.kora import app, layout, learning, nouvelles, objectifs, partie, partie_carte, persist, points, render, render_objectifs, render_panels, theme, vision
from src.kora.log import LogKind
from src.kora.render import Renderer
from src.kora.sim import hover_lines, new_game
from src.kora.types import Season, Terrain
from src.kora.world import axial_to_offset, make_filled_world, offset_to_axial

# La planete n'est qu'un fond pour ces essais (conftest._planete_simple).
pytestmark = pytest.mark.planete_simple

W, H = 1536, 864
SRC = Path(__file__).resolve().parents[1] / "src" / "kora"


def _state():
    """Une partie neuve sur une plaine a l'echelle, une bande etrangere en
    vue, deux cases a l'est."""
    st = new_game(make_filled_world(480, 240, Terrain.VALLEE, wrap_x=True))
    st.clock.paused = True
    band = st.bands[partie_carte.first_player_band(st)]
    band.stock = 900.0
    col, row = axial_to_offset(band.position)
    other = next(b for b in st.bands.values() if b.tribe_id != band.tribe_id)
    other.position, other.population, other.path = offset_to_axial((col + 2) % 480, row), 24, []
    for b in (band, other):
        b.fu, b.fv = points.center(b.position)
    vision.recompute_vision(st)
    return st


def _mine(st):
    return st.bands[partie_carte.first_player_band(st)]


def _stranger(st):
    return next(b for b in st.bands.values() if b.tribe_id != st.viewer)


def _news(st, text, kind=LogKind.POLITIQUE):
    st.log.add(kind, text, st.clock.year, st.clock.week, _mine(st).position)


def _play(st=None, size=(W, H)):
    pygame.init()
    st = st or _state()
    renderer = Renderer(pygame.display.set_mode(size))
    play = partie.Play(renderer, None, app._start_view(st, partie_carte.first_player_band(st), *size))
    _frames(play, 2)
    return play


def _frames(play, n=1, dt=1 / 60):
    for _ in range(n):
        play.now += dt
        play._frame(dt)


@pytest.fixture
def mouse(monkeypatch):
    """La souris et les touches tenues, posees par le test."""
    box = SimpleNamespace(at=(0, 0), mods=0)
    monkeypatch.setattr(pygame.mouse, "get_pos", lambda: box.at)
    monkeypatch.setattr(pygame.key, "get_mods", lambda: box.mods)
    return box


@pytest.fixture
def watch():
    got = carte_couverte.Watch().install()
    yield got
    got.remove()


# --- A : la carte d'abord -----------------------------------------------------------------


def test_the_interface_covers_little_of_the_map(watch, mouse):
    """Au repos, une bande choisie, a la taille de son ecran : 7 % au plus
    hors de la fiche, et 12 % avec une fiche de 380 x 140 (avant : 21 a 35 %,
    la fiche 15 ; les nouvelles jusqu'a 6, la bulle du sol 5)."""
    play = _play()
    play.selected = _mine(play.state).id
    mouse.at = (W // 2, H // 3)
    for k in range(4):
        _news(play.state, f"Les Nomou et les Akor{k} font la paix.")
    play.last_log_seq = play.state.log.seq - 4
    _frames(play, 40)
    assert play.renderer.hover_rect, "la bulle du sol est là"
    got = carte_couverte.measure(play.renderer, watch.rects)
    said = carte_couverte.words(got)
    assert got["parts"]["la fiche"] > 0, said
    assert got["hors_fiche"] <= 0.07, said
    assert got["hors_fiche"] + 380 * 140 / (W * (H - layout.HUD_HEIGHT)) <= 0.12, said


def test_the_measure_never_counts_twice():
    assert carte_couverte.union_area([(0, 0, 10, 10), (5, 5, 10, 10), (0, 0, 10, 10)], (0, 0, 100, 100)) == 175
    assert carte_couverte.union_area([(-50, 0, 60, 10)], (0, 0, 100, 100)) == 100, "hors de l'écran : rien"


# --- B : une chose, un endroit --------------------------------------------------------------

# Ce que valent les trous des textes du code, quand X n'y suffit pas.
_WRITERS = {"note", "note_all", "_note", "_log", "_tell"}


def _texts(node) -> list[str]:
    """Les textes possibles d'une expression ; un trou vaut X, un mot qui
    s'accorde (« bande{'s' if n > 1 else ''} ») ses deux formes."""
    if isinstance(node, ast.Constant):
        return [node.value] if isinstance(node.value, str) else []
    if isinstance(node, ast.JoinedStr):
        out = [""]
        for part in node.values:
            inner = part.value if isinstance(part, ast.FormattedValue) else part
            got = (_texts(inner) or ["X"]) if isinstance(inner, (ast.Constant, ast.IfExp, ast.JoinedStr)) else ["X"]
            out = [a + b for a in out for b in got][:64]
        return out
    if isinstance(node, ast.IfExp):
        return _texts(node.body) + _texts(node.orelse)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        return [a + b for a in (_texts(node.left) or ["X"]) for b in (_texts(node.right) or ["X"])]
    return []


def _journal_lines():
    """(le fichier, la ligne, le texte) de chaque ligne que le jeu ecrit au
    journal, lue dans le code."""
    for path in sorted(SRC.glob("*.py")):
        tree = ast.parse(path.read_text(encoding="utf-8"))
        for fn in (n for n in ast.walk(tree) if isinstance(n, ast.FunctionDef)):
            named: dict = {}
            for n in ast.walk(fn):
                if isinstance(n, ast.Assign) and len(n.targets) == 1 and isinstance(n.targets[0], ast.Name):
                    named.setdefault(n.targets[0].id, []).extend(_texts(n.value))
            for n in ast.walk(fn):
                if not isinstance(n, ast.Call):
                    continue
                name = n.func.attr if isinstance(n.func, ast.Attribute) else getattr(n.func, "id", "")
                if name not in _WRITERS:
                    continue
                for arg in n.args:
                    for text in named.get(arg.id, []) if isinstance(arg, ast.Name) else _texts(arg):
                        if len(text) >= 10 and " " in text.strip():
                            yield path.name, n.lineno, text


def test_every_journal_line_has_its_place():
    """UNE CHOSE, UN ENDROIT : une ligne nouvelle du journal demande une
    decision (nouvelles.RULES : l'ecran, ou le Journal seul parce qu'un autre
    endroit le dit deja), sinon elle redevient une pub sur la carte."""
    lines = list(_journal_lines())
    assert len(lines) > 100, "le code se lit"
    # Deux trous qui ne sont pas des noms : la saison, le niveau d'un batiment.
    holes = (("X commence.", "L'hiver commence."), (", niveau X", ", niveau 2"))

    def filled(text):
        for hole, real in holes:
            text = text.replace(hole, real)
        return text

    unknown = sorted({(f, n, t) for f, n, t in lines if nouvelles.rule_of(filled(t)) is None})
    assert not unknown, "sans décision dans nouvelles.RULES : " + "\n".join(f"{f}:{n} {t}" for f, n, t in unknown)


def test_what_the_screen_already_says_stays_in_the_journal():
    for text in (
        "L'hiver commence.",
        "Famine : 3 morts dans la bande d'Ilta.",
        "Disette : la bande d'Ilta n'a plus que 2 semaines de vivres.",
        "Le clan de Diar met 120 vivres à l'abri : la cache en garde 120.",
    ):
        assert not nouvelles.on_screen(text), text
    for text in ("Nouveau savoir : Cueillette. +10 % de cueillette.", "Une crise commence : le grand hiver.", "Ilta, votre chef, est mort."):
        assert nouvelles.on_screen(text), text
    assert nouvelles.on_screen("Une ligne que personne n'a classée."), "mieux vaut la voir"


def test_two_news_at_most_two_lines_each(mouse):
    """Dix lignes d'un coup : deux dalles, deux lignes au plus, les graves
    d'abord ; le texte entier dans la bulle ; le journal garde les dix."""
    play = _play()
    st = play.state
    long = "Les Nomou attaquent le camp des Akor, qui se défend jusqu'au soir et perd la moitié de ses réserves d'hiver, puis s'en va vers le nord."
    first = st.log.seq
    play.last_log_seq = first
    for text in [long] + [f"Les Nomou et les Akor{k} font la paix." for k in range(8)] + ["Nouveau savoir : Cueillette. +10 % de cueillette : le petit gibier compte."]:
        _news(st, text, LogKind.COMBAT if "attaquent" in text else LogKind.POLITIQUE)
    _frames(play, 30)
    rects = play.renderer.toast_rects
    assert 1 <= len(rects) <= partie.MAX_TOASTS == 2
    for (_x, _y, _w, h), _t, lines in rects:
        assert h <= 56 and (not isinstance(lines, (list, tuple)) or len(lines) <= 2), "deux lignes"
    assert any("Savoir appris : Cueillette." in t["forms"] for _r, t, _l in rects)
    assert len([e for e in st.log.entries if e.seq > first]) == 10, "le journal garde tout"
    _frames(play, 1)
    for _ in range(60):
        _frames(play, 1, 0.1)
    assert not play.renderer.toast_rects or st.clock.paused, "elles partent vite"


def test_a_grave_news_is_not_pushed_out():
    grave = {"text": "g", "rank": 0}
    news = [grave] + [{"text": str(k), "rank": 1} for k in range(5)]
    kept = partie.keep_toasts(news)
    assert grave in kept and len(kept) == 2 and kept[-1]["text"] == "4"


def test_nothing_under_study_is_said_once(monkeypatch):
    """« Rien à l'étude » : le bouton « Choisir un savoir » de la barre, et lui
    seul (avant : une alerte, un onglet qui brille, une nouvelle, le bouton)."""
    st = _state()
    st.tribes[st.viewer].learning = None
    monkeypatch.setattr(learning, "available", lambda state, tid: ["cueillette"])
    assert objectifs.research_idle(st, st.viewer), "un savoir peut s'apprendre"
    assert not [a for a in objectifs.alertes(st) if "savoir" in a["key"] or "étude" in a["text"]]
    play = _play(st)
    glowing = []
    real = play.renderer._draw_tab
    play.renderer._draw_tab = lambda rect, label, active, alert, icon, *a, **k: (glowing.append(label) if alert else None, real(rect, label, active, alert, icon, *a, **k))[1]
    _frames(play, 3)
    assert "Savoirs" not in glowing
    assert not [t for t in play.toasts if "étude" in t["text"]]
    accounts = render._hud_accounts(st)
    assert not any(acc.get("badge") for acc in accounts), "plus de pastille à côté des vivres"


# --- la colonne de gauche ---------------------------------------------------------------------


def test_the_village_path_is_one_line_and_stays_as_he_left_it(mouse):
    """Plie par defaut (l'etape en cours, son rang) ; un clic le deplie ;
    reglages.json s'en souvient pour la partie suivante."""
    play = _play()
    box = play.renderer.goal_box
    assert box and box[3] <= 30, ("une ligne", box)
    at = (box[0] + box[2] // 2, box[1] + box[3] // 2)
    mouse.at = at
    for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP):
        play._on_event(pygame.event.Event(kind, pos=at, button=1))
    _frames(play, 2)
    assert play.renderer.goal_box[3] > 60, "déplié"
    assert persist.load_prefs()[render_objectifs.FOLD_PREF] is False
    again = _play()
    assert again.renderer.goal_box[3] > 60, "une autre partie : toujours déplié"


def test_the_path_moves_on_once_the_seeds_are_known():
    """« Savoir appris : Premières semailles » a l'ecran, et l'etape disait
    encore « Apprendre Premières semailles » : le village demande aussi la
    sedentarite, l'etape la nomme."""
    st = _state()
    st.tribes[st.viewer].knowledge.update(("huttes", "fumage", "cueillette"))
    goal = objectifs.chemin(st)
    assert goal["steps"][goal["current"]]["title"] == "Apprendre Premières semailles"
    st.tribes[st.viewer].knowledge.add("semis")
    goal = objectifs._chemin(st, st.tribes[st.viewer])
    step = goal["steps"][goal["current"]]
    assert step["title"] == "Adopter la sédentarité" and step["tech"] == "sedentarite" and not step["done"]


def test_three_alerts_at_most_one_line_each(monkeypatch, mouse):
    """Cinq alertes : trois lignes d'une meme hauteur, puis « et 2 autres »
    (avant : quatre, en deux lignes ; la plus grave reste la premiere :
    objectifs._alertes les range)."""
    play = _play()
    rows = [{"key": f"part:{k}", "tone": "danger" if k == 0 else "alerte", "text": f"Alerte {k}", "icon": "vivres", "action": f"band:{k}"} for k in range(5)]
    monkeypatch.setattr(objectifs, "alertes", lambda st: rows)
    said = []
    real = theme.text
    monkeypatch.setattr(theme, "text", lambda surf, text, *a, **k: (said.append(text), real(surf, text, *a, **k))[1])
    _frames(play, 2)
    assert objectifs.MAX_ALERTS == 3
    hits = [rect for rect, action in play.renderer.alert_hits if str(action).startswith("band:")]
    assert len(hits) == 4 and all(h[3] <= 30 for h in hits) and hits[3][2] < 100, hits
    assert "et 2 autres" in said and not any(t.startswith("Alerte 3") for t in said)
    # La souris sur « et 2 autres » : elle les nomme, un clic mene a la premiere.
    assert render_objectifs.alert_hit(play.renderer, hits[3][0] + 9, hits[3][1] + 9) == "band:3"
    mouse.at = (hits[3][0] + 20, hits[3][1] + 9)
    _frames(play, 60)
    tip = [line for _box, lines in theme.tips_seen() for line in lines]
    assert any("Alerte 3" in t for t in tip) and any("Alerte 4" in t for t in tip), tip
    assert play.renderer.hover_rect is None, "pas la bulle du sol dessous"
    assert objectifs.GRAVITY["danger"] < objectifs.GRAVITY["alerte"]


def test_a_card_in_its_last_week_is_red(mouse, monkeypatch):
    """Le temps ne s'arrete plus seul : une carte a decider se voit dans la
    colonne, une ligne (son nom, ses semaines), rouge sa derniere semaine."""
    assert render_panels.CARD_H <= 30
    assert render_panels.card_last(1) and render_panels.card_last(0) and not render_panels.card_last(2)
    assert render_panels.deadline_text(12, short=True) == "12 sem."
    assert render_panels.deadline_text(1, short=True) == "dernière semaine"


# --- C : court, puis le detail si on le demande ----------------------------------------------


def test_the_ground_bubble_waits_then_leaves(mouse):
    """La bulle du sol vient la souris posee, pas sous chaque pas ; elle s'en
    va des qu'elle repart ; une main qui tremble ne la chasse pas."""
    play = _play()
    r = play.renderer
    mouse.at = (W // 2, 200)
    _frames(play, 2)
    assert not r.hover_rect, "pas tout de suite"
    _frames(play, int(render.HOVER_REST * 60) + 3)
    assert r.hover_rect, "la souris posée"
    mouse.at = (W // 2 + 2, 201)
    _frames(play, 1)
    assert r.hover_rect, "un tremblement"
    mouse.at = (W // 2 + 30, 230)
    _frames(play, 1)
    assert not r.hover_rect, "elle repart : plus de bulle"


def test_the_ground_bubble_is_short_and_alt_says_it_all(mouse):
    play = _play()
    play.selected = None
    r = play.renderer
    from test_donnees_et_etiquettes import _pawn

    mouse.at = _pawn(play, _stranger(play.state))[:2]
    _frames(play, 40)
    assert r._hover_card is not None, "la bulle d'une bande étrangère"
    info, _x, _y, w, h = r._hover_card
    rows = hover_lines(info)
    assert rows[0].startswith("Vallée · nourriture ") and rows[1].startswith("Les ") and "· 24" in rows[1], rows
    assert 2 <= len(rows) <= 3 and h <= 80 and w <= 280, (w, h)
    mouse.mods = pygame.KMOD_ALT
    _frames(play, 1)
    info, _x, _y, w2, h2 = r._hover_card
    assert h2 > h + 40, "Alt tenu : tout"
    lines = r._inspect_lines(info)
    assert any("hiver" in line for line in lines)
    assert not [line for line in lines if line.startswith("Saison")], "la barre la dit déjà"
    mouse.mods = 0
    _frames(play, 1)
    assert r._hover_card[4] == h, "lâché : la bulle courte"


def test_hover_lines_say_the_ground_then_who():
    base = {"terrain_fr": "Jungle", "food": 2.14, "visible": True, "season": Season.ETE, "season_fr": "Été", "zone": ["Influence : Vous (cœur)", "…"], "site": []}
    assert hover_lines(base) == ["Jungle · nourriture 2,1", "Influence : Vous (cœur)"]
    mine = {"population": 24, "ally": True}
    assert hover_lines(base | {"bands": [mine, mine | {"population": 14}]})[1] == "Vous · 24 et 14"
    foe = {"population": 40, "ally": False, "name": "Nomou", "hostile": True}
    assert hover_lines(base | {"bands": [foe]})[1] == "Les Nomou · 40 · en guerre"
    many = base | {"bands": [foe, foe | {"name": "Akor"}, foe | {"name": "Ule"}], "site": ["Campement (Vous)", "Vivres : 246 / 600"], "farm": True}
    assert len(hover_lines(many)) == 3 and hover_lines(many)[0].endswith("à cultiver")
    unseen = hover_lines(base | {"visible": False, "bands": [foe]})
    assert "environ" in unseen[0] and "Nomou" not in " ".join(unseen), "hors de vue : pas les gens"


def test_a_bubble_has_six_rows_and_alt_gives_the_rest(mouse):
    """La bulle commune (theme.tooltip) : TIP_ROWS lignes au plus, le geste
    (en orange) reste, la derniere dit « Alt : la suite » ; Alt tenu, tout."""
    pygame.init()
    surf = pygame.display.set_mode((W, H))
    theme.reset()
    lines = [("Un titre", theme.C.os, "petit_gras")] + [(f"Ligne {k}", theme.C.lin, "mini") for k in range(12)] + [("Clic : y aller", theme.C.braise, "mini")]

    def shown():
        rows = theme._short_rows(lines, 300, False, theme.TIP_ROWS)
        return [row[0] for row in rows]

    rows = shown()
    assert len(rows) == theme.TIP_ROWS
    assert rows[0] == "Un titre" and rows[-2:] == ["Clic : y aller", theme.MORE_ROW]
    short = theme.tooltip(surf, lines, 20, 20, 300)
    mouse.mods = pygame.KMOD_ALT
    assert len(shown()) == 14
    assert theme.tooltip(surf, lines, 20, 20, 300)[3] > short[3]
    mouse.mods = 0
    assert theme._short_rows(lines[:3], 300, False, 6) == theme._tip_rows(lines[:3], 300), "courte : telle quelle"


def test_the_bar_bubbles_are_short():
    """La bulle des vivres : le total, sa tendance, et seulement les bandes en
    danger (avant : dix lignes, une par bande)."""
    pygame.init()
    pygame.display.set_mode((W, H))
    st = _state()
    food = {acc["key"]: acc for acc in render._hud_accounts(st)}["vivres"]
    assert len(food["tip"]) <= 3 and food["tip"][0][0].startswith("Vivres : "), food["tip"]
    assert len(food["tip_all"]) >= len(food["tip"]), "Alt : toutes"
    _mine(st).stock = 0.0
    st.__dict__.pop("_objectifs", None)
    account = objectifs.food_account(st, st.viewer)
    assert len(account["short"]) <= 2 * objectifs.SHORT_FOOD + 1
    for acc in render._hud_accounts(st):
        assert len(acc["tip"]) <= 2 * objectifs.SHORT_FOOD + 2, acc["key"]


def test_the_map_button_is_small(mouse):
    """« Carte : Influence » : l'icone et le nom ; sa liste au clic."""
    play = _play()
    rect = play.renderer.mode_hits["button"]
    assert rect[2] <= 130 and rect[3] <= 30
    for tab in play.renderer.side_hits["tabs"].values():
        assert tab[3] <= 56


def test_every_rule_says_why():
    for pattern, decision, why in nouvelles.table():
        re.compile(pattern)
        assert decision in (nouvelles.JOURNAL, nouvelles.ECRAN, nouvelles.GRAVE) and why, pattern


# --- ce que le jeu joue a montre (2026-12-20, sa partie, un an) ---------------------------------


def test_a_half_gone_news_finishes_leaving_in_a_pause(mouse):
    """La pause venue pendant qu'une nouvelle s'effacait : un fantome gris
    restait dans le coin toute la pause. Elle finit de partir ; une nouvelle
    entiere, elle, attend la reprise."""
    play = _play()
    st = play.state
    _news(st, "Nouveau savoir : Cueillette. +10 % de cueillette.", LogKind.DECOUVERTE)
    _frames(play, 30)
    st.clock.paused = True
    toast = next(t for t in play.toasts if "Cueillette" in t["text"])
    toast["age"] = 1.0
    _frames(play, 120)
    assert any(t is toast for t in play.toasts) and toast["age"] == 1.0, "entière : elle attend"
    toast["age"] = partie.TOAST_LIFE - 0.4
    _frames(play, 60)
    assert not any(t is toast for t in play.toasts), "à moitié effacée : elle part"


def test_a_hunger_still_far_is_said_by_the_short_bubble(monkeypatch):
    """« Aucune bande menacée » au-dessus de « −20 en hiver » (Alt tenu) : la
    bulle courte des vivres nomme la premiere faim annoncee, meme loin."""
    st = _state()
    band = _mine(st)
    food = {"tone": "bon", "text": "", "danger": 0, "rows": [("La bande d'Ilta : 488 vivres, vide en hiver (38 sem.)", "info"), ("Le clan de Diar : 300 vivres, passe l'hiver", "bon")],
            "said": ["−20 en hiver · Scinder : une moitié au repère", ""]}
    monkeypatch.setattr(objectifs, "food_state", lambda state, tid: food)
    short = [text for text, _tone in objectifs.food_account(st, band.tribe_id)["short"]]
    assert "38 sem." in short[0] and "−20 en hiver" in short[1] and len(short) == 2, short
    food["said"] = ["", ""]
    assert [t for t, _tone in objectifs.food_account(st, band.tribe_id)["short"]] == ["Aucune bande menacée."]


def test_the_name_of_a_card_comes_before_its_delay(monkeypatch, mouse):
    """« Une famille err...   dernière semaine » : le nom en entier d'abord, le
    rouge dit deja la fin."""
    from src.kora import events
    drawn = []
    real = theme.text
    monkeypatch.setattr(theme, "text", lambda surf, text, *a, **k: drawn.append(text) or real(surf, text, *a, **k))
    play = _play()
    st = play.state
    monkeypatch.setattr(render_panels, "column_cards", lambda state, ui: [SimpleNamespace(uid=901, event_id="visiteurs", deadline=state.tick_count + 1)])
    title = events.EVENTS["visiteurs"].title
    width = theme.font("petit_gras").size(title)[0]
    assert width <= layout.COL_W - 54 - theme.font("mini_gras").size("1 sem.")[0], width
    drawn.clear()
    _frames(play, 1)
    assert title in drawn and "1 sem." in drawn and "dernière semaine" not in drawn, drawn
    assert st.tick_count >= 0


def test_a_default_choice_always_says_what_was_chosen():
    """Joue a la fusion (2026-12-20) : « Décidé d'office (Une famille
    errante). » : la ligne trop longue perdait LE CHOIX. Pour chaque carte et
    chaque choix, toutes ses formes le disent."""
    from src.kora import events

    for ev in events.EVENTS.values():
        for option in ev.options:
            got = nouvelles.forms(f"Décidé d'office ({ev.title}) : {option.label}.")
            assert all(option.label.rstrip(".!?") in form for form in got), (ev.id, got)


@pytest.mark.parametrize("text, needed", [
    ("Votre peuple a adopté le grand tournant La sédentarité : tout un pan de savoirs s'ouvre.", "La sédentarité"),
    ("La famille rejoint le clan de Netali : −43 vivres, +7 personnes.", "+7 personnes"),
    ("La dispute a tourné à la bagarre : il y a des morts.", "morts"),
    ("Un grand tournant est à votre portée : La sédentarité. Encore jamais découvert : personne au monde ne le connaît.", "La sédentarité"),
])
def test_a_news_keeps_what_matters_on_the_screen(mouse, text, needed):
    """Le testeur 1 de la 0.37 : une ligne seule perdait le nom du tournant,
    les morts, les gens gagnes. Deux lignes au plus, et l'essentiel y est."""
    play = _play()
    _news(play.state, text, LogKind.DECOUVERTE)
    _frames(play, 30)
    drawn = [line for (_rect, _t, lines) in play.renderer.toast_rects for line in lines]
    assert needed in " ".join(drawn), drawn


def test_a_hunger_alert_counts_its_dead():
    """Le testeur 1 de la 0.37, vitesse 5 : 353 gens puis 318, et rien a
    l'ecran ne disait combien de morts (la nouvelle est au Journal)."""
    st = _state()
    band = _mine(st)
    assert objectifs.starved(st, band, "X meurt de faim", "X") == "X meurt de faim"
    band.famine_dead = [[st.tick_count, 5]]
    assert objectifs.starved(st, band, "X meurt de faim", "X") == "X : 5 morts de faim"


def test_a_card_lights_up_when_it_comes_and_turns_red_in_time():
    """Rien n'arrete plus le temps pour une carte : a la vitesse 5, le rouge
    dure plus d'une seconde, l'orange deux, son arrivee trois."""
    from src.kora.clock import WEEKS_PER_SECOND

    assert render_panels.CARD_RED >= WEEKS_PER_SECOND[5] and render_panels.CARD_SOON >= 2 * WEEKS_PER_SECOND[5]
    assert render_panels.CARD_NEW_S >= 2.0


def test_the_open_path_says_its_steps_whole(mouse):
    """Le testeur 1 de la 0.37 : « Huttes et campeme… »."""
    play = _play()
    play.ui["goal_folded"] = False
    _frames(play, 2)
    goal = objectifs.chemin(play.state)
    font = theme.font("mini_gras")
    for i, step in enumerate(goal["steps"]):
        assert font.size(f"{i + 1}. {step['title']}")[0] <= render_objectifs.GOAL_W - 44, step["title"]
    assert play.renderer.goal_box[2] == render_objectifs.GOAL_W


def test_the_mouse_on_a_remembered_village_out_of_sight():
    """Le testeur 2 de la 0.37 : la souris sur un village connu mais hors de
    vue ARRETAIT LE JEU (en 0.36.1 aussi) : le souvenir a gagne son point, et
    la bulle en attendait six valeurs."""
    from src.kora import memory, sim, sites
    from src.kora.vision import vision_of

    st = _state()
    foe = _stranger(st)
    foe.position = offset_to_axial((axial_to_offset(_mine(st).position)[0] + 60) % 480, axial_to_offset(_mine(st).position)[1])
    site = sites.Site(901, "village", foe.tribe_id, foe.position)
    st.sites[site.id] = site
    vis = vision_of(st, st.viewer)
    vis.sites[site.id] = memory._entry(st, site)
    vis.explored.add(foe.position) if hasattr(vis.explored, "add") else None
    assert foe.position not in vis.visible
    info = sim.hex_inspect(st, foe.position)
    assert info["site"] and info["site"][0].startswith("Village des"), info["site"]
    assert hover_lines(info)


def test_a_default_choice_says_with_whom(mouse):
    """Le testeur 2 de la 0.37 : « D'office : Accepter l'alliance. » : avec
    qui ? La ligne d'apres le dit ; l'ecran la prend."""
    play = _play()
    play.last_log_seq = play.state.log.seq
    _news(play.state, "Décidé d'office (Une offre d'alliance) : Accepter l'alliance.", LogKind.DECOUVERTE)
    _news(play.state, "Vous voilà alliés des Lilimae.", LogKind.DECOUVERTE)
    _frames(play, 30)
    drawn = [" ".join(lines) for (_rect, _t, lines) in play.renderer.toast_rects]
    assert drawn == ["D'office : Vous voilà alliés des Lilimae."], drawn


def test_a_war_that_lasts_keeps_its_line():
    """Le testeur 2 de la 0.37 : l'alerte de la guerre s'en allait apres huit
    semaines, la guerre continuait."""
    from src.kora import diplo, guerre

    st = _state()
    foe = _stranger(st).tribe_id
    diplo.make_contact(st, st.viewer, foe)
    guerre.declare_war(st, st.viewer, foe)
    st.__dict__.pop("_objectifs", None)
    st.tick_count += 40
    said = [a["text"] for a in objectifs.alertes(st) if a["key"] == "guerre"]
    assert said and said[0].startswith("En guerre contre"), said


def test_the_odds_say_why():
    """Le testeur 2 de la 0.37 : « 0,49 contre 1 » sans sa raison."""
    preview = {"title": "Attaquer les Nomou (Arli) : clic droit", "ratio": 0.5, "word": "défavorable", "blocked": "", "rows": [
        ("Rapport de force : 0,49 contre 1, défavorable", "mauvais"), ("Vos combattants : 28", "note"), ("Les leurs : 24", "note"),
        ("Leur abri : palissade x1,9", "note"), ("Moral : le vôtre 99, le leur 104", "note"), ("Trajet : environ 2 sem.", "note")]}
    said = [text for text, _col, _font in render.preview_rows(preview, False)]
    assert "Leur abri : palissade x1,9" in said and "Vos combattants : 28" in said and "Trajet : environ 2 sem." not in said


def test_a_grave_card_does_not_look_like_a_small_one():
    """Le testeur 3 de la 0.37 : deux alliances manquees parmi les petites
    cartes, et une petite en rouge passait pour urgente."""
    from src.kora import events, render_panels

    grave = {e.id for e in events.EVENTS.values() if render_panels.card_grave(e)}
    assert {"conquete", "exige_soumission", "offre_alliance", "ravage_subi", "offre_paix_blanche"} <= grave
    assert not {"belle_veine", "fete_mariages", "colporteurs", "offre_commerce", "grotte"} & grave
    assert set(render_panels.GRAVE_CARDS) <= set(events.EVENTS), "des cartes qui existent"
