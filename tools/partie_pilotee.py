"""LA PARTIE PILOTEE : un testeur joue a Kora, ordre par ordre, et VOIT l'ecran (2026-12-02).

Pourquoi : LA METHODE (CLAUDE.md, regles dures) veut que celui qui verifie ne
soit pas celui qui a construit, et qu'il JOUE comme le joueur, en cherchant ce
qui cloche. Un agent ne tient pas de souris : cet outil la lui donne. Le jeu
tourne EN ENTIER (app.run : l'ecran titre, Continuer, la partie, en temps reel,
a 60 images par seconde) et ses evenements viennent d'un fichier d'ordres :
cliquer, glisser (une main qui hesite), la molette, les touches, survoler,
attendre. Apres chaque ordre, une image de l'ecran (la souris y est dessinee)
et le temps des images pendant l'ordre (une image figee : plus de 50 ms).
Un ECRAN DE CHARGEMENT (app._loading) n'est pas une image figee : l'ordre dit
ses textes et sa duree, et chacun a son image (NNNN-chargement-K.png ;
2026-12-08 : le lancement d'une partie se comptait "image figee de 3 s, sans
message", le testeur ne voyait pas les ecrans qui le disaient).

Sa partie n'est jamais touchee : une COPIE dans le dossier de l'essai, et les
sauvegardes du jeu vont dans ce dossier (persist.default_save_path detourne).

usage :
  python tools/partie_pilotee.py lancer DOSSIER [PARTIE.json] [--taille 1536x864] [--fenetre] [--debug]
      (a lancer en arriere-plan : le jeu tourne jusqu'a l'ordre "quitter" ;
      --debug, --debug=CODE : comme Kora.exe --debug, la touche F8 « ca
      cloche », cloche.py ; ses signalements vont dans le dossier de l'essai)
  python tools/partie_pilotee.py envoyer DOSSIER "ORDRE" ["ORDRE" ...]
      (attend que chaque ordre soit joue ; dit l'image et le temps des images)

les ordres (les coordonnees sont celles de l'image, en pixels) :
  clic X Y            clic gauche          clic-droit X Y     clic droit
  double X Y          double clic          survoler X Y       la souris s'y pose (bulles d'aide)
  glisser X1 Y1 X2 Y2 [gauche|droit|milieu] [lent|vite]   un glisser de main (il hesite)
                      ATTENTION : SANS LE MOT « gauche », LE GLISSER SE FAIT AU
                      BOUTON DROIT, celui qui fait tourner la carte (le geste
                      du joueur pour la deplacer). Le bouton droit n'attrape
                      JAMAIS une fenetre : pour deplacer une fenetre (une
                      carte, Tribu, le Journal, Peuples, la fiche du tutoriel)
                      par sa barre de titre, ecrire « gauche » :
                        glisser 1290 97 700 300 gauche
                      (2026-12-11, tour 8 : un testeur a cru que les fenetres
                      ne glissaient pas ; il glissait au bouton droit.)
                      lent / vite : l'allure de la main (normal sans le mot).
  molette X Y N       N crans (N > 0 : vers l'avant, rapproche ; N < 0 : eloigne)
  touche NOM [tenir N]   echap, entree, espace, tab, gauche, droite, haut, bas,
                         plus, moins, une lettre, un chiffre, f1... ; tenir N images
  tenir alt | lacher alt   garder une touche Alt, Maj ou Ctrl enfoncee pendant
                         les ordres qui suivent (Alt : le detail d'une bulle)
  ecrire TEXTE        taper du texte (un nom), comme au clavier : hors d'un
                      champ, chaque lettre est une touche du jeu
  attendre S          laisser le jeu tourner S secondes
                      ATTENTION : LE JEU TOURNE AUSSI ENTRE DEUX ORDRES, en temps
                      reel, pendant que le testeur reflechit (le temps qui
                      tourne continue de passer). Le "duree_s" d'un resultat ne
                      compte que l'ordre : pour mesurer un pas (des semaines
                      par seconde), mettre le jeu en pause avant de reflechir,
                      ou lire la date avant ET apres un seul "attendre"
                      (2026-12-11, tour 8 : « 16 semaines en 2,7 s a la
                      vitesse 1 » ; le jeu avait tourne 8 s, entre les ordres).
                      CE QUI S'EST PASSE ENTRE DEUX ORDRES SE VOIT (2026-12-12,
                      tour 8 quater : un testeur a cru avoir pose la souris
                      sur une carte AVANT qu'elle se rouvre seule ; elle
                      s'etait rouverte pendant qu'il reflechissait, et son
                      « survoler » etait venu dessus) : plus de ENTRE_S
                      secondes depuis l'ordre d'avant, l'ordre le dit (« avant
                      l'ordre, le jeu a tourne 9,4 s ») et l'image de l'ecran
                      a son debut, avant tout geste : NNNN-avant.png.
  image               juste une image de l'ecran
Chaque ordre dit aussi la part de la carte que l'interface couvre a la fin de
l'ordre, et sans la fiche de la bande (tools/carte_couverte.py ; 2026-12-20).
  quitter             fermer le jeu (sans ordre pendant 10 minutes, il se ferme seul)
"""

from __future__ import annotations

import json
import math
import os
import random
import shutil
import sys
import time
import traceback
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import carte_couverte  # noqa: E402

FROZEN_MS = 50.0
# Sans ordre pendant tant de secondes, le jeu se ferme seul (2026-12-03 : deux
# essais oublies ont tourne une nuit et un jour, en mangeant le processeur
# pendant que le joueur jouait sur la meme machine).
IDLE_QUIT_S = 600.0
# Plus de tant de secondes entre deux ordres : l'image du debut de l'ordre
# (NNNN-avant.png), avant tout geste, et le temps passe (entre_s).
ENTRE_S = 1.5


# --- le client : envoyer des ordres -----------------------------------------------------------


def send(folder: Path, orders: list[str], timeout: float = 180.0) -> int:
    folder = Path(folder)
    queue = folder / "ordres.jsonl"
    done = folder / "resultats"
    if not (folder / "en_marche").exists():
        print(f"Le jeu ne tourne pas dans {folder} (lancer d'abord : partie_pilotee.py lancer {folder})")
        err = folder / "erreur.txt"
        if err.exists():
            print(err.read_text(encoding="utf-8"))
        return 2
    n0 = sum(1 for _ in queue.open(encoding="utf-8")) if queue.exists() else 0
    with queue.open("a", encoding="utf-8") as f:
        for i, order in enumerate(orders):
            f.write(json.dumps({"n": n0 + i, "ordre": order}, ensure_ascii=False) + "\n")
    code = 0
    for i, order in enumerate(orders):
        res = done / f"{n0 + i:04d}.json"
        t0 = time.time()
        while not res.exists():
            if time.time() - t0 > timeout:
                print(f"[{order}] pas de reponse en {timeout:.0f} s (le jeu est-il fige ?)")
                err = folder / "erreur.txt"
                if err.exists():
                    print(err.read_text(encoding="utf-8"))
                return 3
            if not (folder / "en_marche").exists():
                print(f"[{order}] le jeu s'est arrete.")
                err = folder / "erreur.txt"
                if err.exists():
                    print(err.read_text(encoding="utf-8"))
                return 4
            time.sleep(0.05)
        time.sleep(0.05)
        r = json.loads(res.read_text(encoding="utf-8"))
        line = f"[{r['ordre']}] {r['images']} images en {r['duree_s']:.1f} s ; moyenne {r['moyenne_ms']:.0f} ms, pire {r['pire_ms']:.0f} ms"
        if r.get("couvert"):
            line += f" ; {r['couvert']}"
        if r["figees"]:
            line += f" ; {r['figees']} image(s) figee(s) (> {FROZEN_MS:.0f} ms)"
        if r.get("chargements"):
            line += f" ; ecran de chargement {r['chargement_ms'] / 1000.0:.1f} s : " + " / ".join(r["chargements"])
        if r.get("erreur"):
            line += f" ; ORDRE NON COMPRIS : {r['erreur']}"
            code = 1
        print(line)
        if r.get("avant"):
            print(f"   avant l'ordre, le jeu a tourne {r['entre_s']:.1f} s sans ordre ; l'ecran au debut de l'ordre : {r['avant']}")
        print(f"   image : {r['image']}")
    return code


# --- le serveur : le jeu qui obeit aux ordres ---------------------------------------------------


KEY_NAMES = {
    "echap": "K_ESCAPE", "escape": "K_ESCAPE", "entree": "K_RETURN", "entrée": "K_RETURN",
    "espace": "K_SPACE", "tab": "K_TAB", "gauche": "K_LEFT", "droite": "K_RIGHT",
    "haut": "K_UP", "bas": "K_DOWN", "plus": "K_PLUS", "+": "K_PLUS", "moins": "K_MINUS",
    "-": "K_MINUS", "retour": "K_BACKSPACE", "suppr": "K_DELETE",
}


class Pilot:
    def __init__(self, folder: Path, w: int, h: int) -> None:
        import pygame

        self.pg = pygame
        self.folder = folder
        self.w, self.h = w, h
        self.pos = (w // 2, h // 2)
        self.pressed = [False, False, False]
        self.mods = 0
        self.rng = random.Random(11)
        self.queue = folder / "ordres.jsonl"
        self.results = folder / "resultats"
        self.images = folder / "images"
        self.results.mkdir(exist_ok=True)
        self.images.mkdir(exist_ok=True)
        self.next_n = 0
        self.current = None  # (n, ordre, generateur, debut, periodes, erreur)
        # Les ecrans de chargement de l'ordre en cours (loading) : leurs
        # textes, leur duree ; une periode qui en a montre un n'est pas figee.
        # Il reste a l'ecran jusqu'a la premiere image du jeu (shown : la
        # premiere image de la partie se peint sous "La carte se dessine...").
        self.loads: list = []
        self.load_ms = 0.0
        self.loaded = False
        self.shown = False
        self.ticks = 0
        self.given = -1
        self.last_tick = time.perf_counter()
        self.capture_due = None
        self.quit = False
        self.last_order = time.perf_counter()
        self.before = None
        # Ce que l'image couvre de la carte (carte_couverte.Watch), et le
        # Renderer de la partie (celui qui dessine).
        self.watch = None
        self.renderer = None

    # -- les gestes : chacun rend, image apres image, la liste des evenements
    def ev(self, kind, **kw):
        return self.pg.event.Event(kind, **kw)

    def idle(self, frames):
        for _ in range(frames):
            yield []

    def wait(self, seconds):
        end = time.perf_counter() + seconds
        while time.perf_counter() < end:
            yield []

    def move(self, x, y):
        old = self.pos
        self.pos = (int(x), int(y))
        if self.pos == old:
            # UNE SOURIS IMMOBILE N'ENVOIE RIEN (2026-12-12, tour 8 ter : le
            # « clic » au meme point envoyait six mouvements de distance
            # nulle ; une vraie souris qui ne bouge pas n'en envoie aucun, et
            # une garde qui les compterait comme un geste serait trompee).
            return []
        buttons = tuple(1 if p else 0 for p in self.pressed)
        return [self.ev(self.pg.MOUSEMOTION, pos=self.pos, rel=(self.pos[0] - old[0], self.pos[1] - old[1]), buttons=buttons)]

    def hover(self, x, y):
        # La main va vers le point en quelques images, puis s'y pose.
        x0, y0 = self.pos
        for k in range(1, 7):
            yield self.move(x0 + (x - x0) * k / 6, y0 + (y - y0) * k / 6)
        yield from self.idle(30)

    def click(self, x, y, button=1, times=1):
        yield from self.hover(x, y)
        for t in range(times):
            self.pressed[button - 1] = True
            yield [self.ev(self.pg.MOUSEBUTTONDOWN, pos=self.pos, button=button)]
            yield from self.idle(self.rng.randint(3, 6))
            self.pressed[button - 1] = False
            yield [self.ev(self.pg.MOUSEBUTTONUP, pos=self.pos, button=button)]
            yield from self.idle(4 if t + 1 < times else 20)

    def drag(self, x1, y1, x2, y2, button=3, pace="normal"):
        yield from self.hover(x1, y1)
        self.pressed[button - 1] = True
        yield [self.ev(self.pg.MOUSEBUTTONDOWN, pos=self.pos, button=button)]
        step = {"lent": 5.0, "normal": 11.0, "vite": 24.0}[pace]
        dist = math.hypot(x2 - x1, y2 - y1)
        n = max(2, int(dist / step))
        k, rng = 0, self.rng
        while k < n:
            if rng.random() < 0.12:
                yield from self.idle(rng.randint(1, 6))
            k = min(n, k + (1 if rng.random() < 0.8 else 2))
            f = k / n
            yield self.move(x1 + (x2 - x1) * f + rng.uniform(-1, 1), y1 + (y2 - y1) * f + rng.uniform(-1, 1))
        yield self.move(x2, y2)
        yield from self.idle(3)
        self.pressed[button - 1] = False
        yield [self.ev(self.pg.MOUSEBUTTONUP, pos=self.pos, button=button)]
        yield from self.idle(20)

    def wheel(self, x, y, n):
        yield from self.hover(x, y)
        way = 1 if n > 0 else -1
        for _ in range(abs(n)):
            yield [self.ev(self.pg.MOUSEWHEEL, x=0, y=way, flipped=False, precise_x=0.0, precise_y=float(way), touch=False, which=0)]
            yield from self.idle(self.rng.randint(2, 5))
        yield from self.idle(30)

    def keycode(self, name):
        pg = self.pg
        low = name.lower()
        if low in KEY_NAMES:
            return getattr(pg, KEY_NAMES[low])
        if len(low) == 1 and (low.isalnum()):
            return getattr(pg, f"K_{low}")
        return pg.key.key_code(name)

    def key(self, name, hold=2):
        code = self.keycode(name)
        uni = name if len(name) == 1 else ""
        yield [self.ev(self.pg.KEYDOWN, key=code, mod=self.mods, unicode=uni, scancode=0)]
        yield from self.idle(max(1, hold))
        yield [self.ev(self.pg.KEYUP, key=code, mod=self.mods, unicode=uni, scancode=0)]
        yield from self.idle(20)

    def write(self, text):
        # UN VRAI CLAVIER ENVOIE LES DEUX (2026-12-25) : la touche, et la
        # lettre. Le texte seul ne s'ecrivait pas dans les champs du jeu (ils
        # lisent la touche), et ne montrait pas un raccourci qui se declenche.
        for ch in text:
            try:
                code = self.pg.key.key_code(ch.lower())
            except ValueError:
                code = 0
            yield [self.ev(self.pg.KEYDOWN, key=code, mod=self.mods, unicode=ch, scancode=0), self.ev(self.pg.TEXTINPUT, text=ch)]
            yield [self.ev(self.pg.KEYUP, key=code, mod=self.mods, unicode=ch, scancode=0)]
            yield from self.idle(1)
        yield from self.idle(10)

    def parse(self, order: str):
        words = order.split()
        if not words:
            raise ValueError("ordre vide")
        verb, args = words[0].lower(), words[1:]
        num = lambda i: float(args[i])  # noqa: E731
        if verb == "clic":
            return self.click(num(0), num(1))
        if verb in ("clic-droit", "clicdroit"):
            return self.click(num(0), num(1), button=3)
        if verb == "double":
            return self.click(num(0), num(1), times=2)
        if verb == "survoler":
            return self.hover(num(0), num(1))
        if verb == "glisser":
            rest = [a.lower() for a in args[4:]]
            button = 1 if "gauche" in rest else 2 if "milieu" in rest else 3
            pace = "lent" if "lent" in rest else "vite" if "vite" in rest else "normal"
            return self.drag(num(0), num(1), num(2), num(3), button, pace)
        if verb == "molette":
            return self.wheel(num(0), num(1), int(num(2)))
        if verb == "touche":
            hold = int(args[2]) if len(args) >= 3 and args[1].lower() == "tenir" else 2
            self.keycode(args[0])  # une touche inconnue : l'ordre est refuse, le jeu continue
            return self.key(args[0], hold)
        if verb in ("tenir", "lacher"):
            mod = {"alt": self.pg.KMOD_LALT, "maj": self.pg.KMOD_LSHIFT, "ctrl": self.pg.KMOD_LCTRL}[args[0].lower()]
            self.mods = self.mods | mod if verb == "tenir" else self.mods & ~mod
            return self.idle(10)
        if verb == "ecrire":
            return self.write(order.split(None, 1)[1] if len(words) > 1 else "")
        if verb == "attendre":
            return self.wait(num(0))
        if verb == "image":
            return self.idle(2)
        if verb == "quitter":
            self.quit = True
            return self.idle(1)
        raise ValueError(f"verbe inconnu : {verb}")

    # -- la file d'ordres
    def poll(self):
        if self.current is not None or not self.queue.exists():
            return
        lines = self.queue.read_text(encoding="utf-8").splitlines()
        if len(lines) <= self.next_n:
            return
        item = json.loads(lines[self.next_n])
        self.next_n += 1
        gap = time.perf_counter() - self.last_order
        self.last_order = time.perf_counter()
        self.before = None
        if gap > ENTRE_S and self.pg.display.get_surface() is not None:
            # L'ecran tel qu'il est AVANT ce geste (le jeu a tourne pendant
            # que le testeur reflechissait).
            img = self.images / f"{item['n']:04d}-avant.png"
            self.pg.image.save(self.pg.display.get_surface(), str(img))
            self.before = (str(img), gap)
        try:
            gen, err = self.parse(item["ordre"]), None
        except (ValueError, IndexError, KeyError, AttributeError) as e:
            gen, err = self.idle(1), str(e)
        self.current = [item["n"], item["ordre"], gen, time.perf_counter(), [], err]
        self.loads, self.load_ms, self.loaded = [], 0.0, False

    def finish(self):
        n, order, _gen, t0, periods, err = self.current
        surf = self.pg.display.get_surface().copy()
        # La souris, dessinee sur l'image (pas dans le jeu).
        x, y = self.pos
        self.pg.draw.polygon(surf, (255, 255, 255), [(x, y), (x, y + 16), (x + 4, y + 12), (x + 11, y + 12)])
        self.pg.draw.polygon(surf, (0, 0, 0), [(x, y), (x, y + 16), (x + 4, y + 12), (x + 11, y + 12)], 1)
        img = self.images / f"{n:04d}.png"
        self.pg.image.save(surf, str(img))
        periods = periods[1:] or [0.0]
        covered = ""
        if self.renderer is not None and self.watch.rects:
            covered = carte_couverte.words(carte_couverte.measure(self.renderer, self.watch.rects))
        res = {
            "n": n, "ordre": order, "image": str(img), "images": len(periods),
            "duree_s": time.perf_counter() - t0, "moyenne_ms": sum(periods) / len(periods),
            "pire_ms": max(periods), "figees": sum(1 for p in periods if p > FROZEN_MS), "erreur": err,
            "chargements": list(self.loads), "chargement_ms": self.load_ms,
            "couvert": covered,
            "avant": self.before[0] if self.before else None, "entre_s": self.before[1] if self.before else 0.0,
        }
        tmp = self.results / f"{n:04d}.tmp"
        tmp.write_text(json.dumps(res, ensure_ascii=False), encoding="utf-8")
        tmp.replace(self.results / f"{n:04d}.json")
        self.current = None
        self.last_order = time.perf_counter()

    def events(self):
        """pygame.event.get : une fois par image, les evenements de l'ordre en cours."""
        if self.given == self.ticks:
            return []
        self.given = self.ticks
        self.poll()
        if self.current is None:
            if time.perf_counter() - self.last_order > IDLE_QUIT_S:
                self.quit = True
            return [self.ev(self.pg.QUIT)] if self.quit else []
        try:
            return next(self.current[2])
        except StopIteration:
            self.finish()
            return []

    def tick(self, real_tick, fps=60):
        self.ticks += 1
        ms = real_tick(fps)
        now = time.perf_counter()
        if self.current is not None:
            period = (now - self.last_tick) * 1000.0
            if self.loaded:
                self.load_ms += period
            else:
                self.current[4].append(period)
        self.loaded = self.shown
        self.last_tick = now
        return ms

    def flipped(self):
        """Une image du jeu est montree : l'ecran de chargement s'en va."""
        self.shown = False

    def loading(self, text: str):
        """Un ecran de chargement vient d'etre montre (app._loading) : son
        texte, et son image a cote de celle de l'ordre."""
        self.shown = True
        if self.current is None:
            return
        self.loaded = True
        k = len(self.loads)
        self.loads.append(text)
        self.pg.image.save(self.pg.display.get_surface(), str(self.images / f"{self.current[0]:04d}-chargement-{k}.png"))


class _Clock:
    """pygame.time.Clock, dont le pilote compte les images. Elle se dit en
    temps vrai : le jeu la cadence (cadence.py) comme la sienne."""

    real_time = True

    def __init__(self, pilot) -> None:
        self.real = _Clock.Real()
        self.pilot = pilot

    def tick(self, fps=0):
        return self.pilot.tick(self.real.tick, fps)

    def __getattr__(self, name):
        return getattr(self.real, name)


def serve(folder: Path, game: Path | None, w: int, h: int, window: bool, args=()) -> int:
    folder.mkdir(parents=True, exist_ok=True)
    for old in ("ordres.jsonl", "erreur.txt"):
        (folder / old).unlink(missing_ok=True)
    shutil.rmtree(folder / "resultats", ignore_errors=True)
    shutil.rmtree(folder / "images", ignore_errors=True)
    saves = folder / "appdata" / "Kora" / "saves"
    saves.mkdir(parents=True, exist_ok=True)
    if game is not None:
        # SA PARTIE N'EST JAMAIS TOUCHEE : une copie, la plus recente du dossier de l'essai.
        shutil.copyfile(game, saves / game.name)
        os.utime(saves / game.name, None)
    os.environ["APPDATA"] = str(folder / "appdata")
    if not window:
        os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    sys.path.insert(0, str(ROOT))
    # Sans fenetre, Windows bridait le jeu par moments (moteur.full_speed) :
    # le testeur mesure le jeu au premier plan, celui du joueur.
    sys.path.insert(0, str(HERE))
    import moteur

    moteur.full_speed()
    import pygame
    from src.kora import app, persist

    from src.kora import render

    persist.default_save_path = lambda: saves / "kora.json"
    pilot = Pilot(folder, w, h)
    pilot.watch = carte_couverte.Watch().install()
    real_draw = render.Renderer.draw

    def draw(renderer, *a, **k):
        pilot.renderer = renderer
        return real_draw(renderer, *a, **k)

    render.Renderer.draw = draw
    _Clock.Real = pygame.time.Clock
    pygame.time.Clock = lambda: _Clock(pilot)
    pygame.event.get = lambda *a, **k: pilot.events()
    pygame.event.pump = lambda *a, **k: None
    pygame.mouse.get_pos = lambda: pilot.pos
    pygame.mouse.get_pressed = lambda num_buttons=3: tuple(pilot.pressed)
    pygame.key.get_mods = lambda: pilot.mods
    real_set_mode = pygame.display.set_mode

    def set_mode(size=(0, 0), flags=0, *a, **k):
        # La fenetre a la taille de son ecran (le jeu l'ouvre en 1280x720).
        return real_set_mode((w, h), flags, *a, **k)

    pygame.display.set_mode = set_mode
    real_loading = app._loading

    def loading(renderer, text, part=None):
        real_loading(renderer, text, part)
        pilot.loading(text)

    app._loading = loading
    real_flip = pygame.display.flip

    def flip(*a, **k):
        pilot.flipped()
        return real_flip(*a, **k)

    pygame.display.flip = flip
    (folder / "en_marche").write_text(str(os.getpid()), encoding="utf-8")
    try:
        app.run(args)
    except SystemExit:
        pass
    except Exception:
        (folder / "erreur.txt").write_text(traceback.format_exc(), encoding="utf-8")
        if pilot.current is not None:
            pilot.current[5] = "LE JEU A PLANTE (voir erreur.txt)"
            try:
                pilot.finish()
            except Exception:
                pass
        return 1
    finally:
        (folder / "en_marche").unlink(missing_ok=True)
    return 0


def main(argv) -> int:
    if len(argv) < 2 or argv[0] not in ("lancer", "envoyer"):
        print(__doc__)
        return 2
    folder = Path(argv[1])
    if argv[0] == "envoyer":
        return send(folder, argv[2:])
    rest = argv[2:]
    size, window, game, args = "1536x864", False, None, []
    i = 0
    while i < len(rest):
        if rest[i] == "--taille":
            size, i = rest[i + 1], i + 2
        elif rest[i] == "--fenetre":
            window, i = True, i + 1
        elif rest[i].startswith("--debug"):
            args, i = args + [rest[i]], i + 1
        else:
            game, i = Path(rest[i]), i + 1
    w, h = (int(v) for v in size.lower().split("x"))
    return serve(folder, game, w, h, window, args)


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
