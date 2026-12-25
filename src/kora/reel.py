"""LE STYLE REALISTE DE LA CARTE (2026-12-22) : le choix du style et le relief
cuit d'une planete.

Sa demande : « un style plus realiste pour simuler un vrai monde ». on() :
le style est-il allume (KORA_STYLE=reel, par defaut ; KORA_STYLE=ancien garde
la carte d'avant). Le style ne change RIEN au jeu, seulement au dessin.

relief_of : la hauteur fine d'une planete (data/planetes/<id>.relief, cuite
par tools/cuire_relief.py : l'erosion), l'eau qui passe, les fonds marins, la
temperature et l'humidite. pack_relief l'ecrit : la hauteur = une base lisse
(un point toutes les BASE_STEP cases fines) + un ecart en racine carree dans
un JPEG gris (deux millions d'octets au plus par planete). Une carte sans
relief cuit (un petit monde d'essai) en recoit un, deduit de ses sols
(guessed). Lu par reel_gl (la carte graphique) seulement.
"""

from __future__ import annotations

import io
import math
import os
from pathlib import Path

import numpy as np
import pygame

from src.kora import globe, planets, reel_eau
from src.kora.globe_draw import TERRAIN_CODE
from src.kora.types import Terrain

# Combien de points du relief par case (dans chaque sens).
FINE = 4
# La base lisse : un point toutes les tant de cases FINES ; son pas de hauteur.
BASE_STEP = 8
BASE_SCALE = 4000.0
# L'ecart a la base : la plus grande valeur qu'on garde (en cases). Plus elle
# est grande, plus le pas est gros et le fichier petit : la cuisson prend la
# premiere qui tient dans FILE_MOST octets.
GAP_MOST = (5.0, 5.8, 6.7, 7.8, 9.0, 10.5)
FILE_MOST = 1_980_000
# L'eau qui passe (log2, en cases) : le pas, a deux points par case.
FLOW_SCALE = 20.0
# Le climat et les fonds marins : un point toutes les deux cases.
CLIMATE_STEP = 2


# Dans reglages.json : l'eau et les nuages bougent-ils (oui par defaut).
MOVES_PREF = "monde_bouge"
_STATE = {"moves": True, "refused": False}


def on() -> bool:
    """Le style realiste est-il allume ? (Une carte graphique trop lente le
    refuse, a la mesure du demarrage : reel_gl.Realistic.prepare.)"""
    return not _STATE["refused"] and wanted()


def wanted() -> bool:
    """Le style demande (KORA_STYLE), sans regarder la carte graphique."""
    return os.environ.get("KORA_STYLE", "reel").strip().lower() != "ancien"


def refuse(yes: bool = True) -> None:
    """La carte graphique est trop lente : la carte d'avant, jusqu'a la
    prochaine mesure (la prochaine partie ouverte)."""
    _STATE["refused"] = bool(yes)


def moves() -> bool:
    """L'eau et les nuages de l'inconnu bougent-ils (le reglage du joueur) ?"""
    return _STATE["moves"]


def set_moves(yes: bool) -> None:
    _STATE["moves"] = bool(yes)


def _jpeg(a: np.ndarray) -> np.ndarray:
    surf = pygame.Surface((a.shape[1], a.shape[0]), 0, 24)
    pygame.surfarray.blit_array(surf, np.repeat(a.swapaxes(0, 1)[..., None], 3, axis=2))
    out = io.BytesIO()
    pygame.image.save(surf, out, "relief.jpg")
    return np.frombuffer(out.getvalue(), dtype=np.uint8)


def _unjpeg(data: np.ndarray) -> np.ndarray:
    surf = pygame.image.load(io.BytesIO(data.tobytes()), "relief.jpg")
    w, h = surf.get_size()
    step = surf.get_bytesize()
    raw = np.frombuffer(surf.get_buffer().raw, dtype=np.uint8).reshape(h, surf.get_pitch())
    return np.ascontiguousarray(raw[:, : w * step : step])


def _mean(a: np.ndarray, k: int) -> np.ndarray:
    h, w = a.shape
    return a.reshape(h // k, k, w // k, k).mean(axis=(1, 3))


def _spread(b: np.ndarray, k: int) -> np.ndarray:
    """La base agrandie k fois, en ligne droite entre ses points (la carte
    graphique fait la meme chose : GL_LINEAR, tour du monde en largeur)."""
    h, w = b.shape
    y = (np.arange(h * k) + 0.5) / k - 0.5
    x = (np.arange(w * k) + 0.5) / k - 0.5
    y0, x0 = np.floor(y).astype(np.int64), np.floor(x).astype(np.int64)
    fy, fx = (y - y0)[:, None].astype(np.float32), (x - x0)[None].astype(np.float32)
    top, low = b[np.clip(y0, 0, h - 1)], b[np.clip(y0 + 1, 0, h - 1)]
    a, c = x0 % w, (x0 + 1) % w
    return (top[:, a] * (1 - fx) + top[:, c] * fx) * (1 - fy) + (low[:, a] * (1 - fx) + low[:, c] * fx) * fy


def pack_relief(path: Path, planet, high: np.ndarray, flow: np.ndarray, raw: dict) -> int:
    """Ecrit le relief cuit ; rend sa taille en octets."""
    fine = high.shape[1] // planet.width
    ice = np.repeat(np.repeat(planet.terr == TERRAIN_CODE[Terrain.GLACE], fine, axis=0), fine, axis=1)
    base = np.clip(np.rint(_mean(high, BASE_STEP) * BASE_SCALE), 0, 65535).astype(np.uint16)
    gap = high - _spread(base.astype(np.float32) / np.float32(BASE_SCALE), BASE_STEP)
    gap = np.where(ice, gap * 0.25, gap)
    water = np.clip(np.log2(np.maximum(flow, 1e-6)) * FLOW_SCALE, 0, 255).astype(np.uint8)
    water[ice] = 0
    h, w = water.shape
    water = water.reshape(h // 2, 2, w // 2, 2).max(axis=(1, 3))
    k = CLIMATE_STEP
    byte = lambda a: np.clip(np.rint(a * 255.0), 0, 255).astype(np.uint8)  # noqa: E731
    rest = dict(
        fine=np.int64(fine), base=base, flow=_jpeg(water),
        depth=byte(_mean(np.sqrt(np.clip(-raw["elev"], 0.0, 1.0)), k)), temp=byte(_mean(np.clip(raw["temp"], 0.0, 1.2) / 1.2, k)),
        wet=byte(_mean(np.sqrt(np.clip(raw["wet"], 0.0, 4.0) / 4.0), k)),
    )
    for most in GAP_MOST:
        root = np.sign(gap) * np.sqrt(np.clip(np.abs(gap) / most, 0.0, 1.0))
        out = io.BytesIO()
        np.savez_compressed(out, most=np.float32(most), gap=_jpeg(np.clip(np.rint(127.5 + 127.0 * root), 0, 255).astype(np.uint8)), **rest)
        if out.tell() <= FILE_MOST:
            break
    path.write_bytes(out.getvalue())
    return out.tell()


def relief_of(planet) -> dict:
    """Le relief d'une planete : "base", "gap", "flow", "depth", "temp",
    "wet" (des octets ou des entiers, tels que la carte graphique les lit) et
    "fine" (points par case)."""
    pid = getattr(planet.world, "planet", None)
    if pid:
        for root in planets._roots():
            path = root / "planetes" / f"{pid}.relief"
            if not path.exists():
                continue
            try:
                with np.load(io.BytesIO(path.read_bytes())) as z:
                    out = {k: z[k] for k in z.files}
                out["gap"], out["flow"] = _unjpeg(out["gap"]), _unjpeg(out["flow"])
                out["fine"], out["most"] = int(out["fine"]), float(out.get("most", 6.2))
            except (OSError, ValueError, KeyError):
                break
            if out["gap"].shape == (planet.height * out["fine"], planet.width * out["fine"]):
                return out
            break
    return guessed(planet)


def guessed(planet) -> dict:
    """Un relief deduit des sols, sans erosion : un monde qui n'a pas le sien
    (les petits mondes des essais)."""
    h, w = planet.height, planet.width
    code = planet.terr
    lift = np.full(len(TERRAIN_CODE), 0.12, dtype=np.float32)
    for t, v in {Terrain.EAU: 0.0, Terrain.VALLEE: 0.05, Terrain.MARAIS: 0.02, Terrain.COLLINE: 0.5, Terrain.MONTAGNE: 1.2, Terrain.SOMMET: 1.8}.items():
        lift[TERRAIN_CODE[t]] = v
    high = lift[code]
    rnd = np.random.default_rng(7).random((h, w), dtype=np.float32)
    high = high * (0.5 + rnd)
    alat = np.abs(np.linspace(1.0, -1.0, h, dtype=np.float32))[:, None] * np.ones((1, w), dtype=np.float32)
    wet = np.full(len(TERRAIN_CODE), 1.0, dtype=np.float32)
    for t, v in {Terrain.DESERT: 0.1, Terrain.STEPPE: 0.45, Terrain.FORET: 1.6, Terrain.JUNGLE: 2.4, Terrain.MARAIS: 1.8}.items():
        wet[TERRAIN_CODE[t]] = v
    byte = lambda a: np.clip(np.rint(a * 255.0), 0, 255).astype(np.uint8)  # noqa: E731
    return {
        "fine": 1, "most": GAP_MOST[0], "base": np.clip(high * BASE_SCALE, 0, 65535).astype(np.uint16), "gap": np.full((h, w), 127, dtype=np.uint8),
        "flow": np.zeros((h, w), dtype=np.uint8), "depth": np.full((h, w), 140, dtype=np.uint8),
        "temp": byte(np.clip(1.0 - alat ** 1.35, 0.0, 1.2) / 1.2), "wet": byte(np.sqrt(wet[code] / 4.0)),
    }


def ribbons(planet) -> np.ndarray:
    """Les rivieres pour la carte graphique, un petit trait par ligne : ses
    deux bouts sur la sphere, les demi-largeurs a ces deux bouts, la direction du
    cours, combien il arrete (reel_eau.river_lines : hold), sa taille."""
    w, h = planet.width, planet.height
    if not planet.world.rivers:
        return np.zeros((0, 11), dtype=np.float32)
    grid = np.frombuffer(planet.world.rivers, dtype=np.uint8).reshape(h, w)
    lines = reel_eau.river_lines(reel_eau.to_the_sea(grid, planet._shape_codes()[0] > 0.5))
    x, y = lines["x"].astype(np.float64), lines["y"].astype(np.float64)
    n, m = x.shape
    # Le terrain est deforme (globe.warp) : le point du globe dont la lecture
    # tombe sur (x, y).
    xf, yf = x.copy(), y.copy()
    for _ in range(4):
        dx, dy = globe.warp(xf, yf, w, np.sin, np.sqrt, np.minimum)
        xf, yf = x - dx, y - dy

    def ball(cx, cy):
        lon = (cx + 0.5) * (2.0 * math.pi / w) - math.pi
        lat = math.pi / 2.0 - cy * (math.pi / max(1, h - 1))
        cl = np.cos(lat)
        return np.stack([cl * np.sin(lon), np.sin(lat), cl * np.cos(lon)], axis=-1)

    p = ball(xf, yf)
    seg = np.empty((n, m - 1, 11), dtype=np.float32)
    seg[..., 0:3], seg[..., 3:6] = p[:, :-1], p[:, 1:]
    seg[..., 6], seg[..., 7] = lines["half"][:, :-1], lines["half"][:, 1:]
    seg[..., 8], seg[..., 9] = lines["turn"][:, :-1], lines["hold"][:, 1:]
    seg[..., 10] = lines["size"][:, None]
    return seg.reshape(-1, 11)
