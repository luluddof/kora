"""LE MONDE REALISTE, PAR LA CARTE GRAPHIQUE (2026-12-22) : ce que globe_gpu
dessine quand le style realiste est allume (reel.on).

Trois passes par image, toutes ancrees au monde (rien ne nage) :
  1. LES RIVIERES (_RIVER) : un petit trait par morceau de leurs lignes
     (reel.ribbons) ; chaque point garde sa distance au lit ;
  2. LA MATIERE (_MATTER) : pour chaque pixel, le lieu du globe, le vote des
     neuf centres (les sols, la mer, le brouillard : comme globe_gpu), le
     relief cuit (reel.relief_of) et ses ravins fins (gully), puis ce qu'il y
     a au sol : l'herbe, la terre, les arbres, la roche, la neige, le sable,
     l'eau ; il en sort une couleur, une hauteur, et ce qu'on sait du lieu ;
  3. LA LUMIERE (_LIGHT) : la pente de la hauteur a l'ecran, les ombres
     portees (la lumiere vient du nord-ouest), la mer, l'air au bord du globe.
De loin a pres, les memes formules : un detail plus petit qu'un pixel
s'efface dans sa moyenne (les etages de la texture de bruit), jamais un
palier. Les couleurs sont celles d'une photo d'avion, pas celles de
look.season_color.

LE MOUVEMENT : une saison en remplace une autre en glissant (_year), l'eau et
les nuages de l'inconnu bougent a peine, meme en pause (beat ; Reglages :
reel.moves). LA QUALITE : prepare, sous l'ecran de chargement, lit la planete
et mesure la carte graphique ; trop lente, l'image se dessine plus petite et
plus simple (fast), et trop lente encore, la carte d'avant revient.
"""

from __future__ import annotations

import math
import os
import time

import numpy as np

from src.kora import globe, nappe_gl, reel
from src.kora.globe import HEX_ROW_SHIFT, HEX_ROW_SQUASH
from src.kora.globe_draw import SHAPE_SIGMA, TERRAINS
from src.kora.layout import HUD_HEIGHT, focus_zoom_for
from src.kora.types import Terrain

# D'ou vient la lumiere (x vers la droite, y vers le bas de l'ecran, z vers
# l'oeil) : la meme pour le terrain et pour tout ce qui est pose dessus.
SUN = (-0.62, -0.58, 0.62)
# Le cote d'un cube de la texture de bruit ; il porte NOISE_CELLS vagues.
NOISE = 128
NOISE_CELLS = 4
# Le front des saisons s'etale sur tant de rangees (de chaque cote).
SEASON_BLUR = 7
# Une saison en remplace une autre a l'ecran en tant de secondes (a un tiers
# pres : un fondu qui ralentit). Le temps qui file raccourcit le fondu : deux
# semaines du jeu, pas plus (a la vitesse 5, une saison dure 1,3 seconde : un
# long fondu montrerait l'hiver en retard, et a moitie).
SEASON_EASE = 1.1
EASE_LEAST, EASE_WEEKS = 0.15, 2.2
# L'eau et les nuages : tant d'images par seconde (entre deux, la meme image) ;
# les nuages font tant de cases par seconde (un pixel, de pres).
BEAT = 12
YEAR_BEAT = 24
CLOUD_PACE = 0.018
# La qualite, choisie a la mesure (Realistic.prepare) : au plus tant de
# secondes par dessin, sinon la qualite reduite ; et celle-ci au plus tant,
# sinon la carte d'avant. On dessine au moins WAKE secondes avant de compter.
FULL_BUDGET = 0.0075
FAST_BUDGET = 0.016
FAST_SCALE = 0.66
WAKE = 0.18

# Ce qu'un sol porte : arbres, secheresse, roche, sable | marais, neige
# eternelle, toundra, ravins | jungle, dunes, savane, hauteur de la foret.
SOIL = {
    Terrain.PLAINE: ((0.07, 0.42, 0.02, 0.0), (0.0, 0.0, 0.0, 0.5), (0.0, 0.0, 0.0, 0.7)),
    Terrain.VALLEE: ((0.16, 0.04, 0.0, 0.0), (0.0, 0.0, 0.0, 0.3), (0.0, 0.0, 0.0, 0.8)),
    Terrain.STEPPE: ((0.015, 0.86, 0.05, 0.05), (0.0, 0.0, 0.0, 0.6), (0.0, 0.0, 0.0, 0.5)),
    Terrain.FORET: ((0.95, 0.15, 0.0, 0.0), (0.0, 0.0, 0.0, 0.6), (0.0, 0.0, 0.0, 1.0)),
    Terrain.COLLINE: ((0.14, 0.55, 0.30, 0.0), (0.0, 0.0, 0.0, 0.9), (0.0, 0.0, 0.0, 0.8)),
    Terrain.MONTAGNE: ((0.16, 0.55, 0.75, 0.0), (0.0, 0.16, 0.0, 1.0), (0.0, 0.0, 0.0, 0.8)),
    Terrain.SOMMET: ((0.0, 0.6, 1.0, 0.0), (0.0, 0.85, 0.0, 1.0), (0.0, 0.0, 0.0, 0.5)),
    Terrain.EAU: ((0.0, 0.4, 0.0, 0.1), (0.0, 0.0, 0.0, 0.3), (0.0, 0.0, 0.0, 0.5)),
    Terrain.COTE: ((0.05, 0.45, 0.02, 0.2), (0.0, 0.0, 0.0, 0.4), (0.0, 0.0, 0.0, 0.6)),
    Terrain.DESERT: ((0.0, 1.0, 0.25, 1.0), (0.0, 0.0, 0.0, 0.8), (0.0, 1.0, 0.0, 0.4)),
    Terrain.TOUNDRA: ((0.03, 0.5, 0.12, 0.0), (0.1, 0.0, 1.0, 0.5), (0.0, 0.0, 0.0, 0.4)),
    Terrain.GLACE: ((0.0, 0.5, 0.0, 0.0), (0.0, 1.0, 0.0, 0.15), (0.0, 0.0, 0.0, 0.0)),
    Terrain.MARAIS: ((0.30, 0.05, 0.0, 0.0), (1.0, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.7)),
    Terrain.JUNGLE: ((0.99, 0.0, 0.0, 0.0), (0.0, 0.0, 0.0, 0.7), (1.0, 0.0, 0.0, 1.3)),
    Terrain.SAVANE: ((0.10, 0.62, 0.03, 0.0), (0.0, 0.0, 0.0, 0.4), (0.0, 0.0, 1.0, 0.7)),
}

_VERT = """
#version 330
in vec2 pos;
void main() { gl_Position = vec4(pos, 0.0, 1.0); }
"""

# La camera, partagee par les trois passes.
_CAMERA = """
#version 330
const float PI = 3.14159265358979;
uniform float yaw, pitch, roll, cx, cy, focal, dist, hud;
// (un fondu qui accepte ses bornes a l'envers : smoothstep ne le promet pas)
float ramp(float a, float b, float x) { float t = clamp((x - a) / (b - a), 0.0, 1.0); return t * t * (3.0 - 2.0 * t); }
#define smoothstep ramp
uniform int W, H;
uniform vec2 screen;
bool ray(vec2 sp, out vec3 hit, out float far_, out float face) {
    // Le rayon de ce point de l'ecran : ou il touche le globe (repere de la
    // camera), son chemin, et s'il l'aborde de face (1) ou de biais (0).
    hit = vec3(0.0); far_ = 1.0; face = 0.0;
    vec3 d = normalize(vec3((sp.x - cx) / focal, (cy - sp.y) / focal, -1.0));
    float b = dist * d.z;
    float disc = b * b - (dist * dist - 1.0);
    if (disc < 0.0) return false;
    // Le petit chemin sans soustraire deux nombres voisins (net de tout pres).
    float t = (dist * dist - 1.0) / (-b + sqrt(disc));
    if (t <= 1e-4) return false;
    hit = vec3(d.x * t, d.y * t, dist + d.z * t);
    far_ = t; face = clamp(-dot(hit, d), 0.0, 1.0);
    return true;
}
vec3 to_world(vec3 h) {
    float cr = cos(roll), sr = sin(roll);
    h = vec3(h.x * cr + h.y * sr, -h.x * sr + h.y * cr, h.z);
    float cp = cos(pitch), sp = sin(pitch);
    h = vec3(h.x, h.y * cp + h.z * sp, -h.y * sp + h.z * cp);
    float cw = cos(yaw), sw = sin(yaw);
    return vec3(h.x * cw - h.z * sw, h.y, h.x * sw + h.z * cw);
}
"""

_RIVER_VERT = _CAMERA + """
in vec2 corner;
in vec3 from_; in vec3 to_; in vec2 half_; in float turn; in float size;
flat out vec2 a; flat out vec2 b; flat out vec2 v_half; flat out vec2 v_px; flat out vec2 v_size;
uniform float reach;
vec3 seen(vec3 p) {
    float cw = cos(yaw), sw = sin(yaw);
    p = vec3(p.x * cw + p.z * sw, p.y, -p.x * sw + p.z * cw);
    float cp = cos(pitch), sp = sin(pitch);
    p = vec3(p.x, p.y * cp - p.z * sp, p.y * sp + p.z * cp);
    float cr = cos(roll), sr = sin(roll);
    return vec3(p.x * cr - p.y * sr, p.x * sr + p.y * cr, p.z);
}
void main() {
    vec3 p = seen(from_), q = seen(to_);
    // Derriere le globe : rien.
    if (min(p.z, q.z) * dist < 0.995) { gl_Position = vec4(2.0, 2.0, 2.0, 1.0); return; }
    a = vec2(cx + focal * p.x / (dist - p.z), cy - focal * p.y / (dist - p.z));
    b = vec2(cx + focal * q.x / (dist - q.z), cy - focal * q.y / (dist - q.z));
    float px = focal / (dist - 0.5 * (p.z + q.z)) * 6.28318530718 / float(W);
    float r = reach * px + 1.0;
    vec2 along = b - a; float l = length(along);
    along = l > 1e-3 ? along / l : vec2(1.0, 0.0);
    vec2 s = mix(a - along * r, b + along * r, corner.x) + vec2(-along.y, along.x) * r * (corner.y * 2.0 - 1.0);
    gl_Position = vec4(s / screen * 2.0 - 1.0, 0.0, 1.0);
    v_half = half_; v_size = vec2(size, turn); v_px = vec2(px, 1.0 / max(l * l, 1e-6));
}
"""
_RIVER_FRAG = """
#version 330
flat in vec2 a; flat in vec2 b; flat in vec2 v_half; flat in vec2 v_px; flat in vec2 v_size;
uniform float reach, shy;
out vec4 o;
void main() {
    // La distance (en cases) au trait, son ampleur a cet endroit, la direction
    // du cours sur la carte (plus 8 : le point est a sa gauche), sa taille.
    vec2 p = gl_FragCoord.xy - a, e = b - a;
    float t = clamp(dot(p, e) * v_px.y, 0.0, 1.0);
    float d = length(p - e * t) / v_px.x;
    if (d > reach) discard;
    float h = mix(v_half.x, v_half.y, t);
    o = vec4(d, h, v_size.y + (e.x * p.y - e.y * p.x > 0.0 ? 8.0 : 0.0), v_size.x);
    // Deux cours qui se touchent : le plus proche de son lit l'emporte.
    // (shy : un affluent qui se jette laisse la place au cours ou il va)
    gl_FragDepth = clamp((d - h + shy * (1.0 - v_size.x)) * 0.4 / reach + 0.3, 0.0, 1.0);
}
"""

# La texture de bruit : 128 tranches cote a cote ; r et g deux nuages de
# quatre echelles, b des couronnes d'arbres, a le numero de l'arbre.
_NOISE = """
#version 330
uniform int N, across;
out vec4 o;
uint mix_(uint x) { x ^= x >> 16; x *= 0x7feb352dU; x ^= x >> 15; x *= 0x846ca68bU; x ^= x >> 16; return x; }
uvec3 h3(ivec3 p, int m, int seed) {
    p = ((p % m) + m) % m;
    uint a = mix_(uint(p.x) + 131U * uint(p.y) + 17161U * uint(p.z) + 7919U * uint(seed + m));
    uint b = mix_(a + 0x9e3779b9U), c = mix_(b + 0x9e3779b9U);
    return uvec3(a, b, c);
}
vec3 r3(ivec3 p, int m, int seed) { return vec3(h3(p, m, seed)) / 4294967295.0; }
float grad(vec3 x, int m, int seed) {
    ivec3 i = ivec3(floor(x)); vec3 f = x - floor(x);
    vec3 u = f * f * f * (f * (f * 6.0 - 15.0) + 10.0);
    float s = 0.0;
    for (int k = 0; k < 8; k++) {
        ivec3 c = ivec3(k & 1, (k >> 1) & 1, k >> 2);
        vec3 g = r3(i + c, m, seed) * 2.0 - 1.0;
        vec3 w = mix(1.0 - u, u, vec3(c));
        s += w.x * w.y * w.z * dot(g, f - vec3(c));
    }
    return s;
}
float cloud(vec3 p, int seed) {
    float s = 0.0, a = 1.0; int m = """ + str(NOISE_CELLS) + """;
    for (int k = 0; k < 4; k++) { s += a * grad(p * float(m), m, seed + k * 101); a *= 0.55; m *= 2; }
    return 1.0 / (1.0 + exp(-5.6 * s));
}
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    ivec3 q = ivec3(p.x % N, p.y % N, (p.y / N) * across + p.x / N);
    vec3 x = (vec3(q) + 0.5) / float(N);
    const int M = 16;
    vec3 y = x * float(M); ivec3 i = ivec3(floor(y)); vec3 f = y - floor(y);
    float near_ = 9.0, id = 0.0;
    for (int a = -1; a <= 1; a++) for (int b = -1; b <= 1; b++) for (int c = -1; c <= 1; c++) {
        ivec3 e = ivec3(a, b, c); vec3 h = r3(i + e, M, 5);
        vec3 d = vec3(e) + 0.15 + 0.7 * h - f; float r = 0.62 + 0.62 * h.z; float l = dot(d, d) / (r * r);
        if (l < near_) { near_ = l; id = h.x; }
    }
    o = vec4(cloud(x, 1), cloud(x, 40), sqrt(max(0.0, 1.0 - near_)), id);
}
"""


def _matter(nt: int, nw: int, nres: int, fast: bool = False) -> str:
    """Le sol, l'eau, les nuages, les zones (la grande passe). fast : la qualite
    reduite (moins de ravins fins, pas de cimes une a une)."""
    return _CAMERA + f"""
uniform usampler2D cells;
uniform usampler2D fogt;
uniform sampler2D fields;
uniform sampler2D res;
uniform vec3 rescolors[{nres}];
uniform sampler2D ground;    // la hauteur du relief, en cases (ses etages : de loin)
uniform sampler2D flow;      // l'eau qui passe (0 a 1)
uniform sampler2D climate;   // r profondeur de la mer, g temperature, b humidite
uniform sampler2D year;      // par rangee : la part de chaque saison
uniform sampler3D noise3;
uniform sampler2D fogm;      // r ce qu'on connait, g ce qu'on voit ; leurs etages adoucis
uniform sampler2DArray soils;  // ce que portent les sols (SOIL), et leurs etages : le pays alentour
uniform sampler2D rivers;    // la passe des rivieres : distance, demi-largeur, direction, taille
uniform vec4 warpx[{nw}];
uniform vec4 warpy[{nw}];
uniform float fine, gain;
uniform int plain, resm, grey, has_fields;
uniform float drift;         // le chemin des nuages, en cases
layout(location=0) out vec4 o_color;   // la couleur (racine), l'eau
layout(location=1) out float o_high;   // la hauteur, en cases
layout(location=2) out vec4 o_state;   // connu, en vue, creux, neige
layout(location=3) out vec4 o_over;    // la zone, le champ ou la ressource

const float CASE = 6.28318530718;
const float KK = {-0.5 / (SHAPE_SIGMA * SHAPE_SIGMA)};
// (Une constante du programme, ecrite dans son texte, doublait le temps du
// dessin avec certaines suites d'instructions : 4,8 ms au lieu de 1,6.)
uniform vec4 SOIL[{3 * nt}];

vec3 S(float r, float g, float b) {{ return pow(vec3(r, g, b) / 255.0, vec3(2.2)); }}
int wrapc(float c) {{ int i = int(c); return i - W * int(floor(float(i) / float(W))); }}
float g_fp;   // la taille d'un pixel, en cases (le pire sens)
vec3 g_p;     // le point du globe, tourne (la grille du bruit ne se voit pas)
const mat3 TURN = mat3(0.36, 0.48, -0.80, -0.80, 0.60, 0.0, 0.48, 0.64, 0.60);
const mat3 TILT = mat3(0.7071, 0.5, 0.5, -0.7071, 0.5, 0.5, 0.0, -0.7071, 0.7071);
vec4 nz(float len) {{
    // Le bruit dont la plus grande vague fait `len` cases.
    return textureLod(noise3, g_p * (float(W) / (CASE * {float(NOISE_CELLS)} * len)), log2({NOISE / NOISE_CELLS} * g_fp / len));
}}
vec4 nzs(float len, vec3 shift) {{
    return textureLod(noise3, TILT * g_p * (float(W) / (CASE * {float(NOISE_CELLS)} * len)) + shift, log2({NOISE / NOISE_CELLS} * g_fp / len));
}}
vec4 nzb(float len, vec3 shift, float soft_) {{
    return textureLod(noise3, g_p * (float(W) / (CASE * {float(NOISE_CELLS)} * len)) + shift, max(soft_, log2({NOISE / NOISE_CELLS} * g_fp / len)));
}}
// Ce qu'il reste d'un detail de `len` cases quand un pixel en fait g_fp.
float kept(float len) {{ return 1.0 - smoothstep(0.22, 0.7, g_fp / len); }}
float cover(float share, float n, float soft_, float len) {{
    // Une couverture (des bois, de la neige) : des taches nettes de pres, leur
    // part moyenne de loin. n : un bruit etale entre 0 et 1.
    float k = kept(len);
    float s = mix(0.45, soft_, k);
    return mix(share, smoothstep(1.0 - share - s, 1.0 - share + s, n + (share - 0.5) * 2.0 * s), k);
}}

vec2 uv_of(vec2 q) {{ return vec2((q.x + 0.5) / float(W), (q.y + 0.5) / float(H)); }}
float high_soft(vec2 q) {{
    // La hauteur du relief : lisse quand on l'agrandit (B-spline).
    vec2 size = vec2(textureSize(ground, 0));
    vec2 st = uv_of(q) * size - 0.5; vec2 i = floor(st), f = st - i;
    vec2 w0 = (1.0 - f) * (1.0 - f) * (1.0 - f) / 6.0, w1 = (4.0 - 6.0 * f * f + 3.0 * f * f * f) / 6.0;
    vec2 w3 = f * f * f / 6.0, w2 = 1.0 - w0 - w1 - w3;
    vec2 a = w0 + w1, b = w2 + w3;
    vec2 pa = (i - 0.5 + w1 / a) / size, pb = (i + 1.5 + w3 / b) / size;
    return a.y * (a.x * textureLod(ground, pa, 0.0).r + b.x * textureLod(ground, vec2(pb.x, pa.y), 0.0).r)
         + b.y * (a.x * textureLod(ground, vec2(pa.x, pb.y), 0.0).r + b.x * textureLod(ground, pb, 0.0).r);
}}

vec2 h2(vec2 p) {{
    p.x = mod(p.x, 65536.0);
    vec3 q = fract(vec3(p.xyx) * vec3(0.1031, 0.1030, 0.0973)); q += dot(q, q.yzx + 33.33);
    return fract((q.xx + q.yz) * q.zy);
}}
float ravines(vec2 q, vec2 slope, float cl, float strength, float sharp, float level, out vec2 bent) {{
    // LES RAVINS FINS : des rides qui suivent la plus forte pente (celle du
    // relief, puis celle des rides plus grandes : elles se ramifient). Une
    // ride plus fine que quelques pixels s'efface. Leur grille a un nombre
    // entier de cases autour du monde (pas de couture), moindre vers les poles
    // (level) : elles y gardent leur forme.
    float turns = floor(float(W) * 2.5 * exp2(-0.5 * level));
    float f = 2.5, h = 0.0, pace = turns / (float(W) * 2.5); bent = vec2(0.0);
    for (int o = 0; o < {2 if fast else 4}; o++) {{
        float see = smoothstep(2.5, 7.0, 1.0 / (g_fp * f));
        if (see <= 0.0) break;
        vec2 s = slope + bent; float sl = length(s);
        vec2 dir = vec2(-s.y, s.x) / max(sl, 1e-4);
        vec2 at = vec2((q.x + 0.5) * pace, q.y) * f; vec2 ip = floor(at), fp = at - ip;
        float c = 0.0, sn = 0.0, sum = 0.0;
        for (int i = -1; i <= 1; i++) for (int j = -1; j <= 1; j++) {{
            vec2 e = vec2(i, j); vec2 id = vec2(mod(ip.x + e.x + turns, turns), ip.y + e.y + float(o) * 1931.0 + level * 577.0);
            vec2 pp = fp - e - 0.15 - 0.7 * h2(id);
            float w = exp(-2.2 * dot(pp, pp)); sum += w;
            float m = dot(pp * vec2(cl / pace, 1.0), dir) * 6.2832;
            c += cos(m) * w; sn += sin(m) * w;
        }}
        float str = strength * see * smoothstep(0.015, 0.5, sl);
        float v = c / sum;
        // (une crete vive entre deux ravins, la ou la terre est nue)
        h += str / f * mix(v, 1.0 - 1.7 * sqrt(max(0.0, 0.5 - 0.5 * v)), sharp);
        bent -= str * 6.2832 * dir * sn / sum * 0.75;
        f *= 2.0; turns *= 2.0; strength *= 0.82;
    }}
    return h;
}}
float gully(vec2 q, vec2 slope, float cl, float strength, float sharp, out vec2 bent) {{
    float level = clamp(-2.0 * log2(cl), 0.0, 9.0), l0 = floor(level), t = smoothstep(0.80, 1.0, level - l0);
    float h = ravines(q, slope, cl, strength, sharp, l0, bent);
    if (t > 0.0) {{ vec2 b; h = mix(h, ravines(q, slope, cl, strength, sharp, l0 + 1.0, b), t); bent = mix(bent, b, t); }}
    return h;
}}
const float CROWN = 0.047;   // l'ecart entre deux cimes, en cases (3 pixels au plus pres)
vec3 canopy(vec2 at, float alive, float cone, float small_) {{
    // LES CIMES : une par case d'une grille tremblee (chaque rangee a son
    // propre pas : ni couture au tour du monde, ni cimes ecrasees vers les
    // poles), de tailles inegales, au bord dechire (at est deja tremble).
    // Rend la cime (0..1), son bombe (un dome, ou un cone : les resineux),
    // son numero.
    float jy = at.y / CROWN, j0 = floor(jy); vec3 best = vec3(0.0);
    for (int j = -1; j <= 1; j++) {{
        float row = j0 + float(j);
        float n = max(8.0, floor(float(W) / CROWN * max(0.05, cos(PI / 2.0 - (row + 0.5) * CROWN * PI / float(H - 1)))));
        float jx = at.x / float(W) * n + 0.5 * mod(row, 2.0), i0 = floor(jx);
        for (int i = -1; i <= 1; i++) {{
            vec2 id = vec2(mod(i0 + float(i), n), row);
            vec2 a = h2(id), b = h2(id + 311.7);
            float live = smoothstep(0.0, 0.25, alive * 1.22 - b.x);
            if (live <= 0.0) continue;
            vec2 d = vec2(jx - i0 - float(i), jy - row) - 0.5 - (a - 0.5) * 0.8;
            float r = (0.40 + 0.55 * b.y * b.y + 0.12 * a.y) * (0.6 + 0.4 * live) * small_, l = length(d) / r;
            if (l >= 1.0) continue;
            float up = mix(sqrt(1.0 - l * l), 1.15 * (1.0 - l), cone) * (0.55 + 0.75 * r);
            best.x = max(best.x, clamp((1.0 - l) * r * CROWN / g_fp + 0.4, 0.0, 1.0));
            if (up > best.y) best.yz = vec2(up, fract(a.x * 91.7 + b.x * 13.1));
        }}
    }}
    return best;
}}
float edge(float v, float at) {{ return clamp(0.5 + (v - at) * gain, 0.0, 1.0); }}
{nappe_gl.CAMPS}{nappe_gl.LAND}

float clouds(vec3 P) {{
    // LES NUAGES DE L'INCONNU : des bandes le long des paralleles, tordues en
    // volutes ; ils derivent, tres lentement (drift : en cases).
    vec4 cw = nz(150.0);
    vec3 roll_ = vec3(P.x, P.y * 1.9, P.z) + (cw.rgb - 0.5) * 0.42;
    float wind = float(W) / (CASE * {float(NOISE_CELLS)});
    vec3 go = vec3(0.80, 0.10, 0.59) * drift / {float(NOISE_CELLS)};
    vec4 c0 = textureLod(noise3, (roll_ * wind + go) / 62.0, max(1.6, log2({NOISE / NOISE_CELLS} * g_fp / 62.0)));
    vec4 c1 = textureLod(noise3, (roll_ * wind + go * 1.35) / 17.0 + 0.3, max(1.6, log2({NOISE / NOISE_CELLS} * g_fp / 17.0)));
    vec4 c2 = nzb(2.4, vec3(0.1, 0.9, 0.6) + go * 0.55 / 2.4, 2.4);
    return c0.r * 0.50 + c1.r * 0.32 + c2.g * 0.18;
}}
// Sombres (2026-12-22, en jouant) : clairs, ils se confondaient avec la neige,
// et le pays connu n'etait qu'une miette sombre dans une boule blanche.
vec3 mist(float puff) {{ return mix(S(82.0, 91.0, 104.0), S(134.0, 142.0, 151.0), smoothstep(0.22, 0.80, puff)); }}

void main() {{
    o_color = vec4(0.0); o_high = 0.0; o_state = vec4(0.0); o_over = vec4(0.0);
    vec2 sp = floor(gl_FragCoord.xy) + 0.5;
    vec3 hit; float far_, face;
    if (sp.y < hud || !ray(sp, hit, far_, face)) return;
    vec3 P = to_world(hit);
    float lon = atan(P.x, P.z), lat = asin(clamp(P.y, -1.0, 1.0));
    float xf = (lon + PI) * (float(W) / (2.0 * PI)) - 0.5;
    float yf = (PI / 2.0 - lat) * (float(H - 1) / PI);
    float cl = max(0.12, cos(lat));
    float fp0 = far_ / focal * float(W) / (2.0 * PI);
    g_fp = fp0 / max(0.22, face); g_p = TURN * P;
    float k = 1.0 / g_fp;

    // --- le lieu : le terrain deforme du jeu (globe.warp), puis un bord plus
    // fin (moins d'un cinquieme de case) pour les cotes et les lisieres.
    float dx = 0.0, dy = 0.0, tame = min(1.0, cl * cl * 2.6);
    for (int i = 0; i < {nw}; i++) {{
        // (vers les poles, ses ondes courtes se serrent avec les colonnes : des
        // stries, des cotes en dents de scie ; on les y calme)
        dx += warpx[i].w * sin(warpx[i].x * xf + warpx[i].y * yf + warpx[i].z) * mix(1.0, tame, smoothstep(0.3, 0.9, abs(warpx[i].x)));
        dy += warpy[i].w * sin(warpy[i].x * xf + warpy[i].y * yf + warpy[i].z) * mix(1.0, tame, smoothstep(0.3, 0.9, abs(warpy[i].x)));
    }}
    float m = min(1.0, {globe.WARP_MAX} / (sqrt(dx * dx + dy * dy) + 1e-9));
    vec2 q = vec2(xf + dx * m, yf + dy * m / {HEX_ROW_SQUASH});
    vec4 e1 = nz(1.7), e2 = nzs(0.5, vec3(0.31, 0.17, 0.77));
    vec2 rag = (e1.rg - 0.5) * 0.46 + (e2.rg - 0.5) * 0.22;
    // Pres des poles, une case est une aiguille : on prend ses voisines de
    // gauche et de droite plus loin (tant de colonnes), sinon les cotes y
    // font des dents de scie.
    float fine_ = cl + (e1.b - 0.5) * 0.12, leap = clamp(floor(1.0 / max(fine_, 0.04)), 1.0, 24.0);
    rag.x *= mix(1.0, 1.0 / cl, smoothstep(0.62, 0.35, cl));
    vec2 v = q + rag;

    // --- le vote des neuf centres
    float rc = roundEven(v.y);
    float ws[9]; ivec2 at[9]; float wsum = 0.0; int n = 0;
    for (int j = -1; j <= 1; j++) {{
        int r = clamp(int(rc) + j, 0, H - 1);
        float shift = (r & 1) == 1 ? {HEX_ROW_SHIFT} : -{HEX_ROW_SHIFT};
        float cc = roundEven(v.x - shift);
        float ddy = (v.y - float(r)) * {HEX_ROW_SQUASH};
        for (int i = -1; i <= 1; i++) {{
            float c = cc + float(i) * leap; float ddx = (v.x - (c + shift)) / leap;
            float w = exp((ddx * ddx + ddy * ddy) * KK);
            ws[n] = w; at[n] = ivec2(wrapc(c), r); wsum += w; n++;
        }}
    }}
    // Le brouillard et les zones : sans la dentelure des sols.
    float zs[9]; ivec2 zt[9]; vec2 zd[9]; float zsum = 0.0; n = 0; rc = roundEven(q.y);
    for (int j = -1; j <= 1; j++) {{
        int r = clamp(int(rc) + j, 0, H - 1);
        float shift = (r & 1) == 1 ? {HEX_ROW_SHIFT} : -{HEX_ROW_SHIFT};
        float cc = roundEven(q.x - shift);
        float ddy = (q.y - float(r)) * {HEX_ROW_SQUASH};
        for (int i = -1; i <= 1; i++) {{
            float c = cc + float(i); float ddx = q.x - (c + shift);
            float w = exp((ddx * ddx + ddy * ddy) * KK);
            zs[n] = w; zd[n] = 2.0 * KK * vec2(ddx, ddy * {HEX_ROW_SQUASH}); zt[n] = ivec2(wrapc(c), r); zsum += w; n++;
        }}
    }}
    for (int i = 0; i < 9; i++) zs[i] /= zsum;
    vec4 A = vec4(0.0), B = vec4(0.0), C = vec4(0.0);
    float wet = 0.0, shore = 0.0, land = 0.0, known = 0.0, seen = 0.0;
    for (int i = 0; i < 9; i++) {{
        ws[i] /= wsum;
        uvec4 cs = texelFetch(cells, at[i], 0);
        uint fg = texelFetch(fogt, zt[i], 0).r;
        known += fg >= 1u ? zs[i] : 0.0; seen += fg >= 2u ? zs[i] : 0.0;
        if ((cs.b & 1u) != 0u) wet += ws[i];
        else {{
            float w = ws[i] * sqrt(ws[i]); int c = int(cs.r) * 3;
            A += SOIL[c] * w; B += SOIL[c + 1] * w; C += SOIL[c + 2] * w; land += w;
            shore += (cs.b & 2u) != 0u ? w : 0.0;
        }}
    }}
    if (land > 0.0) {{ A /= land; B /= land; C /= land; shore /= land; }}
    if (known < 1e-4 && textureLod(fogm, uv_of(q), 2.0).r <= 0.0) {{
        // En pleine mer de nuages : rien d'autre a peindre.
        o_color = vec4(sqrt(mist(clouds(P))), 0.0); o_state = vec4(0.0, 0.0, 0.5, 0.0);
        return;
    }}

    // --- le climat, la saison, le relief
    vec2 uv = uv_of(q);
    vec4 cm = textureLod(climate, uv, max(0.0, log2(g_fp * 0.5)));
    float temp = cm.g * 1.2, rain = cm.b * cm.b * 4.0, depth = cm.r * cm.r;
    vec4 yr = textureLod(year, vec2(0.5, (v.y + (e1.g - 0.5) * 9.0 + 0.5) / float(H)), 0.0);
    float spring = yr.r, summer = yr.g, autumn = yr.b, winter = yr.a;
    float lod = log2(max(1e-3, g_fp * fine));
    float high = lod < 0.0 ? high_soft(q) : textureLod(ground, uv, lod).r;
    float wide = textureLod(ground, uv, max(lod + 1.5, 3.6)).r;
    float wider = textureLod(ground, uv, max(lod + 2.5, 5.2)).r;
    // Vers les poles, les cases de la carte sont des aiguilles : leur relief y
    // ferait une etoile. Il s'efface (la calotte est plate).
    float polar = smoothstep(0.06, 0.34, cl);
    high *= polar; wide *= polar; wider *= polar;
    float hollow = clamp((wide - high) * 3.0 + (wider - high) * 0.8, -1.0, 1.0);   // creux : +, crete : -
    float e = max(0.9 / fine, g_fp);
    vec2 slope = vec2(textureLod(ground, uv_of(q + vec2(e / cl, 0.0)), max(0.0, lod)).r - textureLod(ground, uv_of(q - vec2(e / cl, 0.0)), max(0.0, lod)).r,
                      textureLod(ground, uv_of(q + vec2(0.0, e)), max(0.0, lod)).r - textureLod(ground, uv_of(q - vec2(0.0, e)), max(0.0, lod)).r) / (2.0 * e) * polar;
    float stream = textureLod(flow, uv, max(0.0, lod - 1.0)).r;
    vec2 bent = vec2(0.0);
    float carve = B.w > 0.02 && wet < 0.6 ? gully(q, slope, cl, 0.17 * B.w, clamp(0.25 + 0.45 * A.w + 0.35 * A.z, 0.0, 0.8), bent) : 0.0;
    float steep = length(slope + bent * 0.7);
    // De loin, les pentes se moyennent : le relief est rehausse d'autant.
    float push = mix(1.0, 2.1, smoothstep(0.08, 0.7, g_fp));

    // --- la riviere : la distance au lit
    vec4 rv = texelFetch(rivers, ivec2(gl_FragCoord.xy), 0);
    // (sa largeur varie : des resserres, des elargis ; ses rives sont
    // dechirees ; un ruisseau reste un ruisseau, un fleuve un fleuve)
    vec4 n1 = nzs(5.0, vec3(0.13, 0.71, 0.29)), n2 = nz(1.1), n3 = nzs(0.32, vec3(0.5, 0.2, 0.9));
    vec4 n4 = nzs(0.11, vec3(0.9, 0.3, 0.6));
    vec4 nr = nzs(2.1, vec3(0.61, 0.07, 0.43));
    float own = rv.g * (0.62 + 0.80 * nr.r) , half_ = max(own, 0.46 * fp0 * (0.8 + 0.55 * rv.a));
    float off = rv.a > 0.0 ? max(0.0, rv.r + ((n3.r - 0.5) * 0.55 + (n4.r - 0.5) * 0.30 * kept(0.11)) * own) : 9.0;
    float bed = rv.a > 0.0 ? smoothstep(half_ + 0.55 * g_fp, half_ - 0.55 * g_fp, off) * clamp(own / half_ * 1.5, 0.35, 1.0) : 0.0;
    float bank = rv.a > 0.0 ? max(0.0, off - own) : 9.0;
    vec4 n0 = nzs(26.0, vec3(0.77, 0.33, 0.11));
    float grain = n3.r - 0.5;

    // --- LES LIMITES DE CLIMAT : la couleur du sol (l'herbe, le sable, la
    // savane) se fond sur quelques cases dans celle du pays voisin, avec des
    // iles ; les arbres d'une foret, eux, restent dans leurs cases (le sol du
    // jeu compte), mais son bord s'ouvre de clairieres et le pays voisin
    // recoit des bois.
    vec4 nb = nzs(3.1, vec3(0.37, 0.91, 0.53));
    vec2 uvs = uv_of(q + ((n1.rg - 0.5) * 5.0 + (nb.rg - 0.5) * 3.4) / vec2(max(cl, 0.2), 1.0));
    float lods = max(1.9, log2(max(g_fp, 1e-3)) + 1.0);
    vec4 As = textureLod(soils, vec3(uvs, 0.0), lods), Bs = textureLod(soils, vec3(uvs, 1.0), lods), Cs = textureLod(soils, vec3(uvs, 2.0), lods);
    // (le meme, sur une dizaine de cases : l'approche d'un pays)
    vec2 uvf = uv_of(q + ((n0.rg - 0.5) * 16.0 + (n1.ba - 0.5) * 7.0) / vec2(max(cl, 0.2), 1.0));
    vec4 Af = textureLod(soils, vec3(uvf, 0.0), max(3.9, lods)), Cf = textureLod(soils, vec3(uvf, 2.0), max(3.3, lods));
    A.y = mix(A.y, mix(As.y, Af.y, 0.55), 0.70); A.w = mix(A.w, mix(As.w, Af.w, 0.3), 0.50);
    B.z = mix(B.z, Bs.z, 0.50); C.z = mix(C.z, mix(Cs.z, Cf.z, 0.5), 0.70);
    // De loin (une case : quelques pixels), le bord des forets suit de grands
    // caprices : le jeu les limite sur un parallele, a la regle.
    float gust = (n0.b * 0.45 + n1.g * 0.35 + nb.r * 0.20 - 0.5) * 3.2 * smoothstep(0.12, 0.42, Af.x), away = 0.88 * smoothstep(0.07, 0.20, g_fp) * step(1e-6, land);
    A.x = mix(A.x, smoothstep(0.35, 0.65, Af.x + gust), away);
    C.x = mix(C.x, smoothstep(0.25, 0.75, Cf.x + gust), away);
    C.z = mix(C.z, smoothstep(0.10, 0.90, Cf.z - gust), away);
    // (la lisiere serpente : des avancees, des anses d'une demi-case)
    A.x = clamp(A.x + (nb.g * 0.40 + n2.r * 0.60 - 0.5) * 5.0 * A.x * (1.0 - A.x), 0.0, 1.0);
    float forest_ = smoothstep(0.25, 0.75, A.x), sparse = 0.0;   // la foret qui s'eclaircit vers la savane
    if (land > 0.0) {{
        float open_ = 1.0 - forest_, ahead = max(As.x * 0.9, Af.x * 1.1) + (n0.b - 0.5) * 0.35;
        // Des bois en avant de la foret ; des clairieres dans sa lisiere.
        A.x += open_ * smoothstep(0.12, 0.62, ahead) * mix(0.42, 0.62, smoothstep(0.05, 0.3, g_fp)) * smoothstep(0.47, 0.64, nb.r * 0.50 + n1.g * 0.25 + n2.g * 0.25) * (1.0 - A.w * 0.6);
        sparse = (1.0 - open_) * smoothstep(0.86, 0.35, min(As.x + 0.10, Af.x + 0.18));
        A.x -= (1.0 - open_) * mix(0.40, 0.62, smoothstep(0.05, 0.3, g_fp)) * sparse * smoothstep(0.50, 0.64, nb.g * 0.45 + n1.b * 0.25 + n2.r * 0.30);
        A.x = clamp(A.x, 0.0, 1.0);
        C.x = mix(C.x, max(C.x, Cs.x), 0.5 * open_);
    }}

    // --- l'herbe et la terre
    // La saison seche des pays chauds : l'hiver du jeu y roussit l'herbe et y
    // ternit les arbres (il compte autant qu'ailleurs, il doit se voir) ; les
    // pluies du printemps et de l'ete les reverdissent. Pas dans la jungle.
    float warm_ = smoothstep(0.66, 0.80, temp) * (1.0 - A.w) * (1.0 - 0.9 * max(C.x, smoothstep(1.2, 1.9, rain) * (1.0 - C.z)));
    float thirst = warm_ * (winter + 0.30 * autumn), rains = warm_ * (0.8 * spring + summer);
    float dry = clamp(A.y + 0.34 * thirst - 0.12 * rains + (n0.r - 0.5) * 0.26 + (n1.r - 0.5) * 0.30 + (n2.g - 0.5) * 0.14 - hollow * 0.36 - smoothstep(0.08, 0.55, stream) * 0.42 + (0.8 - min(rain, 1.5)) * 0.26, 0.0, 1.0);
    vec3 lush = spring * S(98.0, 122.0, 58.0) + summer * S(92.0, 110.0, 54.0) + autumn * S(116.0, 112.0, 62.0) + winter * S(112.0, 108.0, 74.0);
    vec3 mid = spring * S(134.0, 140.0, 78.0) + summer * S(148.0, 140.0, 82.0) + autumn * S(154.0, 134.0, 80.0) + winter * S(142.0, 126.0, 90.0);
    vec3 straw = spring * S(170.0, 156.0, 104.0) + summer * S(188.0, 164.0, 108.0) + autumn * S(180.0, 150.0, 100.0) + winter * S(164.0, 144.0, 108.0);
    vec3 grass = dry < 0.5 ? mix(lush, mid, dry * 2.0) : mix(mid, straw, dry * 2.0 - 1.0);
    // La savane : verte a la saison des pluies, rousse ensuite.
    vec3 sav = mix(S(122.0, 126.0, 70.0), S(166.0, 143.0, 95.0), clamp(dry * 0.8 + 0.4 * winter + 0.15 * autumn - 0.25 * spring + (1.15 - rain) * 0.45, 0.0, 1.0));
    grass = mix(grass, sav, C.z * 0.85);
    vec3 tun = spring * S(118.0, 112.0, 82.0) + summer * S(112.0, 116.0, 74.0) + autumn * S(136.0, 98.0, 62.0) + winter * S(126.0, 118.0, 98.0);
    grass = mix(grass, mix(tun, S(138.0, 134.0, 118.0), smoothstep(0.5, 0.85, n2.r) * 0.6), B.z);
    grass = mix(grass, mix(S(168.0, 142.0, 92.0), S(188.0, 160.0, 108.0), n1.r * 0.6 + n2.g * 0.4), thirst * mix(0.45, 0.72, smoothstep(0.25, 0.7, dry)));
    // Un pays aride n'a plus d'herbe verte ; un pays chaud et mouille n'a pas
    // de paille (les vallees de la jungle).
    float arid = smoothstep(0.55, 0.22, rain) * smoothstep(0.40, 0.60, temp);
    float steamy = smoothstep(1.2, 1.9, rain) * smoothstep(0.62, 0.78, temp) * (1.0 - C.z);
    grass = mix(grass, mix(S(158.0, 132.0, 92.0), S(142.0, 116.0, 84.0), n1.r), arid * 0.80);
    grass = mix(grass, mix(S(78.0, 99.0, 50.0), S(102.0, 113.0, 62.0), n2.r * 0.5 + n1.r * 0.25 + n3.g * 0.25), steamy * 0.88);
    vec3 soil = mix(S(150.0, 128.0, 90.0), S(178.0, 150.0, 104.0), n1.g);
    float bare = smoothstep(0.62, 0.95, n2.r * 0.55 + n3.g * 0.25 + dry * 0.42 + min(steep, 0.6) * 0.35) * (1.0 - B.z * 0.6);
    vec3 col = mix(grass, soil, bare * 0.62);
    // Le pays change de terre d'une region a l'autre (rousse, grise).
    col *= mix(vec3(1.05, 0.97, 0.90), vec3(0.94, 1.0, 1.03), n0.g);
    col *= 1.0 + (n2.r - 0.5) * 0.16 + grain * 0.22 * kept(0.16) + (n4.r - 0.5) * 0.24 * kept(0.05);

    // --- le sable et ses dunes
    float erg = 0.0, dune = 0.0;
    if (A.w > 0.02) {{
        erg = C.y * smoothstep(0.42, 0.60, n0.g * 0.6 + n1.g * 0.4 - min(steep, 0.7) * 0.5);
        vec3 reg = mix(S(178.0, 146.0, 106.0), S(150.0, 122.0, 94.0), smoothstep(0.3, 0.8, n1.r));
        reg = mix(reg, S(196.0, 172.0, 132.0), smoothstep(0.55, 0.9, stream * 1.4 + hollow * 0.4));
        vec3 sand = mix(S(216.0, 178.0, 122.0), S(204.0, 152.0, 96.0), n0.r);
        // Des bandes de quarante rangees, chacune a son pas (fondues l'une
        // dans l'autre) : la houle des dunes garde sa longueur partout.
        float w1 = 0.0, band = q.y / 40.0, b0 = floor(band - 0.5), bf = smoothstep(0.35, 0.65, band - 0.5 - b0);
        for (int b = 0; b < 2; b++) {{
            float pace = max(0.12, cos(PI / 2.0 - (b0 + float(b) + 0.5) * 40.0 * PI / float(H - 1)));
            vec2 u = vec2(q.x * pace, q.y) + (e1.rg - 0.5) * 0.9;
            float a1 = dot(u, vec2(0.83, 0.55)) * 17.0 + (n2.r - 0.5) * 5.0;
            w1 += abs(fract(a1 / 6.2832) * 2.0 - 1.0) * (b == 0 ? 1.0 - bf : bf);
        }}
        dune = erg * pow(w1, 1.6) * kept(0.37);
        vec3 des = mix(reg, sand, erg);
        des *= 1.0 + (n2.g - 0.5) * 0.14 + (w1 - 0.5) * 0.10 * erg * kept(0.37);
        col = mix(col, des, A.w);
    }}

    // Au sec, l'eau rare dessine tout : le fond des ravins est pale (le sable
    // qu'elle y laisse), les cotes entre eux sont sombres et nues.
    float ribs = clamp(carve / (0.05 * max(B.w, 0.08)), -1.0, 1.0);
    float sere = max(A.w, arid * 0.8) * (1.0 - erg) * smoothstep(0.10, 0.34, steep);
    col = mix(col, mix(S(116.0, 88.0, 66.0), S(140.0, 108.0, 80.0), n2.g), sere * smoothstep(-0.10, 0.65, ribs + (n3.r - 0.5) * 0.6) * 0.75);
    col = mix(col, S(204.0, 176.0, 132.0), sere * smoothstep(-0.10, -0.60, ribs) * 0.55);
    col = mix(col, S(206.0, 180.0, 138.0), max(A.w, arid * 0.6) * (1.0 - erg) * smoothstep(0.38, 0.62, stream + (n3.g - 0.5) * 0.10) * 0.65);

    // --- la roche : les pentes raides, les cretes
    float cliff = steep * push;
    float stony = clamp(smoothstep(0.62 - 0.46 * A.z, 1.15 - 0.65 * A.z, cliff + (n2.g - 0.5) * 0.35 + (n3.r - 0.5) * 0.25 - hollow * 0.30) * (0.25 + A.z + 0.45 * A.w)
                      + A.z * A.z * smoothstep(-0.25, 0.45, -hollow + (n3.r - 0.5) * 0.5 + (n1.g - 0.5) * 0.4) * 0.85, 0.0, 1.0);
    // (au desert, les hauteurs et les pentes sont nues ; le sable est en bas)
    stony = max(stony, A.w * (1.0 - erg) * 0.85 * smoothstep(0.20, 0.55, min(cliff, 0.6) * 0.8 - hollow * 0.45 + (n2.g - 0.5) * 0.35 + (n3.r - 0.5) * 0.30));
    vec3 rock = mix(S(106.0, 101.0, 96.0), S(146.0, 137.0, 125.0), n2.r) * mix(vec3(1.0), vec3(0.90, 0.95, 1.02), winter);
    // Au desert, la roche nue et ses bancs, en escalier sur les pentes.
    float bed_ = abs(fract(high * 9.0 + n1.r * 2.0 + n3.r * 0.35) * 2.0 - 1.0);
    rock = mix(rock, mix(S(128.0, 98.0, 74.0), S(172.0, 134.0, 98.0), mix(0.5, smoothstep(0.25, 0.75, bed_), kept(0.10))), A.w * 0.9);
    rock *= 0.92 + 0.22 * n3.g;
    // Pres des sommets, plus d'herbe verte : des eboulis, un gazon ras.
    float alp = smoothstep(0.25, 0.8, A.z) * smoothstep(-0.25, 0.35, (high - wider) * 0.8 - hollow * 0.4 + (n2.g - 0.5) * 0.7 + B.y);
    col = mix(col, mix(S(134.0, 122.0, 92.0), S(152.0, 140.0, 118.0), n3.g) * (0.9 + 0.2 * n1.r), alp * 0.8 * (1.0 - A.w));
    col = mix(col, rock, stony * 0.9);

    // --- la greve des rivieres
    // Les bancs : la ou le cours s'elargit, d'un cote puis de l'autre ; ils
    // mordent sur l'eau. Entre deux, la rive est humide et sombre.
    float wideriver = smoothstep(1.4, 3.0, rv.a);
    float shoalside = rv.a > 1.5 ? smoothstep(0.50, 0.68, nr.g * 0.62 + n2.g * 0.38 + 0.05 * dry) * (1.0 - B.x) : 0.0;
    float inwater = shoalside * smoothstep(0.42, 0.62, off / max(half_, 1e-4) + (n3.g - 0.5) * 0.5) * smoothstep(half_ + g_fp, half_, off) * kept(0.16);
    bed *= 1.0 - inwater;
    float gravel = rv.a > 0.0 ? max(inwater, shoalside * smoothstep(0.07 + 0.09 * wideriver, 0.0, bank + (n3.r - 0.5) * 0.10)) * mix(0.25, 1.0, kept(0.22)) : 0.0;
    float muddy = rv.a > 0.0 ? smoothstep(0.075, 0.0, bank) * (1.0 - gravel) * kept(0.10) : 0.0;
    col = mix(col, col * vec3(0.60, 0.64, 0.58), muddy * 0.75);
    col = mix(col, mix(S(182.0, 168.0, 138.0), S(158.0, 144.0, 116.0), n4.g) * (0.86 + 0.14 * smoothstep(0.0, 0.05, bank)), gravel * 0.9);

    // --- les arbres
    float frost = temp - 0.10 * max(0.0, high - 0.4);
    float line = smoothstep(0.16, 0.30, frost + (n1.r - 0.5) * 0.08);
    float damp = smoothstep(0.14, 0.60, stream) * (1.0 - smoothstep(0.55, 1.0, A.y) * 0.45) + max(hollow, 0.0) * 0.35;
    // (une rive boisee par morceaux, jamais une haie)
    float river_side = rv.a > 0.0 ? exp(-bank * bank * 16.0) * (0.75 - 0.25 * A.w) * smoothstep(0.34, 0.60, n2.r * 0.45 + nb.g * 0.55) : 0.0;
    float lushness = (smoothstep(0.75, 1.6, rain) * (0.05 + 0.12 * C.z) + 0.13 * steamy) * (1.0 - A.w) * (1.0 - B.x);
    float share = clamp(A.x + lushness + (1.0 - A.x) * clamp(damp * 0.30 * (1.0 - A.w) + river_side * 0.55, 0.0, 0.8) * (1.0 - B.z), 0.0, 1.0);
    // Un pays ouvert reste ouvert : des bosquets, jamais une foret (le sol du
    // jeu compte, le joueur le lit a l'ecran).
    float most_ = mix(0.30, 0.44, smoothstep(0.05, 0.3, g_fp)) + steamy * (0.08 + 0.35 * river_side);
    share = mix(most_ * (1.0 - exp(-share * 1.25 / most_)), share, forest_);
    share *= 1.0 - gravel;
    share *= line * (1.0 - stony * 0.8) * (1.0 - B.y) * (1.0 - 0.75 * erg);
    share = mix(share, share * (0.55 + 0.9 * n1.g), 1.0 - smoothstep(0.75, 0.95, share) * 0.72);
    // Des bosquets : une masse au bord effiloche, peu d'arbres seuls.
    float spread = n2.r * 0.42 + n3.r * 0.30 + e1.g * 0.10 + n4.r * 0.18;
    spread = clamp((spread - 0.5) * 1.75 + 0.5, 0.0, 1.0);
    float thick = share < 0.004 ? 0.0 : cover(share, spread, mix(0.20, 0.17, smoothstep(0.35, 0.85, share)), 0.4);
    float near_ = {"0.0" if fast else "1.0 - smoothstep(0.22, 0.52, g_fp / 0.052)"};
    float snowy = smoothstep(0.76, 0.60, temp);
    float hot = max(C.x, smoothstep(0.74, 0.84, temp));
    // L'hiver, la foret s'ouvre : des clairieres de neige, larges et rares.
    float frozen = winter * snowy;
    thick *= 1.0 - frozen * 0.92 * smoothstep(0.670, 0.712, n2.g * 0.58 + n1.g * 0.24 + n3.r * 0.18);
    // LES ESSENCES : des resineux au froid (et par taches au tempere), des
    // feuillus ailleurs, une broussaille claire et basse au sec.
    float kin = (0.56 - temp) * 1.5 + (n1.g * 0.45 + nb.r * 0.35 + n3.g * 0.20 - 0.5) * 1.3 + (n4.b - 0.5) * 0.35 * kept(0.11);
    float cold = smoothstep(-0.10, 0.10, kin) * (1.0 - hot);
    float scrub = clamp(smoothstep(0.62, 0.30, rain) + 0.45 * smoothstep(0.55, 0.85, A.y), 0.0, 1.0) * (1.0 - smoothstep(0.55, 0.85, A.x)) * (1.0 - cold);
    float naked = winter * (1.0 - cold) * (1.0 - hot);
    vec3 cr = near_ > 0.0 && thick > 0.01 ? canopy(vec2(xf, yf) + (n4.rg - 0.5) * 0.034, thick, cold, 1.0 - 0.25 * scrub - 0.16 * naked * snowy) : vec3(0.0, 0.0, 0.5);
    float dome = min(cr.y, 1.0);
    // (les deux se melent arbre par arbre, la ou ils se rencontrent)
    cold = mix(cold, smoothstep(-0.05, 0.05, kin + (cr.z - 0.5) * 0.45) * (1.0 - hot), near_);
    float wood = mix(thick * mix(0.94, 0.84, naked * snowy), cr.x * smoothstep(0.0, 0.25, thick), near_) * (1.0 - 0.10 * naked) * (1.0 - 0.18 * scrub);
    float under = thick * smoothstep(0.35, 0.9, thick);
    // Leurs teintes : par pays (n1), par bosquet (n3), par arbre (cr.z).
    float hue = clamp(0.5 + (n2.g - 0.5) * 0.9 + (n3.g - 0.5) * 0.7, 0.0, 1.0);
    vec3 fall = mix(mix(S(98.0, 92.0, 48.0), S(116.0, 88.0, 46.0), hue), S(142.0, 102.0, 50.0), 0.55 * smoothstep(0.60, 0.80, n3.r * 0.6 + n1.r * 0.4) + 0.30 * near_ * smoothstep(0.70, 0.95, cr.z));
    vec3 leaf = spring * mix(S(82.0, 104.0, 50.0), S(98.0, 116.0, 58.0), hue) + summer * mix(S(54.0, 78.0, 38.0), S(74.0, 96.0, 46.0), hue)
              + autumn * fall + winter * mix(S(90.0, 84.0, 80.0), S(110.0, 103.0, 97.0), hue);
    leaf = mix(leaf, mix(mix(S(45.0, 56.0, 31.0), S(60.0, 70.0, 38.0), hue), mix(S(18.0, 42.0, 36.0), S(31.0, 57.0, 46.0), hue), winter), cold);
    leaf = mix(leaf, mix(mix(S(38.0, 62.0, 32.0), S(54.0, 76.0, 36.0), hue), S(76.0, 92.0, 48.0), smoothstep(0.45, 0.72, n1.g * 0.55 + n2.r * 0.45) * 0.75), hot);
    leaf = mix(leaf, mix(S(92.0, 100.0, 52.0), S(112.0, 108.0, 60.0), hue), C.z * (1.0 - C.x) * 0.8);
    leaf = mix(leaf, mix(S(112.0, 110.0, 68.0), S(134.0, 124.0, 80.0), hue), scrub * 0.85);
    leaf = mix(leaf, mix(S(112.0, 98.0, 66.0), S(138.0, 118.0, 78.0), hue), thirst * (0.62 - 0.40 * river_side) * (1.0 - cold));
    leaf *= (0.86 + 0.28 * n1.r) * (0.84 + 0.32 * n3.g) * mix(1.0, 0.80 + 0.40 * cr.z, near_) * (1.0 + (n4.g - 0.5) * mix(0.75, 0.40, near_) * kept(0.06));
    // Des arbres clairsemes ont la couleur du pays (le fond reste calme).
    leaf = mix(leaf, sqrt(leaf * grass), max(0.45 * smoothstep(0.75, 0.25, share), 0.55 * sparse));
    // L'ombre entre les cimes : la meme part, vue ou moyennee.
    leaf *= mix(0.90, 0.68 + 0.36 * dome, near_);
    col = mix(col, leaf * 0.62, under * 0.80);
    col = mix(col, leaf, wood);

    // --- le marais : l'eau noire entre les roseaux
    float pool = 0.0;
    if (B.x > 0.02) {{
        pool = B.x * cover(0.30, n2.r * 0.6 + n3.g * 0.4, 0.05, 0.4);
        vec3 reed = mix(S(92.0, 98.0, 58.0), S(120.0, 112.0, 70.0), n3.r) * mix(vec3(1.0), vec3(1.12, 1.0, 0.86), autumn + winter);
        col = mix(col, reed, B.x * 0.75 * (1.0 - wood));
        col = mix(col, S(38.0, 50.0, 46.0), pool * (1.0 - wood * 0.6));
    }}

    // --- les champs des villages : des parcelles
    float field = 0.0;
    if (has_fields == 1) {{
        float fany = 0.0, fval = 0.0;
        for (int i = 0; i < 9; i++) {{ float f = texelFetch(fields, at[i], 0).r; fany += (f > 0.0 ? 1.0 : 0.0) * ws[i]; fval += f * ws[i]; }}
        field = smoothstep(0.30, 0.42, fany) * clamp((fval / max(1e-6, fany) - 0.22) / 0.3, 0.0, 1.0);
        if (field > 0.0) {{
            vec2 u = vec2(q.x * cl, q.y); u = vec2(u.x * 0.94 + u.y * 0.34, -u.x * 0.34 + u.y * 0.94) * vec2(4.2, 7.0) + rag * 1.2;
            u.x += floor(u.y) * 0.37; vec2 id = h2(floor(u)); vec2 b = abs(fract(u) - 0.5);
            vec3 crop = spring * mix(S(112.0, 128.0, 60.0), S(142.0, 116.0, 80.0), id.x) + summer * mix(S(200.0, 172.0, 98.0), S(142.0, 142.0, 72.0), smoothstep(0.30, 0.95, id.x))
                      + autumn * mix(S(196.0, 164.0, 100.0), S(134.0, 104.0, 72.0), id.x) + winter * mix(S(132.0, 106.0, 78.0), S(120.0, 118.0, 74.0), id.x);
            crop *= 0.90 + 0.18 * id.y;
            crop = mix(crop, S(86.0, 96.0, 48.0), smoothstep(0.44, 0.5, max(b.x, b.y)) * 0.55 * kept(0.12));
            col = mix(col, crop, field * 0.92); wood *= 1.0 - field; pool *= 1.0 - field;
        }}
    }}

    // --- la neige : l'hiver, les hauteurs, les glaces
    float chill = temp - 0.13 * max(0.0, high - 0.5) - 0.05 * max(0.0, -hollow) + (n1.g - 0.5) * 0.10 + (n2.r - 0.5) * 0.05;
    float snow = winter * smoothstep(0.76, 0.60, chill) + (spring * 0.45 + autumn * 0.35) * smoothstep(0.42, 0.24, chill);
    snow = max(snow, smoothstep(0.02, 0.55, B.y - 0.62 * smoothstep(0.40, 1.15, cliff) * (1.0 - smoothstep(0.92, 1.0, B.y)) + (n2.r - 0.5) * 0.30 + (n3.g - 0.5) * 0.22 + 0.34 * clamp((high - wider) * 0.9, -0.7, 0.8) + 0.10 * max(0.0, hollow)) * smoothstep(0.0, 0.2, B.y));
    // Elle ne tient pas sur les pentes raides ni sur les cretes balayees : la
    // roche y perce ; elle comble les creux.
    // Les neiges eternelles s'accrochent mieux que celle de l'hiver.
    float bare_ = smoothstep(0.85, 1.60, cliff + (n3.r - 0.5) * 0.45 - hollow * 0.70);
    float blanket = winter * snow * (1.0 - B.y);   // un manteau : les petits ravins s'y noient
    col = mix(col, rock * 0.86, bare_ * snow * 0.8 * winter);
    snow = clamp(snow * (1.0 - mix(0.80 * smoothstep(0.70, 1.3, cliff), 0.92 * bare_, winter * (1.0 - 0.6 * B.y))), 0.0, 1.0);
    // (des plaques au bord net, effilochees : une neige floue passerait pour
    // des nuages)
    snow = cover(snow, n1.b * 0.20 + n2.g * 0.32 + n3.r * 0.20 + (n4.g - 0.5) * 0.14 * kept(0.11) + 0.04 + (0.5 + 0.5 * hollow) * 0.20, mix(0.26, 0.09, kept(0.16)), 0.4);
    // Sous les arbres, elle se voit entre les cimes ; un peu sur les branches.
    // (par grandes nappes : un semis de points clairs ferait du gravier)
    float powder = snow * winter * wood * mix(0.13, 0.03 + 0.36 * smoothstep(0.42, 0.68, n2.g * 0.55 + n3.r * 0.45), cold) * mix(0.8, 0.62 + 0.36 * smoothstep(0.30, 0.95, dome), near_);
    float white = max(snow * (1.0 - max(wood * 0.95, under * mix(0.10 + 0.25 * n2.r, 0.93, winter))), powder);
    vec3 flake = mix(S(226.0, 231.0, 238.0), S(204.0, 217.0, 232.0), smoothstep(0.0, 0.8, hollow));
    flake = mix(flake, mix(S(222.0, 231.0, 238.0), S(190.0, 210.0, 226.0), smoothstep(0.55, 0.8, n1.r) * 0.6), smoothstep(0.8, 1.0, B.y));
    // L'ombre des arbres sur la neige est bleue.
    flake = mix(flake, S(142.0, 166.0, 204.0), winter * clamp(under * 0.75 + 0.5 * smoothstep(0.02, 0.5, thick), 0.0, 1.0) * (1.0 - wood) * 0.8);
    col = mix(col, flake, white);

    // --- l'eau : la mer, les lacs, les rivieres
    float shoreline = wet - 0.5;
    float px_vote = g_fp * 0.8;
    float sea = smoothstep(-0.6 * px_vote, 0.6 * px_vote, shoreline);
    float sandy = shore * smoothstep(0.20, 0.45, 1.0 - stony) * (1.0 - B.y);
    float lake = smoothstep(0.003, 0.012, high) * smoothstep(0.06, 0.01, depth);
    sandy *= 1.0 - 0.65 * lake;
    float beach = (1.0 - sea) * smoothstep(-0.20, -0.06, shoreline + (n3.g - 0.5) * 0.10) * sandy;
    col = mix(col, mix(S(208.0, 188.0, 146.0), S(188.0, 166.0, 124.0), n3.r), beach * 0.85 * (1.0 - white));
    float off_shore = smoothstep(0.5, 1.0, wet);
    float tropic = smoothstep(0.55, 0.85, temp);
    float deep = clamp(off_shore * (0.34 + 0.20 * n1.g) + depth * 2.3 + (n1.r - 0.5) * 0.12 + (n0.r - 0.5) * 0.10 + (1.0 - tropic) * 0.10, 0.0, 1.0);
    // Un lac (plus haut que la mer) : sombre, sans haut-fond clair.
    deep = max(deep, lake * (0.36 + 0.40 * off_shore)); tropic *= 1.0 - lake * 0.7;
    vec3 shoal = mix(S(74.0, 116.0, 122.0), S(84.0, 162.0, 164.0), tropic);
    vec3 shelf = mix(S(36.0, 76.0, 98.0), S(34.0, 98.0, 124.0), tropic);
    vec3 abyss = mix(S(18.0, 42.0, 68.0), S(14.0, 44.0, 82.0), tropic);
    vec3 blue = mix(shoal, shelf, smoothstep(0.0, 0.34, deep));
    blue = mix(blue, abyss, smoothstep(0.25, 0.85, deep));
    float foam = sea * smoothstep(0.075, 0.02, shoreline + (n3.r - 0.5) * 0.05) * smoothstep(0.35, 0.62, e2.g + 0.15) * kept(0.12) * (1.0 - B.y) * (1.0 - lake);
    blue = mix(blue, S(222.0, 232.0, 232.0), foam * 0.75);
    col = mix(col, blue, sea);
    // La riviere : claire sur ses bords, profonde au milieu ; l'hiver, prise
    // de glace dans les pays froids.
    bed *= 1.0 - sea;
    float mid_ = clamp(1.0 - off / max(half_, 1e-4), 0.0, 1.0) * smoothstep(0.6, 2.2, half_ / max(g_fp, 1e-4)) + 0.42 * smoothstep(2.2, 0.6, half_ / max(g_fp, 1e-4));
    float deepness = clamp(mid_ * 1.35 + (nr.r - 0.5) * 0.5 + (n2.g - 0.5) * 0.4 - shoalside * 0.35 + 0.10 * wideriver, 0.0, 1.0);
    vec3 stream_ = mix(S(92.0, 108.0, 98.0), S(70.0, 94.0, 98.0), smoothstep(0.0, 0.32, deepness));
    stream_ = mix(stream_, S(42.0, 66.0, 76.0), smoothstep(0.28, 0.85, deepness));
    // Le ciel s'y mire par nappes.
    stream_ = mix(stream_, S(96.0, 120.0, 132.0), 0.30 * smoothstep(0.50, 0.68, n2.b * 0.55 + n3.b * 0.45) * smoothstep(1.0, 3.0, half_ / g_fp));
    stream_ *= 1.0 + (n4.g - 0.5) * 0.16 * kept(0.05);
    stream_ = mix(stream_, S(66.0, 98.0, 92.0), B.x * 0.5);
    float ice = winter * smoothstep(0.62, 0.44, temp + (n2.g - 0.5) * 0.12);
    stream_ = mix(stream_, S(206.0, 220.0, 228.0), ice * smoothstep(0.75, 0.25, mid_ + (n3.g - 0.5) * 0.7));
    col = mix(col, stream_, bed);
    float water = max(sea, max(bed, pool * 0.7 * (1.0 - snow)));

    // --- la hauteur : le relief, ses ravins, les dunes, les cimes, le lit
    float top = high * push + carve * (1.0 - 0.75 * blanket) + dune * 0.075;
    // (la masse d'un bois, ses bosses, puis ses cimes : fines, peu marquees)
    float crown = (1.0 - field) * (1.0 - bed) * mix(1.0, C.w, 0.6) * (1.0 - 0.55 * scrub) * (1.0 - 0.30 * naked);
    top += crown * (thick * (0.020 + (n3.r - 0.5) * 0.030) * kept(0.16) + thick * (n4.r - 0.5) * 0.045 * kept(0.07) * (1.0 - near_) + near_ * wood * dome * mix(0.011, 0.016, cold));
    top += (n4.g - 0.5) * 0.008 * kept(0.05) * (1.0 - thick);
    top += (n3.g - 0.5) * 0.018 * kept(0.16) * (1.0 - snow * 0.6);
    top -= bed * 0.05 * kept(0.12) + (1.0 - smoothstep(0.0, 0.10, bank)) * 0.02 * kept(0.12) * (1.0 - bed);
    top = mix(top, 0.0, sea);

    // --- la zone et sa frontiere, la ressource
    float border = 0.0;
    {_overlay_code()}

    // --- l'inconnu : une mer de nuages au-dessus du sol
    float veil = 0.0;
    if (known < 0.999 || textureLod(fogm, uv, 2.0).r < 0.98) {{
        float puff = clouds(P);
        // Jamais au-dela de ce qui est connu : le nuage deborde DANS le connu,
        // et s'y effiloche.
        float soft_ = min(known, textureLod(fogm, uv, 1.2).r + (0.5 - puff) * 0.35 * smoothstep(0.5, 0.7, known));
        veil = known <= 0.5 ? 1.0 : min(1.0 - smoothstep(0.50, 0.96, soft_), mix(1.0, 0.6, smoothstep(0.55, 0.9, known)));
        // LE BORD DU PAYS CONNU ONDULE (2026-12-22, le testeur : "une pilule",
        // "des hexagones decoupes dans les nuages") : ce qu'on connait est fait
        // de disques a six cotes ; les nuages y entrent en langues, de quelques
        // cases, et jettent leur ombre sur la terre (la neige s'en detache).
        float afar = smoothstep(0.03, 0.30, g_fp);
        vec2 sway = (vec2(nzs(11.0, vec3(0.4)).r, nzs(11.0, vec3(0.9, 0.1, 0.6)).g) - 0.5) * 9.0
                  + (vec2(nzs(4.5, vec3(0.7)).g, nzs(4.5, vec3(0.2, 0.8, 0.5)).r) - 0.5) * 4.0;
        float held = min(textureLod(fogm, uv, 2.0).r, textureLod(fogm, uv + sway / vec2(float(W), float(H)), 1.6).r);
        veil = max(veil, afar * smoothstep(0.74, 0.46, held + (nz(2.5).g - 0.5) * 0.45));
        col *= mix(vec3(1.0), vec3(0.50, 0.54, 0.62), smoothstep(0.99, 0.55, held) * (0.35 + 0.65 * afar));
        col = mix(col, mist(puff), veil);
        water *= 1.0 - veil; o_over.a *= 1.0 - veil; border *= step(veil, 0.6);
    }}
    o_color = vec4(sqrt(clamp(col, 0.0, 1.0)), water);
    o_high = top;
    // LE BORD DE CE QU'ON VOIT : la lumiere baisse sur deux cases, sans trait.
    vec2 sh = vec2(0.65 / float(W), 0.65 / float(H));
    float sight = 0.25 * (textureLod(fogm, uv + sh, 1.0).g + textureLod(fogm, uv - sh, 1.0).g
                        + textureLod(fogm, uv + vec2(sh.x, -sh.y), 1.0).g + textureLod(fogm, uv + vec2(-sh.x, sh.y), 1.0).g);
    sight = smoothstep(0.10, 0.90, sight + (n2.r - 0.5) * 0.10);
    o_state = vec4(1.0 - veil, sight, 0.5 + 0.5 * hollow, border);
}}
"""


def _overlay_code() -> str:
    """La ressource la plus forte (le vote de globe_gpu._frag), ou la nappe
    d'influence (nappe_gl.PAINT)."""
    return """
    if (resm == 1) {
        int rid[9]; float ra[9];
        for (int i = 0; i < 9; i++) { vec4 t = texelFetch(res, zt[i], 0); rid[i] = int(t.r); ra[i] = t.g; }
        int win = 0; float best = -1.0;
        for (int i = 0; i < 9; i++) {
            float s = 0.0; for (int j = 0; j < 9; j++) if (rid[j] == rid[i]) s += zs[j];
            if (s > best || (s == best && rid[i] < win)) { best = s; win = rid[i]; }
        }
        if (win > 0) {
            float sa = 0.0, sw = 0.0;
            for (int i = 0; i < 9; i++) if (rid[i] == win) { sa += ra[i] * zs[i]; sw += zs[i]; }
            o_over = vec4(rescolors[win] / 255.0, sa / max(1e-6, sw));
        }
    } else if (plain == 1) {
""" + nappe_gl.PAINT + """
    }
"""


_LIGHT = _CAMERA + f"""
const float CELLS = {float(NOISE_CELLS)}, TEXELS = {NOISE / NOISE_CELLS};
""" + """
uniform sampler2D m_color, m_high, m_state, m_over;
uniform sampler3D noise3;
uniform vec3 sun;
uniform float limb, time;   // time : en secondes (l'eau)
uniform int moving;
uniform int trade, resm, grey, plain, swap;
out vec4 color;
vec3 S(float r, float g, float b) { return pow(vec3(r, g, b) / 255.0, vec3(2.2)); }
float hash(vec2 p) { vec3 q = fract(vec3(p.xyx) * 0.1031); q += dot(q, q.yzx + 33.33); return fract((q.x + q.y) * q.z); }
ivec2 lim(ivec2 p) { return clamp(p, ivec2(0, int(hud)), ivec2(screen) - 1); }
float hh(ivec2 p) { return texelFetch(m_high, lim(p), 0).r; }

vec3 sky(vec2 sp) {
    // L'espace : noir, quelques etoiles, la lueur de l'air au bord du globe.
    vec3 c = S(9.0, 10.0, 14.0);
    vec2 cell = floor(sp / 23.0); float h = hash(cell);
    if (h > 0.90) {
        vec2 at = (cell + 0.2 + 0.6 * vec2(hash(cell + 7.1), hash(cell + 3.7))) * 23.0;
        float d = length(sp - at); c += vec3(0.75, 0.82, 1.0) * exp(-d * d * 1.6) * (h - 0.90) * 5.0;
    }
    float r = length(sp - vec2(cx, cy)) - limb;
    float thick = max(5.0, limb * 0.035);
    vec2 dir = normalize(sp - vec2(cx, cy));
    float day = 0.55 + 0.45 * dot(dir, normalize(sun.xy));
    c += S(118.0, 172.0, 236.0) * exp(-max(r, 0.0) / thick * 2.6) * day * 0.85;
    return c;
}

void main() {
    ivec2 p = ivec2(gl_FragCoord.xy);
    vec2 sp = vec2(p) + 0.5;
    vec3 hit; float far_, face;
    vec3 c;
    bool ok = sp.y >= hud && ray(sp, hit, far_, face);
    if (!ok) c = sp.y < hud ? S(14.0, 11.0, 9.0) : sky(sp);
    else {
        vec4 mc = texelFetch(m_color, p, 0), st = texelFetch(m_state, p, 0), ov = texelFetch(m_over, p, 0);
        vec3 base = mc.rgb * mc.rgb; float water = mc.a;
        float fp = far_ / focal * float(W) / (2.0 * PI);
        float h = texelFetch(m_high, p, 0).r;
        // La pente de la hauteur a l'ecran, en cases par case (vers le bord du
        // globe, un pixel couvre plus de terrain).
        vec2 g = vec2(hh(p + ivec2(1, 0)) - hh(p - ivec2(1, 0)), hh(p + ivec2(0, 1)) - hh(p - ivec2(0, 1))) / (2.0 * fp);
        vec2 out_ = normalize(sp - vec2(cx, cy) + 1e-3);
        g += out_ * dot(g, out_) * (max(face, 0.25) - 1.0);
        float veil = 1.0 - st.r;
        g *= (1.0 - water) * (1.0 - smoothstep(0.1, 0.8, veil));
        // Les pentes douces se voient mieux, les raides ne noircissent pas.
        float gl = length(g); g *= 1.75 / (1.0 + 0.95 * gl);
        vec3 L = normalize(sun);
        vec3 n = normalize(vec3(-g, 1.0));
        float dif = max(dot(n, L), 0.0) / L.z;
        // Les ombres portees : on marche vers la lumiere.
        vec2 dir = normalize(L.xy); float rise = L.z / length(L.xy) * fp; float dark = 0.0;
        for (int i = 1; i <= STEPS; i++) {
            float d = float(i) * 1.3 * STRIDE + float(i * i) * 0.34 * STRIDE * STRIDE;
            float over = (hh(p + ivec2(round(dir * d))) - h - rise * d) / (fp * (1.5 + 0.22 * d));
            dark = max(dark, over);
        }
        float shade = 1.0 - 0.72 * smoothstep(0.0, 1.0, dark) * (1.0 - smoothstep(0.1, 0.8, veil));
        // Le fond des vallees voit moins de ciel (sous les nuages, rien ne se devine).
        float open = 1.0 - 0.30 * max(0.0, st.b * 2.0 - 1.0) * (1.0 - veil);
        // La rondeur du globe, de loin seulement (de pres, tout est de face).
        vec3 N = hit;                                              // la normale du globe, repere camera (y vers le haut)
        float round_ = 0.30 + 0.70 * smoothstep(-0.25, 0.95, dot(N, normalize(vec3(-0.42, 0.40, 0.80))));
        vec3 warm = vec3(0.80, 0.745, 0.655), cool = vec3(0.20, 0.255, 0.345);
        float up = 0.75 + 0.25 * n.z;
        vec3 lit = warm * dif * shade + cool * open * up;
        c = base * lit;
        // L'eau : le ciel s'y reflete un peu, le soleil y fait une nappe.
        if (water > 0.0) {
            float fres = 0.03 + 0.55 * pow(1.0 - face, 4.0);
            vec3 w = base * (0.30 + 0.70 * shade) + S(150.0, 186.0, 220.0) * fres;
            // De pres, elle respire : deux houles fines qui se croisent (a
            // peine), et la lueur du ciel sur leurs cretes.
            float near_ = 1.0 - smoothstep(0.018, 0.055, fp);
            if (near_ > 0.0 && moving == 1) {
                vec3 at = to_world(hit) * float(W) / (6.28318530718 * CELLS);
                float swell = textureLod(noise3, at / 0.80 + vec3(0.021, 0.008, -0.015) * time, log2(TEXELS * fp / 0.80)).r
                            + textureLod(noise3, at.zxy / 0.55 + vec3(-0.018, 0.016, 0.011) * time, log2(TEXELS * fp / 0.55)).g - 1.0;
                w *= 1.0 + 0.16 * swell * near_;
                w += S(170.0, 196.0, 214.0) * smoothstep(0.16, 0.42, swell) * 0.035 * near_ * shade;
            }
            vec3 hv = normalize(normalize(vec3(-0.42, 0.40, 0.80)) + vec3(0.0, 0.0, 1.0));
            w += vec3(1.0, 0.94, 0.82) * pow(max(dot(N, hv), 0.0), 60.0) * 0.05 * (1.0 - face * 0.4);
            c = mix(c, w, water);
        }
        c *= round_;
        // Ce qu'on a vu autrefois : le meme pays sous un ciel couvert (la
        // lumiere baisse, les couleurs restent : 2026-12-22, le testeur, "brun,
        // terne, et il couvre presque tout"), l'air plus epais.
        float seen = st.g;
        float lum = dot(c, vec3(0.25, 0.65, 0.10));
        vec3 old = mix(vec3(lum), c, 0.88) * vec3(0.56, 0.61, 0.67) + S(112.0, 128.0, 148.0) * 0.040;
        c = mix(old, c, mix(1.0, seen, st.r));
        // Les modes de carte (globe_gpu.ground), les zones, les ressources.
        if (trade == 1) c = mix(vec3(lum), c, 0.35) * 0.34;
        else if (resm == 1) { c *= 0.34 * (1.0 - ov.a); }
        else if (grey == 1) c = mix(vec3(lum), c, 0.3) * 0.58;
        if (ov.a > 0.0 && (resm == 1 || grey == 1)) {
            vec3 zc = pow(ov.rgb, vec3(2.2));
            if (resm == 1) c += zc * ov.a * round_ * mix(0.5, 1.0, seen);
            // (l'eau garde presque sa couleur : un fleuve reste un fleuve)
            else c = mix(c, zc * (0.35 + 0.65 * clamp(lum * 3.2, 0.0, 1.2)) * round_ * mix(0.5, 1.0, seen), ov.a * (1.0 - 0.6 * water));
        }
        // L'air : bleu et epais vers le bord du globe.
        float air = pow(1.0 - face, 2.6) * 0.72;
        c = mix(c, S(128.0, 172.0, 222.0) * (0.35 + 0.65 * round_), air);
        // Le bord du disque, lisse sur un pixel.
        float r = length(sp - vec2(cx, cy)) - limb;
        c = mix(c, sky(sp), clamp(r + 0.5, 0.0, 1.0));
    }
    c = pow(clamp(c, 0.0, 1.0), vec3(1.0 / 2.2));
    if (ok && plain == 1) {
        // LA FRONTIERE : un trait fin a la couleur du peuple dans son lit
        // sombre, et sa teinte qui s'eteint vers l'interieur. Un pays seulement
        // deja vu garde la sienne (son sol est deja plus sombre ; 2026-12-25 :
        // eteinte aussi, quatre voisins etaient quatre fois le meme gris) ;
        // l'air la couvre au bord du globe.
        vec4 st = texelFetch(m_state, p, 0), ov = texelFetch(m_over, p, 0);
        float near_ = (1.0 - 0.85 * pow(1.0 - face, 2.6)) * st.r;
        float awake = mix(1.25, 1.0, st.g), lum = dot(c, vec3(0.30, 0.55, 0.15)) * 255.0;
        vec3 people = mix(vec3(dot(ov.rgb, vec3(0.30, 0.55, 0.15))), ov.rgb, mix(1.15, 1.0, st.g)) * mix(0.88, 1.0, st.g);
        float m = st.a * 2.1;
        // (sur la neige : plus mure, legere ; pleine, une terre sans personne
        // passait pour un lac gele, 2026-12-25 ; le trait dit le bord)
        float snowy = ramp(150.0, 225.0, lum), laid = mix(ov.a, min(1.3 * ov.a, 0.22), snowy);
        if (grey == 0) c = mix(c, people * (0.35 + 0.65 * min(lum / 150.0, 1.12)) * mix(1.0, 0.82, snowy), min(0.8, laid) * near_ * awake * (1.0 - 0.9 * texelFetch(m_color, p, 0).a));   // (l'eau reste de l'eau)
        c = mix(c, vec3(22.0, 16.0, 12.0) / 255.0, 0.42 * clamp(m, 0.0, 1.0) * near_ * mix(0.80, 1.0, st.g));
        c = mix(c, people * 1.04, 0.92 * clamp(m - 0.8, 0.0, 1.0) * near_ * mix(0.88, 1.0, st.g));
    }
    c += (hash(sp) - 0.5) / 255.0;
    color = swap == 1 ? vec4(c.bgr, 1.0) : vec4(c, 1.0);
}
"""

# La hauteur fine, remise en place par la carte graphique : la base lisse et
# l'ecart en racine carree (reel.pack_relief).
_UNPACK = """
#version 330
uniform sampler2D base, gap; uniform vec2 size; uniform float most, scale;
out float o;
void main() {
    vec2 uv = gl_FragCoord.xy / size;
    float c = (texelFetch(gap, ivec2(gl_FragCoord.xy), 0).r * 255.0 - 127.5) / 127.0;
    if (abs(c) < 0.006) c = 0.0;
    o = max(0.0, texture(base, uv).r * scale + sign(c) * c * c * most);
}
"""
# Les pays plats, lisses : la compression y laisse des marches (des carres de
# huit points), que la lumiere rase montrerait. Une vraie pente ne bouge pas.
_EVEN = """
#version 330
// Vers les poles, les points d'une rangee se serrent (et les paves de l'image
// comprimee avec eux : des stries) : on adoucit le long de la rangee, pour
// garder partout la meme finesse.
uniform sampler2D rough;
out float o;
void main() {
    ivec2 p = ivec2(gl_FragCoord.xy), size = textureSize(rough, 0);
    float cl = max(0.03, sin(3.14159265 * (float(p.y) + 0.5) / float(size.y)));
    float reach = 0.95 * sqrt(max(0.0, 1.0 / (cl * cl) - 1.0));
    float acc = texelFetch(rough, p, 0).r, sum = 1.0;
    int most = int(min(ceil(reach * 2.6), 60.0));
    for (int i = 1; i <= most; i++) {
        float w = exp(-0.5 * float(i * i) / (reach * reach));
        acc += w * (texelFetch(rough, ivec2((p.x + i) % size.x, p.y), 0).r + texelFetch(rough, ivec2((p.x - i + size.x) % size.x, p.y), 0).r);
        sum += 2.0 * w;
    }
    o = acc / sum;
}
"""
_SMOOTH = """
#version 330
uniform sampler2D rough;
out float o;
void main() {
    ivec2 n = textureSize(rough, 0), p = ivec2(gl_FragCoord.xy);
    float h = texelFetch(rough, p, 0).r, sum = 0.0, all_ = 0.0;
    for (int j = -3; j <= 3; j++) for (int i = -3; i <= 3; i++) {
        ivec2 q = ivec2((p.x + i + n.x) % n.x, clamp(p.y + j, 0, n.y - 1));
        float v = texelFetch(rough, q, 0).r;
        float w = exp(-float(i * i + j * j) / 6.0) * smoothstep(0.045, 0.010, abs(v - h));
        sum += v * w; all_ += w;
    }
    o = sum / all_;
}
"""

_UNITS = {
    "ground": 8, "flow": 9, "climate": 10, "year": 11, "noise3": 12, "rivers": 13,
    "m_color": 14, "m_high": 15, "m_state": 16, "m_over": 17, "fogm": 18, "soils": 19,
}
# Celles de la partie, a leur place de globe_gpu.
_GAME_UNITS = {"cells": 0, "fogt": 2, "fields": 5, "res": 6}


# La qualite reduite : l'image, dessinee plus petite, agrandie a l'ecran.
_GROW = """
#version 330
uniform sampler2D small;
uniform vec2 screen;
out vec4 o;
void main() { o = textureLod(small, gl_FragCoord.xy / screen, 0.0); }
"""


class Realistic:
    """Les programmes et les textures du style realiste, pour un GpuGlobe
    (globe_gpu) : ses cartes de la partie (cells, fogt, zid...) y servent."""

    def __init__(self, gpu, nres: int, res_colors) -> None:
        self.gpu = gpu
        self.ctx = ctx = gpu.ctx
        self.mgl = gpu.mgl
        nt = len(TERRAINS)
        self.table = [tuple(float(v) for v in row) for t in TERRAINS for row in SOIL[t]]
        quad = ctx.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], dtype="f4").tobytes())
        self.quad = quad
        self.river = ctx.program(vertex_shader=_RIVER_VERT, fragment_shader=_RIVER_FRAG)
        self.grow = ctx.program(vertex_shader=_VERT, fragment_shader=_GROW)
        self.grow_va = ctx.vertex_array(self.grow, [(quad, "2f", "pos")])
        self.nt, self.nres, self.res_colors = nt, nres, [tuple(float(v) for v in c) for c in res_colors]
        self.fast = False
        self.measured: dict = {}   # par taille d'ecran : le temps d'un dessin
        self._compile()
        self.noise = self._noise()
        self.nappe = nappe_gl.NappeGL(ctx, self.mgl)
        self.planet = None
        self.tex: dict = {}
        self.year_lines = None
        self.river_va = self.bars_va = None
        self.size = None
        self.frames: list = []
        # Le mouvement : les saisons montrees (elles glissent vers les vraies),
        # et l'heure de ce dessin.
        self.year = self.year_goal = None
        self.year_at = self.year_moved = 0.0
        self.ease = SEASON_EASE
        self.born = time.perf_counter()

    def _compile(self) -> None:
        """Les deux grandes passes, a la qualite choisie (self.fast)."""
        ctx = self.ctx
        steps = "#define STEPS %d\n#define STRIDE %.1f\n" % ((6, 1.7) if self.fast else (12, 1.0))
        self.matter = ctx.program(vertex_shader=_VERT, fragment_shader=_matter(self.nt, self.gpu.nw, self.nres, self.fast))
        self.light = ctx.program(vertex_shader=_VERT, fragment_shader=_LIGHT.replace("#version 330\n", "#version 330\n" + steps, 1))
        self.matter_va = ctx.vertex_array(self.matter, [(self.quad, "2f", "pos")])
        self.light_va = ctx.vertex_array(self.light, [(self.quad, "2f", "pos")])
        put(self.matter, rescolors=self.res_colors, SOIL=self.table, **(_UNITS | _GAME_UNITS | nappe_gl.UNITS))
        put(self.light, sun=SUN, **_UNITS)

    def prepare(self, planet, target, size) -> None:
        """SOUS L'ECRAN DE CHARGEMENT : les textures de cette planete, puis la
        mesure de la carte graphique a cette taille d'ecran, sur une vue
        difficile (une foret, de pres). Trop lente : la qualite reduite ;
        encore trop lente : la carte d'avant (reel.refuse). Une carte au repos
        tourne dix fois moins vite (210 MHz contre 2250 sur une RTX 4060) : on
        la reveille avant de compter. KORA_FINESSE=haut ou bas : sans
        mesurer."""
        want = os.environ.get("KORA_FINESSE", "").strip().lower()
        if planet is not self.planet:
            self._world(planet)
        if want in ("haut", "bas"):
            if self.fast != (want == "bas"):
                self._turn(want == "bas")
            reel.refuse(False)
            return
        if size in self.measured and not self.fast and self.measured[size] <= FULL_BUDGET:
            return   # deja vue assez rapide a cette taille
        # Un verdict de lenteur se reverifie a chaque partie ouverte : un autre
        # programme occupait peut-etre la carte graphique.
        if self.fast:
            self._turn(False)
        camera, modes = self._hard(planet, size)
        took = self._time(planet, target, size, camera, modes)
        if took > FULL_BUDGET:
            self._turn(True)
            took = self._time(planet, target, size, camera, modes)
        self.measured[size] = took
        self.fog_gen = None   # le vrai brouillard revient au premier dessin
        reel.refuse(took > FAST_BUDGET)

    def _hard(self, planet, size) -> tuple[dict, dict]:
        """Une vue difficile : la foret la plus dense, au zoom d'une partie, a
        decouvert (globe_gpu.prepare a renvoye un brouillard vide)."""
        w, h = size
        self._fog(planet)
        self.tex["fogm"].write(np.full((planet.height, planet.width, 2), 255, dtype=np.uint8).tobytes())
        self.tex["fogm"].build_mipmaps()
        woods = np.isin(planet.terr, [i for i, t in enumerate(TERRAINS) if t in (Terrain.FORET, Terrain.JUNGLE)]).astype(np.float32)
        k = 16
        rows, cols = planet.height // k, planet.width // k
        dense = woods[: rows * k, : cols * k].reshape(rows, k, cols, k).mean(axis=(1, 3)) if rows and cols else np.zeros((1, 1))
        row, col = np.unravel_index(int(dense.argmax()), dense.shape)
        lon, lat = globe.lonlat_from_offset(col * k + k // 2, row * k + k // 2, planet.width, planet.height)
        cx, cy, focal, dist = globe.view_params(focus_zoom_for(planet.world), w, h, HUD_HEIGHT)
        limb = focal / max(1e-2, dist * dist - 1.0) ** 0.5
        camera = {"yaw": -lon, "pitch": lat, "roll": 0.0, "cx": cx, "cy": cy, "focal": focal, "dist": dist, "hud": float(HUD_HEIGHT), "limb": limb}
        return camera, {"trade": 0, "resm": 0, "grey": 0, "plain": 0, "has_fields": 0, "swap": 0}

    def _turn(self, fast: bool) -> None:
        self.fast = fast
        self._compile()
        self._constants(self.planet)

    def _time(self, planet, target, size, camera: dict, modes: dict) -> float:
        """Le temps d'un dessin (le quart le plus rapide : ce que sait faire la
        carte graphique, bien reveillee)."""
        start = time.perf_counter()
        times = []
        while len(times) < 6 or time.perf_counter() - start < WAKE:
            t0 = time.perf_counter()
            self.draw(planet, target, size, camera, modes)
            self.ctx.finish()
            times.append(time.perf_counter() - t0)
            if time.perf_counter() - start > 3.0 * WAKE:
                break   # tres lente : c'est vu
        last = sorted(times[len(times) // 3 :])
        return last[len(last) // 4]

    # --- ce qui ne change pas -------------------------------------------

    def _noise(self):
        """La texture de bruit (un cube qui se repete), calculee une fois."""
        ctx, n = self.ctx, NOISE
        across = 16
        prog = ctx.program(vertex_shader=_VERT, fragment_shader=_NOISE)
        va = ctx.vertex_array(prog, [(self.quad, "2f", "pos")])
        w, h = n * across, n * (n // across)
        tex = ctx.texture((w, h), 4, dtype="f1")
        fbo = ctx.framebuffer([tex])
        put(prog, N=n, across=across)
        fbo.use()
        va.render(self.mgl.TRIANGLE_STRIP)
        flat = np.frombuffer(fbo.read(components=4), dtype=np.uint8).reshape(n // across, n, across, n, 4)
        cube = flat.transpose(0, 2, 1, 3, 4).reshape(n, n, n, 4)
        out = ctx.texture3d((n, n, n), 4, np.ascontiguousarray(cube).tobytes(), dtype="f1")
        out.build_mipmaps()
        out.filter = (self.mgl.LINEAR_MIPMAP_LINEAR, self.mgl.LINEAR)
        for old in (fbo, tex, va, prog):
            old.release()
        return out

    def _world(self, planet) -> None:
        """Le relief, le climat et les rivieres d'une planete (une fois : la
        planete du menu et celle de la partie, la meme carte, les partagent)."""
        ctx, mgl = self.ctx, self.mgl
        old = self.planet
        if old is not None and "soils" in self.tex and _same_map(old, planet):
            self.planet = planet
            self.year_lines = self.year = self.fog_gen = None
            return
        for old in self.tex.values():
            old.release()
        self.tex = {}
        data = reel.relief_of(planet)
        fine = data["fine"]
        fh, fw = data["gap"].shape
        base = ctx.texture((data["base"].shape[1], data["base"].shape[0]), 1, data["base"].astype("<u2").tobytes(), dtype="nu2")
        gap = ctx.texture((fw, fh), 1, data["gap"].tobytes(), dtype="f1", alignment=1)
        base.filter = (mgl.LINEAR, mgl.LINEAR)
        base.repeat_x, base.repeat_y = True, False
        gap.filter = (mgl.NEAREST, mgl.NEAREST)
        # On le deplie, on efface les paves de l'image, on l'egalise vers les poles.
        steps = (
            (_UNPACK, {"base": 8, "gap": 9, "size": (float(fw), float(fh)), "most": data["most"], "scale": 65535.0 / reel.BASE_SCALE}),
            (_SMOOTH, {"rough": 8}), (_EVEN, {"rough": 8}),
        )
        base.use(8)
        gap.use(9)
        used = [base, gap]
        for code, values in steps:
            flat = ctx.texture((fw, fh), 1, dtype="f2")
            flat.filter = (mgl.NEAREST, mgl.NEAREST)
            prog = ctx.program(vertex_shader=_VERT, fragment_shader=code)
            va = ctx.vertex_array(prog, [(self.quad, "2f", "pos")])
            fbo = ctx.framebuffer([flat])
            put(prog, **values)
            fbo.use()
            va.render(mgl.TRIANGLE_STRIP)
            flat.use(8)
            used += [fbo, va, prog, flat]
        for old in used[:-1]:
            old.release()
        self.tex["ground"] = self._smooth(flat)
        flow = data["flow"]
        self.tex["flow"] = self._smooth(ctx.texture((flow.shape[1], flow.shape[0]), 1, flow.tobytes(), dtype="f1", alignment=1))
        cm = np.stack([data["depth"], data["temp"], data["wet"]], axis=-1)
        self.tex["climate"] = self._smooth(ctx.texture((cm.shape[1], cm.shape[0]), 3, np.ascontiguousarray(cm).tobytes(), dtype="f1", alignment=1))
        self.tex["soils"] = self._soils(planet)
        self.year_lines = self.year = None
        self.fog_gen = None
        self.fine = float(fine)
        self._constants(planet)
        lines = reel.ribbons(planet)
        self.river_va, self.river_n = None, len(lines)
        self.bars_va = None
        if len(lines):
            corner = ctx.buffer(np.array([0, 0, 1, 0, 0, 1, 1, 1], dtype="f4").tobytes())
            def rows(lines):
                return ctx.vertex_array(self.river, [
                    (corner, "2f", "corner"), (ctx.buffer(lines.tobytes()), "3f 3f 2f 1f 4x 1f/i", "from_", "to_", "half_", "turn", "size"),
                ])

            self.river_va = rows(lines)
            # Celles qui arretent un pays (nappe_gl.LAND) : pas les ruisseaux.
            # (leur taille y est remplacee par combien elles arretent)
            wide = lines[(lines[:, -1] >= nappe_gl.BARS) & (lines[:, -2] > 0.0)]
            wide[:, -1] = wide[:, -2]
            self.bars_n = len(wide)
            self.bars_va = rows(wide) if len(wide) else None
        self.planet = planet

    def _constants(self, planet) -> None:
        """Ce que les programmes savent de la planete."""
        put(self.matter, fine=self.fine, W=planet.width, H=planet.height)
        put(self.light, W=planet.width)
        put(self.river, W=planet.width)
        tx, ty = globe._warp_terms(planet.width)
        put(self.matter, warpx=[tuple(float(v) for v in t) for t in tx], warpy=[tuple(float(v) for v in t) for t in ty])

    def _soils(self, planet):
        """Ce que porte le sol de chaque case (SOIL), avec ses etages : les
        couleurs d'un pays se fondent dans celles du pays voisin sur quelques
        cases. L'eau y prend le sol de sa rive (pas de bord entre les deux)."""
        water, _coast, soil = planet._shape_codes()
        soil, todo = soil.copy(), water > 0.5
        for _ in range(8):
            for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
                near = np.roll(soil, (dy, dx), (0, 1))
                free = ~np.roll(todo, (dy, dx), (0, 1)) & todo
                soil[free] = near[free]
                todo = todo & ~free
        table = np.array([[SOIL[t][k] for t in TERRAINS] for k in range(3)], dtype=np.float32)
        table[2, :, 3] /= 1.5
        data = np.clip(np.rint(table[:, soil] * 255.0), 0, 255).astype(np.uint8)
        tex = self.ctx.texture_array((planet.width, planet.height, 3), 4, np.ascontiguousarray(data).tobytes(), dtype="f1", alignment=1)
        return self._smooth(tex)

    def _smooth(self, tex):
        tex.build_mipmaps()
        tex.filter = (self.mgl.LINEAR_MIPMAP_LINEAR, self.mgl.LINEAR)
        tex.repeat_x, tex.repeat_y = True, False
        return tex

    # --- a chaque image --------------------------------------------------

    def beat(self) -> int:
        """Un nombre qui change quand l'image doit se refaire d'elle-meme : une
        saison qui glisse (YEAR_BEAT fois par seconde), l'eau et les nuages
        (BEAT fois par seconde, si le joueur les veut)."""
        now = time.perf_counter() - self.born
        if self.year is not None and self.year is not self.year_goal:
            return int(now * YEAR_BEAT) + 1
        return -int(now * BEAT) - 1 if reel.moves() else 0

    def _year(self, planet, now: float) -> None:
        """La part de chaque saison par rangee : le front des saisons s'etale
        (la neige n'arrive pas sur une ligne droite), et la carte passe d'une
        semaine a l'autre en glissant, jamais d'un saut de couleur."""
        lines = planet.shown_seasons()[0]
        old = self.year_lines
        if old is None or len(old) != len(lines) or any(a is not b for a, b in zip(old, lines)):
            self.year_lines = list(lines)
            self.year_goal = _season_share(lines)
            if self.year is None or self.year.shape != self.year_goal.shape:
                self.year = self.year_goal   # une planete neuve : sans glisser
            self.ease = max(EASE_LEAST, min(SEASON_EASE, EASE_WEEKS * (now - self.year_moved)))
            self.year_moved = now
            self.year_at = now
        elif self.year is self.year_goal and "year" in self.tex:
            return
        if self.year is not self.year_goal:
            part = 1.0 - math.exp(-min(0.1, max(0.0, now - self.year_at)) / self.ease)
            gap = self.year_goal - self.year
            self.year = self.year_goal if float(np.abs(gap).max()) < 0.006 else self.year + gap * part
        self.year_at = now
        data = np.clip(np.rint(self.year * 255.0), 0, 255).astype(np.uint8)
        tex = self.tex.get("year")
        if tex is None:
            tex = self.tex["year"] = self.ctx.texture((1, len(lines)), 4, data.tobytes(), dtype="f1", alignment=1)
            tex.filter = (self.mgl.LINEAR, self.mgl.LINEAR)
            tex.repeat_x = tex.repeat_y = False
        else:
            tex.write(data.tobytes())

    def _fog(self, planet) -> None:
        """Ce qu'on connait et ce qu'on a sous les yeux, avec leurs etages : le
        bord des nuages s'effiloche, la lumiere baisse sur deux cases."""
        if self.fog_gen == planet.fog_gen:
            return
        self.fog_gen = planet.fog_gen
        data = np.ascontiguousarray(np.stack([planet.fog > 0, planet.fog > 1], axis=-1).astype(np.uint8) * np.uint8(255))
        tex = self.tex.get("fogm")
        if tex is None:
            tex = self.tex["fogm"] = self.ctx.texture((planet.width, planet.height), 2, data.tobytes(), dtype="f1", alignment=1)
            self._smooth(tex)
        else:
            tex.write(data.tobytes())
            tex.build_mipmaps()

    def _sized(self, size) -> None:
        """Les images intermediaires, a la taille de l'ecran."""
        if self.size == size:
            return
        for old in self.frames:
            old.release()
        ctx, mgl = self.ctx, self.mgl

        def tex(comps, kind):
            t = ctx.texture(size, comps, dtype=kind)
            t.filter = (mgl.NEAREST, mgl.NEAREST)
            t.repeat_x = t.repeat_y = False
            return t

        self.t_river, self.t_bars = tex(4, "f2"), tex(4, "f2")
        self.t_matter = [tex(4, "f1"), tex(1, "f4"), tex(4, "f1"), tex(4, "f1")]
        depth = ctx.depth_renderbuffer(size)
        self.f_river, self.f_bars = ctx.framebuffer([self.t_river], depth), ctx.framebuffer([self.t_bars], depth)
        self.f_matter = ctx.framebuffer(self.t_matter)
        self.t_small = tex(4, "f1")
        self.t_small.filter = (mgl.LINEAR, mgl.LINEAR)
        self.f_small = ctx.framebuffer([self.t_small])
        self.frames = [self.f_river, self.f_bars, self.f_matter, self.f_small, depth, self.t_river, self.t_bars, *self.t_matter, self.t_small]
        self.size = size

    def draw(self, planet, target, size, camera: dict, modes: dict) -> None:
        """La planete dans `target` (le cadre de globe_gpu)."""
        ctx, mgl = self.ctx, self.mgl
        if planet is not self.planet:
            self._world(planet)
        whole = size
        if self.fast:
            # Moins de points a peindre ; les noms et les gens, poses par
            # pygame, restent nets.
            size = (max(1, round(size[0] * FAST_SCALE)), max(1, round(size[1] * FAST_SCALE)))
            camera = camera | {k: camera[k] * FAST_SCALE for k in ("cx", "cy", "focal", "hud", "limb")}
        self._sized(size)
        now = time.perf_counter()
        self._year(planet, now)
        self._fog(planet)
        # Le reglage a non : une eau et des nuages immobiles (pas effaces).
        hour = now - self.born if reel.moves() else 0.0
        camera = camera | {"screen": (float(size[0]), float(size[1]))}
        for prog in (self.river, self.matter, self.light):
            put(prog, **camera)
        case = camera["focal"] * (2.0 * math.pi / max(1, planet.width)) / max(1e-3, camera["dist"] - 1.0)
        self.f_river.use()
        ctx.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
        if self.river_va is not None:
            put(self.river, reach=max(0.55, 2.5 / case), shy=0.0)
            ctx.enable(mgl.DEPTH_TEST)
            self.river_va.render(mgl.TRIANGLE_STRIP, instances=self.river_n)
            ctx.disable(mgl.DEPTH_TEST)
        if modes["plain"]:
            self.f_bars.use()
            ctx.clear(0.0, 0.0, 0.0, 0.0, depth=1.0)
            if self.bars_va is not None:
                put(self.river, reach=nappe_gl.SIDE, shy=0.6)
                ctx.enable(mgl.DEPTH_TEST)
                self.bars_va.render(mgl.TRIANGLE_STRIP, instances=self.bars_n)
                ctx.disable(mgl.DEPTH_TEST)
            self.t_bars.use(nappe_gl.UNITS["bars"])
        for name in ("ground", "flow", "climate", "year", "fogm", "soils"):
            self.tex[name].use(_UNITS[name])
        self.noise.use(_UNITS["noise3"])
        self.t_river.use(_UNITS["rivers"])
        if modes["plain"]:
            put(self.matter, **self.nappe.bind(planet.nappe))
        put(self.matter, gain=max(1.0, case / 0.8), drift=hour * CLOUD_PACE, **modes)
        self.f_matter.use()
        self.matter_va.render(mgl.TRIANGLE_STRIP)
        for name, tex in zip(("m_color", "m_high", "m_state", "m_over"), self.t_matter):
            tex.use(_UNITS[name])
        put(self.light, time=hour, moving=1, **modes)
        if not self.fast:
            target.use()
            self.light_va.render(mgl.TRIANGLE_STRIP)
            return
        self.f_small.use()
        self.light_va.render(mgl.TRIANGLE_STRIP)
        self.t_small.use(_UNITS["m_color"])
        put(self.grow, small=_UNITS["m_color"], screen=(float(whole[0]), float(whole[1])))
        target.use()
        self.grow_va.render(mgl.TRIANGLE_STRIP)


def _same_map(a, b) -> bool:
    """Les deux planetes ont-elles la meme carte (sols et rivieres) ?"""
    return (
        getattr(a.world, "planet", None) == getattr(b.world, "planet", None)
        and np.array_equal(a.terr, b.terr) and bytes(a.world.rivers or b"") == bytes(b.world.rivers or b"")
    )


def _season_share(lines) -> np.ndarray:
    """Par rangee, la part de chaque saison, etalee sur ses voisines."""
    share = np.zeros((len(lines), 4), dtype=np.float32)
    for i, line in enumerate(lines):
        first = line[0]
        if line.count(first) == len(line):
            share[i, int(first)] = 1.0
        else:
            got = np.bincount(np.fromiter(line, np.int64, len(line)), minlength=4)[:4]
            share[i] = got / max(1, got.sum())
    pad = SEASON_BLUR
    for _ in range(3):
        big = np.concatenate([np.repeat(share[:1], pad, 0), share, np.repeat(share[-1:], pad, 0)])
        run = np.cumsum(np.concatenate([np.zeros((1, 4), np.float32), big]), axis=0)
        share = ((run[2 * pad + 1 :] - run[: -2 * pad - 1]) / (2 * pad + 1)).astype(np.float32)
    return share


def put(prog, **values) -> None:
    """Des variables du programme (celles dont il ne se sert pas : passees)."""
    for name, value in values.items():
        if name in prog:
            prog[name].value = value
