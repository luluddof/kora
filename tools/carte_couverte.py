"""LA CARTE COUVERTE : combien de la carte l'interface cache (2026-12-20).

Pourquoi : le joueur (« on dirait un site couvert de pub tellement c'est
surchargé »). Huit tours avaient chacun ajoute un rappel ; personne ne
comptait ce que leur somme cachait. Cet outil le compte : les rectangles
DESSINES sur l'ecran pendant une image (theme.panel, theme.button, les
nouvelles, ce que le Renderer declare couvrir), additionnes SANS compter
deux fois ce qui se recouvre, rapportes a la carte (l'ecran moins la barre
du haut). Deux nombres : tout, et tout SANS la fiche de la bande.

La cible du chantier « un ecran leger » : au repos, une bande choisie, a
1536 x 864, 12 % au plus avec la fiche, 7 % sans elle (tests/
test_ecran_leger.py le garde).

usage :
  python tools/carte_couverte.py PARTIE.json [--taille 1536x864] [--image FICHIER.png]
(la partie est lue, jamais ecrite ; les reglages du joueur ne sont pas lus.)
tools/partie_pilotee.py dit ces deux nombres apres chaque ordre.
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent


def union_area(rects, clip) -> int:
    """L'aire couverte par ces rectangles (x, y, w, h) dans clip, chaque pixel
    compte une fois."""
    cx, cy, cw, ch = clip
    boxes = []
    for r in rects:
        x0, y0 = max(cx, int(r[0])), max(cy, int(r[1]))
        x1, y1 = min(cx + cw, int(r[0] + r[2])), min(cy + ch, int(r[1] + r[3]))
        if x1 > x0 and y1 > y0:
            boxes.append((x0, y0, x1, y1))
    ys = sorted({b[1] for b in boxes} | {b[3] for b in boxes})
    area = 0
    for top, bottom in zip(ys, ys[1:]):
        spans = sorted((b[0], b[2]) for b in boxes if b[1] <= top and b[3] >= bottom)
        end, wide = None, 0
        for x0, x1 in spans:
            if end is None or x0 > end:
                wide, end = wide + x1 - x0, x1
            elif x1 > end:
                wide, end = wide + x1 - end, x1
        area += wide * (bottom - top)
    return area


class Watch:
    """Note ce que chaque image dessine (Renderer.draw) : les rectangles
    poses sur l'ecran. Pose sur theme et sur le Renderer (install), retire
    par remove : le jeu n'en sait rien."""

    def __init__(self) -> None:
        self.rects: list = []
        self._undo: list = []

    def install(self) -> "Watch":
        import pygame

        from src.kora import render, theme

        def noting(real):
            def drawn(surf, rect, *a, **k):
                if surf is pygame.display.get_surface():
                    self.rects.append(tuple(int(v) for v in rect))
                return real(surf, rect, *a, **k)

            return drawn

        def starting(real):
            def draw(*a, **k):
                self.rects = []
                return real(*a, **k)

            return draw

        for owner, name, wrap in ((theme, "panel", noting), (theme, "button", noting), (render.Renderer, "draw", starting)):
            real = getattr(owner, name)
            self._undo.append((owner, name, real))
            setattr(owner, name, wrap(real))
        return self

    def remove(self) -> None:
        for owner, name, real in self._undo:
            setattr(owner, name, real)
        self._undo = []


def parts(renderer, rects) -> dict:
    """{nom: ses rectangles} de la derniere image : la fiche de la bande, la
    colonne de gauche, les nouvelles, les onglets, le bouton des cartes, la
    bulle du sol, et le reste (les bulles, les fenetres)."""
    def box(v):
        return [tuple(v)] if v and len(v) == 4 and v[2] > 0 else []

    r = renderer
    card = (getattr(r, "band_hits", None) or {}).get("box")
    column = box(getattr(r, "goal_box", None))
    column += [tuple(rect) for rect, _a in (getattr(r, "alert_hits", None) or ())]
    column += [tuple(rect) for key, rect in (getattr(r, "event_hits", None) or {}).items() if isinstance(key, int)]
    side = getattr(r, "side_hits", None) or {}
    out = {
        "la fiche": box(card),
        "la colonne": column,
        "les nouvelles": [tuple(t[0]) for t in (getattr(r, "toast_rects", None) or ())],
        "les onglets": [tuple(v) for v in (side.get("tabs") or {}).values()],
        "le bouton des cartes": box((getattr(r, "mode_hits", None) or {}).get("button")),
        "la bulle du sol": box(getattr(r, "hover_rect", None)),
    }
    known = [x for v in out.values() for x in v]

    def inside(a):
        cx, cy = a[0] + a[2] / 2, a[1] + a[3] / 2
        return any(k[0] <= cx <= k[0] + k[2] and k[1] <= cy <= k[1] + k[3] for k in known)

    declared = [tuple(v) for v in r.cover_rects()] if hasattr(r, "cover_rects") else []
    out["le reste"] = [x for x in list(rects) + declared if not inside(x)]
    return out


def measure(renderer, rects) -> dict:
    """{"tout", "hors_fiche" : la part de la carte couverte (de 0 a 1) ;
    "parts" : celle de chaque chose} a la derniere image dessinee."""
    from src.kora.layout import HUD_HEIGHT

    w, h = renderer.screen.get_size()
    clip = (0, HUD_HEIGHT, w, h - HUD_HEIGHT)
    whole = clip[2] * clip[3]
    split = parts(renderer, rects)
    every = [x for v in split.values() for x in v]
    bare = [x for k, v in split.items() if k != "la fiche" for x in v]
    return {
        "tout": union_area(every, clip) / whole,
        "hors_fiche": union_area(bare, clip) / whole,
        "parts": {k: union_area(v, clip) / whole for k, v in split.items()},
    }


def words(got: dict) -> str:
    """Les nombres d'une mesure en une ligne."""
    detail = ", ".join(f"{k} {100 * v:.1f}" for k, v in got["parts"].items() if v > 0.0005)
    return f"carte couverte : {100 * got['tout']:.1f} % ; sans la fiche {100 * got['hors_fiche']:.1f} % ({detail})"


def main(argv) -> int:
    if not argv or argv[0].startswith("--"):
        print(__doc__)
        return 2
    game, size, image = Path(argv[0]), "1536x864", None
    i = 1
    while i < len(argv):
        if argv[i] == "--taille":
            size, i = argv[i + 1], i + 2
        elif argv[i] == "--image":
            image, i = argv[i + 1], i + 2
        else:
            print(f"option inconnue : {argv[i]}")
            return 2
    os.environ["SDL_VIDEODRIVER"] = "dummy"
    os.environ["SDL_AUDIODRIVER"] = "dummy"
    sys.path.insert(0, str(ROOT))
    import tempfile

    import pygame

    from src.kora import app, persist
    from src.kora.partie import Play
    from src.kora.render import Renderer

    persist.default_save_path = lambda: Path(tempfile.gettempdir()) / "kora-carte-couverte" / "kora.json"
    w, h = (int(v) for v in size.lower().split("x"))
    pygame.init()
    watch = Watch().install()
    renderer = Renderer(pygame.display.set_mode((w, h)))
    pygame.mouse.get_pos = lambda: (w // 2, h // 3)
    boot, mode = app._continue_boot(app._Worlds(), w, h, path=game)
    play = Play(renderer, None, boot, map_mode=mode)
    for _ in range(90):
        play.now += 1 / 60
        play._frame(1 / 60)
    print(words(measure(renderer, watch.rects)))
    if image:
        pygame.image.save(renderer.screen, image)
    return 0


if __name__ == "__main__":
    sys.stdout.reconfigure(encoding="utf-8")
    raise SystemExit(main(sys.argv[1:]))
