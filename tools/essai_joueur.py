"""L'ESSAI DU JOUEUR : jouer sa partie comme lui AVANT de livrer (2026-12-02).

Pourquoi : il a du jouer, puis le dire, pour qu'on voie que la carte se
figeait et se pixelisait pendant un glisser. Les mesures des chantiers
faisaient des gestes reguliers (la souris bouge a chaque image), jamais une
vraie main, qui hesite. Cet outil passe par LA VRAIE BOUCLE du jeu
(Play.run : les evenements de pygame, clock.tick, en temps reel) avec une
MAIN DE JOUEUR (un hasard fixe) :
  - des glissers au clic droit et au clic gauche qui hesitent (la souris
    s'arrete 1 a 6 images, repart, change de vitesse et de sens) ;
  - la molette par rafales, vers la souris ; + et - ;
  - les fleches tenues ; Tab (la camera glisse vers la bande) ;
  - un clic d'ordre sur la carte ;
en pause, puis a chaque vitesse demandee, sur une COPIE de sa partie la plus
recente (%APPDATA%\\Kora\\saves, jamais touchee : l'essai a son APPDATA a lui),
a la taille de son ecran.

Il dit, geste par geste : la PIRE IMAGE (le temps entre deux images, ce que
voit le joueur), les images FIGEES (> 50 ms, > 100 ms), les ALTERNANCES DE
NETTETE pendant un geste (la carte nette, puis floue, puis nette : lue dans
Renderer.sharp_part si le dessin la donne, sinon Renderer._layer_fine), le
temps pour redevenir net apres le geste. Puis chaque image prise pendant un
geste et dans les secondes qui le suivent est comparee a l'image nette de LA
MEME VUE (la camera y revient a la fin, jeu en pause, plusieurs secondes de
repos) : le DETAIL (sous 75 % : floue ou pixelisee), l'ECART (les pixels qui
ne sont pas ceux de l'image nette) et les BLOCS (des aretes droites que
l'image nette n'a pas : un morceau cuit a cote d'un morceau pas cuit). Ce
sont des mesures sur l'image, pas sur ce que le dessin croit faire ; les
blocs trouves sont sauves cote a cote (bloc-*.png). Il ecrit des IMAGES A
REGARDER (une
planche par geste, et l'image entiere au milieu de chaque glisser) : les
REGARDER fait partie de l'essai. Il rend 1 si une image depasse --pire ms
pendant un geste, si la nettete alterne, si la carte perd du detail ou si
un bloc se voit.

LE TEMPS (2026-12-10, tour 6 ter) : a chaque vitesse, les SEMAINES PAR
SECONDE quand le temps tourne vraiment. Une pause qui vient seule (une
carte, une famine : sa partie de l'an 6 en avait une) arretait le temps
pour le reste des gestes de la vitesse, sans le dire : les gestes "vitesse
5" se mesuraient en pause. Elle est relevee aussitot (comme Espace, sans la
garde), comptee, et son temps retire ; le rapport le dit. Le temps tourne
donc pendant les gestes : chaque image prise garde la partie telle que
l'ecran la montrait (sim.snapshot, ou la copie du debut de la semaine si
elle se calculait : la semaine montree), et l'image nette de reference se
fait sur CET instant (sim._restore), pas sur la partie des dizaines de
semaines plus tard (l'hiver contre l'ete : de faux blocs, un faux flou).
Le temps de l'outil (copies, instants) est retire du temps des images.

usage :
  python tools/essai_joueur.py [PARTIE.json] [--taille 1536x864]
         [--vitesses 0,1,3,5] [--sortie DOSSIER] [--racine CODE] [--pire 100]
         [--fenetre]
PARTIE : par defaut sa partie la plus recente. --racine : un autre arbre du
code (une version d'avant, pour comparer). --fenetre : une vraie fenetre (par
defaut sans fenetre : SDL_VIDEODRIVER=dummy). Voir aussi CLAUDE.md (en fin de
chantier) et docs/code/ajouter-un-systeme.txt (4.11).
"""

from __future__ import annotations

import datetime
import json
import math
import os
import random
import shutil
import sys
import time
from pathlib import Path

HERE = Path(__file__).resolve().parent
FROZEN_MS = 50.0
FRAME_MS = 1000.0 / 60.0


def _args(argv):
    opts = {"taille": "1536x864", "vitesses": "0,1,3,5", "sortie": None, "racine": str(HERE.parent), "pire": "100"}
    flags, pos = set(), []
    i = 0
    while i < len(argv):
        a = argv[i]
        if a.startswith("--") and a[2:] in opts:
            opts[a[2:]] = argv[i + 1]
            i += 2
            continue
        if a.startswith("--"):
            flags.add(a[2:])
        else:
            pos.append(a)
        i += 1
    return opts, flags, pos


def his_latest_game() -> Path:
    saves = Path(os.environ.get("APPDATA", "")) / "Kora" / "saves"
    games = sorted(saves.glob("partie-*.json"), key=lambda p: p.stat().st_mtime)
    if not games:
        raise SystemExit(f"Aucune partie dans {saves} : donner PARTIE.json")
    return games[-1]


# --- la main du joueur ------------------------------------------------------------------------


class Hand:
    """La souris et le clavier d'un joueur : chaque image, la liste des
    evenements de pygame, et ou est la souris (pygame.mouse.get_pos)."""

    def __init__(self, w: int, h: int, seed: int = 7) -> None:
        self.w, self.h = w, h
        self.rng = random.Random(seed)
        self.pos = (w // 2, h // 2)
        self.pressed = [False, False, False]

    def _ev(self, kind, **kw):
        import pygame

        return pygame.event.Event(kind, **kw)

    def idle(self, frames: int):
        for _ in range(frames):
            yield []

    def drag(self, button: int, frames: int):
        """Un glisser de vraie main : il part d'un point de la carte, avance
        par a-coups, s'arrete 1 a 6 images de temps en temps, change de sens."""
        import pygame

        rng = self.rng
        x, y = self.w * rng.uniform(0.35, 0.6), self.h * rng.uniform(0.35, 0.55)
        self.pos = (int(x), int(y))
        self.pressed[button - 1] = True
        yield [self._ev(pygame.MOUSEBUTTONDOWN, pos=self.pos, button=button)]
        speed, ang = rng.uniform(4, 14), rng.uniform(0, 6.283)
        pause = 0
        for i in range(frames):
            if pause > 0:
                pause -= 1
                yield []
                continue
            if rng.random() < 0.12:
                pause = rng.randint(1, 6)
            if rng.random() < 0.08:
                ang += rng.uniform(-1.6, 1.6)
            speed = min(22.0, max(1.0, speed + rng.uniform(-3, 3)))
            dx, dy = speed * math.cos(ang), speed * math.sin(ang)
            nx = min(self.w - 40, max(40, x + dx))
            ny = min(self.h - 60, max(90, y + dy))
            if (nx, ny) == (x, y):
                ang += 3.14
            rel = (int(nx) - int(x), int(ny) - int(y))
            x, y = nx, ny
            self.pos = (int(x), int(y))
            buttons = tuple(1 if p else 0 for p in self.pressed)
            yield [self._ev(pygame.MOUSEMOTION, pos=self.pos, rel=rel, buttons=buttons)]
        self.pressed[button - 1] = False
        yield [self._ev(pygame.MOUSEBUTTONUP, pos=self.pos, button=button)]

    def wheel(self, bursts: int):
        """La molette par rafales (2 a 5 crans rapproches), vers la souris."""
        import pygame

        rng = self.rng
        for _ in range(bursts):
            self.pos = (int(self.w * rng.uniform(0.3, 0.7)), int(self.h * rng.uniform(0.3, 0.6)))
            way = rng.choice((1, -1))
            for _ in range(rng.randint(2, 5)):
                yield [self._ev(pygame.MOUSEWHEEL, x=0, y=way, flipped=False, precise_x=0.0, precise_y=float(way), touch=False, which=0)]
                yield from self.idle(rng.randint(1, 4))
            yield from self.idle(rng.randint(10, 30))

    def key(self, key: int, hold: int):
        import pygame

        yield [self._ev(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0)]
        yield from self.idle(hold)
        yield [self._ev(pygame.KEYUP, key=key, mod=0, unicode="", scancode=0)]

    def screen(self, key: int):
        """Ouvrir un ecran au clavier, le lire un moment, le fermer (Echap)."""
        import pygame

        self.pos = (int(self.w * 0.5), int(self.h * 0.5))
        yield [self._ev(pygame.KEYDOWN, key=key, mod=0, unicode="", scancode=0)]
        yield [self._ev(pygame.KEYUP, key=key, mod=0, unicode="", scancode=0)]
        yield from self.idle(24)
        yield [self._ev(pygame.KEYDOWN, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0)]
        yield [self._ev(pygame.KEYUP, key=pygame.K_ESCAPE, mod=0, unicode="", scancode=0)]
        yield from self.idle(6)

    def click(self, at):
        import pygame

        self.pos = at
        yield [self._ev(pygame.MOUSEBUTTONDOWN, pos=at, button=1)]
        yield from self.idle(self.rng.randint(3, 8))
        yield [self._ev(pygame.MOUSEBUTTONUP, pos=at, button=1)]


# Les ecrans que le joueur ouvre au clavier (le README, "Les touches").
SCREEN_KEYS = [
    ("K_t", "Savoirs (T)"),
    ("K_b", "Tribu (B)"),
    ("K_p", "Peuples (P)"),
    ("K_j", "Journal (J)"),
    ("K_a", "Armee (A)"),
    ("K_w", "Guerres (W)"),
    ("K_m", "Commerce (M)"),
    ("K_g", "Tresor (G)"),
    ("K_n", "Pays (N)"),
    ("K_d", "Decisions (D)"),
]


def gestures(hand: Hand, speeds: list[int]):
    """Le jeu de gestes, a chaque vitesse : (nom du geste, ses images)."""
    import pygame

    for sp in speeds:
        tag = "pause" if sp == 0 else f"vitesse {sp}"
        yield (f"{tag} : reglage", "speed", sp)
        yield (f"{tag} : repos", hand.idle(40), None)
        yield (f"{tag} : glisser clic droit", hand.drag(3, 150), None)
        yield (f"{tag} : apres le glisser", hand.idle(60), None)
        yield (f"{tag} : glisser clic gauche", hand.drag(1, 120), None)
        yield (f"{tag} : apres le glisser gauche", hand.idle(60), None)
        yield (f"{tag} : molette", hand.wheel(3), None)
        yield (f"{tag} : apres la molette", hand.idle(50), None)
        yield (f"{tag} : fleches", hand.key(pygame.K_LEFT, 40), None)
        yield (f"{tag} : fleche haut", hand.key(pygame.K_UP, 25), None)
        yield (f"{tag} : touche +", hand.key(pygame.K_PLUS, 2), None)
        yield (f"{tag} : touche -", hand.key(pygame.K_MINUS, 2), None)
        yield (f"{tag} : Tab", hand.key(pygame.K_TAB, 2), None)
        yield (f"{tag} : apres Tab", hand.idle(60), None)
        yield (f"{tag} : clic d'ordre", hand.click((int(hand.w * 0.62), int(hand.h * 0.45))), None)
        yield (f"{tag} : apres le clic", hand.idle(40), None)
        if sp == 0:
            # Les ecrans, en pause : chacun s'ouvre, se lit, se ferme (Echap).
            for key, label in SCREEN_KEYS:
                yield (f"{tag} : ecran {label}", hand.screen(getattr(pygame, key)), None)


# --- l'essai --------------------------------------------------------------------------------


class TimedClock:
    """L'horloge du jeu (pygame.time.Clock, dont tick ne se remplace pas),
    dont l'essai lit chaque tick : le temps vrai entre deux images. Elle
    se dit en temps vrai : le jeu la cadence (cadence.py) comme la sienne."""

    real_time = True

    def __init__(self, real) -> None:
        self.real = real
        self.tick = real.tick

    def __getattr__(self, name):
        return getattr(self.real, name)


def detail(surf) -> float:
    """Le DETAIL d'une image de la carte (2026-12-02) : l'ecart moyen entre
    pixels voisins au centre de l'ecran (la carte, sans les bords de
    l'interface). Une carte floue ou pixelisee en a moins que la carte nette :
    le rapport entre l'image d'un geste et l'image au repos qui suit dit si la
    carte se degrade pendant le geste (ce que le joueur voit, pas ce que le
    dessin croit faire)."""
    import numpy as np
    import pygame

    w, h = surf.get_size()
    a = pygame.surfarray.array3d(surf)[int(w * 0.22):int(w * 0.78), int(h * 0.1):int(h * 0.6)].astype(np.float32).mean(axis=2)
    return float(np.abs(np.diff(a, axis=0)).mean() + np.abs(np.diff(a, axis=1)).mean())


def ui_mask(rgb):
    """Les pixels de l'interface (le brun sombre des panneaux et des bulles,
    elargi de 8 px pour leurs bords) : on n'y cherche pas d'aretes de carte."""
    import numpy as np

    r, g, b = (rgb[..., i].astype(np.int16) for i in range(3))
    m = (r >= 10) & (r <= 45) & (r - g >= 3) & (g - b >= 2)
    out = m.copy()
    for d in range(1, 9):
        out[d:, :] |= m[:-d, :]
        out[:-d, :] |= m[d:, :]
    m2 = out.copy()
    for d in range(1, 9):
        out[:, d:] |= m2[:, :-d]
        out[:, :-d] |= m2[:, d:]
    return out


def _longest(v) -> int:
    import numpy as np

    v = v.astype(np.int8)
    if not v.any():
        return 0
    d = np.diff(np.concatenate(([0], v, [0])))
    return int((np.where(d == -1)[0] - np.where(d == 1)[0]).max())


def seams(surf, min_len: int = 64, step: float = 2.0, ratio: float = 2.5, band: int = 2) -> list:
    """Les ARETES DROITES de la carte (2026-12-02) : un saut net de couleur
    (plus fort que ses voisins a 2 px, donc pas un degrade) tenu en ligne
    droite sur min_len px, a 2 px pres, hors de l'interface. Un bord de
    morceau (une tuile pas encore cuite a cote d'une cuite) en est une ; une
    cote ou une riviere ondule. Compare a la MEME VUE au repos (seams_new),
    il ne reste que les aretes de passage : les blocs que le joueur voit."""
    import numpy as np
    import pygame

    rgb = pygame.surfarray.array3d(surf)
    gray = rgb.astype(np.float32).mean(axis=2)
    ui = ui_mask(rgb)
    out = []
    for axis, name in ((0, "verticale"), (1, "horizontale")):
        a = gray if axis == 0 else gray.T
        u = ui if axis == 0 else ui.T
        d = np.abs(np.diff(a, axis=0))
        nb = np.maximum(np.pad(d, ((2, 0), (0, 0)))[:-2], np.pad(d, ((0, 2), (0, 0)))[2:])
        sharp = (d >= step) & (d >= ratio * nb + 0.5) & ~u[:-1] & ~u[1:]
        pooled = sharp.copy()
        for k in range(1, band + 1):
            pooled[k:] |= sharp[:-k]
            pooled[:-k] |= sharp[k:]
        last = -99
        for x in range(2, pooled.shape[0] - 2):
            if pooled[x].sum() < min_len:
                continue
            n = _longest(pooled[x])
            if n >= min_len and x - last > 2 * band + 1:
                out.append((name, x, n))
                last = x
    return out


def seams_new(shot, ref) -> list:
    """Les aretes droites de l'image du geste qui ne sont pas dans l'image
    nette de la meme vue (a 3 px pres) : les blocs de passage."""
    old = seams(ref)
    return [s for s in seams(shot) if not any(o[0] == s[0] and abs(o[1] - s[1]) <= 3 for o in old)]


def gap(shot, ref) -> float:
    """La part des pixels de la carte (hors interface) qui s'ecartent nettement
    (plus de 24 sur 255) de l'image nette de la meme vue."""
    import numpy as np
    import pygame

    a = pygame.surfarray.array3d(shot).astype(np.int16)
    b = pygame.surfarray.array3d(ref).astype(np.int16)
    ui = ui_mask(a) | ui_mask(b)
    far = (np.abs(a - b).max(axis=2) > 24) & ~ui
    free = (~ui).sum()
    return float(far.sum()) / float(free) if free else 0.0


REF_FRAMES = 200  # ~6 s de repos par vue de reference (la carte nette s'y pose)


def sharpness(renderer) -> float:
    """La part de la carte dessinee nette (1 : toute), selon le dessin."""
    part = getattr(renderer, "sharp_part", None)
    if part is not None:
        return float(part)
    return 1.0 if getattr(renderer, "_layer_fine", True) else 0.0


def main(argv) -> int:
    opts, flags, pos = _args(argv)
    w, h = (int(v) for v in opts["taille"].lower().split("x"))
    speeds = [int(v) for v in opts["vitesses"].split(",") if v.strip()]
    worst_allowed = float(opts["pire"])
    source = Path(pos[0]) if pos else his_latest_game()
    stamp = datetime.datetime.now().strftime("%Y%m%d-%H%M%S")
    out = Path(opts["sortie"] or Path(os.environ.get("TEMP", ".")) / "kora-essai-joueur" / stamp)
    out.mkdir(parents=True, exist_ok=True)
    # SA PARTIE N'EST JAMAIS TOUCHEE : une copie, et un APPDATA a l'essai.
    game = out / "partie-essai.json"
    shutil.copyfile(source, game)
    os.environ["APPDATA"] = str(out / "appdata")
    (out / "appdata").mkdir(exist_ok=True)
    if "fenetre" not in flags:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    root = opts["racine"]
    sys.path.insert(0, root)
    sys.path.insert(0, str(Path(root) / "tools"))
    import pygame
    import moteur
    # Sans fenetre, Windows bridait la mesure par moments (moteur.full_speed).
    getattr(moteur, "full_speed", lambda: False)()
    from src.kora import app, partie, partie_carte, sim
    from src.kora.render import Renderer
    from src.kora.clock import WEEKS_PER_SECOND

    pygame.init()
    renderer = Renderer(pygame.display.set_mode((w, h), pygame.RESIZABLE))
    state, _view = moteur.load(str(game))
    version = getattr(sys.modules.get("src.kora"), "__version__", "?")
    boot = app._start_view(state, partie_carte.first_player_band(state), w, h)
    # Comme le jeu sous l'ecran de chargement (app.main) : les tables du monde
    # qui se calculent une fois (la duree de l'hiver de chaque rangee : 40 ms),
    # et la memoire rangee ; sinon la premiere semaine mesuree les paie.
    app._warm_tables(state)
    app._settle_memory()
    clock = TimedClock(pygame.time.Clock())
    play = partie.Play(renderer, clock, boot, save_path=out / "sauvegarde-essai.json")
    state.clock.paused = True
    hand = Hand(w, h)

    # La vraie boucle (Play.run) : ses evenements viennent de la main.
    plan = gestures(hand, speeds)
    current = {"name": "debut", "frames": iter(()), "i": 0}
    log: list[dict] = []
    frames_of: dict[str, list] = {}
    shots: dict[str, list] = {}
    ticks = {"n": 0, "given": -1}
    last_tick = [time.perf_counter()]
    # Le temps pris par l'outil lui-meme dans une image (la copie de l'ecran,
    # l'instant garde) : retire de la periode de l'image.
    tool_ms = [0.0]
    real_tick = clock.real.tick

    # Les vues a revoir au repos : chaque image d'un geste garde sa camera ;
    # a la fin, la camera y revient, le jeu en pause, la souris hors de la
    # fenetre, et l'image nette de la MEME VUE sert de reference.
    refs: list[dict] = []
    refs_done = {"started": False}
    # LE TEMPS : par vitesse, [semaines faites, secondes ou il tourne,
    # pauses venues seules relevees, secondes en pause retirees].
    pace: dict[int, list] = {}
    pace_now = {"speed": 0, "tick": state.tick_count, "paused": True}

    def bring_back(snap) -> None:
        """La partie revient a l'instant de l'image (comme TickRunner._undo :
        l'horloge reste le meme objet, en pause) ; les glissements et les
        caps de l'ecran s'oublient (la bande se dessine a sa place)."""
        live = state.clock
        sim._restore(state, snap)
        live.__dict__.update(state.clock.__dict__)
        live.paused, state.clock = True, live
        for memo in ("_glisse", "_shown_heads"):
            state.__dict__.pop(memo, None)

    def ref_frames():
        state.clock.paused = True
        hand.pressed = [False, False, False]
        # Une image d'abord : la semaine commencee se defait (settle) avant
        # qu'on remette les instants des images.
        yield []
        for j, item in enumerate(refs):
            if item.get("snap") is not None:
                bring_back(item["snap"])
            play.globe_yaw, play.globe_pitch, play.globe_roll, play.zoom = item["cam"]
            for attr in ("zoom_goal", "cam_goal", "spin", "zoom_anchor"):
                if hasattr(play, attr):
                    setattr(play, attr, None)
            hand.pos = (-40, -40)
            for f in range(REF_FRAMES):
                current["capture"] = j if f == REF_FRAMES - 1 else None
                yield []
        current["capture"] = None

    def next_events():
        while True:
            try:
                return next(current["frames"])
            except StopIteration:
                try:
                    name, frames, arg = next(plan)
                except StopIteration:
                    if refs and not refs_done["started"]:
                        refs_done["started"] = True
                        current["name"], current["frames"], current["i"] = "reference", ref_frames(), 0
                        continue
                    return None
                if frames == "speed":
                    if arg == 0:
                        state.clock.paused = True
                    else:
                        state.clock.paused = False
                        play.set_speed(arg)
                    pace_now["speed"] = arg
                    continue
                current["name"], current["frames"], current["i"] = name, frames, 0

    def tick(fps=60):
        ticks["n"] += 1
        ms = real_tick(fps)
        now = time.perf_counter()
        period = (now - last_tick[0]) * 1000.0 - tool_ms[0]
        tool_ms[0] = 0.0
        last_tick[0] = now
        # Le temps de cette image, a sa vitesse : il tournait, ou une pause
        # venue seule l'avait arrete (relevee ici, comptee, son temps retire).
        sp = pace_now["speed"] if current["name"] != "reference" else 0
        if sp:
            row = pace.setdefault(sp, [0, 0.0, 0, 0.0])
            row[0] += state.tick_count - pace_now["tick"]
            row[1 if not pace_now["paused"] else 3] += period / 1000.0
            if state.clock.paused and getattr(play, "pause_why", None) is not None:
                row[2] += 1
                play.pause_why = None
                state.clock.paused = False
        pace_now["tick"], pace_now["paused"] = state.tick_count, state.clock.paused
        if log:
            log[-1]["period"] = period
        return ms

    def get(*_a, **_k):
        # Une fois par image (par clock.tick), comme la file de pygame.
        if ticks["given"] == ticks["n"]:
            return []
        ticks["given"] = ticks["n"]
        events = next_events()
        if events is None:
            return [pygame.event.Event(pygame.QUIT)]
        log.append({"name": current["name"], "period": None, "sharp": None, "speed": None})
        current["i"] += 1
        return events

    real_frame = play._frame

    def frame(dt):
        res = real_frame(dt)
        if current["name"] == "reference":
            j = current.get("capture")
            if j is not None:
                refs[j]["ref"] = pygame.Surface.copy(renderer.screen)
            return res
        if log:
            entry = log[-1]
            entry["sharp"] = sharpness(renderer)
            entry["speed"] = 0 if state.clock.paused else state.clock.speed
            name = entry["name"]
            frames_of.setdefault(name, []).append(entry)
            k = len(frames_of[name])
            if ("glisser" in name and k in (10, 40, 75)) or ("molette" in name and k in (6, 20)) or ("apres" in name and k in (2, 30, 45)) or ("fleche" in name and k == 20) or ("ecran" in name and k == 20):
                t_tool = time.perf_counter()
                shot = pygame.Surface.copy(renderer.screen)
                shots.setdefault(name, []).append(shot)
                if "ecran" not in name:
                    # L'instant montre : la copie du debut de la semaine qui
                    # se calcule (la semaine montree), sinon la partie.
                    keep = getattr(play.runner, "_keep", None)
                    snap = keep[0] if play.runner.steps is not None and keep else sim.snapshot(state)
                    refs.append({"name": name, "shot": shot, "snap": snap, "cam": (play.globe_yaw, play.globe_pitch, play.globe_roll, play.zoom)})
                tool_ms[0] += (time.perf_counter() - t_tool) * 1000.0
        return res

    clock.tick = tick
    play._frame = frame
    pygame.event.get = get
    pygame.mouse.get_pos = lambda: hand.pos
    pygame.mouse.get_pressed = lambda num_buttons=3: tuple(hand.pressed)
    t0 = time.perf_counter()
    play.run()
    total = time.perf_counter() - t0

    # Le rapport, geste par geste.
    lines = [
        f"ESSAI DU JOUEUR - Kora {version} - {datetime.datetime.now():%Y-%m-%d %H:%M}",
        f"partie : copie de {source.name} ; ecran {w}x{h} ; vitesses {speeds} ; {len(log)} images en {total:.0f} s",
        f"une image figee : plus de {FROZEN_MS:.0f} ms entre deux images (a 60 images/s : {FRAME_MS:.0f} ms)",
        "",
        f"{'geste':<38} {'images':>6} {'moy.':>6} {'pire':>6} {'>50ms':>6} {'>100ms':>7} {'alternances':>12} {'net':>5}",
    ]
    failures = []
    for name, entries in frames_of.items():
        periods = [e["period"] for e in entries if e["period"] is not None]
        if not periods:
            continue
        sharp = [e["sharp"] for e in entries]
        # Une alternance : la carte redevient nette puis floue DANS le geste.
        alt = 0
        if "apres" not in name and "repos" not in name:
            for a, b, c in zip(sharp, sharp[1:], sharp[2:]):
                if b > a + 0.25 and c < b - 0.25:
                    alt += 1
        worst = max(periods)
        frozen = sum(1 for p in periods if p > FROZEN_MS)
        frozen2 = sum(1 for p in periods if p > 100.0)
        settle = next((i for i, s in enumerate(sharp) if s >= 0.999), None)
        lines.append(
            f"{name:<38} {len(periods):>6} {sum(periods)/len(periods):>5.0f}  {worst:>5.0f}  {frozen:>5}  {frozen2:>6}  {alt:>11}  "
            + (f"{settle:>4}" if "apres" in name else "    ")
        )
        if "repos" not in name and worst > worst_allowed:
            failures.append(f"{name} : une image de {worst:.0f} ms (le seuil : {worst_allowed:.0f})")
        if alt:
            failures.append(f"{name} : la nettete alterne {alt} fois pendant le geste")
    lines.append("")
    lines.append("net : apres un geste, le nombre d'images avant que la carte soit toute nette.")
    lines.append("")
    lines.append("LE TEMPS : les semaines par seconde quand le temps tourne (les pauses venues")
    lines.append("seules relevees aussitot, leur temps retire) ; promis : " + ", ".join(f"vitesse {k} : {v}" for k, v in sorted(WEEKS_PER_SECOND.items())))
    for sp, (weeks, secs, pauses, lost) in sorted(pace.items()):
        lines.append(
            f"  vitesse {sp} : {weeks} semaines en {secs:.1f} s = {weeks / max(1e-9, secs):.2f} par seconde"
            + (f" ; {pauses} pause(s) venue(s) seule(s) relevee(s) ({lost:.1f} s retirees)" if pauses else "")
        )
    # Chaque image d'un geste (et des secondes qui le suivent), comparee a
    # l'image nette de LA MEME VUE (la camera y revient a la fin, jeu en
    # pause, plusieurs secondes de repos) : le DETAIL (moins de 75 % : floue
    # ou pixelisee), l'ECART (la part des pixels qui ne sont pas ceux de
    # l'image nette) et les ARETES DROITES de passage (des blocs : un morceau
    # cuit a cote d'un morceau pas cuit). Le joueur voit tout cela.
    lines.append("")
    lines.append("chaque image du geste contre l'image nette de la meme vue :")
    lines.append(f"  {'geste':<38} {'detail':>7} {'ecart':>7} {'blocs':>6}")
    by_name: dict[str, list] = {}
    for item in refs:
        if item.get("ref") is not None:
            by_name.setdefault(item["name"], []).append(item)
    for name, items in by_name.items():
        parts, gaps, blocks = [], [], []
        for item in items:
            ref_detail = detail(item["ref"])
            if ref_detail > 0:
                parts.append(detail(item["shot"]) / ref_detail)
            gaps.append(gap(item["shot"], item["ref"]))
            blocks.append(seams_new(item["shot"], item["ref"]))
        part = min(parts) if parts else 1.0
        worst_gap = max(gaps) if gaps else 0.0
        n_blocks = max(len(b) for b in blocks) if blocks else 0
        lines.append(f"  {name:<38} {part * 100:>6.0f}% {worst_gap * 100:>6.1f}% {n_blocks:>6}")
        if part < 0.75 and "apres" not in name:
            failures.append(f"{name} : la carte perd du detail ({part * 100:.0f} % de l'image nette de la meme vue : floue ou pixelisee)")
        if n_blocks:
            where = next(b for b in blocks if len(b) == n_blocks)
            failures.append(f"{name} : {n_blocks} arete(s) droite(s) de bloc que l'image nette n'a pas ({', '.join(f'{o} a {p} px, {n} px de long' for o, p, n in where[:3])})")
        for i, item in enumerate(items):
            if blocks[i] or gaps[i] > 0.02:
                safe = "".join(c if c.isalnum() else "_" for c in name)[:50]
                side = pygame.Surface((w * 2 + 8, h))
                side.fill((255, 0, 255))
                side.blit(item["shot"], (0, 0))
                side.blit(item["ref"], (w + 8, 0))
                pygame.image.save(side, str(out / f"bloc-{safe}-{i}-geste_gauche_net_droite.png"))
    if not by_name:
        lines.append("  (aucune image de reference : rien a comparer)")
    lines.append("")
    lines.append("detail : le pire rapport au net (100 % : aussi net) ; ecart : la pire part des pixels")
    lines.append("loin de l'image nette ; blocs : des aretes droites que l'image nette n'a pas.")
    lines.append("")
    if failures:
        lines.append(f"ECHEC ({len(failures)}) :")
        lines.extend("  - " + f for f in failures)
    else:
        lines.append("REUSSI : aucune image au-dessus du seuil, aucune alternance de nettete, ni flou ni bloc.")
    lines.append("")
    lines.append(f"Les images a REGARDER : {out}")
    # Les planches : quelques images par geste, et l'image entiere au milieu
    # de chaque glisser.
    for i, (name, surfs) in enumerate(shots.items()):
        safe = "".join(c if c.isalnum() else "_" for c in name)[:60]
        if ("glisser" in name and len(surfs) >= 2) or "ecran" in name:
            pygame.image.save(surfs[min(1, len(surfs) - 1)], str(out / f"{i:02d}-{safe}-plein.png"))
        thumbs = [pygame.transform.smoothscale(s, (w // 2, h // 2)) for s in surfs]
        sheet = pygame.Surface((w // 2 * len(thumbs), h // 2))
        for k, t in enumerate(thumbs):
            sheet.blit(t, (k * (w // 2), 0))
        pygame.image.save(sheet, str(out / f"{i:02d}-{safe}.png"))
    text = "\n".join(lines)
    (out / "rapport.txt").write_text(text, encoding="utf-8")
    (out / "images.json").write_text(json.dumps(log), encoding="utf-8")
    print(text)
    return 1 if failures else 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
