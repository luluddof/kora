"""LA NAPPE D'INFLUENCE, PAR LA CARTE GRAPHIQUE (2026-12-22) : la part de
chaque peuple en chaque pixel, et ce qu'on en peint (nappe.py dit quoi).

  1. LES RELEVES (_SPOT_VERT) : un point par releve, avec ses parts d'avant et
     d'apres ; il ecrit dans une petite texture (un pixel par releve de la
     planete, un canal par peuple proche) la part DU MOMENT. C'est tout ce qui
     se refait quand la nappe glisse : quelques milliers de points, aucune
     texture renvoyee.
  2. LE POINT (CAMPS) : pour chaque pixel, la moyenne ponderee des releves a
     moins de REACH rangees (la meme que nappe.part_au_point), et sa pente
     calculee avec elle : la distance au bord en pixels, donc un trait de la
     meme epaisseur partout. Le lieu exact du pixel : jamais globe.warp, jamais
     la case la plus proche.
  3. LA PEINTURE (PAINT) : voir la.
Sert a reel_gl (le style realiste)."""

from __future__ import annotations

import numpy as np

from src.kora.globe import HEX_ROW_SHIFT
from src.kora.influence import ZONE_MIN
from src.kora.nappe import CHANNELS, REACH, TIGHT, TILE

LAYERS = CHANNELS // 4
_SPOT_VERT = f"""
#version 330
in vec2 spot;
{chr(10).join(f"in vec4 a{k}; in vec4 b{k};" for k in range(LAYERS))}
uniform float done; uniform vec2 size; uniform float tall;
flat out vec4 part;
void main() {{
    int k = gl_InstanceID;
    part = {" : ".join(f"k == {k} ? mix(a{k}, b{k}, done)" for k in range(LAYERS - 1))} : mix(a{LAYERS - 1}, b{LAYERS - 1}, done);
    gl_Position = vec4((spot + vec2(0.5, 0.5 + float(k) * tall)) / size * 2.0 - 1.0, 0.0, 1.0);
}}
"""
_SPOT_FRAG = """
#version 330
flat in vec4 part;
out vec4 o;
void main() { o = part; }
"""

CAMPS = f"""
uniform sampler2D npart;      // la part du moment : un pixel par releve, les etages l'un sous l'autre
uniform usampler2D nwho;      // qui tient chaque canal (0 : personne), par pave de {TILE} releves
uniform sampler2D ncolor;     // par peuple : sa couleur (rangee 0 : avant, 1 : apres), son pays
uniform int nlay, ntw, nth;
uniform float nglide;
const int CROWD = 6;
int c_n; int c_who[CROWD]; vec3 c_f[CROWD]; vec3 c_tint[CROWD];   // la part et sa pente (par rangee, sur la planete)
void camps(vec2 at, bool edge_) {{
    c_n = 0;
    // La vraie largeur d'une colonne ici, en rangees (points.largeur).
    float wide_ = max({TIGHT}, 2.0 * float(H - 1) / float(W) * sin(3.14159265 * at.y / float(H - 1)));
    float mid = clamp(floor(at.y + 0.5), 0.0, float(H - 1));
    float sh = mod(mid, 2.0) > 0.5 ? {HEX_ROW_SHIFT} : -{HEX_ROW_SHIFT};
    ivec2 tile = ivec2(min(wrapc(floor(at.x - sh + 0.5)) / {TILE}, ntw - 1), min(int(mid) / {TILE}, nth - 1));
    uvec4 who[{LAYERS}]; uint any_ = 0u;
    for (int l = 0; l < nlay; l++) {{ who[l] = texelFetch(nwho, ivec2(tile.x, tile.y + l * nth), 0); any_ |= who[l].x | who[l].y | who[l].z | who[l].w; }}
    if (any_ == 0u) return;
    vec4 s[{LAYERS}], gx[{LAYERS}], gy[{LAYERS}]; float ws = 0.0; vec2 wg = vec2(0.0);
    for (int l = 0; l < nlay; l++) {{ s[l] = vec4(0.0); gx[l] = vec4(0.0); gy[l] = vec4(0.0); }}
    for (float r = max(0.0, ceil(at.y - {REACH})); r <= min(float(H - 1), at.y + {REACH}); r += 1.0) {{
        float dy = at.y - r, h = {REACH * REACH:.7f} - dy * dy;
        if (h <= 0.0) continue;
        h = sqrt(h) / wide_;
        float x0 = at.x - (mod(r, 2.0) > 0.5 ? {HEX_ROW_SHIFT} : -{HEX_ROW_SHIFT});
        for (float q = ceil(x0 - h); q <= x0 + h; q += 1.0) {{
            float dx = (x0 - q) * wide_, k = 1.0 - (dx * dx + dy * dy) * {1.0 / (REACH * REACH):.9f};
            if (k <= 0.0) continue;
            ivec2 p = ivec2(wrapc(q), int(r));
            // (jamais vu : ce releve ne compte pas, la nappe passe sous les nuages)
            if (edge_ && texelFetch(fogt, p, 0).r == 0u) continue;
            float w = k * k * k; vec2 g = {-6.0 / (REACH * REACH):.9f} * k * k * vec2(dx, dy);
            ws += w; wg += g;
            for (int l = 0; l < nlay; l++) {{ vec4 v = texelFetch(npart, ivec2(p.x, p.y + l * H), 0); s[l] += w * v; gx[l] += g.x * v; gy[l] += g.y * v; }}
        }}
    }}
    if (ws <= 1e-6) return;
    for (int l = 0; l < nlay; l++) for (int c = 0; c < 4; c++) {{
        float f = s[l][c] / ws;
        if (f < 0.002 || who[l][c] == 0u) continue;
        vec3 v = vec3(f, (gx[l][c] - f * wg.x) / ws, (gy[l][c] - f * wg.y) / ws);
        vec4 t = mix(texelFetch(ncolor, ivec2(int(who[l][c]), 0), 0), texelFetch(ncolor, ivec2(int(who[l][c]), 1), 0), nglide);
        int land = int(t.a + 0.5), i = 0;
        while (i < c_n && c_who[i] != land) i++;
        if (i == c_n) {{ if (c_n == CROWD) continue; c_who[i] = land; c_f[i] = vec3(0.0); c_tint[i] = vec3(0.0); c_n++; }}
        c_f[i] += v; c_tint[i] += t.rgb * f;
    }}
    for (int i = 0; i < c_n; i++) c_tint[i] /= max(c_f[i].x, 1e-6);
}}
"""

# LE PAYS DANS LE BORD : jamais un bruit au hasard, le vrai relief et les
# vraies rivieres, et jamais plus de NEAR largeurs de deplacement (la regle, qui
# lit la valeur nue, ne le sait pas : une unite ne se trouve pas dehors quand
# le dessin la montre dedans).
#   - une pente suit le vallon qu'elle domine : un bord qui passe pres d'une
#     crete se pose dessus, il s'avance dans les creux ;
#   - une rive arrete : un bord qui longe une riviere a moins de NEAR s'y pose.
NEAR = 0.45
# Jusqu'ou la passe des rivieres dit leur distance (en cases) : le bord y glisse
# vers la rive sans pli.
SIDE = 0.85
# Les cours d'eau qui arretent un pays : la riviere (2), le fleuve (3) ; un
# ruisseau se passe d'un pas.
BARS = 2
# La plus petite pente comptee, en part par largeur : plus plat que cela, un
# bord n'est pas une ligne (il se fond, sans trait).
SOFT = 0.045
# LE BORD SUIT LE PAYS : il glisse un peu vers le bas des pentes (NEAR rangee au
# plus), d'autant plus que la pente est forte. Deux echelles du relief, chacune :
# (son etage dans `ground` : 3, un point toutes les deux cases ; 2, un par case),
# la pente ou il glisse a moitie de sa part, combien une pente qui tourne le
# retient, sa part. Avant, une savane presque plate (0,05) le poussait autant
# qu'une montagne, et chaque petite bosse le retournait : des facettes, des
# angles, des hexagones. Une montagne pousse toujours autant.
FALLS = ((2, 0.07, 0.8, 0.45), (3, 0.04, 1.0, 0.55))
LAND = f"""
// La distance au bord (la ou t vaut 0), en rangees : la pente g, et `bend`,
// comme elle change (au col entre deux clans, la pente est nulle : sans lui,
// le trait s'y ouvrait).
float gap_(float t, float g, float bend) {{ return 2.0 * t / (g + sqrt(g * g + 2.0 * bend * abs(t)) + 1e-6); }}
vec3 fall(vec2 q, float cl, int lod_) {{
    // La pente du pays, a l'echelle de quatre releves (plus fin, le bord se
    // taillait en facettes ; B-spline : sans pli), et comme elle tourne vite.
    vec2 size = vec2(textureSize(ground, lod_)), st = uv_of(q) * size - 0.5, i = floor(st), f = st - i, g = 1.0 - f;
    vec2 w[4] = vec2[4](g * g * g / 6.0, (4.0 - 6.0 * f * f + 3.0 * f * f * f) / 6.0, (4.0 - 6.0 * g * g + 3.0 * g * g * g) / 6.0, f * f * f / 6.0);
    vec2 d[4] = vec2[4](-0.5 * g * g, 1.5 * f * f - 2.0 * f, 2.0 * g - 1.5 * g * g, 0.5 * f * f);
    vec2 e[4] = vec2[4](g, 3.0 * f - 2.0, 1.0 - 3.0 * f, f);
    vec2 o = vec2(0.0); vec3 k = vec3(0.0);
    for (int b = 0; b < 4; b++) for (int a = 0; a < 4; a++) {{
        ivec2 p = ivec2(i) + ivec2(a - 1, b - 1);
        p.x = (p.x % int(size.x) + int(size.x)) % int(size.x); p.y = clamp(p.y, 0, int(size.y) - 1);
        float h = texelFetch(ground, p, lod_).r;
        o += h * vec2(d[a].x * w[b].y, w[a].x * d[b].y);
        k += h * vec3(e[a].x * w[b].y, w[a].x * e[b].y, d[a].x * d[b].y);
    }}
    vec2 u = size / vec2(float(W) * cl, float(H));
    k *= vec3(u * u, u.x * u.y * 1.4142);
    return vec3(o * u, length(k));
}}
uniform sampler2D bars;       // les rivieres qui arretent (la passe des rivieres : distance, demi-largeur, direction, taille)
vec2 n_down; float n_low; vec4 n_bank;
void lay(vec2 q, float hollow_, float cl) {{
    // Le pays de ce pixel : ou descend la pente (0 a 1), s'il est en creux (+)
    // ou sur une crete (-), et la riviere : sa normale, la distance signee a son
    // lit, combien elle compte ici.
    // (la ou la pente change de sens d'un pas a l'autre, elle compte moins :
    // sinon le bord se replie sur lui-meme)
    vec3 r = fall(q, cl, {FALLS[0][0]}); float steep_ = dot(r.xy, r.xy), turns_ = r.z * r.z;
    n_down = -{FALLS[0][3]} * r.xy / sqrt(steep_ + {FALLS[0][1] ** 2:.6f} + {FALLS[0][2]} * turns_);
    r = fall(q, cl, {FALLS[1][0]});
    n_down -= {FALLS[1][3]} * r.xy / sqrt(dot(r.xy, r.xy) + {FALLS[1][1] ** 2:.6f} + {FALLS[1][2]} * r.z * r.z);
    n_low = hollow_ / sqrt(hollow_ * hollow_ + 0.0009 + 0.5 * steep_ + 0.10 * turns_);
    n_bank = vec4(0.0); vec4 river = texelFetch(bars, ivec2(gl_FragCoord.xy), 0);
    if (river.a > 0.0) {{
        float side = river.b > 4.0 ? 1.0 : -1.0, turn = river.b - (river.b > 4.0 ? 8.0 : 0.0);
        n_bank = vec4(-sin(turn), cos(turn), side * river.r, river.a * smoothstep({SIDE}, 0.10, river.r));
    }}
}}
float banked(float z, vec2 slope) {{
    // Un bord qui longe la riviere, assez pres d'elle, s'y pose : au milieu de
    // l'eau (sur une rive, il y ouvrait un trou avant de s'y poser).
    if (n_bank.w <= 0.0) return z;
    float c = dot(slope, n_bank.xy) / max(length(slope), 1e-6), s = n_bank.z * c;
    return mix(z, s, n_bank.w * smoothstep(0.0, {SOFT}, length(slope)) * smoothstep(0.55, 0.85, abs(c)) * smoothstep({NEAR}, 0.04, abs(z - s)));
}}
"""

# LA PEINTURE. Le sol reste lisible : la teinte garde sa lumiere (reel_gl,
# _LIGHT). Dense ou les gens vivent, legere au bord, nulle dehors ; un trait
# fin la ou moins de ZONE_MIN des gens se tournent vers eux.
PAINT = f"""
        camps(vec2(xf, yf), textureLod(fogm, uv, 2.0).r < 0.999);
        const float M = {ZONE_MIN};
        float z1 = -9.0, z2 = 9.0, zs2 = 9.0, both = 0.0, firm = 0.0, rim_ = 0.0;
        vec3 fa = vec3(0.0), fb = vec3(0.0), tint_ = vec3(0.0), other_ = vec3(0.0);
        if (c_n > 0) {{
            lay(q, wide - high, cl);
            // La part au point que la pente rejoint : la meme pour tous.
            for (int i = 0; i < c_n; i++) {{ c_f[i].x = max(0.0, c_f[i].x + {NEAR} * dot(c_f[i].yz, n_down)); }}
            int a = -1, b = -1;
            for (int i = 0; i < c_n; i++) {{
                if (a < 0 || c_f[i].x > c_f[a].x) {{ b = a; a = i; }}
                else if (b < 0 || c_f[i].x > c_f[b].x) b = i;
            }}
            fa = c_f[a]; tint_ = c_tint[a];
            if (b >= 0) {{
                fb = c_f[b];
                vec3 fd = fa - fb;
                z2 = banked(fd.x / max(length(fd.yz), 0.012), fd.yz);
                zs2 = c_who[a] < c_who[b] ? z2 : -z2;
                int own_ = c_who[a];
                if (z2 < 0.0) {{ vec3 v = fa; fa = fb; fb = v; own_ = c_who[b]; tint_ = c_tint[b]; z2 = -z2; }}
                both = smoothstep(0.04, M, fb.x);
                // Les rayures : la couleur des autres, fondue la ou deux autres
                // se valent (sinon elle change le long d'une ligne).
                vec3 sum_ = vec3(0.0); float w_ = 0.0;
                for (int i = 0; i < c_n; i++) {{ if (c_who[i] == own_) continue; float k_ = c_f[i].x / max(fb.x, 1e-4); k_ *= k_ * k_; k_ *= k_; sum_ += k_ * c_tint[i]; w_ += k_; }}
                other_ = w_ > 0.0 ? sum_ / w_ : tint_;
            }}
        }}
        // Comme la pente change ici, par rangee.
        float bend_ = min(0.6, sqrt((dot(dFdx(fa.yz), dFdx(fa.yz)) + dot(dFdy(fa.yz), dFdy(fa.yz))) / max(1e-12, dot(dFdx(P), dFdx(P)) + dot(dFdy(P), dFdy(P)))) * 6.2831853 / float(W));
        if (c_n > 0) {{
            // La ou la part est plate et proche du seuil, un cheveu de plus
            // ouvrirait une grande tache d'un coup : le pays y nait en fondu
            // (SOFT : la pente comptee au moins), et sans trait.
            firm = length(fa.yz);
            float bare_ = gap_(fa.x - M, max(firm, {SOFT} * smoothstep(0.08, 0.02, bend_)), bend_);
            z1 = banked(bare_, fa.yz);
            // Le lisere : pas la ou la part est plate (un filet de pays entre
            // deux bosses devenait une goutte pleine), ni le long d'une
            // riviere que le pays passe (2026-12-25, le 2e testeur).
            rim_ = smoothstep({0.25 * SOFT}, {0.8 * SOFT}, firm) * pow(smoothstep(1.5, 0.0, max(z1, bare_)), 1.6);
            firm = smoothstep({0.25 * SOFT}, {0.8 * SOFT}, sqrt(firm * firm + 0.5 * bend_ * bend_));
        }}
        // (la distance au bord en pixels : un trait de la meme epaisseur partout)
        float px1 = z1 / clamp(length(vec2(dFdx(z1), dFdy(z1))), 0.6 * g_fp, 6.0 * g_fp);
        float px2 = z2 / clamp(length(vec2(dFdx(zs2), dFdy(zs2))), 0.6 * g_fp, 2.4 * g_fp);
        if (c_n > 0) {{
            float size_ = 1.0 / g_fp, thin = mix(0.55, 1.0, smoothstep(3.0, 14.0, size_));
            vec3 pen = tint_; float bar_ = 0.0;
            float inside = smoothstep(-0.10, 0.16, z1);
            float line_ = firm * clamp((1.7 * thin - abs(px1)) / 1.7, 0.0, 1.0);
            if (both > 0.0) {{
                line_ = max(line_, both * inside * clamp((1.7 * thin - abs(px2 - 1.2 * thin)) / 1.7, 0.0, 1.0));
                float share = min(0.5, fb.x / max(fa.x + fb.x, 1e-4));
                float oct = log2(size_ / 9.0), step_ = floor(oct), turn_ = smoothstep(0.75, 1.0, oct - step_);
                float u = xf + yf;
                float s1 = abs(fract(u * exp2(step_)) - 0.5) * 2.0, s2 = abs(fract(u * exp2(step_ + 1.0)) - 0.5) * 2.0;
                float soft1 = 1.6 * exp2(step_) * g_fp * 1.4, soft2 = soft1 * 2.0;
                float m1 = smoothstep(-soft1, soft1, share - s1), m2 = smoothstep(-soft2, soft2, share - s2);
                bar_ = both * mix(m1, m2, turn_);
                tint_ = mix(tint_, other_, bar_);
            }}
            float s = min(1.0, fa.x + fb.x);
            // (2026-12-24 : a 0,55, un pays rouge rendait l'herbe et les bois
            // bruns : plus legere au coeur, et un lisere le long du bord, qui
            // dit a qui c'est sans couvrir le pays)
            float dense = inside * (mix(0.05, 0.19, pow(clamp((s - M) / 0.78, 0.0, 1.0), 1.15)) + 0.42 * rim_) * (1.0 + 0.28 * n_low);
            // (une rayure se voit autant au bord du pays qu'en son milieu, et
            // entre deux rayures la couleur d'ici : a 0,36 et sans fond, deux
            // voisins semblables n'en montraient aucune, 2026-12-25)
            float shared_ = both * smoothstep(0.05, 0.22, fb.x / max(fa.x + fb.x, 1e-4));
            dense = max(dense, mix(0.30 * shared_, 0.50, bar_) * inside);
            // De loin, un pays est une tache de couleur (2026-12-25 : a moins de
            // cinq pixels par lieue, il n'en restait que des points).
            dense = max(dense, 0.46 * inside * smoothstep(9.0, 3.5, size_));
            border = 0.85 * line_;
            // (une couleur trop sombre se perdrait : dans le sol, et le trait dans son lit)
            tint_ = mix(tint_, pen, step(0.02, line_));
            tint_ = min(tint_ * clamp(mix(0.52, 0.74, step(0.02, line_)) / max(max(tint_.r, tint_.g), max(tint_.b, 0.05)), 1.0, 2.2), 1.0);
            dense *= 1.0 - sea; border *= 1.0 - sea;
            o_over = vec4(tint_, dense);
        }}
"""

UNITS = {"npart": 20, "nwho": 21, "ncolor": 22, "bars": 23}


class NappeGL:
    """La nappe d'une planete dans la carte graphique (un contexte : celui de
    globe_gpu)."""

    def __init__(self, ctx, mgl) -> None:
        self.ctx, self.mgl = ctx, mgl
        self.prog = ctx.program(vertex_shader=_SPOT_VERT, fragment_shader=_SPOT_FRAG)
        self.nappe = None
        self.key = self.shown = None
        self.part = self.fbo = self.points = self.va = self.who = self.colors = None
        self.count = 0
        self._who = None

    def _texture(self, old, size, comps, dtype, data):
        if old is not None and old.size == size and old.components == comps:
            old.write(data)
            return old
        if old is not None:
            old.release()
        tex = self.ctx.texture(size, comps, data, dtype=dtype)
        tex.filter = (self.mgl.NEAREST, self.mgl.NEAREST)
        tex.repeat_x = tex.repeat_y = False
        return tex

    def _load(self, nappe) -> None:
        """Les tableaux de la nappe (refaits au plus une fois par semaine)."""
        width, height, layers = nappe.width, nappe.height, nappe.layers
        size = (width, height * layers)
        if self.part is None or self.part.size != size:
            for old in (self.fbo, self.part):
                if old is not None:
                    old.release()
            self.part = self.ctx.texture(size, 4, dtype="f2")
            self.part.filter = (self.mgl.NEAREST, self.mgl.NEAREST)
            self.fbo = self.ctx.framebuffer([self.part])
        for old in (self.va, self.points):
            if old is not None:
                old.release()
        self.va = self.points = None
        self.count = len(nappe.points)
        if self.count:
            self.points = self.ctx.buffer(nappe.points.tobytes())
            names = ["spot"] + [f"{x}{k}" for k in range(layers) for x in "ab"]
            self.va = self.ctx.vertex_array(self.prog, [(self.points, "2f" + " 4f 4f" * layers, *names)])
        # Qui tient les canaux : les rangees qui changent.
        who = nappe.who
        old = self._who
        if self.who is None or old is None or old.shape != who.shape:
            self.who = self._texture(self.who, (who.shape[1], who.shape[0]), 4, "u2", who.tobytes())
        else:
            rows = np.flatnonzero((old != who).reshape(len(who), -1).any(axis=1))
            if len(rows):
                r0, r1 = int(rows[0]), int(rows[-1]) + 1
                self.who.write(who[r0:r1].tobytes(), viewport=(0, r0, who.shape[1], r1 - r0))
        self._who = who
        colors = nappe.colors
        self.colors = self._texture(self.colors, (colors.shape[1], 2), 4, "f4", colors.tobytes())

    def bind(self, nappe) -> dict:
        """La part du moment dans sa texture (refaite si la nappe a glisse) ;
        rend les variables de CAMPS."""
        if self.nappe is not nappe or self.key != nappe.gen:
            self._load(nappe)
            self.nappe, self.key, self.shown = nappe, nappe.gen, None
        if self.shown != nappe.done:
            self.shown = nappe.done
            self.fbo.use()
            self.ctx.clear(0.0, 0.0, 0.0, 0.0)
            if self.va is not None:
                put(self.prog, done=float(nappe.done), size=(float(nappe.width), float(nappe.height * nappe.layers)), tall=float(nappe.height))
                self.va.render(self.mgl.POINTS, instances=nappe.layers)
        for name, tex in (("npart", self.part), ("nwho", self.who), ("ncolor", self.colors)):
            tex.use(UNITS[name])
        return {"nlay": nappe.layers, "ntw": nappe.tiles[0], "nth": nappe.tiles[1], "nglide": float(nappe.done)}


def put(prog, **values) -> None:
    """Des variables du programme (celles dont il ne se sert pas : passees)."""
    for name, value in values.items():
        if name in prog:
            prog[name].value = value
