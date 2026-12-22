"""OUTILS COMMUNS DES CROQUIS : les couches lissees de la vue, plusieurs passes GLSL, les contours, le texte."""
import sys, math
from pathlib import Path
ICI1 = Path(__file__).resolve().parent; sys.path.insert(0, str(ICI1.parent / "kit"))
import numpy as np, pygame, moderngl
import rendu
from rendu import Vue, ctx, ENTETE, _VERT, W, H, SS, jeu_theme
theme = jeu_theme()
SORTIE = Path("./docs/maquettes/styles2")

# --- les champs lisses ------------------------------------------------------------------------------------------
def flou(a, s):
    """Flou gaussien (numpy), bords repetes."""
    r = int(3 * s + 1); k = np.exp(-np.arange(-r, r + 1) ** 2 / (2 * s * s)); k = (k / k.sum()).astype(np.float32)
    for ax in (0, 1):
        n = a.shape[ax]; b = np.pad(a, [(r, r) if i == ax else (0, 0) for i in (0, 1)], mode="edge").astype(np.float32); o = np.zeros_like(a, np.float32)
        for i, q in enumerate(k): o += q * (b[i:i + n] if ax == 0 else b[:, i:i + n])
        a = o
    return a
def _jfa(seed):
    """Distance au plus proche point vrai de `seed` (inondation par sauts)."""
    h, w = seed.shape; Y, X = np.mgrid[0:h, 0:w].astype(np.int32); sx = np.where(seed, X, -99999); sy = np.where(seed, Y, -99999)
    best = np.where(seed, 0, 1 << 40).astype(np.int64); k = 256
    while k >= 1:
        for dy in (-k, 0, k):
            for dx in (-k, 0, k):
                if not dx and not dy: continue
                y0, y1, x0, x1 = max(0, dy), min(h, h + dy), max(0, dx), min(w, w + dx)
                d = (slice(y0, y1), slice(x0, x1)); g = (slice(y0 - dy, y1 - dy), slice(x0 - dx, x1 - dx))
                nx, ny = sx[g], sy[g]; q = (X[d] - nx).astype(np.int64) ** 2 + (Y[d] - ny).astype(np.int64) ** 2; m = q < best[d]
                best[d] = np.where(m, q, best[d]); sx[d] = np.where(m, nx, sx[d]); sy[d] = np.where(m, ny, sy[d])
        k //= 2
    return np.sqrt(np.minimum(best, 1 << 30)).astype(np.float32)
def signe(m, s):
    """Distance signee (pixels 1x ; > 0 dedans) au bord du masque `m`, d'abord adouci de `s` pixels (comme coupe aux ciseaux)."""
    b = flou(m.astype(np.float32), s) > .5 if s else m > 0
    return flou(np.clip(_jfa(~b) - _jfa(b), -250, 250) , 1.2)
def champs(v):
    f = ICI1 / f"champs_{v.nom}.npz"
    if f.exists(): z = np.load(f); return {k: z[k] for k in z.files}
    c = v.c; n = {k: i for i, k in enumerate(v.obj["sols"])}; so = c["sol"][::2, ::2]; o = {}
    h = c["hauteur"][::2, ::2].astype(np.float32); o["lisse"] = flou(h, 22)
    o["val"] = signe(np.isin(so, [n["VALLEE"], n["MARAIS"]]), 5); o["bois"] = signe(np.isin(so, [n["JUNGLE"], n["FORET"]]), 5)
    o["connu"] = signe(c["brume"][::2, ::2] > 0, 6); o["vue"] = signe(c["brume"][::2, ::2] == 2, 6); o["zone"] = signe(c["zone"][::2, ::2] == v.obj["joueur"]["zone"], 5)
    d = np.full((H, W), 200., np.float32); la = np.zeros((H, W), np.float32)
    for r in v.obj["rivieres"]:
        p = np.array(r["pts"], np.float32); x0, y0 = np.maximum(p.min(0) - 200, 0).astype(int); x1, y1 = np.minimum(p.max(0) + 200, (W, H)).astype(int)
        if x1 <= x0 or y1 <= y0: continue
        Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32); b = np.full(X.shape, 1e9, np.float32)
        for a, e in zip(p[:-1], p[1:]):
            q = e - a; L = float(q @ q) + 1e-6; t = np.clip(((X - a[0]) * q[0] + (Y - a[1]) * q[1]) / L, 0, 1); b = np.minimum(b, (X - a[0] - t * q[0]) ** 2 + (Y - a[1] - t * q[1]) ** 2)
        b = np.sqrt(b) ; s = (slice(y0, y1), slice(x0, x1)); m = b - r["large"] < d[s] - la[s]; d[s] = np.where(m, b, d[s]); la[s] = np.where(m, r["large"], la[s])
    o["riv"] = d; o["large"] = flou(la, 3); np.savez_compressed(f, **{k: x.astype(np.float32) for k, x in o.items()}); return o

# --- plusieurs passes sur la carte graphique ----------------------------------------------------------------------
COMMUN = """
uniform sampler2D tA, tB, t1;                      // tA : hauteur lissee, vallee, bois, riviere ; tB : connu, vue, zone, largeur
vec4 A(vec2 p){ return textureLod(tA,(p+.5)/taille,0.); }        // p : pixels 2x ; les distances sont en pixels 1x
vec4 B(vec2 p){ return textureLod(tB,(p+.5)/taille,0.); }
vec4 P1(vec2 p){ vec2 u=(p+.5)/taille; return textureLod(t1,vec2(u.x,1.-u.y),0.); }   // la passe d'avant
vec2 lieu(ivec2 p){ vec3 w=monde(p); return vec2(atan(w.x,w.z)*sqrt(1.-w.y*w.y),asin(w.y))/CASE; }   // en cases, ancre au sol
vec2 h22(vec2 p){ vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973)); q+=dot(q,q.yzx+33.33); return fract((q.xx+q.yz)*q.zy); }
vec3 h32(vec2 p){ vec3 q=fract(vec3(p.xyx)*vec3(.1031,.1030,.0973)); q+=dot(q,q.yxz+33.33); return fract((q.xxy+q.yzz)*q.zyx); }
vec3 gd(vec2 p){ vec2 i=floor(p),f=fract(p),u=f*f*f*(f*(f*6.-15.)+10.),du=30.*f*f*(f*(f-2.)+1.);   // bruit doux et sa pente
 vec2 ga=h22(i)*2.-1.,gb=h22(i+vec2(1,0))*2.-1.,gc=h22(i+vec2(0,1))*2.-1.,ge=h22(i+vec2(1,1))*2.-1.;
 float va=dot(ga,f),vb=dot(gb,f-vec2(1,0)),vc=dot(gc,f-vec2(0,1)),vd=dot(ge,f-vec2(1,1));
 return vec3(va+u.x*(vb-va)+u.y*(vc-va)+u.x*u.y*(va-vb-vc+vd), ga+u.x*(gb-ga)+u.y*(gc-ga)+u.x*u.y*(ga-gb-gc+ge)+du*(u.yx*(va-vb-vc+vd)+vec2(vb,vc)-va)); }
vec3 ravines(vec2 p, vec2 dir){ vec2 i=floor(p),f=fract(p); vec3 s=vec3(0.); float t=0.;     // des rides couchees dans le sens de la pente
 for(int b=-1;b<=1;b++)for(int a=-1;a<=1;a++){ vec2 o=vec2(a,b),q=f-o-(h22(i+o)*.8+.1); float w=max(0.,1.-dot(q,q)/1.21); w*=w*w; float m=dot(q,dir)*6.2832; s+=vec3(cos(m),-sin(m)*dir)*w; t+=w; } return s/t; }
// des croupes erodees : la grande forme (n), puis des ravins qui la descendent. x : hauteur ; y : creux (0) ou crete (1) ; z : pente
vec3 collines(vec2 u, float fr, int oct, float force, float large){
 vec3 n=gd(u*fr)+vec3(.45,.95,.95)*gd(u*fr*2.1+7.); float pt=length(n.yz); vec2 dir=n.zy*vec2(1.,-1.)/(pt+.25)*large; float a=1.,k=fr*4.2,h=0.,t=0.; vec2 g=vec2(0.);
 for(int i=0;i<oct;i++){ vec3 e=ravines(u*k+float(i)*3.7,dir+g*.10); h+=e.x*a; g+=e.zy*vec2(1.,-1.)*a; t+=a; a*=.42; k*=1.9; }
 float c=h/t; return vec3(n.x+c*force*smoothstep(.05,1.1,pt),c*.5+.5,pt); }
"""
def _surf(a):
    a = a.astype(np.uint16); a = ((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] + 2) // 4).astype(np.uint8)
    s = pygame.Surface((W, H)); pygame.surfarray.blit_array(s, a.transpose(1, 0, 2)); return s
class Pays:
    """La vue `pays`, avec les champs lisses ; peindre(corps1, corps2...) : chaque passe ecrit vec4 passe(ivec2 p), la suivante la lit par P1."""
    def __init__(self, nom="pays"):
        self.v = v = Vue(nom); self.o = v.obj; self.f = f = champs(v); c = ctx()
        def t(a): x = c.texture((W, H), 4, np.ascontiguousarray(np.stack(a, -1).astype("f4")).tobytes(), dtype="f4"); x.filter = (moderngl.LINEAR, moderngl.LINEAR); x.repeat_x = x.repeat_y = False; return x
        self.tA = t([f["lisse"], f["val"], f["bois"], f["riv"]]); self.tB = t([f["connu"], f["vue"], f["zone"], f["large"]]); self.ms = 0
    def peindre(self, *corps):
        c = ctx(); v = self.v; ww, hh = v.size; self.ms = 0.; avant = None
        cst = "\n".join(f"const int {n}={i};" for i, n in enumerate(v.obj["sols"])) + "\n" + "\n".join(f"const int {n}={i};" for i, n in enumerate(v.obj["saisons"]))
        for k, co in enumerate(corps):
            der = k == len(corps) - 1; src = ENTETE.replace("CONSTANTES", cst).replace("#line 1\n", "") + COMMUN + co + "\nvoid main(){ ivec2 p=ivec2(int(gl_FragCoord.x),int(taille.y)-1-int(gl_FragCoord.y)); sortie=passe(p); }\n"
            prog = c.program(vertex_shader=_VERT, fragment_shader=src); tx = dict(v.tex); tx["tA"] = self.tA; tx["tB"] = self.tB
            if avant: tx["t1"] = avant
            for i, (n, x) in enumerate(tx.items()):
                x.use(i)
                if n in prog: prog[n].value = i
            for n, x in (("casePx", v.case_px * SS), ("taille", (float(ww), float(hh))), ("temps", 0.)):
                if n in prog: prog[n].value = x
            cible = c.texture((ww, hh), 4, dtype="f1" if der else "f2"); cible.filter = (moderngl.LINEAR, moderngl.LINEAR); cible.repeat_x = cible.repeat_y = False
            fbo = c.framebuffer([cible]); vao = c.vertex_array(prog, [(v.quad, "2f", "pos")]); fbo.use(); c.finish(); q = c.query(time=True)
            with q: vao.render(moderngl.TRIANGLE_STRIP)
            c.finish(); self.ms += q.elapsed / 1e6; avant = cible
        return _surf(np.frombuffer(fbo.read(components=3), np.uint8).reshape(hh, ww, 3)[::-1])
    def groupes(self):
        """Les cinq clans (nom, nombre, pied) du haut vers le bas, puis le village."""
        n = {48: "Tadita", 50: "Nera", 31: "Emaemae", 60: "Arare", 57: "Illi"}; g = []
        for j in self.o["jetons"]:
            k = next(int(e["texte"]) for e in self.o["etiquettes"] if e["texte"].isdigit() and abs(e["y"] - j["y"]) < 3 and 0 < e["x"] - j["x"] < 40); g.append((n[k], k, j["x"] + {50: -12, 48: 4}.get(k, 0), j["y"]))   # deux clans voisins : un pas de cote, pour lire les deux noms
        return sorted(g, key=lambda q: q[3]), (self.o["villages"][0]["x"], self.o["villages"][0]["y"])
def contour(champ, niveau=0., lisse=5, pas=2.0):
    """Les lignes fermees (listes de points 1x, regulieres) ou le champ passe par `niveau`."""
    m = pygame.mask.Mask((W + 40, H + 40)); a = np.pad(champ > niveau, 20)
    s = pygame.Surface((W + 40, H + 40), pygame.SRCALPHA); pygame.surfarray.pixels_alpha(s)[:] = (a.T * 255).astype(np.uint8); m = pygame.mask.from_surface(s); out = []
    for c in m.connected_components(60):
        p = np.array(c.outline(), np.float32) - 20 + .5
        k = np.exp(-np.arange(-3 * lisse, 3 * lisse + 1) ** 2 / (2. * lisse * lisse)); k /= k.sum(); r = 3 * lisse
        q = np.concatenate([p[-r:], p, p[:r]]); q = np.stack([np.convolve(q[:, i], k, "valid") for i in (0, 1)], 1); q = np.concatenate([q, q[:1]])
        L = np.concatenate([[0], np.cumsum(np.hypot(*np.diff(q, axis=0).T))]); n = max(8, int(L[-1] / pas)); t = np.linspace(0, L[-1], n, endpoint=False); out.append(np.stack([np.interp(t, L, q[:, i]) for i in (0, 1)], 1))
    return out

# --- le texte et les petites choses ---------------------------------------------------------------------------------
def mel(a, b, t): return tuple(int(a[i] + (b[i] - a[i]) * t) for i in range(3))
def police(nom, t): return theme.font_file(nom, t)
def largeur(t, nom, taille): return police(nom, taille).size(t)[0]
def ecrire(s, t, x, y, nom, taille, c, a="g", halo=None, r=2, force=255):
    """Ecrit `t` ; (x, y) : la ligne du milieu des petites lettres. a : g(auche), c(entre), d(roite)."""
    f = police(nom, taille); i = f.render(t, True, c); w, h = i.get_size(); x0 = x - (0 if a == "g" else w / 2 if a == "c" else w); y0 = y - h * .5; x0, y0 = round(x0), round(y0)
    if halo:
        m = f.render(t, True, halo); b = pygame.Surface((w + 2 * r + 4, h + 2 * r + 4), pygame.SRCALPHA); b.fill((*halo, 0))
        for dx in range(-r, r + 1):
            for dy in range(-r, r + 1):
                if dx * dx + dy * dy <= r * r + .5: b.blit(m, (r + 2 + dx, r + 2 + dy))
        b.set_alpha(force); s.blit(b, (x0 - r - 2, y0 - r - 2))
    s.blit(i, (x0, y0)); return x0 + w
def toile(w=W, h=H, z=1): return pygame.Surface((int(w * z), int(h * z)), pygame.SRCALPHA)
def poser(s, t, x=0, y=0, z=3, alpha=255):
    t = pygame.transform.smoothscale(t, (round(t.get_width() / z), round(t.get_height() / z))) if z != 1 else t
    if alpha < 255: t.set_alpha(alpha)
    s.blit(t, (round(x), round(y)))
def ombre(s, forme, dx, dy, r, c=(0, 0, 0), a=120):
    """L'ombre d'un dessin (alpha) : decalee, floue. `forme` : surface plein ecran ou (surface, x, y)."""
    f, x, y = forme if isinstance(forme, tuple) else (forme, 0, 0); m = int(3 * r + 2); w, h = f.get_size(); t = pygame.Surface((w + 2 * m, h + 2 * m), pygame.SRCALPHA)
    al = np.pad(pygame.surfarray.array_alpha(f), m).astype(np.float32); al = flou(al, r) if r > .3 else al; t.fill((*c, 0)); pygame.surfarray.pixels_alpha(t)[:] = np.clip(al * a / 255., 0, 255).astype(np.uint8); s.blit(t, (round(x + dx - m), round(y + dy - m)))
def plaque(w, h, r, c, z=4, bord=None, e=1, coins=None):
    t = toile(w, h, z); pygame.draw.rect(t, bord or c, (0, 0, w * z, h * z), border_radius=int(r * z))
    if bord: pygame.draw.rect(t, c, (e * z, e * z, (w - 2 * e) * z, (h - 2 * e) * z), border_radius=int(max(0, r - e) * z))
    return pygame.transform.smoothscale(t, (int(w), int(h)))
def garder(nom, s): SORTIE.mkdir(parents=True, exist_ok=True); pygame.image.save(s, str(SORTIE / f"{nom}.png"))
BARRE = ("Automne, an 20", "362 gens", "Vivres 2767, -64 par semaine")
