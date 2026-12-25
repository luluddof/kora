"""« CA CLOCHE » (2026-12-25) : le mode debug (--debug et un code), sa touche
F8, ce qu'elle garde (cloche.py, signalement.py), et l'outil qui relit
(tools/signalements.py). Par la vraie boucle (app.play, app.title_screen).

LE DEPOT EST PUBLIC : le vrai code n'est ecrit dans aucun essai ; ils posent
le leur (code). Le dernier essai verifie qu'aucun fichier de git ne le dit."""

import io
import json
import os
import struct
import subprocess
import sys
import zipfile
from pathlib import Path

os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import pygame
import pytest

from src.kora import app, cloche, glisse, partie, partie_carte, persist, session, signalement
from src.kora.persist import load_game, loads_game, save_text
from src.kora.render import Renderer
from src.kora.sim import new_game, tick
from src.kora.types import Terrain
from src.kora.world import make_filled_world

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))

import code_debug  # noqa: E402
import signalements  # noqa: E402

W, H = 1536, 864
ESSAI = "ESSAI234"  # un code d'essai, pas le vrai


@pytest.fixture(autouse=True)
def _chacun_chez_soi(tmp_path, monkeypatch):
    """Le mode eteint avant et apres ; les signalements et la sauvegarde dans
    un dossier a soi ; un code d'essai, vite verifie."""
    monkeypatch.setattr(signalement, "CODE_SEL", "00ff" * 8)
    monkeypatch.setattr(signalement, "CODE_TOURS", 1000)
    monkeypatch.setattr(signalement, "CODE_EMPREINTE", signalement.empreinte(ESSAI, "00ff" * 8, 1000))
    chemin = tmp_path / "Kora" / "saves" / "kora.json"
    monkeypatch.setattr(persist, "default_save_path", lambda: chemin)
    monkeypatch.setattr(partie, "default_save_path", lambda: chemin)
    monkeypatch.setattr(persist, "error_path", lambda: tmp_path / "kora_erreur.txt")
    cloche.eteindre()
    pygame.init()
    pygame.event.clear()
    yield
    if cloche.MODE is not None:
        cloche.MODE.depot.wait()
    cloche.eteindre()


def _sol():
    return make_filled_world(48, 36, Terrain.VALLEE, wrap_x=True)


def _monde(graine):
    return new_game(_sol(), setup={"seed": graine})


def _key(k, mod=0):
    return pygame.event.Event(pygame.KEYDOWN, key=k, mod=mod, unicode="", scancode=0)


def _up(k):
    return pygame.event.Event(pygame.KEYUP, key=k, mod=0, unicode="", scancode=0)


def _texte(s):
    """Ce qu'envoie un clavier : la touche ET la lettre."""
    out = []
    for ch in s:
        try:
            k = pygame.key.key_code(ch.lower())
        except ValueError:
            k = 0
        out += [_key(k), pygame.event.Event(pygame.TEXTINPUT, text=ch), _up(k)]
    return out


def _clic(at):
    return [pygame.event.Event(kind, pos=at, button=1) for kind in (pygame.MOUSEBUTTONDOWN, pygame.MOUSEBUTTONUP)]


def _centre(rect):
    return (rect[0] + rect[2] // 2, rect[1] + rect[3] // 2)


F8 = _key(pygame.K_F8)
ENTREE, ECHAP = _key(pygame.K_RETURN), _key(pygame.K_ESCAPE)


class _Clock:
    def tick(self, fps=0) -> int:
        return 16


def _scenario(monkeypatch, etapes):
    """pygame.event.get rend les evenements d'une etape par image, puis QUIT.
    Une etape : une liste, ou une fonction (elle peut verifier) qui en rend
    une."""
    suite = iter(etapes)

    def get(*_a, **_k):
        try:
            etape = next(suite)
        except StopIteration:
            return [pygame.event.Event(pygame.QUIT)]
        evenements = (etape() if callable(etape) else etape) or []
        for e in evenements:
            if hasattr(e, "pos"):
                pygame.mouse.set_pos(e.pos)
        return evenements

    monkeypatch.setattr(pygame.event, "get", get)


def _jouer(monkeypatch, etapes, st=None, mp=None):
    st = st or _monde(11)
    renderer = Renderer(pygame.display.set_mode((W, H)))
    _scenario(monkeypatch, etapes)
    boot = app._start_view(st, partie_carte.first_player_band(st), W, H)
    app.play(renderer, _Clock(), boot, mp)
    if cloche.MODE is not None:
        cloche.MODE.depot.wait()
    return st


def _la_partie(monkeypatch):
    """La partie (Play) que app.play va creer : une boite."""
    boite = []
    vrai = partie.Play.__init__

    def init(self, *a, **k):
        boite.append(self)
        vrai(self, *a, **k)

    monkeypatch.setattr(partie.Play, "__init__", init)
    return boite


def _monde_dit(st) -> dict:
    """La partie, a comparer : sa sauvegarde, sans l'ordre ou elle ecrit les
    lieux epuises (un ensemble : une semaine defaite l'ecrit dans un autre
    ordre, la meme)."""
    dit = json.loads(save_text(st, {}))
    dit["exhaustion"].sort()
    return dit


def _zips(tmp_path):
    return sorted((tmp_path / "Kora" / "signalements").glob("*.zip"))


def _rien(n=1):
    return [[] for _ in range(n)]


def _pixels(surf):
    return pygame.image.tobytes(surf, "RGB")


# --- le lancement et le code --------------------------------------------------------


def test_the_command_line_asks_for_the_debug_mode():
    assert signalement.demande([]) == (False, "")
    assert signalement.demande(["--debug"]) == (True, "")
    assert signalement.demande(["--debug=abc"]) == (True, "abc")
    assert signalement.demande(["--inconnu", "partie.json", "-x", "--debugger", ""]) == (False, "")


def test_without_debug_nothing_exists(monkeypatch, tmp_path):
    """Ni touche, ni marque, ni image gardee, ni fichier : les crochets
    rendent la main, et F8 n'est qu'une touche que le jeu ne connait pas."""
    renderer = Renderer(pygame.display.set_mode((W, H)))
    for args in ((), ["--inconnu", "x"]):
        assert cloche.entrer(renderer, _Clock(), args) is True
        assert cloche.MODE is None
    evenements = [F8]
    assert cloche.trier(evenements, None) is evenements, "la liste même : aucun travail"
    screen = renderer.screen
    screen.fill((10, 20, 30))
    avant = _pixels(screen)
    cloche.poser(screen, renderer)
    cloche.charge("...")
    cloche.cacher((0, 0, 10, 10))
    assert _pixels(screen) == avant and not cloche.tient()
    images = []

    def voir():
        images.append(_pixels(pygame.display.get_surface().subsurface((W - 70, H - 50, 70, 50))))

    st = _monde(11)
    st.clock.paused = True
    _jouer(monkeypatch, _rien(4) + [voir, [F8], *_rien(3), voir], st)
    assert images[0] == images[1], "F8 ne change rien"
    assert not _zips(tmp_path) and not (tmp_path / "Kora" / "signalements").exists()


def test_main_hands_its_arguments_to_the_game():
    source = (ROOT / "main.py").read_text(encoding="utf-8")
    assert "run(sys.argv[1:])" in source


def test_the_right_code_only():
    assert signalement.code_bon(ESSAI)
    assert signalement.code_bon(" essai-234 "), "on l'écrit comme on veut"
    for faux in ("", "ESSAI235", "ESSAI23", "é", "x" * 5000):
        assert not signalement.code_bon(faux)


def test_no_code_in_the_source_opens_nothing(monkeypatch):
    monkeypatch.setattr(signalement, "CODE_EMPREINTE", "")
    assert not signalement.code_bon(ESSAI) and not signalement.code_bon("")


def test_the_code_screen(monkeypatch):
    """Un mauvais code se dit et se retape ; le bon allume le mode ; Echap
    joue sans ; fermer la fenetre quitte ; --debug=CODE ne demande rien."""
    renderer = Renderer(pygame.display.set_mode((W, H)))
    notes = []
    dessiner = cloche._dessiner_le_code
    monkeypatch.setattr(cloche, "_dessiner_le_code", lambda s, c, note, e: notes.append(note) or dessiner(s, c, note, e))

    def entrer(etapes, args=("--debug",)):
        notes.clear()
        _scenario(monkeypatch, etapes)
        return cloche.entrer(renderer, _Clock(), args)

    assert entrer([_texte("nonnon22"), [ENTREE], [], [], _texte("Essai234"), [ENTREE], []]) and cloche.MODE is not None
    assert any("pas le bon code" in n for n in notes)
    assert entrer([_texte("x"), [ECHAP]]) and cloche.MODE is None, "jouer sans debug"
    assert entrer([[ENTREE], [], [ECHAP]]) and cloche.MODE is None, "un champ vide ne valide pas"
    assert not entrer([[]]) and cloche.MODE is None, "la fenêtre fermée : le jeu se ferme"
    assert entrer([], ("--debug=" + ESSAI,)) and cloche.MODE is not None and not notes, "donné au lancement : pas d'écran"
    assert entrer([[], [ECHAP]], ("--debug=faux",)) and cloche.MODE is None and "pas le bon code" in notes[0]


# --- l'appui ------------------------------------------------------------------------


def test_the_picture_is_the_screen_before_the_sheet(monkeypatch, tmp_path):
    """L'image gardee est celle que le joueur voyait a l'appui, au pixel
    pres : ni la fiche, ni son voile."""
    cloche.allumer()
    vues = {}

    def voir(nom):
        def etape():
            vues[nom] = _pixels(pygame.display.get_surface())
            return [F8] if nom == "avant" else []

        return etape

    _jouer(monkeypatch, _rien(8) + [voir("avant"), [], voir("fiche"), _texte("La carte a sauté, là-bas"), [ENTREE], *_rien(3)])
    (chemin,) = _zips(tmp_path)
    with zipfile.ZipFile(chemin) as z:
        image = pygame.image.load(io.BytesIO(z.read("image.png")), "image.png")
        fiche = json.loads(z.read("signalement.json"))
        assert sorted(z.namelist())[-3:] == ["image.png", "partie.json", "signalement.json"]
        assert z.testzip() is None
    assert image.get_size() == (W, H)
    assert _pixels(image) == vues["avant"] != vues["fiche"]
    assert fiche["phrase"] == "La carte a sauté, là-bas"
    assert fiche["taille_de_l_ecran"] == [W, H] and fiche["ecran"] == "la carte"
    assert fiche["date_du_jeu"].startswith("an ") and fiche["moteur"] and "journal" in fiche


def test_the_seconds_before_and_the_gestures(monkeypatch, tmp_path):
    """Les images d'avant l'appui (reduites, dans l'ordre), et les gestes
    avec leur place et leur moment."""
    monkeypatch.setattr(cloche, "AVANT_CHAQUE", 0.0)
    cloche.allumer()
    molette = pygame.event.Event(pygame.MOUSEWHEEL, x=0, y=1, flipped=False, precise_x=0.0, precise_y=1.0)
    _jouer(monkeypatch, _rien(20) + [_clic((700, 300)), [molette], [molette], [_key(pygame.K_t)], [_key(pygame.K_t)], [F8], [ENTREE]])
    fiche = signalements.lire(_zips(tmp_path)[0])
    assert len(fiche["avant"]) == cloche.AVANT_IMAGES
    temps = [a["secondes"] for a in fiche["avant"]]
    assert temps == sorted(temps) and temps[-1] <= 0.0
    dits = [(g["geste"], g.get("place") or g.get("touche")) for g in fiche["gestes"]]
    assert dits[0] == ("clic gauche", [700, 300]) and ("touche", "t") in dits
    assert [g["crans"] for g in fiche["gestes"] if g["geste"] == "molette"] == [2.0], "une molette tournee d'un coup : un geste"
    with zipfile.ZipFile(_zips(tmp_path)[0]) as z:
        petite = pygame.image.load(io.BytesIO(z.read("avant/01.jpg")), "a.jpg")
    assert petite.get_size() == cloche.AVANT_TAILLE


def test_escape_writes_nothing(monkeypatch, tmp_path):
    cloche.allumer()
    menus = []
    boite = _la_partie(monkeypatch)
    _jouer(monkeypatch, _rien(3) + [[F8], _texte("bof"), [ECHAP], [], lambda: menus.append(boite[0].menu_open)])
    assert not _zips(tmp_path) and menus == [False], "Échap ferme la fiche, n'ouvre pas le menu du jeu"


def test_typing_never_plays(monkeypatch, tmp_path):
    """Les lettres de la phrase sont aussi des touches du jeu (S scinde, C
    campe, Espace, 1 a 5, H, P, T, F1...) : aucune n'y arrive ; et une fleche
    tenue (la camera) ne le reste pas."""
    cloche.allumer()
    boite = _la_partie(monkeypatch)
    vus = {}

    def lire(nom):
        def etape():
            p = boite[0]
            vus[nom] = (len(p.state.bands), p.state.clock.paused, p.state.clock.speed, p.side_panel, p.renderer.map_mode, p.menu_open, p.show_engine, p.globe_yaw, p.globe_pitch, p.zoom, p.selected)

        return etape

    st = _monde(11)
    st.clock.paused = True
    touches = [_key(k) for k in (pygame.K_F1, pygame.K_F3, pygame.K_F5, pygame.K_TAB, pygame.K_LEFT, pygame.K_UP, pygame.K_HOME)]
    _jouer(monkeypatch, _rien(3) + [lire("avant"), [_key(pygame.K_LEFT), F8], _texte("sc hptrjgvb 12345"), touches, [ECHAP], *_rien(5), lire("apres")], st)
    assert vus["avant"] == vus["apres"]
    assert not boite[0].held, "plus rien de tenu"


@pytest.mark.parametrize("pause", [False, True])
def test_time_waits_then_goes_on_exactly_as_before(monkeypatch, tmp_path, pause):
    """La fiche ouverte : ni l'horloge du monde, ni celle de l'ecran
    n'avancent ; ensuite la vitesse, la pause et sa raison sont les memes."""
    cloche.allumer()
    boite = _la_partie(monkeypatch)
    vus = []

    def lire():
        p = boite[0]
        ck = p.state.clock
        vus.append((p.state.tick_count, ck.year, ck.week, ck.paused, ck.speed, p.pause_why, p.now))

    def regler():
        ck = boite[0].state.clock
        ck.paused, ck.speed = pause, 4

    _jouer(monkeypatch, _rien(3) + [regler, *_rien(40), [F8], lire, *_rien(60), lire, _texte("ok"), [ENTREE], lire, *_rien(80), lire])
    ouvert, encore, _garde, apres = vus
    assert ouvert == encore, "rien n'a bougé pendant la fiche"
    assert apres[3:6] == ouvert[3:6] == (pause, 4, None)
    assert apres[6] > ouvert[6]
    assert (apres[0] > ouvert[0]) is (not pause), "le temps repart s'il tournait, et seulement alors"


def test_the_reason_of_the_pause_survives(monkeypatch, tmp_path):
    """Un grand ecran a arrete le temps (le joueur l'a demande) : apres le
    signalement, c'est toujours lui qui le tient, et le fermer le relance."""
    from test_pause_et_saison import _prefs

    _prefs(monkeypatch)
    cloche.allumer()
    boite = _la_partie(monkeypatch)
    vus = []

    def lire():
        vus.append((boite[0].state.clock.paused, boite[0].pause_why))

    def partir():
        boite[0].state.clock.paused = False

    _jouer(monkeypatch, _rien(3) + [partir, [], [_key(pygame.K_t)], *_rien(5), lire, [F8], _texte("t"), [ENTREE], *_rien(5), lire, [_key(pygame.K_t)], *_rien(5), lire])
    assert vus[0][0] and vus[0][1][0] == "ecran"
    assert vus[1] == vus[0] and vus[2] == (False, None)
    fiche = signalements.lire(_zips(tmp_path)[0])
    assert fiche["pause"] is True and fiche["raison_de_la_pause"][0] == "ecran" and "grand écran" in fiche["ecran"]


def test_the_world_is_the_same_with_or_without_a_report(monkeypatch, tmp_path):
    """Garder un signalement au milieu d'une semaine ne change pas la suite :
    chaque semaine de la partie est celle d'une partie sans signalement."""

    def semaines(avec: bool) -> dict:
        cloche.eteindre()
        if avec:
            cloche.allumer()
        boite, vues = _la_partie(monkeypatch), {}

        def regler():
            p = boite[-1]
            p.state.clock.paused, p.state.clock.speed = False, 5
            fin = p.runner.on_week

            def note():
                vues[p.state.tick_count] = _monde_dit(p.state)
                fin()

            p.runner.on_week = note

        appui = [[F8], _texte("ici"), [ENTREE]] if avec else _rien(3)
        etapes = _rien(3) + [regler]
        for _ in range(12):
            etapes += _rien(11) + appui
        _jouer(monkeypatch, etapes + _rien(60), _monde(5))
        return vues

    sans, avec = semaines(False), semaines(True)
    communes = sorted(set(sans) & set(avec))
    assert len(communes) >= 8
    assert all(sans[n] == avec[n] for n in communes)
    assert len(_zips(tmp_path)) == 12, "un fichier par signalement, même dans la même seconde"


def test_a_running_week_is_undone_for_the_report():
    """sim.TickRunner.rest : la semaine commencee se defait, le temps marche
    toujours, et elle se refait, la meme."""
    from src.kora.sim import TickRunner

    st, temoin = (_monde(5) for _ in range(2))
    st.clock.paused, st.clock.speed = False, 5
    debut = _monde_dit(st)
    runner = TickRunner(st)
    for _ in range(400):
        runner.frame(0.05, spent=1.0)
        if runner.in_step:
            break
    assert runner.in_step
    runner.rest()
    assert not runner.busy and not st.clock.paused and _monde_dit(st) == debut
    while st.tick_count < 3 or runner.busy:
        runner.frame(0.05)
    for _ in range(st.tick_count):
        tick(temoin)
    temoin.clock.paused, temoin.clock.speed = False, 5
    assert _monde_dit(st) == _monde_dit(temoin)


def test_the_glides_wait_too():
    st = _monde(5)
    st.clock.paused = False
    glisse.hold(st)
    fige = glisse._books(st)[2]["at"]
    assert fige is not None
    glisse._books(st)[1]["x"] = ("courbe", fige - 0.1, 0.5)
    assert glisse._moment(st, fige + 30.0) == fige + 30.0
    assert glisse._books(st)[1]["x"][1] == pytest.approx(fige + 29.9), "le glissement reprend ou il en était"


# --- ce qui est garde -----------------------------------------------------------------


def test_the_saved_game_opens_and_plays_the_same(monkeypatch, tmp_path):
    cloche.allumer()
    st = _monde(7)
    for _ in range(30):
        tick(st)
    textes = []
    boite = _la_partie(monkeypatch)
    _jouer(monkeypatch, _rien(4) + [[F8], lambda: textes.append(save_text(boite[0].state, boite[0]._save_view())), [ENTREE]], st)
    cible, _fiche = signalements.deplier(_zips(tmp_path)[0], tmp_path / "ouvert")
    texte = (cible / "partie.json").read_text(encoding="utf-8")
    assert texte == textes[0]
    a, b = load_game(cible / "partie.json", _sol())[0], loads_game(textes[0], _sol())[0]
    for _ in range(25):
        tick(a)
        tick(b)
    assert _monde_dit(a) == _monde_dit(b)


def test_the_player_s_save_is_never_written(monkeypatch, tmp_path):
    """La touche ne touche pas a la sauvegarde : ni son contenu, ni sa date,
    ni un fichier de plus a cote."""
    cloche.allumer()
    chemin = persist.default_save_path()
    chemin.parent.mkdir(parents=True)
    chemin.write_text("la partie du joueur", encoding="utf-8")
    os.utime(chemin, (1_700_000_000, 1_700_000_000))
    monkeypatch.setattr(partie.Play, "persist", lambda self, *a, **k: None)
    _jouer(monkeypatch, _rien(4) + [[F8], _texte("x"), [ENTREE], *_rien(5)])
    assert len(_zips(tmp_path)) == 1
    assert chemin.read_text(encoding="utf-8") == "la partie du joueur" and chemin.stat().st_mtime == 1_700_000_000
    assert [p.name for p in chemin.parent.iterdir()] == ["kora.json"]


def test_nothing_personal_leaves(monkeypatch, tmp_path):
    """Ni chemin, ni nom d'utilisateur, ni adresse : dans la phrase, le
    journal, la derniere erreur."""
    monkeypatch.setenv("USERNAME", "Zébulon")
    monkeypatch.setenv("COMPUTERNAME", "PC-DE-ZEB")
    (tmp_path / "kora_erreur.txt").write_text(
        'Kora 0.39.0 Zébulon\nTraceback\n  File "C:\\Users\\Zébulon d\'Arc\\kora\\src\\kora\\sim.py", line 3, in tick\n'
        "PermissionError: [WinError 5] 'C:\\\\Users\\\\Zébulon\\\\AppData\\\\kora.json'\n\\\\PC-DE-ZEB\\partage\\x.txt sur 192.168.1.24:5555 et fe80::1c2d:3e4f\n",
        encoding="utf-8",
    )
    cloche.allumer()
    phrase = "voir C:/Users/Zébulon/bureau, 82.65.10.4 ou zeb@exemple.fr"
    _jouer(monkeypatch, _rien(4) + [[F8], _texte(phrase), [ENTREE]])
    chemin = _zips(tmp_path)[0]
    fiche = signalements.lire(chemin)
    erreur = fiche["derniere_erreur"]["texte"]
    assert "src/kora/sim.py" in erreur and "PermissionError" in erreur and "kora.json" in erreur, "ce qui sert reste"
    with zipfile.ZipFile(chemin) as z:
        textes = "\n".join([z.read(nom).decode("utf-8") for nom in ("signalement.json", "partie.json")] + z.namelist())
    from src.kora import net

    for trahit in ("Zébulon", "PC-DE-ZEB", "Users", "192.168", "82.65", "fe80", "exemple.fr", str(tmp_path), Path.home().name, *net.local_addresses()):
        assert trahit not in textes, trahit


def test_cleaning_keeps_what_the_game_says():
    for dit in ("an 13, semaine 35 : +7 personnes, −55 vivres", "2026-12-25 19:26:35", "0.39.0", "12:30", "Disette : la bande d'Ilta, 3/4", "Vitesse 5 : 9,8 sem./s"):
        assert signalement.propre(dit) == dit, dit
    assert signalement.propre('File "D:\\jeux\\kora\\tools\\x.py", line 2') == 'File "tools/x.py", line 2'
    assert signalement.propre("ouvert C:\\Users\\moi\\secret") == "ouvert <chemin>"


def test_an_address_on_the_screen_is_blacked_out(monkeypatch, tmp_path):
    """L'adresse de l'hote (la creation du peuple pour rejoindre) : un
    rectangle noir sur l'image, et son texte n'est pas garde."""
    monkeypatch.setattr(cloche, "AVANT_CHAQUE", 0.0)
    cloche.allumer()
    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai"}, saisie=lambda: True)
    for _ in range(2):
        screen.fill((200, 200, 200))
        cloche.cacher((100, 200, 300, 40))
        cloche.poser(screen)
    recus = list(cloche.trier([*_texte("192"), F8], lieu))
    assert len(recus) == 9 and F8 not in recus, "l'écran reçoit les siens, pas F8"
    cloche.MODE.garder()
    cloche.MODE.depot.wait()
    with zipfile.ZipFile(_zips(tmp_path)[0]) as z:
        image = pygame.image.load(io.BytesIO(z.read("image.png")), "i.png")
        petite = pygame.image.load(io.BytesIO(z.read("avant/01.jpg")), "a.jpg")
        fiche = json.loads(z.read("signalement.json"))
    assert fiche["adresses_noircies"] == 1, "celui qui lit l'image sait que ce noir est voulu"
    assert sum(image.get_at((250, 220))[:3]) < 60 and sum(image.get_at((250, 260))[:3]) > 500
    assert sum(petite.get_at((125, 110))[:3]) < 90
    assert [g["geste"] for g in fiche["gestes"]] == ["écrit dans un champ (non gardé)"]


def test_the_menus_hide_their_addresses():
    """L'adresse tapee pour rejoindre, et celles de ce PC au salon."""
    import random

    from src.kora import render_menu
    from test_mp_ui import _pair

    renderer = Renderer(pygame.display.set_mode((W, H)))
    cloche.allumer()
    setup = render_menu.new_setup(random.Random(3)) | {"mode": "join", "address": "10.0.0.7"}
    render_menu.draw_setup(renderer, setup, 0.0, None)
    assert cloche.MODE.caches_en_cours == [tuple(render_menu.setup_layout(W, H)["address"])]
    cloche.MODE.caches_en_cours.clear()
    host, client = _pair()
    render_menu.draw_lobby(renderer, client, 0.0, None)
    assert not cloche.MODE.caches_en_cours, "l'ami ne voit pas d'adresse"
    render_menu.draw_lobby(renderer, host, 0.0, None)
    assert len(cloche.MODE.caches_en_cours) == 1
    host.close()


def test_a_refused_disk_is_told(monkeypatch, tmp_path):
    """Le disque refuse : le jeu le dit, continue, et un second essai garde
    le meme signalement."""
    cloche.allumer()
    (tmp_path / "Kora").mkdir()
    bloc = tmp_path / "Kora" / "signalements"
    bloc.write_text("un fichier à la place du dossier", encoding="utf-8")
    dits = []

    def attendre():
        cloche.MODE.depot.wait()

    def lire():
        dits.append(cloche.MODE.mot["texte"])

    def reessayer():
        lire()
        bloc.unlink()
        cloche.MODE.places["mot_bouton"]
        return _clic(_centre(cloche.MODE.places["mot_bouton"]))

    _jouer(monkeypatch, _rien(3) + [[F8], _texte("le disque"), [ENTREE], attendre, [], reessayer, attendre, [], lire])
    assert "pas pu être écrit" in dits[0] and "C'est gardé" in dits[1]
    assert signalements.lire(_zips(tmp_path)[0])["phrase"] == "le disque"
    assert not list(bloc.glob("*.tmp"))


def test_a_broken_game_is_still_reported(monkeypatch, tmp_path):
    """Ce que l'on signale peut etre un etat casse : le signalement se fait
    quand meme, et dit ce qui manque."""
    cloche.allumer()

    def casse(self):
        raise KeyError("C:\\Users\\moi\\x")

    monkeypatch.setattr(partie.Play, "debug_text", casse)
    _jouer(monkeypatch, _rien(3) + [[F8], _texte("cassé"), [ENTREE]])
    fiche = signalements.lire(_zips(tmp_path)[0])
    assert fiche["partie"] is False and "KeyError" in fiche["partie_impossible"] and "Users" not in fiche["partie_impossible"]


# --- partout -----------------------------------------------------------------------------


def test_the_mark_and_the_buttons_take_the_mouse(monkeypatch, tmp_path):
    """La marque ouvre la fiche ; un clic sur la fiche ne traverse pas ;
    « Garder » a la souris."""
    cloche.allumer()
    boite = _la_partie(monkeypatch)
    choisi = []
    m = lambda: cloche.MODE  # noqa: E731

    def garder():
        choisi.append(boite[0].selected)
        return _clic(_centre(m().places["garder"]))

    def bouger():
        return [pygame.event.Event(pygame.MOUSEMOTION, pos=(500, 400), rel=(9, 9), buttons=(0, 0, 0))]

    _jouer(monkeypatch, _rien(3) + [lambda: _clic(_centre(m().marque)), _texte("à la souris"), bouger, [], lambda: _clic((m().places["boite"][0] + 5, m().places["boite"][1] + 5)), garder, *_rien(2)])
    assert signalements.lire(_zips(tmp_path)[0])["phrase"] == "à la souris"
    assert choisi == [boite[0].selected]


def test_the_title_screen_too(monkeypatch, tmp_path):
    cloche.allumer()
    renderer = Renderer(pygame.display.set_mode((W, H)))
    worlds = app._Worlds()
    _scenario(monkeypatch, _rien(3) + [[F8], _texte("le titre est trop haut"), [ENTREE], *_rien(2)])
    assert app.title_screen(renderer, _Clock(), worlds) == ("quit",)
    cloche.MODE.depot.wait()
    fiche = signalements.lire(_zips(tmp_path)[0])
    assert fiche["ecran"] == "écran titre" and fiche["partie"] is False and fiche["phrase"] == "le titre est trop haut"


@pytest.mark.parametrize("cote", ["hote", "ami"])
def test_with_friends_the_world_goes_on_and_stays_the_same(monkeypatch, tmp_path, cote):
    """A plusieurs, la fiche n'arrete personne : le monde avance pendant
    qu'on ecrit, les deux mondes restent les memes, aucune lettre n'est un
    ordre."""
    from test_mp_ui import _pair

    monkeypatch.setattr(app, "multi_save_path", lambda: tmp_path / "multi.json")
    monkeypatch.setattr(partie, "multi_save_path", lambda: tmp_path / "multi.json")
    host, client = _pair()
    host.set_speed(5)
    ici, autre = (host, client) if cote == "hote" else (client, host)
    cloche.allumer()
    vus = {}

    def lire(nom):
        def etape():
            autre.pump(0.05)
            siennes = sum(1 for b in ici.state.bands.values() if b.tribe_id == ici.state.viewer)
            vus[nom] = (ici.state.tick_count, siennes, cloche.tient())

        return etape

    pas = lambda: autre.pump(0.05)  # noqa: E731
    ecrit = [lambda e=e: (autre.pump(0.05), [e])[1] for e in _texte("sc hp c")]
    _jouer(monkeypatch, [pas] * 5 + [lambda: (pas(), [F8])[1], lire("ouvert")] + ecrit + [pas] * 60 + [lire("fin"), lambda: (pas(), [ENTREE])[1]] + [pas] * 5, ici.state, ici)
    assert not vus["ouvert"][2], "l'écran n'est pas figé"
    assert vus["fin"][0] > vus["ouvert"][0] + 2, "le monde avance pendant la fiche"
    assert vus["fin"][1] == vus["ouvert"][1], "aucune bande scindée par une lettre"
    if not host.state.clock.paused:
        host.toggle_pause()
    for _ in range(50):
        host.pump(0.0)
        client.pump(0.0)
        pygame.time.wait(2)
    assert client.state.tick_count == host.state.tick_count
    assert session.sync_digest(client.state) == session.sync_digest(host.state)
    fiche = signalements.lire(_zips(tmp_path)[0])
    assert fiche["a_plusieurs"] == ici.role and fiche["partie"]
    cible, _f = signalements.deplier(_zips(tmp_path)[0], tmp_path / "ouvert")
    assert "127.0.0.1" not in (cible / "partie.json").read_text(encoding="utf-8") + json.dumps(fiche), "l'adresse de la connexion ne part pas"
    sol = make_filled_world(48, 24, Terrain.PLAINE, wrap_x=True)
    assert load_game(cible / "partie.json", sol)[0].tick_count == int(fiche["semaine_absolue"])
    host.close()


# --- le champ ----------------------------------------------------------------------------------


def test_the_text_field(monkeypatch):
    champ = cloche.Champ(40)
    for e in _texte("dejà vu"):
        champ.ecrire(e.text) if e.type == pygame.TEXTINPUT else None
    champ.touche(_key(pygame.K_HOME))
    champ.touche(_key(pygame.K_RIGHT))
    champ.touche(_key(pygame.K_DELETE))
    champ.ecrire("é")
    assert champ.texte == "déjà vu"
    champ.touche(_key(pygame.K_END))
    champ.touche(_key(pygame.K_BACKSPACE))
    assert champ.texte == "déjà v"
    monkeypatch.setattr(cloche, "coller", lambda: "ête\r\nment\tcollé " + "x" * 99)
    champ.touche(_key(pygame.K_v, pygame.KMOD_CTRL))
    assert champ.texte.startswith("déjà vête ment collé x") and len(champ.texte) == 40 and champ.plein
    # Le retour arriere tenu se repete.
    champ.touche(_key(pygame.K_BACKSPACE))
    champ.tenue = (champ.tenue[0], 0.0)
    surf = pygame.display.set_mode((W, H))
    champ.dessiner(surf, (10, 10, 300, 136), 5)
    assert len(champ.texte) == 38
    champ.lache(pygame.K_BACKSPACE)
    assert champ.tenue is None


def test_long_text_wraps_without_losing_a_letter():
    from src.kora import theme

    police = theme.font("texte")
    for texte in ("", "mot", "une phrase assez longue pour passer à la ligne deux ou trois fois, vraiment", "x" * 300, "a  b " * 40, " " * 200):
        lignes = cloche.couper(police, texte, 200)
        assert "".join(texte[a:b] for a, b in lignes) == texte
        assert all(b > a for a, b in lignes) or texte == ""
        assert all(police.size(texte[a:b].rstrip())[0] <= 200 for a, b in lignes)


def test_the_picture_file_is_a_true_png():
    surf = pygame.Surface((37, 23))
    for x in range(37):
        for y in range(23):
            surf.set_at((x, y), (x * 7 % 256, y * 11 % 256, (x * y) % 256))
    octets = cloche.png(_pixels(surf), 37, 23)
    assert _pixels(pygame.image.load(io.BytesIO(octets), "a.png")) == _pixels(surf)


# --- relire : un zip peut venir d'un inconnu ----------------------------------------------------


def _zip(chemin, fichiers, retouche=None):
    with zipfile.ZipFile(chemin, "w", zipfile.ZIP_DEFLATED) as z:
        for nom, octets in fichiers:
            info = nom if isinstance(nom, zipfile.ZipInfo) else zipfile.ZipInfo(nom)
            info.compress_type = zipfile.ZIP_DEFLATED
            z.writestr(info, octets)
    if retouche:
        chemin.write_bytes(retouche(chemin.read_bytes()))
    return chemin


BON = ("signalement.json", b'{"phrase": "ok", "version": "1", "quand": "2026-12-25 10:00:00", "ecran": "la carte"}')


def _lien():
    info = zipfile.ZipInfo("image.png")
    info.external_attr = 0o120777 << 16
    return info


@pytest.mark.parametrize(
    "fichiers",
    [
        [BON, ("../dehors.txt", b"x")],
        [BON, ("..\\dehors.txt", b"x")],
        [BON, ("C:/dehors.txt", b"x")],
        [BON, ("/dehors.txt", b"x")],
        [BON, ("avant/../../dehors.jpg", b"x")],
        [BON, ("avant/01.jpg:flux", b"x")],
        [BON, ("lance.exe", b"x")],
        [BON, ("image.png\n", b"x")],
        [BON, (_lien(), b"/etc/passwd")],
        [BON, *((f"avant/{k:02d}.jpg", b"x") for k in range(99))],
        [("image.png", b"x")],
        [("signalement.json", b"[" * 200_000)],
        [("signalement.json", b"[1, 2]")],
        [("signalement.json", b"\xff\xfe pas du json")],
        [("signalement.json", b'{"phrase": "' + b"a" * (signalements.FICHE_MAX + 10) + b'"}')],
    ],
    ids=["parent", "parent-windows", "disque", "racine", "avant-parent", "flux", "exe", "retour", "lien", "trop-de-fichiers", "sans-fiche", "json-profond", "json-liste", "pas-json", "fiche-geante"],
)
def test_a_trapped_zip_is_refused(tmp_path, fichiers):
    chemin = _zip(tmp_path / "piege.zip", fichiers)
    ou = tmp_path / "ici" / "ouvert"
    with pytest.raises(signalements.Refus):
        signalements.deplier(chemin, ou)
    assert not ou.exists() and not list(tmp_path.rglob("dehors*")), "rien n'est écrit"
    assert signalements.main(["ouvrir", str(chemin), str(ou)]) == 1
    assert signalements.main(["liste", str(tmp_path)]) == 0, "la liste la dit refusée, sans tomber"


def test_a_bomb_or_a_liar_is_refused(tmp_path, monkeypatch):
    """Trop gros une fois deplie ; ou une taille annoncee petite, et bien
    plus d'octets : on compte ce qui sort."""
    monkeypatch.setattr(signalements, "FICHIER_MAX", 100_000)
    bombe = _zip(tmp_path / "bombe.zip", [BON, ("image.png", b"\0" * 3_000_000)])
    with pytest.raises(signalements.Refus):
        signalements.deplier(bombe, tmp_path / "x")
    vraie = struct.pack("<I", 3_000_000)
    menteur = _zip(tmp_path / "menteur.zip", [BON, ("image.png", b"\0" * 3_000_000)], lambda o: o.replace(vraie, struct.pack("<I", 10)))
    with pytest.raises(signalements.Refus):
        signalements.deplier(menteur, tmp_path / "x")
    pourri = tmp_path / "pourri.zip"
    pourri.write_bytes(b"PK\x03\x04 n'importe quoi")
    with pytest.raises(signalements.Refus):
        signalements.lire(pourri)
    assert not (tmp_path / "x").exists()


def test_the_list_is_newest_first_and_clean(tmp_path, capsys):
    _zip(tmp_path / "a.zip", [BON])
    _zip(tmp_path / "b.zip", [("signalement.json", json.dumps({"phrase": "rouge \x1b[31m et \u202e envers", "quand": "2026-12-26 10:00:00"}).encode())])
    assert signalements.main(["liste", str(tmp_path)]) == 0
    dit = capsys.readouterr().out
    assert "envers" in dit and dit.index("\nb\n") < dit.index("\na\n") and "\x1b" not in dit and "\u202e" not in dit
    assert signalements.main(["ouvrir", "a", str(tmp_path / "la"), "--de", str(tmp_path)]) == 0
    assert "« ok »" in capsys.readouterr().out and (tmp_path / "la" / "a" / "signalement.json").exists()


# --- le code n'est pas dans le depot ---------------------------------------------------------------


def test_the_code_tool_writes_only_a_print_in_the_source(tmp_path):
    source, clair = tmp_path / "signalement.py", tmp_path / "code-debug.txt"
    texte = (ROOT / "src" / "kora" / "signalement.py").read_text(encoding="utf-8")
    source.write_text(texte, encoding="utf-8")
    code = code_debug.tirer()
    assert len(code) == signalement.CODE_LONGUEUR and set(code) <= set(signalement.CODE_LETTRES)
    code_debug.poser(code, source, clair)
    ecrit = source.read_text(encoding="utf-8")
    assert code not in ecrit and ecrit != texte and clair.read_text(encoding="utf-8").strip() == code
    with pytest.raises(SystemExit):
        code_debug.poser("court", source, clair)


def test_the_real_code_is_nowhere_in_git():
    """La vraie empreinte est lente et entiere ; le code, s'il est sur cette
    machine (code-debug.txt), n'est dans aucun fichier que git suit ou va
    suivre."""
    source = (ROOT / "src" / "kora" / "signalement.py").read_text(encoding="utf-8")
    assert "CODE_TOURS = 600_000" in source
    clair = ROOT / "code-debug.txt"
    if not clair.exists() or not (ROOT / ".git").exists():
        pytest.skip("pas de code en clair sur cette machine")
    suivis = subprocess.run(["git", "ls-files", "-co", "--exclude-standard", "-z"], cwd=ROOT, capture_output=True, check=True).stdout.decode("utf-8").split("\0")
    assert "code-debug.txt" not in suivis, "git doit l'ignorer"
    code = clair.read_bytes().strip().upper()
    for nom in filter(None, suivis):
        fichier = ROOT / nom
        if fichier.is_file() and fichier.suffix not in (".png", ".ttf", ".ogg", ".gif", ".mp4"):
            assert code not in fichier.read_bytes().upper(), nom
