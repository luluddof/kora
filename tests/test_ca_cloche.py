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


def _le_jeu_seul(monkeypatch) -> list:
    """L'ecran de chaque image, juste avant que le mode debug y dessine."""
    vues = []
    vrai = cloche.Cloche.poser

    def poser(self, screen, renderer=None):
        vues.append(_pixels(screen))
        vrai(self, screen, renderer)

    monkeypatch.setattr(cloche.Cloche, "poser", poser)
    return vues


def _image(chemin, nom="image.png"):
    with zipfile.ZipFile(chemin) as z:
        return pygame.image.load(io.BytesIO(z.read(nom)), nom)


def _sans_perte(surf) -> bytes:
    sortie = io.BytesIO()
    pygame.image.save(surf, sortie, "a.png")
    return sortie.getvalue()


def test_the_picture_is_the_screen_before_the_sheet(monkeypatch, tmp_path):
    """L'image gardee est celle que le joueur voyait a l'appui, au pixel
    pres : ni la fiche, ni son voile, ni la marque."""
    cloche.allumer()
    vues, jeu = {}, _le_jeu_seul(monkeypatch)

    def voir(nom):
        def etape():
            vues[nom] = _pixels(pygame.display.get_surface())
            vues.setdefault("jeu", jeu[-1])
            return [F8] if nom == "avant" else []

        return etape

    _jouer(monkeypatch, _rien(8) + [voir("avant"), [], voir("fiche"), _texte("La carte a sauté, là-bas"), [ENTREE], *_rien(3)])
    (chemin,) = _zips(tmp_path)
    with zipfile.ZipFile(chemin) as z:
        image = pygame.image.load(io.BytesIO(z.read("image.png")), "image.png")
        fiche = json.loads(z.read("signalement.json"))
        assert sorted(z.namelist())[-3:] == ["image.png", "partie.json", "signalement.json"]
        assert "partie_avant.json" not in z.namelist(), "aucun ordre : pas de partie d'avant"
        assert z.testzip() is None
    assert image.get_size() == (W, H)
    assert _pixels(image) == vues["jeu"] != vues["avant"] != vues["fiche"]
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
    for chemin in _zips(tmp_path):
        with zipfile.ZipFile(chemin) as z:
            fiche, garde = json.loads(z.read("signalement.json")), json.loads(z.read("partie.json"))
        assert fiche["semaine_absolue"] == garde["tick_count"], "la fiche parle de la partie gardée, pas de la semaine à moitié faite"
        assert fiche["date_du_jeu"] == f"an {garde['clock']['year']}, semaine {garde['clock']['week']}"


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
        dits.append((cloche.MODE.dit, (cloche.MODE.raison or ("",))[0]))

    def bouton():
        return _clic(_centre(cloche.MODE.places["bouton"]))

    def reessayer():
        bloc.unlink()
        return bouton()

    un = [[F8], _texte("le disque"), [ENTREE], attendre, [], lire]
    deux = [[F8], _texte("encore lui"), [ENTREE], attendre, [], lire]
    _jouer(monkeypatch, _rien(3) + un + deux + [bouton, attendre, [], lire, reessayer, attendre, [], lire])
    for dit, raison in dits[:3]:
        assert dit == "Pas gardé Réessayer" and "n'a pas pu être écrit (" in raison
    assert dits[3] == ("C'est gardé Ouvrir le dossier", "")
    assert sorted(signalements.lire(z)["phrase"] for z in _zips(tmp_path)) == ["encore lui", "le disque"], "les deux, chacun une fois"
    assert not list(bloc.glob("*.tmp"))


@pytest.mark.parametrize("disque", [True, False], ids=["garde", "refuse"])
def test_every_report_is_told(monkeypatch, tmp_path, disque):
    """Un testeur (2026-12-25) : « On garde tout cela... » restait a l'ecran 5
    fois sur 29, le zip ecrit. Le jeu lit ce que le fil a fini a chaque
    image ; ici, il le lit entre CHAQUE instruction du fil : le resultat
    arrive quand meme."""
    import threading

    cloche.allumer()
    mode = cloche.MODE
    if not disque:
        (tmp_path / "Kora").mkdir()
        (tmp_path / "Kora" / "signalements").write_text("un fichier", encoding="utf-8")
    lectures = []

    def espion(frame, event, arg):
        if frame.f_code.co_name != "work" or not frame.f_code.co_filename.endswith("signalement.py"):
            return None
        frame.f_trace_opcodes = True
        lectures.append(event)
        mode._fini()
        return espion

    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai"})
    threading.settrace(espion)
    try:
        list(cloche.trier([F8, ENTREE], lieu))
        mode.depot.wait()
    finally:
        threading.settrace(None)
    assert lectures.count("opcode") > 10
    cloche.poser(screen)
    assert mode.dit == ("C'est gardé Ouvrir le dossier" if disque else "Pas gardé Réessayer")


def test_nothing_waits_for_the_disk(monkeypatch, tmp_path):
    """Trois signalements coup sur coup : aucun n'attend l'ecriture du
    precedent, et la marque dit qu'on garde tant que tout n'est pas ecrit."""
    import threading

    cloche.allumer()
    feu, vrai = threading.Event(), signalement.ecrire
    monkeypatch.setattr(signalement, "ecrire", lambda *a, **k: (feu.wait(10), vrai(*a, **k))[1])
    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai"})
    dits = []
    for phrase in ("un", "deux", "trois"):
        list(cloche.trier([F8, *_texte(phrase), ENTREE], lieu))
        cloche.poser(screen)
        dits.append(cloche.MODE.dit)
    feu.set()
    cloche.MODE.depot.wait()
    cloche.poser(screen)
    assert dits == ["On garde..."] * 3 and cloche.MODE.dit.startswith("C'est gardé")
    assert sorted(signalements.lire(z)["phrase"] for z in _zips(tmp_path)) == ["deux", "trois", "un"]


def test_a_sheet_that_cannot_be_made_is_told(monkeypatch, tmp_path):
    """Ce qui casse avant l'ecriture (une image illisible) : dit, et a
    refaire ; le jeu continue."""
    cloche.allumer()
    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai"})
    vrai = cloche.contenu
    monkeypatch.setattr(cloche, "contenu", lambda *a: 1 / 0)
    list(cloche.trier([F8, *_texte("cassée"), ENTREE], lieu))
    cloche.poser(screen)
    assert cloche.MODE.dit == "Pas gardé Réessayer" and "ZeroDivisionError" in cloche.MODE.raison[0]
    monkeypatch.setattr(cloche, "contenu", vrai)
    list(cloche.trier(_clic(_centre(cloche.MODE.places["bouton"])), lieu))
    cloche.MODE.depot.wait()
    assert signalements.lire(_zips(tmp_path)[0])["phrase"] == "cassée"


@pytest.mark.parametrize("taille", [(1280, 720), (1536, 864), (1920, 1080)])
def test_what_the_mark_says_covers_nothing(monkeypatch, tmp_path, taille):
    """« C'est gardé » a la place de la marque : dans la colonne des onglets,
    sous le dernier, meme avec neuf onglets ; il part tout seul, ou d'un clic
    a cote de son bouton."""
    from src.kora import layout

    cloche.allumer()
    mode = cloche.MODE
    screen = pygame.display.set_mode(taille)
    lieu = cloche.Lieu(lambda: {"ecran": "essai"})
    onglets = layout.side_layout(*taille, army=True, commerce=True, treasury=True, country=True, wars=True, decide=True)["tabs"].values()
    assert len(onglets) == 9
    pygame.mouse.set_pos((400, 300))

    def garder():
        list(cloche.trier([F8, ENTREE], lieu))
        mode.depot.wait()
        cloche.poser(screen)
        assert mode.dit == "C'est gardé Ouvrir le dossier" and list(mode.places) == ["bouton"]

    garder()
    x, y, w, h = mode.marque
    assert (x, w) == (min(o[0] for o in onglets), layout.TAB_W) and y + h <= taille[1]
    assert y > max(o[1] + o[3] for o in onglets)
    montres = []
    monkeypatch.setattr(signalement, "montrer_dossier", lambda: montres.append(1) or True)
    assert list(cloche.trier(_clic(_centre(mode.places["bouton"])), lieu)) == [] and montres == [1]
    list(cloche.trier(_clic((x + 30, y + 8)), lieu))
    cloche.poser(screen)
    assert mode.dit == "Debug · F8" and mode.prise is None
    garder()
    pygame.mouse.set_pos((400, 300))
    mode.garde["t"] -= cloche.MOT_VIE + 0.1
    cloche.poser(screen)
    assert mode.dit == "Debug · F8" and not mode.places


def test_a_second_report_shows_the_game_alone(monkeypatch, tmp_path):
    """Un signalement juste apres un autre (2026-12-25, un testeur) : ni
    l'ancien message, ni la marque, ni la fiche sur ses images ; celles
    d'avant couvrent aussi ce qui precede la premiere fiche, et le disent."""
    monkeypatch.setattr(cloche, "AVANT_CHAQUE", 0.0)
    monkeypatch.setattr(cloche, "POIDS_MAX", 10**9)
    monkeypatch.setattr(cloche, "_jpg", _sans_perte)
    cloche.allumer()
    vues, dits = _le_jeu_seul(monkeypatch), []
    voir = lambda: dits.append((cloche.MODE.dit, vues[-1])) or [F8]  # noqa: E731
    attendre = lambda: cloche.MODE.depot.wait()  # noqa: E731
    st = _monde(11)
    st.clock.paused = True
    _jouer(monkeypatch, _rien(20) + [[F8], _texte("un"), [ENTREE], attendre, [], [], voir, _texte("deux"), [ENTREE]], st)
    assert dits[0][0].startswith("C'est gardé")
    second = next(z for z in _zips(tmp_path) if signalements.lire(z)["phrase"] == "deux")
    assert _pixels(_image(second)) == dits[0][1]
    fiche = signalements.lire(second)
    assert len(fiche["avant"]) == cloche.AVANT_IMAGES
    vieilles = [a.get("avant_la_fiche_precedente", False) for a in fiche["avant"]]
    assert vieilles == sorted(vieilles, reverse=True) and True in vieilles and False in vieilles
    (avant,) = fiche["fiches_precedentes"]
    assert avant["gardee"] is True and avant["ouverte"] < avant["fermee"] < 0
    for a in fiche["avant"]:
        assert (a["secondes"] <= avant["ouverte"]) if a.get("avant_la_fiche_precedente") else (a["secondes"] >= avant["fermee"])
    # Le coin de la marque, sur les petites images : celui du jeu seul.
    jeu = pygame.transform.smoothscale(pygame.image.frombytes(dits[0][1], (W, H), "RGB"), cloche.AVANT_TAILLE)
    coin = pygame.Rect(cloche.AVANT_TAILLE[0] - 45, cloche.AVANT_TAILLE[1] - 50, 45, 50)
    temoin = pygame.surfarray.array3d(jeu.subsurface(coin)).astype(int)
    for a in fiche["avant"][-3:]:
        ici = pygame.surfarray.array3d(_image(second, a["image"]).subsurface(coin)).astype(int)
        assert abs(ici - temoin).mean() < 1.5, "ni marque, ni message"


@pytest.mark.parametrize("vivant", [False, True], ids=["seul", "a-plusieurs"])
def test_two_presses_in_one_frame(monkeypatch, tmp_path, vivant):
    """« Garder » puis F8 lus dans la meme image (un clavier rapide, une
    image lente) : l'ecran montre encore la fiche, l'image gardee non."""
    cloche.allumer()
    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai"}, vivant=vivant)

    def image(couleur):
        if cloche.tient():
            return cloche.image_tenue()
        screen.fill(couleur)
        cloche.poser(screen)

    image((10, 90, 40))
    list(cloche.trier([F8], lieu))
    image((90, 10, 40))
    list(cloche.trier([ENTREE, F8, ENTREE], lieu))
    cloche.MODE.depot.wait()
    couleurs = [{tuple(im.get_at((x, y))[:3]) for x in range(0, W, 7) for y in range(0, H, 7)} for im in map(_image, _zips(tmp_path))]
    assert {(10, 90, 40)} in couleurs and len(couleurs) == 2 and all(len(c) == 1 for c in couleurs)
    assert ({(90, 10, 40)} in couleurs) is vivant


def test_the_frames_per_second_leave_the_sheet_out(monkeypatch, tmp_path):
    """Ecrire vingt secondes n'est ni une image de vingt secondes, ni zero
    image par seconde : les chiffres du signalement suivant sont ceux du
    jeu."""
    cloche.allumer()
    mode = cloche.MODE
    lieu = cloche.Lieu(lambda: {"ecran": "essai"})
    pygame.display.set_mode((W, H))
    heure = [1000.0]
    monkeypatch.setattr(cloche.time, "perf_counter", lambda: heure[0])

    def images(n):
        for _ in range(n):
            heure[0] += 0.1
            list(cloche.trier([], lieu))

    images(50)
    mode.ouvrir(lieu)
    images(200)
    mode.annuler()
    images(30)
    mode.ouvrir(lieu)
    dit = mode.prise["cadence"]
    assert dit["pire_image_ms"] < 210 and sum(dit["images_par_seconde"]) in range(78, 82)


# --- pour trouver la cause ----------------------------------------------------------------


def test_the_last_gestures_keep_their_picture(monkeypatch, tmp_path):
    """L'ecran juste avant chacun des derniers clics et touches ; pas un
    glisser, pas ce qui bouge la vue ; le zip ne depasse pas son poids."""
    monkeypatch.setattr(cloche, "POIDS_MAX", 10**9)
    monkeypatch.setattr(cloche, "_jpg", _sans_perte)
    cloche.allumer()
    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai"}, sous=lambda x, y: {"dans": "la carte"})

    def image(n, evenements):
        screen.fill((n * 10, 0, 0))
        cloche.poser(screen)
        list(cloche.trier(evenements, lieu))

    for n in range(20):
        image(n, _clic((100 + n, 50)) if n % 2 else [_key(pygame.K_t)])
    image(20, [_key(pygame.K_LEFT), _key(pygame.K_LSHIFT)])
    image(21, [_souris(pygame.MOUSEBUTTONDOWN, (300, 300)), _souris(pygame.MOUSEBUTTONUP, (600, 500))])
    image(22, [F8])
    list(cloche.trier([ENTREE], lieu))
    cloche.MODE.depot.wait()
    (chemin,) = _zips(tmp_path)
    fiche = signalements.lire(chemin)
    vus = [g for g in fiche["gestes"] if "image" in g]
    assert len(vus) == cloche.GESTES_VUS == len({g["image"] for g in vus})
    assert [_image(chemin, g["image"]).get_at((50, 50))[0] for g in vus] == [n * 10 for n in range(8, 20)], "l'écran d'avant chaque geste"
    assert {g["geste"] for g in vus} == {"clic gauche", "touche"} and vus[-1]["sur"] == {"dans": "la carte"}
    cible = signalements.deplier(chemin, tmp_path / "ouvert")[0]
    assert all((cible / g["image"]).exists() for g in vus)


def test_the_zip_keeps_its_weight(monkeypatch, tmp_path):
    """Un ecran tres charge : les petites images rapetissent, l'ecran et la
    partie restent entiers."""
    import numpy as np

    monkeypatch.setattr(cloche, "POIDS_MAX", 2_500_000)
    monkeypatch.setattr(cloche, "AVANT_CHAQUE", 0.0)
    cloche.allumer()
    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai", "partie": "{}"})
    # Un sol dont le PNG pese comme celui de la carte (1,5 Mo), et plus.
    grain = np.random.default_rng(5).integers(0, 10, (W // 2, H // 2, 3), dtype=np.uint8).repeat(2, axis=0).repeat(2, axis=1) * 9
    for n in range(20):
        pygame.surfarray.blit_array(screen, np.roll(grain, n, axis=0))
        cloche.poser(screen)
        list(cloche.trier(_clic((100 + n, 50)), lieu))
    list(cloche.trier([F8, ENTREE], lieu))
    cloche.MODE.depot.wait()
    (chemin,) = _zips(tmp_path)
    with zipfile.ZipFile(chemin) as z:
        poids = {i.filename: i.compress_size for i in z.infolist()}
    assert poids["image.png"] > 600_000 and chemin.stat().st_size <= cloche.POIDS_MAX
    petite = _image(chemin, signalements.lire(chemin)["gestes"][-1]["image"]).get_size()
    assert petite[0] < cloche.AVANT_TAILLE[0] and petite[0] / petite[1] == pytest.approx(16 / 9, abs=0.02)


def test_the_last_moments_stay_when_the_room_is_short(monkeypatch, tmp_path):
    """Un grand ecran et une vieille partie ne laissent presque rien : les
    images les plus vieilles s'en vont, jamais les dernieres."""
    import numpy as np

    monkeypatch.setattr(cloche, "AVANT_CHAQUE", 0.0)
    cloche.allumer()
    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai"})
    de = np.random.default_rng(6)
    for n in range(20):
        pygame.surfarray.blit_array(screen, de.integers(0, 90, (W // 8, H // 8, 3), dtype=np.uint8).repeat(8, axis=0).repeat(8, axis=1))
        cloche.poser(screen)
        list(cloche.trier(_clic((100 + n, 50)), lieu))
    avant = [(a[0], "", a, a[1]) for a in cloche.MODE.avant]
    prise = {"avant": [a[2] for a in avant], "gestes": [dict(g) for g in cloche.MODE.gestes]}
    entier = sum(map(len, cloche._petites_images(prise, 10**9)[2].values()))
    vus = []
    for reste in (entier, entier // 4, entier // 8, 0):
        images, gestes, fichiers = cloche._petites_images(prise, reste)
        assert {nom for _quoi, nom in images + gestes} == set(fichiers)
        assert images[-1][0] is prise["avant"][-1] and gestes[-1][0] is prise["gestes"][-1]
        assert reste == 0 or sum(map(len, fichiers.values())) <= reste
        vus.append((len(images), len(gestes)))
    assert vus[0] == (cloche.AVANT_IMAGES, cloche.GESTES_VUS) and vus[-1] == (3, 3) and vus == sorted(vus, reverse=True)


def test_the_same_picture_is_kept_once(monkeypatch, tmp_path):
    """En pause, quinze images d'avant sont la meme : un fichier, que chacune
    nomme avec son moment ; un seul bouton de plus en fait une autre ; un
    ecran deja vu reprend la sienne."""
    monkeypatch.setattr(cloche, "AVANT_CHAQUE", 0.0)
    cloche.allumer()
    screen = pygame.display.set_mode((W, H))
    lieu = cloche.Lieu(lambda: {"ecran": "essai"})
    for n in range(13):
        screen.fill((40, 60, 80))
        if 5 <= n < 9:
            pygame.draw.rect(screen, (90, 60, 80), (300, 300, 12, 12))
        cloche.poser(screen)
        list(cloche.trier([_key(pygame.K_t)] if n == 7 else [], lieu))
    list(cloche.trier([F8, ENTREE], lieu))
    cloche.MODE.depot.wait()
    (chemin,) = _zips(tmp_path)
    fiche = signalements.lire(chemin)
    noms = [a["image"] for a in fiche["avant"]]
    assert len(noms) == 14 and len(set(noms)) == 2 and noms[0] == noms[4] == noms[9] != noms[5] == noms[8]
    assert [g["image"] for g in fiche["gestes"]] == [noms[7]]
    with zipfile.ZipFile(chemin) as z:
        assert sum(n.endswith(".jpg") for n in z.namelist()) == 2


def test_a_click_says_what_it_was_on(monkeypatch, tmp_path):
    """Un geste dit la chose, pas seulement la place : la fenetre, le bouton,
    ce qu'on y viserait ; la bulle ouverte a l'appui est gardee."""
    from src.kora import layout, theme

    cloche.allumer()
    boite = _la_partie(monkeypatch)
    st = _monde(11)
    st.clock.paused = True
    onglet = lambda: _clic(_centre(boite[0].renderer.side_hits["tabs"]["journal"]))  # noqa: E731
    bouton = lambda: _clic(_centre(cloche.MODE.boutons[-1][0]))  # noqa: E731
    fenetre = lambda: _clic((boite[0].renderer.windows["panel:savoirs"].box[0] + 200, boite[0].renderer.windows["panel:savoirs"].box[1] + 12))  # noqa: E731
    bulle = lambda: monkeypatch.setattr(theme, "tips_seen", lambda: [((1, 2, 3, 4), ["Un savoir", [("vivres", "+7", 1), ("gens", "3", 0)]])])  # noqa: E731
    _jouer(monkeypatch, _rien(4) + [onglet, *_rien(4), [_key(pygame.K_j)], *_rien(3), [_key(pygame.K_t)], *_rien(4), fenetre, [], bouton, *_rien(3), _clic((620, 40)), [], bulle, [F8], [ENTREE]], st)
    fiche = signalements.lire(_zips(tmp_path)[0])
    clics = [g["sur"] for g in fiche["gestes"] if g["geste"] == "clic gauche"]
    assert clics[0]["dans"] == "le bord droit" and clics[0]["vise"] == "tab_journal"
    assert clics[1]["dans"] == "le panneau savoirs"
    assert clics[2]["bouton"], clics[2]
    assert clics[3]["dans"] == "la barre du haut" and 40 < layout.HUD_HEIGHT
    assert fiche["bulles"] == [{"place": [1, 2, 3, 4], "texte": ["Un savoir", "+7 · 3"]}]
    assert theme.button is cloche._bouton
    cloche.eteindre()
    assert theme.button is cloche._vrai_bouton, "sans le mode, le bouton du jeu, sans détour"


def test_the_game_before_the_order_replays_the_defect(monkeypatch, tmp_path):
    """partie_avant.json : la partie juste avant le dernier ordre (ou le
    dernier choix sur une carte) ; les ordres donnes depuis, rejoues sur
    elle, semaine par semaine, refont partie.json."""
    from src.kora import commands

    cloche.allumer()
    boite = _la_partie(monkeypatch)
    avant = []

    def regler():
        ck = boite[0].state.clock
        ck.paused, ck.speed = False, 5

    def ordonner(*quoi):
        def etape():
            p = boite[0]
            if not avant:
                p.runner.after(lambda: avant.append(_monde_dit(p.state)))
            p.issue(commands.make(p.me(), *quoi))

        return etape

    st = _monde(5)
    bande = partie_carte.first_player_band(st)
    x, y = st.bands[bande].position.q, st.bands[bande].position.r
    # Le premier ordre est « un choix sur une carte » pour l'outil : sa copie
    # reste, meme quand d'autres ordres suivent.
    monkeypatch.setattr(cloche, "CHOIX", ("learn",))
    etapes = _rien(3) + [regler, *_rien(30), ordonner("learn", "pierre_taillee"), *_rien(45), ordonner("goto", bande, x + 1, y), *_rien(45), ordonner("goto", bande, x, y + 1), *_rien(30), [F8], [ENTREE]]
    _jouer(monkeypatch, etapes, st)
    cible, fiche = signalements.deplier(_zips(tmp_path)[0], tmp_path / "ouvert")
    assert [o["ordre"][1] for o in fiche["ordres"]] == ["learn", "goto", "goto"]
    assert fiche["partie_avant"]["ordre"][1] == "learn" and fiche["partie_avant"]["secondes"] < 0

    def sans_vue(dit):
        # Ni la camera, ni la vitesse, ni le brouillard (la copie d'une
        # semaine ne l'a pas : il ne change pas la suite).
        return {k: v for k, v in dit.items() if k not in ("view", "clock", "explored", "memory")}

    rejoue = load_game(cible / "partie_avant.json", _sol())[0]
    assert sans_vue(_monde_dit(rejoue)) == sans_vue(json.loads(json.dumps(avant[0]))), "la partie d'avant, exactement"
    ordres = list(fiche["ordres"])
    assert ordres[-1]["semaine"] > ordres[0]["semaine"], "des semaines entre eux"
    while rejoue.tick_count < fiche["semaine_absolue"] or ordres:
        while ordres and ordres[0]["semaine"] == rejoue.tick_count:
            commands.apply(rejoue, ordres.pop(0)["ordre"])
        if rejoue.tick_count < fiche["semaine_absolue"]:
            tick(rejoue)
    apres = load_game(cible / "partie.json", _sol())[0]
    assert sans_vue(_monde_dit(rejoue)) == sans_vue(_monde_dit(apres))


def test_a_burst_of_orders_makes_one_copy(monkeypatch):
    """Un curseur qu'on tire donne un ordre par cran : une copie de la partie
    par seconde au plus, la premiere ; et rien d'une autre partie."""
    from src.kora import sim

    faites = []
    vrai = sim.snapshot
    monkeypatch.setattr(sim, "snapshot", lambda st: faites.append(1) or vrai(st))
    st, autre = _monde(5), _monde(6)
    cloche.ordre(st, [0, "budget", "x", 1])
    assert not faites, "sans le mode, rien"
    steps = iter(())
    assert cloche.avant_l_ordre(st, [0, "event", 1, 0], steps) is steps
    cloche.allumer()
    for k in range(30):
        cloche.ordre(st, [0, "budget", "x", k])
    assert len(faites) == 1 and cloche.MODE.copie_d_avant(st)["ordre"][3] == 0 and len(cloche.MODE.ordres) == 30
    assert cloche.MODE.copie_d_avant(autre) is None


# --- la fiche se deplace, et ne perd pas une phrase --------------------------------------


def _souris(kind, at, boutons=(1, 0, 0)):
    if kind == pygame.MOUSEMOTION:
        return pygame.event.Event(kind, pos=at, rel=(0, 0), buttons=boutons)
    return pygame.event.Event(kind, pos=at, button=1)


def test_the_sheet_moves_by_its_title(monkeypatch, tmp_path):
    """Prise par son titre, elle suit la souris, reste a l'ecran, et le
    jeu n'en sait rien ; la suivante s'ouvre a sa place de depart."""
    cloche.allumer()
    boite = _la_partie(monkeypatch)
    m = lambda: cloche.MODE  # noqa: E731
    places, vues = [], []

    def lire():
        places.append(m().places["boite"])
        p = boite[0]
        vues.append((p.globe_yaw, p.globe_pitch, p.selected))

    def prendre(dx, dy, lacher=True):
        def etape():
            x, y, *_ = m().places["boite"]
            out = [_souris(pygame.MOUSEBUTTONDOWN, (x + 40, y + 20)), _souris(pygame.MOUSEMOTION, (x + 40 + dx, y + 20 + dy))]
            return out + ([_souris(pygame.MOUSEBUTTONUP, (x + 40 + dx, y + 20 + dy))] if lacher else [])

        return etape

    seule = lambda: [_souris(pygame.MOUSEMOTION, (700, 600), (0, 0, 0))]  # noqa: E731
    en_haut = lambda: pygame.mouse.set_pos((700, 100))  # noqa: E731
    lache = lambda: [_souris(pygame.MOUSEBUTTONUP, (900, 500))]  # noqa: E731
    _jouer(
        monkeypatch,
        _rien(3) + [en_haut, [F8], [], lire, prendre(-150, -60), [], lire, seule, [], lire, prendre(-3000, 3000), [], lire, prendre(200, -100, False), [], lire, lache, seule, [], lire, [ECHAP], [], en_haut, [F8], [], lire],
    )
    (x0, y0, w, h) = places[0]
    assert places[1] == places[2] == (x0 - 150, y0 - 60, w, h)
    assert places[3] == (0, H - h, w, h), "au bord : toute entière"
    assert places[4] == places[5] == (200, H - h - 100, w, h)
    assert places[6] == places[0]
    assert len(set(vues)) == 1, "la carte n'a pas glissé"


def test_a_phrase_is_not_lost_by_one_key(monkeypatch, tmp_path):
    """Echap sur une phrase : elle revient au prochain F8 (« Effacer » la
    vide), et part une fois gardee ; deux mots ne reviennent pas ; un texte
    vide se garde."""
    cloche.allumer()
    textes = []
    m = lambda: cloche.MODE  # noqa: E731
    lire = lambda: textes.append((m().champ.texte, "effacer" in m().places))  # noqa: E731
    longue = "la carte saute quand je zoome"
    effacer = lambda: _clic(_centre(m().places["effacer"]))  # noqa: E731
    bouger = lambda: setattr(m(), "prise", m().prise | {"bouge": True})  # noqa: E731
    etapes = [[F8], _texte("bof"), [ECHAP], [], [F8], [], lire, _texte(longue), [ECHAP], [], [F8], [], lire, _texte(" !"), [ECHAP], [], [F8], [], lire, bouger, effacer, [], lire, [ECHAP], []]
    etapes += [[F8], [], lire, _texte(longue), [ECHAP], [], [F8], [], [ENTREE], [], [F8], [], lire, [ENTREE]]
    _jouer(monkeypatch, _rien(3) + etapes)
    assert textes == [("", False), (longue, True), (longue + " !", True), ("", False), ("", False), ("", False)]
    assert sorted(signalements.lire(z)["phrase"] for z in _zips(tmp_path)) == ["", longue]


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
    reglages = lambda: _clic(_centre(renderer.title_hits["buttons"]["reglages"]))  # noqa: E731
    _scenario(monkeypatch, _rien(3) + [reglages, [], [ECHAP], [], [F8], _texte("le titre est trop haut"), [ENTREE], *_rien(2)])
    assert app.title_screen(renderer, _Clock(), worlds) == ("quit",)
    cloche.MODE.depot.wait()
    fiche = signalements.lire(_zips(tmp_path)[0])
    assert fiche["ecran"] == "écran titre" and fiche["partie"] is False and fiche["phrase"] == "le titre est trop haut"
    assert fiche["gestes"][0]["sur"]["dans"] == "écran titre" and fiche["gestes"][0]["sur"]["vise"] == "reglages"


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
        [BON, ("souris/image.png", b"x")],
        [BON, ("gestes/../partie.json", b"x")],
        [BON, *((f"avant/{k:02d}.jpg", b"x") for k in range(99))],
        [("image.png", b"x")],
        [("signalement.json", b"[" * 200_000)],
        [("signalement.json", b"[1, 2]")],
        [("signalement.json", b"\xff\xfe pas du json")],
        [("signalement.json", b'{"phrase": "' + b"a" * (signalements.FICHE_MAX + 10) + b'"}')],
    ],
    ids=["parent", "parent-windows", "disque", "racine", "avant-parent", "flux", "exe", "retour", "lien", "souris", "gestes-parent", "trop-de-fichiers", "sans-fiche", "json-profond", "json-liste", "pas-json", "fiche-geante"],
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


def _jpeg(w, h) -> bytes:
    sortie = io.BytesIO()
    surf = pygame.Surface((w, h))
    surf.fill((0, 60, 90))
    pygame.image.save(surf, sortie, "a.jpg")
    return sortie.getvalue()


def test_the_mouse_and_the_clicks_are_drawn_on_a_copy(tmp_path):
    """ouvrir : souris/ montre ou etait la souris et ou il a clique, sur
    l'ecran, les images d'avant et celles des gestes ; les originales ne
    bougent pas d'un octet."""
    images = {"image.png": _sans_perte(pygame.Surface((800, 400))), "avant/01.jpg": _jpeg(400, 200), "avant/02.jpg": _jpeg(400, 200), "gestes/01.jpg": _jpeg(400, 200)}
    fiche = {
        "taille_de_l_ecran": [800, 400], "souris": [700, 300],
        "avant": [{"image": "avant/01.jpg", "secondes": -9.0, "souris": [40, 40]}, {"image": "avant/02.jpg", "secondes": -1.0, "souris": [600, 100]}],
        "gestes": [
            {"secondes": -1.5, "geste": "clic gauche", "place": [200, 100], "sur": {"dans": "la carte à décider", "bouton": "Voir"}, "image": "gestes/01.jpg"},
            {"secondes": -0.5, "geste": "glissé gauche", "de": [100, 300], "place": [500, 300]},
        ],
    }
    chemin = _zip(tmp_path / "signalement-2026-12-25_20h57m57.zip", [("signalement.json", json.dumps(fiche).encode()), *images.items()])
    assert signalements.main(["ouvrir", "20h57m57", str(tmp_path / "ici"), "--de", str(tmp_path)]) == 0
    cible = tmp_path / "ici" / chemin.stem
    assert all((cible / nom).read_bytes() == octets for nom, octets in images.items())
    assert sorted(f.name for f in (cible / "souris").iterdir()) == ["avant-01.png", "avant-02.png", "geste-01.png", "image.png"]

    def vif(nom, x, y):
        im = pygame.image.load(cible / "souris" / nom)
        return [tuple(im.get_at((x + dx, y + dy))[:3]) for dx in range(-16, 17) for dy in range(-16, 25)]

    rose, jaune = (255, 60, 200), (255, 255, 0)
    assert rose in vif("image.png", 200, 100) and rose in vif("image.png", 300, 300) and jaune in vif("image.png", 700, 300)
    # Les petites (la moitie de l'ecran) se relisent agrandies deux fois.
    assert rose in vif("avant-02.png", 200, 100) and jaune in vif("avant-02.png", 600, 100) and rose not in vif("avant-02.png", 500, 300), "le glissé est venu après"
    assert jaune in vif("avant-01.png", 40, 40) and rose not in vif("avant-01.png", 200, 100)
    assert rose in vif("geste-01.png", 200, 100)


def test_marking_a_picture_from_a_stranger(tmp_path, monkeypatch):
    """Une image qui annonce des milliards de points ne se decode pas ; une
    fiche aux places folles ne fait rien tomber : le signalement s'ouvre,
    sans l'image marquee."""
    bombe = bytearray(_sans_perte(pygame.Surface((8, 8))))
    bombe[16:24] = struct.pack(">II", 60_000, 60_000)
    lus = []
    vrai = pygame.image.load
    monkeypatch.setattr(pygame.image, "load", lambda *a: lus.append(1) or vrai(*a))
    folle = {
        "taille_de_l_ecran": [800, 400], "souris": ["x", None],
        "avant": [{"image": "../../dehors.jpg", "secondes": 1, "souris": [1e300, float("nan")]}, {"image": "avant/01.jpg", "secondes": "hier"}, {"image": "avant/02.jpg", "secondes": -1, "souris": [10**9, 5]}],
        "gestes": [{"secondes": -1, "geste": "clic", "place": [float("inf"), 2]}, {"secondes": -1, "geste": ["clic"], "place": [1, 2], "sur": "rien"}, {"secondes": -1, "geste": "clic", "place": [-9e5, 9e5], "de": {}, "sur": {"dans": {"a": 1}}}],
    }
    for k, fiche in enumerate((folle, folle | {"taille_de_l_ecran": [0, 0]}, folle | {"taille_de_l_ecran": None, "bulles": [{"texte": 3}, 4], "ordres": {"a": 1}, "partie_avant": []})):
        chemin = _zip(tmp_path / f"f{k}.zip", [("signalement.json", json.dumps(fiche).encode()), ("image.png", bytes(bombe)), ("avant/01.jpg", b"pas une image"), ("avant/02.jpg", _jpeg(40, 20))])
        assert signalements.main(["ouvrir", str(chemin), str(tmp_path / "ici")]) == 0
        assert not (tmp_path / "ici" / f"f{k}" / "souris" / "image.png").exists()
    assert len(lus) == 1, "la seule vraie image"
    assert not list(tmp_path.rglob("dehors*"))


def test_a_piece_of_the_name_is_enough_but_never_a_guess(tmp_path, capsys):
    """« 20h57m57 » ouvre le bon ; un bout que deux noms portent les liste,
    et n'ouvre rien."""
    for nom in ("signalement-2026-12-25_20h57m25", "signalement-2026-12-25_20h57m57", "signalement-2026-12-25_20h57m57-2"):
        _zip(tmp_path / f"{nom}.zip", [BON])
    ici = tmp_path / "ici"
    assert signalements.main(["ouvrir", "20h57m", str(ici), "--de", str(tmp_path)]) == 1
    dit = capsys.readouterr().out
    assert dit.count("signalement-2026-12-25_20h57m") == 3 and "« ok »" in dit and not ici.exists()
    assert signalements.main(["ouvrir", "20h57m25", str(ici), "--de", str(tmp_path)]) == 0
    assert signalements.main(["ouvrir", "signalement-2026-12-25_20h57m57", str(ici), "--de", str(tmp_path)]) == 0, "un nom entier : lui"
    assert [d.name for d in sorted(ici.iterdir())] == ["signalement-2026-12-25_20h57m25", "signalement-2026-12-25_20h57m57"]
    assert signalements.main(["ouvrir", "21h", str(ici), "--de", str(tmp_path)]) == 1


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
