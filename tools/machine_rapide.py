"""Une machine plus rapide pour les essais : ce qu'ils attendent en temps reel se voit.

La machine de GitHub (release.yml) fait tourner la suite plus vite que la
notre ; le 2026-12-13, deux essais y ont echoue (la 0.36.0 n'a pas ete
publiee) : l'un laissait tourner le temps du jeu pendant une attente, l'autre
comptait qu'une fenetre fermee 30 images le restait plus de 0,25 s. Ce
greffon de pytest fait lire au moteur (sim.time.perf_counter : combien de
semaines une image calcule) et aux fenetres (fenetres._now) une horloge qui
avance RAPIDE fois moins vite (20 par defaut) : la meme chose qu'une machine
20 fois plus rapide. Un essai qui passe ici et ici seulement (ou l'inverse)
depend de la vitesse de la machine : le corriger (une horloge du test, pas
une attente).

    PYTHONPATH=tools .venv/Scripts/python.exe -m pytest -q -p machine_rapide tests/...
    (RAPIDE=50 pour plus vite encore)
"""
import os
import time as _time

import pytest

RAPIDE = float(os.environ.get("RAPIDE", "20"))


class _FastTime:
    """Le module time, dont perf_counter avance RAPIDE fois moins vite."""

    def __init__(self):
        self._t0 = _time.perf_counter()

    def perf_counter(self):
        return self._t0 + (_time.perf_counter() - self._t0) / RAPIDE

    def __getattr__(self, name):
        return getattr(_time, name)


@pytest.fixture(autouse=True)
def _machine_rapide(monkeypatch):
    import pygame

    from src.kora import fenetres, sim

    monkeypatch.setattr(sim, "time", _FastTime())
    real = pygame.time.get_ticks
    t0 = real()
    monkeypatch.setattr(fenetres, "_now", lambda: (t0 + (real() - t0) / RAPIDE) / 1000.0)
    yield
