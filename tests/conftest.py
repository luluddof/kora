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
# LA PLANETE PAR LA CARTE GRAPHIQUE (globe_gpu, 2026-12-03) : la suite teste
# le dessin par le processeur, le secours des machines sans OpenGL 3.3 (et
# du serveur de tests de GitHub) ; test_carte_graphique.py teste la carte
# graphique elle-meme (son propre contexte).
os.environ.setdefault("KORA_GPU", "0")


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
    lisait son dossier) ; et le temps ne s'arrete pas de lui-meme (la pause a
    l'arrivee d'une carte ou d'une famine, 2026-12-08) : les essais qui font
    passer des semaines les attendent toutes. tests/test_pause_et_saison.py
    remet les pauses (oui par defaut, comme dans le jeu)."""
    from src.kora import persist

    # A part (un sous-dossier) : jamais parmi les sauvegardes d'un essai.
    path = tmp_path / "reglages_essai" / "reglages.json"
    path.parent.mkdir()
    # Un grand ecran qui cache la carte (l'arbre, les decisions : partie.
    # SCREEN_WORDS, 2026-12-11) n'arrete pas non plus le temps des essais.
    # Ni un savoir fini (partie.PAUSE_PREFS « recherche », 2026-12-12).
    prefs = {"pause_decision": False, "pause_famine": False, "pause_ecran": False, "pause_recherche": False}
    path.write_text(json.dumps(prefs), encoding="utf-8")
    monkeypatch.setattr(persist, "prefs_path", lambda: path)
    yield
