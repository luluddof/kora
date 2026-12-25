"""LA PLANETE PAR LA CARTE GRAPHIQUE (2026-12-03).

Sa demande : "tu comprends ce qu'est un jeu fluide ? bouger la souris ou
zoomer, c'est si lent et peu fluide" ; puis "le flou du visuel, pas ouf non
plus". Le dessin par le processeur (globe_draw) coutait 30 ms et plus par
image en mouvement : il fallait une image rapide et floue pendant le geste,
puis une image nette par morceaux au repos. Ici, la carte graphique calcule
CHAQUE PIXEL a chaque image (moins d'une milliseconde) : la carte est nette
tout le temps, au glisser comme au zoom ; plus d'image rapide, plus de flou.

Les memes formules que globe_draw, pixel par pixel (un "nuanceur" : le
programme que la carte graphique fait tourner pour chaque pixel) : le rayon
qui touche la sphere, la rotation inverse, la longitude et la latitude, le
terrain deforme (globe.warp), le pochoir des neuf centres (la cloche de
SHAPE_SIGMA), le vote des sols, de l'eau et de la plage, la palette des
saisons, l'eclairage 0.34 + 0.66 z ; de loin (une case de moins de
SHAPE_MIN_PX pixels), la case la plus proche teintee de ses rivieres ; les
modes de carte (commerce, ressources, carte politique), les zones
d'influence (le vote des camps, la bande du bord), les terres des villages.
Comparee au rendu net du processeur sur sa partie : 0,2 a 0,6 % des pixels
different (des bords de forme).

Ce qui change exprès : LE BROUILLARD NET. Avant, un flou de deux cases
(_soft_fog) agrandi en douceur ; ici, le brouillard vote comme les sols (le
pochoir) : un bord COURBE et net, adouci sur un pixel seulement. Les terres
des villages de meme (leur bord est une forme, plus un degrade). Chaque pixel
est la moyenne de ss x ss points (ss = 2 si la carte graphique le tient en
moins de SS_BUDGET secondes : des bords lisses, sans escalier).

Le calque de la planete se lit dans la surface pygame (read_into, l'ordre des
octets de la surface : swap) ; les rivieres, les noms de l'atlas et tout le
reste se posent par-dessus en pygame (render.py). Sans moderngl, sans OpenGL
3.3 (une vieille machine, le serveur de tests de GitHub) ou avec KORA_GPU=0,
shared() rend None : le dessin par le processeur prend le relais.
"""

from __future__ import annotations

import os
import time

import numpy as np
import pygame

from src.kora import globe, reel, reel_gl
from src.kora.globe import HEX_ROW_SHIFT, HEX_ROW_SQUASH
from src.kora.globe_draw import (
    BEACH_COAST,
    BEACH_WATER,
    FIELD_ALPHA,
    FIELD_COLOR,
    FOG_UNEXPLORED,
    RIVER_COLOR,
    RIVER_TINT,
    SHAPE_MIN_PX,
    SHAPE_SIGMA,
    TERRAIN_CODE,
    TERRAINS,
    _PALETTE,
    hex_screen_px,
)
from src.kora.resources import COLORS, NAMES
from src.kora.types import Terrain

# Les bords lisses (ss x ss points par pixel) si la carte graphique dessine
# la planete en moins de tant de secondes ; sinon un point par pixel.
SS_BUDGET = 0.004
# Une image envoyee sans attendre (GpuGlobe._send) se prend apres tant de
# secondes (au moins, au plus) : l'attente s'allonge quand la prendre a fait
# attendre le jeu (une carte graphique au repos tourne au ralenti).
MAIL_LEAST, MAIL_MOST = 0.016, 0.110
MAIL_LATE = 0.0028
# Le bord du brouillard et des champs : la cloche du pochoir monte d'environ
# tant par case en travers d'un bord ; le bord net tient sur un pixel.
EDGE_SLOPE = 0.8
# Les points par pixel ne servent qu'a moins de tant de pixels d'un bord (une
# cote, une frontiere, le brouillard) : plus loin ils donnent tous la couleur
# du centre. A 1,5, une trentaine de pixels d'une cote changeaient sur sa
# partie (le pochoir saute d'une case) ; a 2,5, aucun (au plus 1 sur 255), pour
# deux fois moins de travail que partout.
LONE_PX = 2.5
# Le saut des poids du pochoir quand il change de centres (0,024 au plus,
# calcule pour SHAPE_SIGMA 0,5) : un vote plus serre que cela se lisse aussi
# pres de ces lignes.
STENCIL_JUMP = 0.03
# Les terres des villages : la part du pochoir qui fait le bord de leur forme.
FIELD_EDGE = 0.35
# Les couleurs du fond (render.Renderer._paint_background).
SPACE = (14, 11, 9)
OCEAN_RING = (70, 110, 150)

# Les textures et leur numero d'unite (celui du programme).
_UNITS = ("cells", "seasons", "fogt", "zid", "zop", "fields", "res", "zcolors")
# Les textures refaites ensemble (les zones : leurs peuples, leurs opacites,
# leurs couleurs).
_GROUPS = {"zid": ("zid", "zop", "zcolors")}
_SHARED: list = []
REASON = ""

_VERT = """
#version 330
in vec2 pos;
void main() { gl_Position = vec4(pos, 0.0, 1.0); }
"""


def _frag(nt: int, nw: int, nres: int) -> str:
    water = TERRAIN_CODE[Terrain.EAU]
    coast = TERRAIN_CODE[Terrain.COTE]
    tint = ", ".join(f"{float(v):.6f}" for v in RIVER_TINT)
    return f"""
#version 330
uniform usampler2D cells;   // r : sol de la forme ; g : sol de la case ; b : eau 1, cote 2, riviere << 2
uniform usampler2D seasons; // r : la saison de la case
uniform usampler2D fogt;    // r : 0 jamais vu, 1 vu autrefois, 2 sous les yeux
uniform isampler2D zid;    // r : le peuple (indice, -1 : personne) ; g : son camp
uniform sampler2D zop;      // r : l'opacite dedans ; g : l'opacite de la case
uniform sampler2D fields;   // r : la part de champ qui reste (0 : pas de champ)
uniform sampler2D res;      // r : la ressource la plus forte (indice + 1, 0 : aucune) ; g : son opacite
uniform vec3 rescolors[{nres}];
uniform sampler2D zcolors;  // rgb : la couleur de chaque peuple
uniform vec3 palette[{4 * nt}];
uniform vec4 warpx[{nw}];
uniform vec4 warpy[{nw}];
uniform float yaw, pitch, roll, cx, cy, focal, dist, hud, gain, zone_edge;
uniform float icx, icy, r_fog, r_ring, limb;
uniform int W, H, ss, far, trade, resm, grey, plain, has_fields, swap;
out vec4 color;

const float PI = 3.14159265358979;
const vec3 SPACE = vec3({SPACE[0]}.0, {SPACE[1]}.0, {SPACE[2]}.0);
const vec3 OCEAN = vec3({OCEAN_RING[0]}.0, {OCEAN_RING[1]}.0, {OCEAN_RING[2]}.0);
const vec3 UNEXPLORED = vec3({FOG_UNEXPLORED[0]}.0, {FOG_UNEXPLORED[1]}.0, {FOG_UNEXPLORED[2]}.0);
const vec3 RIVER = vec3({float(RIVER_COLOR[0])}, {float(RIVER_COLOR[1])}, {float(RIVER_COLOR[2])});
const float TINT[4] = float[4]({tint});
const vec3 FIELD = vec3({float(FIELD_COLOR[0])}, {float(FIELD_COLOR[1])}, {float(FIELD_COLOR[2])});

int wrapc(float c) {{
    int i = int(c);
    return i - W * int(floor(float(i) / float(W)));
}}

vec3 background(vec2 p) {{
    vec2 d = p - vec2(icx, icy);
    float r2 = dot(d, d);
    if (r_fog >= 0.0 && r2 <= r_fog * r_fog) return UNEXPLORED;
    if (r_ring >= 0.0 && r2 <= r_ring * r_ring) return OCEAN;
    return SPACE;
}}

vec3 ground(vec3 base, vec4 rc) {{
    // Le mode de carte sur la couleur du sol (globe_draw.Planet._ground) ;
    // rc : la ressource (sa couleur, son opacite).
    if (trade == 1) {{
        float g = (base.r + base.g + base.b) / 3.0;
        return (base * 0.35 + vec3(g) * 0.65) * 0.55;
    }}
    if (resm == 1) {{
        return base * (0.55 * (1.0 - rc.a)) + rc.rgb * rc.a;
    }}
    if (grey == 1) {{
        float g = (base.r + base.g + base.b) / 3.0;
        return (base * 0.3 + vec3(g) * 0.7) * 0.75;
    }}
    return base;
}}

float edge(float v, float at) {{
    // Un bord net, adouci sur un pixel (gain : pixels par unite du vote).
    return clamp(0.5 + (v - at) * gain, 0.0, 1.0);
}}

bool lonlat(vec2 sp, out float xf, out float yf, out float hz) {{
    // Le rayon de ce point de l'ecran : ou il touche la planete (la colonne
    // et la rangee, sans deformation ; hz : vers la camera).
    xf = 0.0; yf = 0.0; hz = 0.0;
    if (sp.y < hud) return false;
    float lx = (sp.x - cx) / focal;
    float ly = (cy - sp.y) / focal;
    float inv = 1.0 / sqrt(lx * lx + ly * ly + 1.0);
    lx *= inv; ly *= inv;
    float lz = -inv;
    float b = 2.0 * dist * lz;
    float disc = b * b - 4.0 * (dist * dist - 1.0);
    if (disc < 0.0) return false;
    float root = sqrt(disc);
    float t1 = (-b - root) / 2.0;
    float t2 = (-b + root) / 2.0;
    float t = t1 > 1e-4 ? t1 : t2;
    if (t <= 1e-4) return false;
    float hx = lx * t, hy = ly * t;
    hz = dist + lz * t;
    // Le roulis de la camera defait d'abord (globe.inverse_rotate).
    float cr = cos(roll), sr = sin(roll);
    float hx0 = hx * cr + hy * sr;
    hy = -hx * sr + hy * cr;
    hx = hx0;
    float cp = cos(pitch), sp_ = sin(pitch);
    float y1 = hy * cp + hz * sp_;
    float z1 = -hy * sp_ + hz * cp;
    float cyw = cos(yaw), syw = sin(yaw);
    float x2 = hx * cyw - z1 * syw;
    float z2 = hx * syw + z1 * cyw;
    float lon = atan(x2, z2);
    float lat = asin(clamp(y1, -1.0, 1.0));
    xf = (lon + PI) * (float(W) / (2.0 * PI)) - 0.5;
    yf = (PI / 2.0 - lat) * (float(H - 1) / PI);
    return true;
}}

bool shade(vec2 sp, out vec3 col, out float mg) {{
    // mg : de combien le plus serre des votes de ce point (les sols, l'eau,
    // la plage, les zones, les champs, les ressources, le brouillard, la
    // saison) est loin de basculer, en unites de vote (main en tire une
    // distance en pixels au bord le plus proche).
    col = vec3(0.0);
    mg = 0.0;
    float xf, yf, hz;
    if (!lonlat(sp, xf, yf, hz)) return false;
    mg = 1e9;
    // Le terrain deforme (globe.warp).
    float dx = 0.0, dy = 0.0;
    for (int i = 0; i < {nw}; i++) {{
        dx += warpx[i].w * sin(warpx[i].x * xf + warpx[i].y * yf + warpx[i].z);
        dy += warpy[i].w * sin(warpy[i].x * xf + warpy[i].y * yf + warpy[i].z);
    }}
    float m = sqrt(dx * dx + dy * dy) + 1e-9;
    float k = min(1.0, {globe.WARP_MAX} / m);
    float xw = xf + dx * k;
    float yw = yf + dy * k / {HEX_ROW_SQUASH};
    float lit = 0.34 + 0.66 * clamp(hz, 0.0, 1.0);
    // Le pochoir : les neuf centres autour du point, la cloche.
    float kk = -0.5 / ({SHAPE_SIGMA} * {SHAPE_SIGMA});
    float rc = roundEven(yw);
    float ws[9]; ivec2 at[9];
    float wsum = 0.0;
    int n = 0;
    for (int drow = -1; drow <= 1; drow++) {{
        int r = clamp(int(rc) + drow, 0, H - 1);
        float shift = (r & 1) == 1 ? {HEX_ROW_SHIFT} : -{HEX_ROW_SHIFT};
        float cc = roundEven(xw - shift);
        float ddy = (yw - float(r)) * {HEX_ROW_SQUASH};
        for (int dcol = -1; dcol <= 1; dcol++) {{
            float c = cc + float(dcol);
            float ddx = xw - (c + shift);
            float w = exp((ddx * ddx + ddy * ddy) * kk);
            ws[n] = w; at[n] = ivec2(wrapc(c), r); wsum += w; n++;
        }}
    }}
    for (int i = 0; i < 9; i++) ws[i] /= wsum;
    // La case sous le point (sans pochoir) : la saison.
    ivec2 near = ivec2(wrapc(roundEven(xf)), clamp(int(roundEven(yf)), 0, H - 1));
    // Les ressources EN FORMES : la plus forte de chaque case vote (le
    // pochoir), comme les sols ; son opacite, la moyenne de ses cases.
    vec4 rcol = vec4(0.0);
    if (resm == 1) {{
        int rid[9]; float ra[9];
        for (int i = 0; i < 9; i++) {{
            vec4 t = texelFetch(res, at[i], 0);
            rid[i] = int(t.r); ra[i] = t.g;
        }}
        int win = 0; float top = -1.0, sec = 0.0;
        for (int i = 0; i < 9; i++) {{
            bool first = true;
            for (int j = 0; j < i; j++) if (rid[j] == rid[i]) first = false;
            if (!first) continue;
            float s = 0.0;
            for (int j = 0; j < 9; j++) if (rid[j] == rid[i]) s += ws[j];
            if (s > top || (s == top && rid[i] < win)) {{ sec = max(sec, top); top = s; win = rid[i]; }}
            else sec = max(sec, s);
        }}
        mg = min(mg, (top - sec) * 0.5);
        if (win > 0) {{
            float sa = 0.0, sw = 0.0;
            for (int i = 0; i < 9; i++) if (rid[i] == win) {{ sa += ra[i] * ws[i]; sw += ws[i]; }}
            rcol = vec4(rescolors[win], sa / max(1e-6, sw));
        }}
    }}
    vec3 base;
    int own = -1;
    float za = 0.0;
    if (far == 1) {{
        // De tres loin : la case la plus proche (globe_draw.Planet.cells_at),
        // teintee de ses rivieres.
        int r0 = clamp(int(floor(yw)), 0, H - 1);
        int r1 = min(r0 + 1, H - 1);
        int bc = 0, br = r0; float bd = 1e30;
        for (int j = 0; j < 2; j++) {{
            int rr = j == 0 ? r0 : r1;
            float shift = (rr & 1) == 1 ? {HEX_ROW_SHIFT} : -{HEX_ROW_SHIFT};
            float cc = floor(xw - shift + 0.5);
            float ex = xw - (cc + shift);
            float ey = (yw - float(rr)) * {HEX_ROW_SQUASH};
            float d = ex * ex + ey * ey;
            if (j == 0 || d < bd) {{ bd = d; bc = wrapc(cc); br = rr; }}
        }}
        ivec2 cell = ivec2(bc, br);
        mg = 0.0;  // de loin, les cases font un pixel ou moins : tout est bord
        uvec4 cs = texelFetch(cells, cell, 0);
        uint season = texelFetch(seasons, cell, 0).r;
        base = palette[int(season) * {nt} + int(cs.g)];
        float a = TINT[int(cs.b >> 2u)];
        base = base * (1.0 - a) + RIVER * a;
        base = ground(base, rcol);
        if (plain == 1) {{
            own = texelFetch(zid, cell, 0).r;
            za = texelFetch(zop, cell, 0).g;
        }}
    }} else {{
        // Les formes : le vote de l'eau, des sols, de la plage.
        float wet = 0.0, landw = 0.0, shore = 0.0;
        float scores[{nt}];
        for (int i = 0; i < {nt}; i++) scores[i] = 0.0;
        for (int i = 0; i < 9; i++) {{
            uvec4 cs = texelFetch(cells, at[i], 0);
            float wa = (cs.b & 1u) != 0u ? 1.0 : 0.0;
            wet += wa * ws[i];
            float lw = ws[i] * (1.0 - wa);
            landw += lw;
            scores[int(cs.r)] += lw;
            shore += ((cs.b & 2u) != 0u ? 1.0 : 0.0) * ws[i];
        }}
        int code = 0; float best = scores[0], second = 0.0;
        for (int i = 1; i < {nt}; i++) {{
            if (scores[i] > best) {{ second = best; best = scores[i]; code = i; }}
            else second = max(second, scores[i]);
        }}
        bool sea = wet > 0.5;
        shore = shore / max(1e-6, landw);
        bool beach = !sea && wet > {BEACH_WATER} && shore >= {BEACH_COAST};
        if (sea) code = {water}; else if (beach) code = {coast};
        mg = min(mg, abs(wet - 0.5));
        if (!sea) {{
            mg = min(mg, abs(wet - {BEACH_WATER}));
            // La part de cote : un rapport, il bouge jusqu'a deux fois plus vite.
            if (wet > {BEACH_WATER}) mg = min(mg, abs(shore - {BEACH_COAST}) * landw * 0.5);
            if (!beach) mg = min(mg, (best - second) * 0.5);
        }}
        uint season = texelFetch(seasons, near, 0).r;
        // La saison change par rangees entieres : le bord de deux rangees
        // de saisons differentes.
        uint s_up = texelFetch(seasons, ivec2(near.x, max(near.y - 1, 0)), 0).r;
        uint s_dn = texelFetch(seasons, ivec2(near.x, min(near.y + 1, H - 1)), 0).r;
        if (s_up != season || s_dn != season) mg = min(mg, abs(fract(yf) - 0.5) * {HEX_ROW_SQUASH} * {EDGE_SLOPE});
        base = ground(palette[int(season) * {nt} + code], rcol);
        if (plain == 1) {{
            // Les zones en surfaces (globe_draw.Planet._bake_zones) : le
            // camp et le peuple qui l'emportent, la bande du bord.
            int ow[9]; int gr[9]; float inn[9];
            bool any_ = false, same = true;
            for (int i = 0; i < 9; i++) {{
                ivec4 z = texelFetch(zid, at[i], 0);
                ow[i] = z.r; gr[i] = z.g; inn[i] = texelFetch(zop, at[i], 0).r;
                any_ = any_ || ow[i] >= 0;
            }}
            for (int i = 1; i < 9; i++) same = same && ow[i] == ow[0] && gr[i] == gr[0];
            if (any_) {{
                int win = ow[0], gid = gr[0];
                bool bord = false;
                if (!same) {{
                    float gtop = -1.0, gsec = -1.0, otop = -1.0, osec = 0.0;
                    for (int i = 0; i < 9; i++) {{
                        bool first = true;
                        for (int j = 0; j < i; j++) if (gr[j] == gr[i]) first = false;
                        if (first) {{
                            float s = 0.0;
                            for (int j = 0; j < 9; j++) if (gr[j] == gr[i]) s += ws[j];
                            if (s > gtop || (s == gtop && gr[i] < gid)) {{ gsec = gtop; gtop = s; gid = gr[i]; }}
                            else if (s > gsec) gsec = s;
                        }}
                        first = true;
                        for (int j = 0; j < i; j++) if (ow[j] == ow[i]) first = false;
                        if (first) {{
                            float s = 0.0;
                            for (int j = 0; j < 9; j++) if (ow[j] == ow[i]) s += ws[j];
                            if (s > otop || (s == otop && ow[i] < win)) {{ osec = max(osec, otop); otop = s; win = ow[i]; }}
                            else osec = max(osec, s);
                        }}
                    }}
                    bord = (gtop - gsec) < 0.45;
                    float gs = max(gsec, 0.0);
                    mg = min(mg, min((otop - osec) * 0.5, min((gtop - gs) * 0.5, abs(gtop - gs - 0.45) * 0.5)));
                }}
                if (gid >= 0 && win >= 0) {{
                    float si = 0.0, sw = 0.0;
                    for (int i = 0; i < 9; i++) if (ow[i] == win) {{ si += inn[i] * ws[i]; sw += ws[i]; }}
                    own = win;
                    za = floor(clamp((bord ? zone_edge : si / max(1e-6, sw)) * 255.0, 0.0, 255.0)) / 255.0;
                }}
            }}
        }}
    }}
    vec3 ground_lit = min(floor(base * lit), vec3(255.0));
    // Les terres des villages puis la zone par-dessus (_zones_into).
    vec3 zrgb = vec3(0.0);
    float zal = 0.0;
    if (has_fields == 1) {{
        float fany = 0.0, fval = 0.0;
        for (int i = 0; i < 9; i++) {{
            float f = texelFetch(fields, at[i], 0).r;
            fany += (f > 0.0 ? 1.0 : 0.0) * ws[i];
            fval += f * ws[i];
        }}
        mg = min(mg, abs(fany - {FIELD_EDGE}));
        float fa = edge(fany, {FIELD_EDGE}) * clamp((fval / max(1e-6, fany) - 0.22) / 0.3, 0.0, 1.0);
        if (fa > 0.01) {{
            float furrow = 0.82 + 0.18 * sin(xf * (2.0 * PI * 2.5) + yf * 4.0);
            zrgb = clamp(FIELD * (lit * furrow), 0.0, 255.0);
            zal = fa * {FIELD_ALPHA};
        }}
    }}
    if (own >= 0) {{
        vec3 zc = texelFetch(zcolors, ivec2(own, 0), 0).rgb * lit;
        float a = za + zal * (1.0 - za);
        zrgb = clamp((zc * za + zrgb * zal * (1.0 - za)) / max(a, 1e-6), 0.0, 255.0);
        zal = a;
    }}
    col = ground_lit * (1.0 - zal) + zrgb * zal;
    // Le brouillard NET : il vote comme les sols (le pochoir) ; son bord
    // est une courbe, adoucie sur un pixel.
    float known = 0.0, seen = 0.0;
    for (int i = 0; i < 9; i++) {{
        uint f = texelFetch(fogt, at[i], 0).r;
        known += (f >= 1u ? 1.0 : 0.0) * ws[i];
        seen += (f >= 2u ? 1.0 : 0.0) * ws[i];
    }}
    col *= edge(known, 0.5) * (0.55 + 0.45 * edge(seen, 0.5));
    mg = min(mg, min(abs(known - 0.5), abs(seen - 0.5)));
    if (far == 0 && mg < {STENCIL_JUMP}) {{
        // Le pochoir change de centres sur des lignes (la rangee, la colonne
        // la plus proche) ; ses poids y sautent d'au plus STENCIL_JUMP : un
        // vote aussi serre peut basculer la, en plus de son bord.
        float sw = min(abs(fract(yw) - 0.5) * {HEX_ROW_SQUASH},
                       min(abs(fract(xw - {HEX_ROW_SHIFT}) - 0.5), abs(fract(xw + {HEX_ROW_SHIFT}) - 0.5)));
        mg = min(mg, sw * {EDGE_SLOPE});
    }}
    return true;
}}

float cols_per_px(vec2 sp, float xf, float yf) {{
    // De combien de colonnes (les rangees comptees en colonnes) le point
    // bouge pour un pixel, la ou il est (la planete fuit vers son bord) ;
    // -1 : un rayon voisin manque la planete.
    float ax, ay, bx, by, h;
    if (!lonlat(sp + vec2(1.0, 0.0), ax, ay, h) || !lonlat(sp + vec2(0.0, 1.0), bx, by, h)) return -1.0;
    float dax = abs(ax - xf), dbx = abs(bx - xf);
    dax = min(dax, float(W) - dax);
    dbx = min(dbx, float(W) - dbx);
    return max(length(vec2(dax, (ay - yf) * {HEX_ROW_SQUASH})), length(vec2(dbx, (by - yf) * {HEX_ROW_SQUASH})));
}}

void main() {{
    vec2 p = floor(gl_FragCoord.xy);
    vec3 bg = background(p);
    vec3 c0 = vec3(0.0);
    float m0 = 0.0;
    vec2 mid = p + 0.5;
    bool hit0;
    if (far == 1 && ss > 1) {{
        // De loin tout est bord : les points du pixel, sans celui du centre.
        float a, b, c;
        hit0 = lonlat(mid, a, b, c);
    }} else {{
        hit0 = shade(mid, c0, m0);
    }}
    vec3 rgb;
    float off = length(mid - vec2(cx, cy)) - limb;
    if (ss == 1) {{
        rgb = hit0 ? c0 : bg;
    }} else if (!hit0 && (mid.y < hud || off > 1.5)) {{
        // Le ciel (ou sous la barre du haut), loin du bord de la planete.
        rgb = bg;
    }} else {{
        // Plusieurs points par pixel seulement pres d'un bord (une cote, une
        // frontiere, le brouillard, le bord de la planete) : ailleurs ils
        // donneraient tous la couleur du centre. Le vote bouge au plus de
        // EDGE_SLOPE par colonne : le bord est a m0 / (EDGE_SLOPE * colonnes
        // par pixel) pixels ; les points du pixel sont a moins d'un demi-pixel.
        bool lone = false;
        if (hit0 && far == 0 && abs(off) > 1.5) {{
            float xf, yf, h;
            lonlat(mid, xf, yf, h);
            float cpp = cols_per_px(mid, xf, yf);
            lone = cpp > 0.0 && m0 > {LONE_PX} * {EDGE_SLOPE} * cpp;
        }}
        if (lone) {{
            rgb = c0;
        }} else {{
            vec3 acc = vec3(0.0);
            for (int i = 0; i < ss; i++) {{
                for (int j = 0; j < ss; j++) {{
                    vec2 sp = p + (vec2(float(i), float(j)) + 0.5) / float(ss);
                    vec3 c;
                    float m;
                    acc += shade(sp, c, m) ? c : bg;
                }}
            }}
            rgb = acc / float(ss * ss);
        }}
    }}
    rgb = rgb / 255.0;
    color = swap == 1 ? vec4(rgb.b, rgb.g, rgb.r, 1.0) : vec4(rgb, 1.0);
}}
"""


def _runs(rows: np.ndarray, gap: int = 8) -> list:
    """Des rangees (triees) en paquets [debut, fin) : deux rangees a moins de
    `gap` l'une de l'autre vont dans le meme paquet (un seul envoi)."""
    if not len(rows):
        return []
    cuts = np.flatnonzero(np.diff(rows) > gap) + 1
    return [(int(part[0]), int(part[-1]) + 1) for part in np.split(rows, cuts)]


def shared():
    """La planete par la carte graphique (un GpuGlobe pour tout le jeu), ou
    None : pas de moderngl, pas d'OpenGL 3.3, ou KORA_GPU=0 (REASON dit
    pourquoi). Essayee une seule fois."""
    global REASON
    if _SHARED:
        return _SHARED[0]
    gpu = None
    if os.environ.get("KORA_GPU", "1") == "0":
        REASON = "KORA_GPU=0"
    else:
        try:
            import moderngl

            ctx = moderngl.create_standalone_context(require=330)
            gpu = GpuGlobe(ctx)
            REASON = ctx.info.get("GL_RENDERER", "")
        except Exception as exc:  # pas de carte graphique utilisable
            REASON = f"{type(exc).__name__}: {exc}"
            gpu = None
    _SHARED.append(gpu)
    return gpu


class GpuGlobe:
    """Le programme de la carte graphique, les cartes de la planete en
    textures (refaites quand elles changent : leur numero), le cadre ou se
    dessine l'image."""

    def __init__(self, ctx) -> None:
        import moderngl

        self.mgl = moderngl
        self.ctx = ctx
        nt = len(TERRAINS)
        self.nw = len(globe.WARP_SCALES) * globe.WARP_WAVES
        self.prog = ctx.program(vertex_shader=_VERT, fragment_shader=_frag(nt, self.nw, len(NAMES) + 1))
        quad = ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4").tobytes())
        self.vao = ctx.vertex_array(self.prog, [(quad, "2f", "pos")])
        self._members: dict = {}
        self._set("palette", [tuple(float(v) for v in c) for c in _PALETTE.reshape(-1, 3)])
        self._set("rescolors", [(0.0, 0.0, 0.0)] + [tuple(float(v) for v in COLORS[n]) for n in NAMES])
        for unit, name in enumerate(_UNITS):
            self._set(name, unit)
        self.planet = None
        self.tex: dict = {}
        # Ce qui est dans chaque texture (une copie : on n'envoie que les
        # rangees qui changent).
        self._copies: dict = {}
        # Les cartes des zones deja envoyees (Planet.zone_owner...).
        self._zone_src = None
        self._zone_rows = None
        # Les rangees de saisons deja envoyees (world._hex_season : des listes
        # remplacees entieres, jamais modifiees sur place).
        self._season_lines = None
        self.gens: dict = {}
        self.fbo = None
        self.fbo_size = None
        # Les points par pixel, choisis par taille d'ecran (_calibrate).
        self.ss: dict = {}
        self.draw_s = 0.0
        # Le style realiste (reel_gl), prepare a sa premiere image ; l'image
        # qu'on n'attend pas (_send, take) et l'heure de son depart.
        self.realistic = None
        self.mail = None
        self.mail_at = None
        self.mail_wait = 0.045

    def _set(self, name: str, value) -> None:
        """Une variable du programme (absente si le programme ne s'en sert
        pas : le compilateur l'a retiree)."""
        member = self._members.get(name)
        if member is None and name not in self._members:
            try:
                member = self.prog[name]
            except KeyError:
                member = None
            self._members[name] = member
        if member is not None:
            member.value = value

    def _upload(self, name: str, arr: np.ndarray, dtype: str) -> None:
        """La carte `arr` (rangees x colonnes [x composantes]) dans sa
        texture, lue case par case (sans lissage) : creee, ou seules ses
        rangees qui ont change sont renvoyees (le brouillard qui avance d'une
        case, une zone qui bouge : quelques rangees, pas toute la planete)."""
        arr = np.ascontiguousarray(arr)
        h, w = arr.shape[:2]
        comps = 1 if arr.ndim == 2 else arr.shape[2]
        tex = self.tex.get(name)
        old = self._copies.get(name)
        if tex is None or old is None or old.shape != arr.shape or old.dtype != arr.dtype:
            if tex is not None:
                tex.release()
            tex = self.ctx.texture((w, h), comps, arr.tobytes(), dtype=dtype)
            tex.filter = (self.mgl.NEAREST, self.mgl.NEAREST)
            tex.repeat_x = tex.repeat_y = False
            self.tex[name] = tex
            self._copies[name] = arr.copy()
        else:
            diff = old != arr
            if diff.ndim == 3:
                diff = diff.any(axis=2)
            for r0, r1 in _runs(np.flatnonzero(diff.any(axis=1))):
                tex.write(arr[r0:r1].tobytes(), viewport=(0, r0, w, r1 - r0))
                old[r0:r1] = arr[r0:r1]
        tex.use(_UNITS.index(name))

    def _zones(self, planet) -> None:
        """Les zones (le peuple et son camp ; les opacites), renvoyees par
        rangees : seules celles ou une des quatre cartes de sync_zones a
        change (sync_zones remplace ses cartes, il ne les modifie jamais sur
        place : on compare l'ancienne a la nouvelle, et la meme est sautee).
        Un monde de 1536 x 768 cases : 25 ms tout refait, 3 ms ainsi."""
        h = planet.height
        src = (planet.zone_owner, planet.zone_group, planet.zone_inner, planet.zone_alpha)

        def ids(r0, r1):
            out = np.empty((r1 - r0, planet.width, 2), dtype=np.int16)
            out[..., 0] = src[0][r0:r1]
            out[..., 1] = src[1][r0:r1]
            return out

        def ops(r0, r1):
            out = np.empty((r1 - r0, planet.width, 2), dtype=np.uint8)
            out[..., 0] = np.clip(np.rint(src[2][r0:r1] * 255.0), 0, 255)
            # L'opacite d'une case : arrondie vers le bas, comme le processeur.
            out[..., 1] = np.clip(src[3][r0:r1] * 255.0, 0, 255).astype(np.uint8)
            return out

        prev = self._zone_src
        rows_now = getattr(planet, "zone_rows", None)
        if prev is None or "zid" not in self.tex or prev[0].shape != src[0].shape:
            # Tout renvoyer (la copie gardee ne dit plus ce qu'il y a dedans).
            self._copies.pop("zid", None)
            self._copies.pop("zop", None)
            self._upload("zid", ids(0, h), "i2")
            self._upload("zop", ops(0, h), "f1")
        else:
            # Hors des rangees d'une zone (avant ou maintenant), les deux
            # cartes valent rien partout : seules celles-la se comparent.
            if rows_now is None or self._zone_rows is None:
                cand = np.arange(h)
            else:
                cand = np.union1d(self._zone_rows, rows_now)
            changed = np.zeros(len(cand), dtype=bool)
            for k, (new, old) in enumerate(zip(src, prev)):
                if not len(cand) or new is old or (k == 1 and new is src[0] and old is prev[0]):
                    # La meme carte (ou le camp qui est le peuple, deja compare).
                    continue
                changed |= (new[cand] != old[cand]).any(axis=1)
            for name, pack in (("zid", ids), ("zop", ops)):
                tex = self.tex[name]
                for r0, r1 in _runs(cand[changed]):
                    tex.write(pack(r0, r1).tobytes(), viewport=(0, r0, planet.width, r1 - r0))
                tex.use(_UNITS.index(name))
        self._zone_src = src
        self._zone_rows = rows_now
        colors = np.asarray(planet.zone_colors, dtype=np.float32).reshape(-1, 3)
        self._upload("zcolors", colors[None, :, :], "f4")

    def _bind(self, planet) -> None:
        """Les cartes de cette planete, chacune renvoyee quand son numero
        change (la saison, le brouillard, les zones, les champs, les
        ressources montrees)."""
        w, h = planet.width, planet.height
        gens = self.gens
        if planet is not self.planet:
            self.planet = planet
            gens.clear()
            self._zone_src = None
            self._set("W", w)
            self._set("H", h)
            tx, ty = globe._warp_terms(w)
            self._set("warpx", [tuple(float(v) for v in t) for t in tx])
            self._set("warpy", [tuple(float(v) for v in t) for t in ty])
            water, coast, soil = planet._shape_codes()
            cells = np.zeros((h, w, 4), dtype=np.uint8)
            cells[..., 0] = soil
            cells[..., 1] = planet.terr
            flags = (water > 0.5).astype(np.uint8) | ((coast > 0.5).astype(np.uint8) << 1)
            cells[..., 2] = flags | (np.minimum(planet.river_size, 3).astype(np.uint8) << 2)
            self._upload("cells", cells, "u1")
        else:
            self.tex["cells"].use(_UNITS.index("cells"))

        def fresh(name, gen) -> bool:
            if gens.get(name, ()) != gen:
                gens[name] = gen
                return True
            for tex in _GROUPS.get(name, (name,)):
                self.tex[tex].use(_UNITS.index(tex))
            return False

        if fresh("seasons", planet.season_gen()):
            self._seasons(planet)
        if fresh("fogt", planet.fog_gen):
            self._upload("fogt", planet.fog, "u1")
        if fresh("zid", planet.zone_gen):
            self._zones(planet)
        if fresh("fields", planet._fields_gen):
            grid = np.zeros((h, w), dtype=np.uint8)
            for cell in planet._fields_key or ():
                col, row = cell[0], cell[1]
                if 0 <= row < h:
                    left = cell[2] if len(cell) > 2 else 1.0
                    grid[row, col % w] = max(1, min(255, round(left * 255)))
            self._upload("fields", grid, "f1")
        res_on = bool(planet.res_on and planet.world.resources)
        if fresh("res", planet.res_hidden if res_on else None):
            if res_on:
                self._upload("res", self._resources(planet), "f4")
            else:
                self._upload("res", np.zeros((1, 1, 2), dtype=np.float32), "f4")

    def _seasons(self, planet) -> None:
        """La saison de chaque case. La saison avance par rangees entieres
        (world.spread_season remplace la liste d'une rangee, il ne la modifie
        jamais sur place) : seules les rangees dont la liste a change sont
        renvoyees, sans refaire la carte de toute la planete chaque semaine
        (Planet.seasons : 1,5 ms sur un grand monde)."""
        lines = planet.shown_seasons()[0]
        old = self._season_lines
        tex = self.tex.get("seasons")
        if tex is None or old is None or len(old) != len(lines) or planet.height != len(lines):
            self._copies.pop("seasons", None)
            self._upload("seasons", planet.seasons().astype(np.uint8, copy=False), "u1")
        else:
            w = planet.width
            changed = np.array([a is not b for a, b in zip(lines, old)], dtype=bool)
            for r0, r1 in _runs(np.flatnonzero(changed)):
                rows = np.empty((r1 - r0, w), dtype=np.uint8)
                for i, line in enumerate(lines[r0:r1]):
                    # Une rangee d'une seule saison (le cas de toutes) : sans
                    # lire ses cases une a une.
                    first = line[0]
                    rows[i] = first if line.count(first) == w else np.fromiter(line, np.uint8, w)
                tex.write(rows.tobytes(), viewport=(0, r0, w, r1 - r0))
            tex.use(_UNITS.index("seasons"))
        self._season_lines = list(lines)

    @staticmethod
    def _resources(planet) -> np.ndarray:
        """Par case : la ressource la plus forte que le joueur connait (son
        indice dans NAMES + 1 ; 0 : aucune) et son opacite (la regle de
        globe_draw.Planet._resources)."""
        h, w = planet.height, planet.width
        out = np.zeros((h, w, 2), dtype=np.float32)
        best = np.zeros((h, w), dtype=np.float32)
        for i, name in enumerate(NAMES):
            layer = planet.world.resources.get(name)
            if not layer or name in planet.res_hidden:
                continue
            v = np.frombuffer(layer, dtype=np.uint8).reshape(h, w) / np.float32(255.0)
            win = (v > best) & (v >= 0.15)
            out[..., 0][win] = i + 1
            best = np.where(win, v, best)
        out[..., 1] = np.where(best >= 0.15, 0.25 + 0.55 * best, 0.0)
        return out

    def draw(self, layer: pygame.Surface, planet, yaw, pitch, roll, cx, cy, focal, dist, hud: int, later: bool = False) -> None:
        """La planete et le fond de l'espace dans `layer` (toute la surface) :
        les memes couleurs que globe_draw et Renderer._paint_background, le
        brouillard net. Les rivieres, le lisere et l'atlas se posent apres.
        Son contexte est rendu courant le temps du dessin (deux cartes
        graphiques ouvertes, les tests : chacune dessine dans le sien).
        later (le style realiste, au repos : l'eau, les nuages, une saison qui
        glisse) : l'image se fait pendant que le jeu continue, `layer` ne
        change pas ; take() la prend quand elle est arrivee."""
        self.mail_at = None
        with self.ctx:
            self._draw(layer, planet, yaw, pitch, roll, cx, cy, focal, dist, hud, later)

    def _draw(self, layer: pygame.Surface, planet, yaw, pitch, roll, cx, cy, focal, dist, hud: int, later: bool = False) -> None:
        w, h = layer.get_size()
        self._bind(planet)
        px = hex_screen_px(planet.world, focal, dist)
        limb = focal / max(1e-2, (dist * dist - 1.0)) ** 0.5
        self._set("yaw", float(yaw))
        self._set("pitch", float(pitch))
        self._set("roll", float(roll))
        self._set("cx", float(cx))
        self._set("cy", float(cy))
        self._set("focal", float(focal))
        self._set("dist", float(dist))
        self._set("hud", float(hud))
        self._set("gain", float(max(1.0, px / EDGE_SLOPE)))
        self._set("zone_edge", float(planet.zone_edge))
        self._set("icx", float(int(cx)))
        self._set("icy", float(int(cy)))
        ring = limb < max(w, h) * 2.4
        self._set("r_fog", float(max(1, int(limb + 1))) if ring else -1.0)
        self._set("r_ring", float(int(limb + 6)) if ring else -1.0)
        self._set("limb", float(limb))
        self._set("far", int(px < SHAPE_MIN_PX))
        trade = bool(planet.trade_on)
        res_on = bool(planet.res_on and planet.world.resources)
        self._set("trade", int(trade))
        self._set("resm", int(not trade and res_on))
        self._set("grey", int(not trade and not res_on and planet.zones_on and (planet.realm_on or bool(planet.turn_pick))))
        self._set("plain", int(planet.zones_on and not trade and not res_on))
        self._set("has_fields", int(bool(planet._fields_key)))
        masks = layer.get_masks()
        direct = layer.get_bitsize() == 32 and layer.get_pitch() == w * 4 and masks[0] in (0xFF0000, 0xFF)
        self._set("swap", int(direct and masks[0] == 0xFF0000))
        if self.fbo_size != (w, h):
            if self.fbo is not None:
                self.fbo.release()
            self.fbo = self.ctx.simple_framebuffer((w, h), components=4)
            self.fbo_size = (w, h)
        if reel.on():
            start = time.perf_counter()
            self._draw_realistic(planet, (w, h), yaw, pitch, roll, cx, cy, focal, dist, hud, limb, trade, res_on, int(direct and masks[0] == 0xFF0000))
            if later and direct:
                self._send(w, h)
            else:
                self._read(layer, direct, w, h)
            self.draw_s = time.perf_counter() - start
            return
        ss = self.ss.get((w, h))
        if ss is None:
            ss = self.ss[(w, h)] = self._calibrate()
        self._set("ss", ss)
        start = time.perf_counter()
        self.fbo.use()
        self.vao.render(self.mgl.TRIANGLE_STRIP)
        self._read(layer, direct, w, h)
        self.draw_s = time.perf_counter() - start

    def _send(self, w: int, h: int) -> None:
        """L'image part vers la memoire sans qu'on l'attende (`take` la prend
        quelques images plus tard)."""
        if self.mail is None or self.mail.size != w * h * 4:
            if self.mail is not None:
                self.mail.release()
            self.mail = self.ctx.buffer(reserve=w * h * 4, dynamic=True)
        self.fbo.read_into(self.mail, components=4, alignment=1)
        self.mail_at = time.perf_counter()

    def take(self, layer) -> bool:
        """L'image envoyee par draw(later=True), dans la surface : vrai si
        elle a eu le temps d'arriver (mail_wait)."""
        start = time.perf_counter()
        if self.mail_at is None or start - self.mail_at < self.mail_wait:
            return False
        view = layer.get_view("2")
        with self.ctx:
            self.mail.read_into(view)
        del view
        self.mail_at = None
        late = time.perf_counter() - start > MAIL_LATE
        self.mail_wait = min(MAIL_MOST, self.mail_wait + 0.016) if late else max(MAIL_LEAST, self.mail_wait - 0.0004)
        return True

    def beat(self) -> int:
        """Le mouvement du style realiste (reel_gl.Realistic.beat) ; 0 : rien
        ne bouge."""
        return self.realistic.beat() if self.realistic is not None and reel.on() else 0

    def prepare(self, planet, size) -> None:
        """SOUS L'ECRAN DE CHARGEMENT (app.play) : le style realiste lit sa
        planete et mesure la carte graphique, sur une foret vue de pres."""
        if not reel.wanted():
            return
        w, h = size
        with self.ctx:
            self._bind(planet)
            if self.realistic is None:
                self._realistic()
            # L'essai se fait a decouvert (les nuages coutent peu) : le vrai
            # brouillard se renvoie au premier dessin.
            self._upload("fogt", np.full((planet.height, planet.width), 2, dtype=np.uint8), "u1")
            self.gens.pop("fogt", None)
            fbo = self.ctx.simple_framebuffer((w, h), components=4)
            try:
                self.realistic.prepare(planet, fbo, (w, h))
            finally:
                fbo.release()

    def _realistic(self) -> None:
        colors = [(0.0, 0.0, 0.0)] + [tuple(float(v) for v in COLORS[n]) for n in NAMES]
        self.realistic = reel_gl.Realistic(self, len(colors), colors)

    def _read(self, layer, direct: bool, w: int, h: int) -> None:
        """L'image de la carte graphique dans la surface pygame."""
        if direct:
            view = layer.get_view("2")
            self.fbo.read_into(view, components=4, alignment=1)
            del view
        else:
            data = self.fbo.read(components=4, alignment=1)
            layer.blit(pygame.image.frombuffer(data, (w, h), "RGBA"), (0, 0))

    def _draw_realistic(self, planet, size, yaw, pitch, roll, cx, cy, focal, dist, hud, limb, trade, res_on, swap) -> None:
        """Le style realiste (reel_gl) : les memes cartes de la partie, un
        autre dessin."""
        if self.realistic is None:
            self._realistic()
        camera = {
            "yaw": float(yaw), "pitch": float(pitch), "roll": float(roll), "cx": float(cx), "cy": float(cy),
            "focal": float(focal), "dist": float(dist), "hud": float(hud), "limb": float(limb),
        }
        modes = {
            "trade": int(trade), "resm": int(not trade and res_on),
            "grey": int(not trade and not res_on and planet.zones_on and (planet.realm_on or bool(planet.turn_pick))),
            "plain": int(planet.zones_on and not trade and not res_on), "has_fields": int(bool(planet._fields_key)), "swap": swap,
        }
        self.realistic.draw(planet, self.fbo, size, camera, modes)

    def _calibrate(self) -> int:
        """Deux points par cote (des bords lisses) si la carte graphique les
        dessine assez vite, sinon un seul."""
        self.fbo.use()
        self._set("ss", 2)
        times = []
        for _ in range(4):
            start = time.perf_counter()
            self.vao.render(self.mgl.TRIANGLE_STRIP)
            self.ctx.finish()
            times.append(time.perf_counter() - start)
        times.sort()
        return 2 if times[1] <= SS_BUDGET else 1
