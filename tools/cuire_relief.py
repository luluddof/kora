"""Cuire LE RELIEF des planetes pour le style realiste : data/planetes/<id>.relief.

    python tools/cuire_relief.py                 # toutes les planetes, et l'ancienne carte
    python tools/cuire_relief.py aurane          # une seule
    python tools/cuire_relief.py aurane --bruts DOSSIER   # garde / relit les hauteurs brutes

Le jeu ne garde ni la hauteur ni le climat d'une planete ; mapgen._generate
(la meme graine) les redonne. Puis L'EROSION, sur la carte graphique
(moderngl), sur une grille quatre fois plus fine que les cases : la terre se
souleve selon son sol (la montagne beaucoup, la vallee presque pas), l'eau
de pluie descend la plus forte pente et creuse selon son debit (la loi de la
puissance d'un cours d'eau : pente x debit^M), jusqu'a l'equilibre : des
cretes, des ravins et des vallees qui se ramifient et TOMBENT TOUS vers les
rivieres du jeu (leurs lignes, reel_eau.river_lines, sont fixees d'avance).
Ce qui est livre (reel.pack_relief) : la hauteur fine, le debit, les fonds
marins, la temperature et l'humidite. Outil de developpement ; le jeu lit.
"""

from __future__ import annotations

import json
import math
import os
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")

import numpy as np  # noqa: E402

from src.kora import mapgen, planets, reel, reel_eau  # noqa: E402
from src.kora.globe_draw import TERRAIN_CODE, Planet  # noqa: E402
from src.kora.types import Terrain  # noqa: E402

T = TERRAIN_CODE
# Le soulevement de chaque sol (la pente, en cases par case, d'un versant qui
# recoit l'eau d'une case) : ce que l'erosion laisse de relief.
LIFT = {
    Terrain.PLAINE: 0.050, Terrain.VALLEE: 0.012, Terrain.STEPPE: 0.060, Terrain.FORET: 0.080,
    Terrain.COLLINE: 0.15, Terrain.MONTAGNE: 0.26, Terrain.SOMMET: 0.36, Terrain.EAU: 0.0,
    Terrain.COTE: 0.05, Terrain.DESERT: 0.055, Terrain.TOUNDRA: 0.065, Terrain.GLACE: 0.05,
    Terrain.MARAIS: 0.006, Terrain.JUNGLE: 0.075, Terrain.SAVANE: 0.045,
}
AREA_POWER = 0.42
TALUS = 2.2
# Le glissement lent des pentes (le sol qui rampe) : il arrondit les collines
# et fixe l'ecart entre deux ravins ; moins fort en montagne (des cretes vives).
SLIDE = (0.12, 0.07)
# Les tours d'erosion a chaque finesse (points par case : tours).
LEVELS = ((1, 800), (2, 1000), (4, 1600))


def raw_fields(pid: str, folder: Path | None) -> dict:
    """La hauteur et le climat d'une planete livree (la meme graine)."""
    if folder is not None and (folder / f"{pid}.npz").exists():
        z = np.load(folder / f"{pid}.npz")
        return {k: z[k] for k in z.files}
    row = planets.info(pid)
    grid, cl = mapgen._generate(row["seed"], mapgen.PLANET_WIDTH, mapgen.PLANET_HEIGHT)
    out = {k: cl[k].astype(np.float32) for k in ("hgt", "temp", "wet", "uplift", "rough", "elev")}
    if folder is not None:
        folder.mkdir(parents=True, exist_ok=True)
        np.savez(folder / f"{pid}.npz", **out)
    return out


def guessed_fields(planet) -> dict:
    """L'ancienne carte : une hauteur et un climat deduits de ses sols."""
    h, w = planet.height, planet.width
    code = planet.terr
    table = np.zeros(len(T), dtype=np.float32)
    for t, v in {Terrain.PLAINE: 0.18, Terrain.VALLEE: 0.10, Terrain.STEPPE: 0.26, Terrain.FORET: 0.2, Terrain.COLLINE: 0.5,
                 Terrain.MONTAGNE: 0.75, Terrain.SOMMET: 0.95, Terrain.DESERT: 0.25, Terrain.COTE: 0.05}.items():
        table[T[t]] = v
    land = (code != T[Terrain.EAU]).astype(np.float32)
    hgt = mapgen._blur(table[code], 6, 6)
    p, lat = mapgen.sphere_points(w, h)
    alat = np.abs(lat) / (math.pi / 2.0)
    temp = 1.0 - alat ** 1.35 - 0.2 * hgt
    wetness = np.ones(len(T), dtype=np.float32)
    for t, v in {Terrain.FORET: 1.6, Terrain.STEPPE: 0.45, Terrain.DESERT: 0.12, Terrain.VALLEE: 1.2}.items():
        wetness[T[t]] = v
    wet = mapgen._blur(wetness[code], 5, 5)
    sea = mapgen._blur(land, 14, 14)
    elev = np.where(land > 0, hgt * 0.9, -0.55 * (1.0 - sea) ** 1.5)
    return {"hgt": hgt.astype(np.float32), "temp": temp.astype(np.float32), "wet": wet.astype(np.float32), "elev": elev.astype(np.float32)}


_VERT = "#version 330\nin vec2 pos; void main(){ gl_Position = vec4(pos, 0.0, 1.0); }"
_HEAD = """#version 330
const float PI = 3.14159265358979;
uniform int W, H, S;
// Un hasard fixe par point et par direction : l'eau ne file pas en lignes
// droites le long de la grille.
float luck(ivec2 p, int i, int j) {
    vec3 q = fract(vec3(float(p.x), float(p.y), float(i * 3 + j + 5)) * vec3(0.1031, 0.1030, 0.0973));
    q += dot(q, q.yzx + 33.33);
    return 0.5 + 1.0 * fract((q.x + q.y) * q.z);
}
// Pres des poles, une case est une aiguille : le voisin de gauche ou de droite
// se prend a tant de points, pour que l'eau et les pentes voient un terrain
// carre partout (sinon les cretes filent toutes vers le pole). Le pas est
// celui de la plus basse des deux rangees : l'eau donnee est l'eau recue.
float squeeze(int row) { return max(0.04, cos(PI * 0.5 - PI * ((float(row) + 0.5) / float(S) - 0.5) / float(H - 1))); }
int stride(int row) { return int(clamp(round(1.0 / squeeze(row)), 1.0, 24.0)); }
int hop(ivec2 p, int j) { return stride(min(p.y, p.y + j)); }
ivec2 at(ivec2 p) { int n = W * S; return ivec2((p.x + n) % n, clamp(p.y, 0, H * S - 1)); }
"""
# Le terrain de depart d'une finesse : le vote des neuf centres (l'eau, le
# soulevement), la hauteur d'avant agrandie, les rivieres posees.
_PREP = _HEAD + """
uniform sampler2D lift;    // 1x : r soulevement, g eau, b niveau de l'eau
uniform sampler2D river;   // Sx : r la hauteur du lit (-1 : pas de riviere)
uniform sampler2D before;  // la finesse d'avant : r hauteur
uniform int first;
layout(location=0) out vec4 fixed_; layout(location=1) out vec4 state;
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
float soft(vec2 p) {
    vec2 i = floor(p), f = fract(p); f = f * f * (3.0 - 2.0 * f);
    return mix(mix(hash(i), hash(i + vec2(1, 0)), f.x), mix(hash(i + vec2(0, 1)), hash(i + vec2(1, 1)), f.x), f.y) * 2.0 - 1.0;
}
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    float x = (float(p.x) + 0.5) / float(S) - 0.5, y = (float(p.y) + 0.5) / float(S) - 0.5;
    float rc = round(y); vec3 acc = vec3(0.0); float sum = 0.0;
    for (int j = -1; j <= 1; j++) {
        int r = clamp(int(rc) + j, 0, H - 1); float shift = (r & 1) == 1 ? 0.25 : -0.25; float cc = round(x - shift);
        for (int i = -1; i <= 1; i++) {
            float c = cc + float(i); vec2 d = vec2(x - c - shift, (y - float(r)) * 0.87); float w = exp(-2.0 * dot(d, d));
            acc += w * texelFetch(lift, ivec2((int(c) + W) % W, r), 0).rgb; sum += w;
        }
    }
    acc /= sum;
    float bed = texelFetch(river, p, 0).r;
    float base = acc.g > 0.5 ? acc.b / acc.g : bed;
    // La grille grossiere trace ses vallees a angle droit : on les tord avant
    // de les creuser plus finement.
    vec2 q = vec2(p) / 7.0 + float(S) * 31.0;
    vec2 bend = 3.0 * vec2(soft(q), soft(q + 57.3)) + 1.4 * vec2(soft(q * 2.3 + 11.0), soft(q * 2.3 + 91.0));
    float h = first == 1 ? acc.r * 0.5 : texture(before, (vec2(p) + 0.5 + bend) / vec2(W * S, H * S)).r;
    h += (hash(vec2(p) + float(S) * 17.0) - 0.5) * (first == 1 ? 0.5 : 0.12) * acc.r;
    if (base > -0.5) h = base;
    fixed_ = vec4(acc.r, base, acc.g > 0.5 ? 1.0 : 0.0, 0.0);
    state = vec4(h, 1.0 / float(S * S), 0.0, 0.0);
}
"""
# Les parts de l'aval de chaque point (l'eau se partage entre ses voisins plus
# bas, selon la pente a la puissance quatre).
_SHARE = _HEAD + """
uniform sampler2D st;
out float o;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    float step_ = 1.0 / float(S);
    float ex = squeeze(p.y) * step_;
    float h = texelFetch(st, p, 0).r, sum = 0.0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        if (i == 0 && j == 0) continue;
        int k = hop(p, j);
        float s = luck(p, i, j) * max(0.0, h - texelFetch(st, at(p + ivec2(i * k, j)), 0).r) / length(vec2(float(i * k) * ex, float(j) * step_));
        sum += s * s * s * s;
    }
    o = sum;
}
"""
_STEP = _HEAD + """
uniform sampler2D st;     // r hauteur, g eau qui passe
uniform sampler2D share;  // r la somme des parts de l'aval
uniform sampler2D fx;     // r soulevement, g hauteur fixee (-1 : libre), b la mer
uniform float power, talus;
uniform vec2 slide;  // le glissement des pentes : en plaine, en montagne
out vec4 o;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    float step_ = 1.0 / float(S);
    float ex = squeeze(p.y) * step_;
    vec4 me = texelFetch(st, p, 0), f = texelFetch(fx, p, 0);
    float h = me.r, area = ex * step_, top = 0.0, hr = h, dr = step_, low = 1e9, lap = 0.0;
    for (int j = -1; j <= 1; j++) for (int i = -1; i <= 1; i++) {
        if (i == 0 && j == 0) continue;
        int k = hop(p, j);
        ivec2 a = at(p + ivec2(i * k, j));
        vec4 q = texelFetch(st, a, 0);
        float d = length(vec2(float(i * k) * ex, float(j) * step_));
        float s = (h - q.r) / d;
        if (s * luck(p, i, j) > top) { top = s * luck(p, i, j); hr = q.r; dr = d; }
        if (s < 0.0) { s *= luck(a, -i, -j); float w = texelFetch(share, a, 0).r; if (w > 0.0) area += q.g * (s * s * s * s) / w; }
        low = min(low, q.r);
        if (i == 0) lap += q.r - h;
        if (j == 0) {
            lap += q.r - h;
            // (et les points sautes entre les deux)
            if (k > 1) lap += texelFetch(st, at(p + ivec2(i, 0)), 0).r - h;
        }
    }
    if (f.g > -0.5) { o = vec4(f.g, area, 0.0, 0.0); return; }
    float creep = mix(slide.x, slide.y, smoothstep(0.06, 0.3, f.r));
    float dt = 0.16 * step_ * step_ / slide.x;
    float n = h + dt * f.r + dt * creep / (step_ * step_) * lap;
    if (top > 0.0) {
        float k = dt * pow(area, power) / dr;
        n = (n + k * hr) / (1.0 + k);
        n = min(n, hr + talus * dr);
    } else n = max(n, low + 1e-4);
    o = vec4(n, area, 0.0, 0.0);
}
"""


def river_bed(lines: dict, bed: np.ndarray, width: int, height: int, scale: int) -> np.ndarray:
    """La hauteur du lit des rivieres sur la grille fine (-1 ailleurs)."""
    out = np.full((height * scale, width * scale), 1e9, dtype=np.float32)
    k = 6
    x, y = lines["x"], lines["y"]
    for i in range(k):
        t = i / k
        px = x[:, :-1] * (1 - t) + x[:, 1:] * t
        py = y[:, :-1] * (1 - t) + y[:, 1:] * t
        z = bed[:, :-1] * (1 - t) + bed[:, 1:] * t
        col = np.floor((px + 0.5) * scale).astype(np.int64) % (width * scale)
        row = np.clip(np.floor((py + 0.5) * scale).astype(np.int64), 0, height * scale - 1)
        np.minimum.at(out, (row.ravel(), col.ravel()), z.ravel())
    out[out > 1e8] = -1.0
    return out


def bed_levels(planet, grid: np.ndarray, lines: dict, level: np.ndarray) -> np.ndarray:
    """La hauteur du lit le long des cours : elle ne fait que descendre, plus
    doucement que les versants voisins (tout le pays verse dans ses rivieres).
    level : le niveau de chaque case d'eau (la mer : 0 ; un lac)."""
    h, w = grid.shape
    water = planet.terr == T[Terrain.EAU]
    rr, cc, nr, nc = reel_eau.downstream(grid)
    left = reel_eau.to_mouth(grid, rr, cc, nr, nc)
    bed = np.full((h, w), 0.0, dtype=np.float32)
    lift = np.array([LIFT[t] for t in Terrain], dtype=np.float32)[planet.terr]
    slope = lift * np.array([0.0, 0.10, 0.055, 0.030], dtype=np.float32)[grid >> 3] + 0.0002
    for i in np.argsort(left, kind="stable").tolist():
        a, b = (rr[i], cc[i]), (nr[i], nc[i])
        bed[a] = (level[b] if water[b] else bed[b]) + slope[a]
    n = len(lines["x"])
    r, c = lines["cell"][:, 0], lines["cell"][:, 1]
    where = np.full((h, w), -1, dtype=np.int64)
    where[rr, cc] = np.arange(len(rr))
    k = where[r, c]
    z0 = bed[r, c]
    z1 = np.where(water[nr[k], nc[k]], level[nr[k], nc[k]], bed[nr[k], nc[k]])
    t = np.linspace(0.0, 1.0, reel_eau.STEPS)[None, :]
    z = z0[:, None] + (z1 - z0)[:, None] * t
    z[len(rr):] = z0[len(rr):, None]
    return z.astype(np.float32)


def lake_levels(planet, high: np.ndarray, lakes: np.ndarray) -> np.ndarray:
    """Le niveau de chaque lac : le point le plus bas de ses cases et de ses
    rives, sur le relief grossier (ou le lac coulait comme une vallee)."""
    label = _pools(lakes)
    lowest = np.full(int(label.max()) + 1, 1e9, dtype=np.float32)
    np.minimum.at(lowest, label.ravel(), high.ravel())
    lowest[0] = 0.0
    return np.where(label > 0, lowest[label], 0.0).astype(np.float32)


def _pools(water: np.ndarray) -> np.ndarray:
    """Les etendues d'eau numerotees (quatre voisins, la carte fait le tour)."""
    h, w = water.shape
    parent: list[int] = [0]

    def root(a: int) -> int:
        while parent[a] != a:
            parent[a] = parent[parent[a]]
            a = parent[a]
        return a

    runs_before: list = []
    label = np.zeros((h, w), dtype=np.int64)
    for r in range(h):
        line = water[r]
        edges = np.flatnonzero(np.diff(np.concatenate([[0], line.astype(np.int8), [0]])))
        runs = []
        for a, b in zip(edges[::2].tolist(), edges[1::2].tolist()):
            mine = 0
            for a0, b0, k0 in runs_before:
                if a0 <= b and a <= b0:
                    k0 = root(k0)
                    if mine and mine != k0:
                        parent[max(mine, k0)] = min(mine, k0)
                        mine = min(mine, k0)
                    else:
                        mine = k0
            if not mine:
                parent.append(len(parent))
                mine = len(parent) - 1
            runs.append((a, b, mine))
            label[r, a:b] = mine
        if len(runs) > 1 and runs[0][0] == 0 and runs[-1][1] == w:
            x, y = root(runs[0][2]), root(runs[-1][2])
            parent[max(x, y)] = min(x, y)
        runs_before = runs
    roots = np.array([root(i) for i in range(len(parent))])
    return roots[label]


def erode(planet, raw: dict, levels=LEVELS, say=print) -> tuple[np.ndarray, np.ndarray]:
    """(la hauteur, l'eau qui passe) sur la grille fine."""
    import moderngl

    w, h = planet.width, planet.height
    ctx = moderngl.create_standalone_context(require=330)
    quad = ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4").tobytes())
    prep = ctx.program(vertex_shader=_VERT, fragment_shader=_PREP)
    share = ctx.program(vertex_shader=_VERT, fragment_shader=_SHARE)
    share_va = ctx.vertex_array(share, [(quad, "2f", "pos")])
    step = ctx.program(vertex_shader=_VERT, fragment_shader=_STEP)
    prep_va = ctx.vertex_array(prep, [(quad, "2f", "pos")])
    step_va = ctx.vertex_array(step, [(quad, "2f", "pos")])
    grid = np.frombuffer(planet.world.rivers, dtype=np.uint8).reshape(h, w) if planet.world.rivers else np.zeros((h, w), np.uint8)
    lines = reel_eau.river_lines(reel_eau.to_the_sea(grid, planet._shape_codes()[0] > 0.5))
    lift = np.array([LIFT[t] for t in Terrain], dtype=np.float32)[planet._shape_codes()[2]]
    water = planet.terr == T[Terrain.EAU]
    # La mer est l'eau la plus etendue ; le reste, des lacs (ils coulent comme
    # des vallees sur le relief grossier, puis gardent un niveau).
    label = _pools(water)
    counts = np.bincount(label.ravel())
    counts[0] = 0
    lakes = water & (counts[label] < 3000)
    lift[water] = 0.0
    # Des piedmonts autour des chaines, et des pays plus ou moins vallonnes.
    big = np.where(lift > 0.1, lift, 0.0)
    lift = np.where(water, 0.0, np.maximum(mapgen._blur(lift, 1, 1), 0.6 * mapgen._blur(big, 10, 10)))
    p, _lat = mapgen.sphere_points(w, h)
    noise = mapgen.Noise3(np.random.default_rng(5))
    rough = mapgen.fbm(noise, p, 26.0, 3) + 0.8 * mapgen.fbm(noise, p, 150.0, 2)
    lift = lift * np.clip(1.0 + 1.6 * rough, 0.3, 2.0)
    level = np.zeros((h, w), dtype=np.float32)
    held = water & ~lakes
    before = ctx.texture((1, 1), 4, np.zeros(4, "f4").tobytes(), dtype="f4")
    out = None
    for n, (scale, turns) in enumerate(levels):
        t0 = time.time()
        size = (w * scale, h * scale)
        one = np.stack([lift, held.astype(np.float32), np.where(held, level, 0.0)], axis=-1).astype(np.float32)
        t_lift = ctx.texture((w, h), 3, one.tobytes(), dtype="f4")
        t_lift.filter = (moderngl.NEAREST, moderngl.NEAREST)
        bed = bed_levels(planet, grid, lines, level)
        t_river = ctx.texture(size, 1, river_bed(lines, bed, w, h, scale).tobytes(), dtype="f4")
        t_river.filter = (moderngl.NEAREST, moderngl.NEAREST)
        t_fixed = ctx.texture(size, 4, dtype="f4")
        t_fixed.filter = (moderngl.NEAREST, moderngl.NEAREST)
        pair = [ctx.texture(size, 4, dtype="f4") for _ in range(2)]
        for tex in pair:
            tex.filter = (moderngl.NEAREST, moderngl.NEAREST)
            tex.repeat_x = True
        fbos = [ctx.framebuffer([tex]) for tex in pair]
        t_share = ctx.texture(size, 1, dtype="f4")
        t_share.filter = (moderngl.NEAREST, moderngl.NEAREST)
        f_share = ctx.framebuffer([t_share])
        t_share.use(3)
        first = ctx.framebuffer([t_fixed, pair[0]])
        t_lift.use(0)
        t_river.use(1)
        before.filter = (moderngl.LINEAR, moderngl.LINEAR)
        before.use(2)
        _put(prep, W=w, H=h, S=scale, lift=0, river=1, before=2, first=int(n == 0))
        first.use()
        prep_va.render(moderngl.TRIANGLE_STRIP)
        t_fixed.use(1)
        _put(share, W=w, H=h, S=scale, st=0)
        _put(step, W=w, H=h, S=scale, st=0, fx=1, share=3, power=AREA_POWER, talus=TALUS, slide=SLIDE)
        for i in range(turns):
            pair[i & 1].use(0)
            f_share.use()
            share_va.render(moderngl.TRIANGLE_STRIP)
            fbos[1 - (i & 1)].use()
            step_va.render(moderngl.TRIANGLE_STRIP)
            if i % 50 == 49:
                ctx.finish()
        before = pair[turns & 1]
        if n == 0 and lakes.any():
            got = np.frombuffer(fbos[turns & 1].read(components=1, dtype="f4"), dtype=np.float32).reshape(h, w)
            level = lake_levels(planet, got, lakes)
            held = water
        if n == len(levels) - 1:
            got = np.frombuffer(fbos[turns & 1].read(components=2, dtype="f4"), dtype=np.float32).reshape(size[1], size[0], 2)
            out = got[..., 0].copy(), got[..., 1].copy()
        say(f"  erosion {scale} points par case : {turns} tours, {time.time() - t0:.1f} s")
    ctx.release()
    return out


def even(field: np.ndarray) -> np.ndarray:
    """La meme finesse partout : vers les poles, les points d'une rangee se
    serrent, et leur detail ferait des rides en eventail. On l'adoucit le long
    de la rangee, d'autant qu'elle est courte."""
    rows, cols = field.shape
    shrink = np.maximum(0.03, np.cos(np.pi * 0.5 - np.pi * (np.arange(rows) + 0.5) / rows))
    spread = 0.62 * np.sqrt(1.0 / shrink**2 - 1.0)
    wave = 2.0 * np.pi * np.arange(cols // 2 + 1) / cols
    out = np.empty_like(field)
    for a in range(0, rows, 256):   # par bandes : la memoire
        part = np.fft.rfft(field[a : a + 256], axis=1)
        part *= np.exp(-0.5 * (spread[a : a + 256, None] * wave[None, :]) ** 2)
        out[a : a + 256] = np.fft.irfft(part, n=cols, axis=1)
    return out


def _put(prog, **values) -> None:
    for name, value in values.items():
        if name in prog:
            prog[name].value = value


def main(argv: list[str]) -> int:
    folder = None
    if "--bruts" in argv:
        k = argv.index("--bruts")
        folder = Path(argv[k + 1])
        argv = argv[:k] + argv[k + 2:]
    ids = argv or [*planets.ids(), planets.LEGACY]
    for pid in ids:
        t0 = time.time()
        world = planets.load(pid)
        planet = Planet(world)
        raw = guessed_fields(planet) if pid == planets.LEGACY else raw_fields(pid, folder)
        high, flow = erode(planet, raw)
        high, flow = even(high), np.exp(even(np.log(np.maximum(flow, 1e-6))))
        size = reel.pack_relief(ROOT / "data" / "planetes" / f"{pid}.relief", planet, high, flow, raw)
        print(f"{pid} : {size / 1e6:.2f} Mo, {time.time() - t0:.0f} s", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
