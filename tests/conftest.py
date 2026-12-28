import json
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

# Les tests du multijoueur n'ecoutent que sur la machine (pas de fenetre du
# pare-feu Windows) : net.BIND.
os.environ.setdefault("KORA_BIND", "127.0.0.1")
# La musique de guerre (music.py) ne sort jamais des haut-parleurs pendant
# les tests.
os.environ["SDL_AUDIODRIVER"] = "dummy"
# AUCUN ESSAI N'OUVRE DE FENETRE : pytest lance seul (sans tools/essais.py) en
# montrait de noires, "pygame window", a celui qui travaille sur le meme PC
# (2026-12-28). Pose avant tout import de pygame.
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
# LA PLANETE PAR LA CARTE GRAPHIQUE (globe_gpu, 2026-12-03) : la suite teste
# le dessin par le processeur, le secours des machines sans OpenGL 3.3 (et
# du serveur de tests de GitHub) ; test_carte_graphique.py teste la carte
# graphique elle-meme (son propre contexte).
os.environ.setdefault("KORA_GPU", "0")
# LE STYLE REALISTE (reel, 2026-12-22) : la suite compare la carte graphique
# au processeur, qui ne connait que le style d'avant ; test_reel.py essaie le
# style realiste.
os.environ.setdefault("KORA_STYLE", "ancien")


import pytest


@pytest.fixture(autouse=True)
def _fresh_theme():
    """Les polices et surfaces de la charte ne survivent pas a un pygame.quit
    (certains tests en font) : chaque test repart de zero."""
    from src.kora import theme

    theme.reset()
    yield


@pytest.fixture(autouse=True)
def _nothing_frozen_survives():
    """LA MEMOIRE DE LA SUITE (2026-12-11 : une suite en un seul processus
    montait a 15 Go et faisait tomber la machine). Une partie qui joue une
    seconde met a part ce qui a dure (partie.Play._settle_gc : gc.freeze) ;
    le jeu le rend en chargeant la partie suivante (app._settle_memory), pas
    un essai, qui bati sa partie lui-meme : chaque partie d'essai restait a
    part, jamais ramassee (le Renderer et ses fenetres font un cycle). Apres
    chaque essai, ce qui a ete mis a part est rendu au ramasse-miettes."""
    yield
    import gc

    if gc.get_freeze_count():
        gc.unfreeze()
        gc.collect()


@pytest.fixture(autouse=True)
def _mouse_in_the_corner():
    """LA SOURIS AU COIN au depart de chaque essai (2026-12-12, tour 8
    quater). La position de la souris est celle de SDL, pas d'un essai : un
    essai la laissait sur le « Suivant » qu'il venait de cliquer, et le
    suivant ouvrait sa fiche du tutoriel juste dessous ; la regle de la souris
    immobile (fenetres.hold_still : rien ne se prend sous une souris qui n'a
    pas bouge) refusait alors son clic, et l'essai echouait selon l'ordre de
    la suite. Chaque essai part de la ou part une partie neuve : le coin."""
    import pygame

    if pygame.display.get_init() and pygame.display.get_surface() is not None:
        pygame.mouse.set_pos((0, 0))
    yield


@pytest.fixture(autouse=True)
def _whole_tree():
    """L'arbre complet au depart de chaque test (une partie dessinee cache
    les savoirs que son sort a ecartes : layout.set_tree_hidden)."""
    from src.kora import layout

    layout.set_tree_hidden(frozenset())
    yield


@pytest.fixture(autouse=True)
def _own_settings(tmp_path, monkeypatch):
    """Les reglages (reglages.json) : jamais ceux du joueur (persist.prefs_path
    lisait son dossier). Vides : ceux d'une partie neuve, ou rien n'arrete le
    temps a la place du joueur (partie.PAUSE_DEFAULT, 2026-12-20). Un essai
    des arrets les demande (tests/test_pause_et_saison.py, _prefs)."""
    from src.kora import persist

    # A part (un sous-dossier) : jamais parmi les sauvegardes d'un essai.
    path = tmp_path / "reglages_essai" / "reglages.json"
    path.parent.mkdir()
    path.write_text(json.dumps({}), encoding="utf-8")
    monkeypatch.setattr(persist, "prefs_path", lambda: path)
    yield


# --- LA PLANETE SIMPLE (2026-12-25) ------------------------------------------------
# Quatre secondes sur cinq de la suite repeignaient la planete entiere par le
# processeur, pour des essais qui jugent un bouton, une fiche ou le temps. Un
# fichier qui porte `pytestmark = pytest.mark.planete_simple` recoit, par la
# porte de la carte graphique (Renderer._gpu_globe), un disque d'une seule
# couleur ; le reste de l'image (jetons, chemins, noms, panneaux) est le vrai.
# Un essai qui juge la carte elle-meme (ses pixels, ce qu'elle montre du pays,
# sa facon de se peindre) porte `vraie_planete` ; un fichier sans marque a
# toujours la vraie planete.
#   KORA_PLANETE=vraie : la vraie planete partout (GitHub Actions) ;
#   KORA_PLANETE=bruit : du hasard, neuf a chaque image ; KORA_PLANETE=noir :
#   rien, le noir.
# AVANT DE MARQUER UN FICHIER, le lancer des quatre facons (le disque, le bruit,
# le noir, la vraie). Un essai qui compte sur la carte echoue avec le disque
# (« la carte change »), avec le bruit (« la carte ne change pas ») ou dans le
# noir (« il y a quelque chose ici ») : il porte vraie_planete.
class PlaneteSimple:
    """Ce que Renderer._paint_gpu demande a la carte graphique."""

    mail_at = None
    COLOR = (96, 112, 72)
    grain = None

    def __init__(self, kind: str = "simple") -> None:
        self.kind, self.noise, self.beats = kind, kind == "bruit", 0

    def beat(self) -> int:
        # Le bruit : une image neuve a chaque fois ; le disque ne bouge pas.
        self.beats += self.noise
        return self.beats

    def prepare(self, planet, size) -> None:
        pass

    def draw(self, layer, planet, yaw, pitch, roll, cx, cy, focal, dist, top, later=False) -> None:
        import pygame

        if self.kind == "noir":
            layer.fill((0, 0, 0))
            return
        layer.fill((14, 11, 9))
        limb = focal / max(1e-6, dist * dist - 1.0) ** 0.5
        pygame.draw.circle(layer, self.COLOR, (int(cx), int(cy)), int(min(limb, 6000)))
        if self.noise:
            # Une grande image de hasard, prise a un autre endroit a chaque fois.
            w, h = layer.get_size()
            if self.grain is None or self.grain.get_width() < w + 512 or self.grain.get_height() < h + 512:
                import numpy as np

                dots = np.random.default_rng(1).integers(0, 256, (w + 512, h + 512, 3), dtype=np.uint8)
                PlaneteSimple.grain = pygame.surfarray.make_surface(dots)
            layer.blit(self.grain, (0, 0), (self.beats * 193 % 512, self.beats * 317 % 512, w, h))


@pytest.fixture(autouse=True)
def _planete_simple(request, monkeypatch):
    kind = os.environ.get("KORA_PLANETE", "simple")
    node = request.node
    if kind != "vraie" and node.get_closest_marker("planete_simple") and not node.get_closest_marker("vraie_planete"):
        from src.kora.render import Renderer

        simple = PlaneteSimple(kind)
        monkeypatch.setattr(Renderer, "_gpu_globe", lambda self: simple)
    yield
