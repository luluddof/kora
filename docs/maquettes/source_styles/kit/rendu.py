"""LE BANC DE DESSIN : un style = un fragment shader GLSL (le meme genre de programme
que le jeu fait deja tourner : src/kora/globe_gpu.py) + des dessins pygame par-dessus.

    from rendu import Vue
    v = Vue("pays")                       # debut | pays | royaume | planete
    img = v.nuancer(GLSL, temps=0.0)      # -> pygame.Surface 1536x864 (dessin fait a 3072x1728, reduit : lisse)
    print(v.ms)                           # le temps de la carte graphique (ms, a 3072x1728)

GLSL : le corps du programme. Il doit definir  vec3 style(ivec2 p)  (p : pixel 2x, y vers le bas)
et rendre une couleur 0..1. L'en-tete (ENTETE) donne les couches et du bruit :
  int   sol(p)        code du sol (constantes PLAINE, FORET... ; 255 : hors de la planete)
  int   saison(p)     constantes PRINTEMPS, ETE, AUTOMNE, HIVER
  int   brume(p)      0 inconnu, 1 deja vu, 2 en vue
  int   zone(p)       -1 personne, sinon le numero du peuple ; vec3 zoneCouleur(int z)
  float force(p)      l'opacite de l'influence (0..1)
  float champ(p)      les champs des villages (0..1)
  vec3  monde(p)      le point sur la sphere (rayon 1) : ancrer ici TOUT bruit ou motif, sinon il
                      nage quand la camera bouge. Une case vaut CASE = 2*PI/1536 en unites de sphere.
  float hauteur(p), temperature(p), humidite(p), zProf(p)
  float dCote(p)  distance signee au rivage (pixels 2x ; >0 sur terre, <0 dans l'eau)
  float dSol(p), dZone(p)  distance au plus proche bord de sol / de zone
  float dBrume(p) >0 dans le connu ; dVue(p) >0 dans le visible
  float bruit(vec3), fbm(vec3, int octaves), vec2 cellule(vec3) (F1, F2 : Worley) ; float hash1(vec3)
  uniform float temps, casePx (pixels 2x par case), joueur ; uniform vec2 taille
On peut lire un voisin : hauteur(p + ivec2(3,0)). `v.obj` : les objets (jetons, villages, rivieres,
etiquettes, noms) en pixels 1x.  v.rivieres_masque(...) : les rivieres en texture (couche 'riviere').
"""
import json, os, sys, time
os.environ.setdefault("SDL_VIDEODRIVER", "dummy")
from pathlib import Path
import numpy as np, pygame, moderngl
ICI = Path(__file__).resolve().parent.parent
W, H, SS = 1536, 864, 2
pygame.init()
if not pygame.display.get_surface(): pygame.display.set_mode((1, 1))
_CTX = None
def ctx():
    global _CTX
    if _CTX is None: _CTX = moderngl.create_standalone_context(require=330)
    return _CTX
_VERT = "#version 330\nin vec2 pos; void main(){ gl_Position=vec4(pos,0.,1.); }"
ENTETE = """#version 330
uniform isampler2D tSols;   // sol, saison, brume, zone
uniform sampler2D tDist;    // dCote, dSol, dZone, dBrume
uniform sampler2D tNature;  // hauteur, temperature, humidite, champ
uniform sampler2D tMonde;   // x, y, z, dVue
uniform sampler2D tPlus;    // force, riviere (0..1), distance a la riviere (pixels 2x), profondeur z
uniform sampler2D tZones;
uniform float temps, casePx, joueur; uniform vec2 taille;
out vec4 sortie;
const float PI=3.14159265; const float CASE=2.0*PI/1536.0;
CONSTANTES
ivec2 lim(ivec2 p){ return clamp(p, ivec2(0), ivec2(taille)-1); }
int sol(ivec2 p){ return texelFetch(tSols,lim(p),0).r; }
int saison(ivec2 p){ return texelFetch(tSols,lim(p),0).g; }
int brume(ivec2 p){ return texelFetch(tSols,lim(p),0).b; }
int zone(ivec2 p){ return texelFetch(tSols,lim(p),0).a; }
float dCote(ivec2 p){ return texelFetch(tDist,lim(p),0).r; }
float dSol(ivec2 p){ return texelFetch(tDist,lim(p),0).g; }
float dZone(ivec2 p){ return texelFetch(tDist,lim(p),0).b; }
float dBrume(ivec2 p){ return texelFetch(tDist,lim(p),0).a; }
float hauteur(ivec2 p){ return texelFetch(tNature,lim(p),0).r; }
float temperature(ivec2 p){ return texelFetch(tNature,lim(p),0).g; }
float humidite(ivec2 p){ return texelFetch(tNature,lim(p),0).b; }
float champ(ivec2 p){ return texelFetch(tNature,lim(p),0).a; }
vec3 monde(ivec2 p){ return texelFetch(tMonde,lim(p),0).xyz; }
float dVue(ivec2 p){ return texelFetch(tMonde,lim(p),0).a; }
float force(ivec2 p){ return texelFetch(tPlus,lim(p),0).r; }
float riviere(ivec2 p){ return texelFetch(tPlus,lim(p),0).g; }
float dRiviere(ivec2 p){ return texelFetch(tPlus,lim(p),0).b; }
float zProf(ivec2 p){ return texelFetch(tPlus,lim(p),0).a; }
vec3 zoneCouleur(int z){ return z<0 ? vec3(0.) : texelFetch(tZones,ivec2(z,0),0).rgb; }
float hash1(vec3 p){ p=fract(p*vec3(.1031,.1030,.0973)); p+=dot(p,p.yzx+33.33); return fract((p.x+p.y)*p.z); }
vec3 hash3(vec3 p){ p=fract(p*vec3(.1031,.1030,.0973)); p+=dot(p,p.yxz+33.33); return fract((p.xxy+p.yxx)*p.zyx); }
float bruit(vec3 x){ vec3 i=floor(x),f=fract(x); f=f*f*(3.-2.*f);
 return mix(mix(mix(hash1(i),hash1(i+vec3(1,0,0)),f.x),mix(hash1(i+vec3(0,1,0)),hash1(i+vec3(1,1,0)),f.x),f.y),
            mix(mix(hash1(i+vec3(0,0,1)),hash1(i+vec3(1,0,1)),f.x),mix(hash1(i+vec3(0,1,1)),hash1(i+vec3(1,1,1)),f.x),f.y),f.z); }
float fbm(vec3 x,int n){ float a=.5,s=0.,t=0.; for(int i=0;i<n;i++){ s+=a*bruit(x); t+=a; a*=.5; x=x*2.03+17.1; } return s/t; }
vec2 cellule(vec3 x){ vec3 i=floor(x),f=fract(x); float a=9.,b=9.; for(int k=-1;k<=1;k++)for(int j=-1;j<=1;j++)for(int l=-1;l<=1;l++){
 vec3 o=vec3(l,j,k); vec3 r=o+hash3(i+o)-f; float d=dot(r,r); if(d<a){b=a;a=d;}else if(d<b)b=d; } return sqrt(vec2(a,b)); }
#line 1
"""
FIN = """
void main(){ ivec2 p=ivec2(int(gl_FragCoord.x), int(taille.y)-1-int(gl_FragCoord.y)); sortie=vec4(clamp(style(p),0.,1.),1.); }
"""
class Vue:
    def __init__(self, nom):
        self.nom = nom
        self.obj = json.loads((ICI / "vues" / f"{nom}.json").read_text(encoding="utf-8"))
        self.jeu = ICI / "vues" / f"{nom}_jeu.png"
        z = np.load(ICI / "vues" / f"{nom}.npz")
        self.c = {k: z[k] for k in z.files}
        self.case_px = self.obj["camera"]["case_px"]
        c = ctx(); self.tex = {}; hh, ww = self.c["sol"].shape; self.size = (ww, hh)
        def t(name, arr, comps, dtype):
            x = c.texture((arr.shape[1], arr.shape[0]), comps, np.ascontiguousarray(arr).tobytes(), dtype=dtype, alignment=1); x.filter = (moderngl.NEAREST, moderngl.NEAREST); self.tex[name] = x
        g = self.c
        t("tSols", np.stack([g["sol"], g["saison"], g["brume"], g["zone"]], -1).astype(np.int16), 4, "i2")
        t("tDist", np.stack([g["d_cote"], g["d_sol"], g["d_zone"], g["d_brume"]], -1).astype(np.float16), 4, "f2")
        t("tNature", np.stack([g["hauteur"], g["temperature"], g["humidite"], g["champ"]], -1).astype(np.float16), 4, "f2")
        t("tMonde", np.concatenate([g["monde"], g["d_vue"][..., None].astype(np.float32)], -1).astype(np.float32), 4, "f4")
        t("tZones", (np.asarray(g["zone_couleurs"], np.float32) / 255.0)[None], 3, "f4")
        riv, driv = self._rivieres()
        t("tPlus", np.stack([g["zone_force"] / 255.0, riv, driv, g["z"].astype(np.float32)], -1).astype(np.float16), 4, "f2")
        self.fbo = c.framebuffer([c.texture(self.size, 4, dtype="f1")]); self.quad = c.buffer(np.array([-1, -1, 1, -1, -1, 1, 1, 1], "f4").tobytes()); self.ms = 0.0
    def _rivieres(self):
        """Les rivieres : le masque lisse et la distance (pixels 2x) a l'axe, bornee a 60."""
        ww, hh = self.size
        d = np.full((hh, ww), 60.0, np.float32); m = np.zeros((hh, ww), np.float32)
        for r in self.obj["rivieres"]:
            p = np.array(r["pts"], np.float32) * SS; half = max(1.0, r["large"] * SS / 2)
            x0, y0 = np.maximum(p.min(0) - 62, 0).astype(int); x1, y1 = np.minimum(p.max(0) + 62, (ww, hh)).astype(int)
            if x1 <= x0 or y1 <= y0: continue
            Y, X = np.mgrid[y0:y1, x0:x1].astype(np.float32); best = np.full(X.shape, 1e9, np.float32)
            for a, b in zip(p[:-1], p[1:]):
                v = b - a; L = float(v @ v) + 1e-6; t = np.clip(((X - a[0]) * v[0] + (Y - a[1]) * v[1]) / L, 0, 1)
                best = np.minimum(best, (X - a[0] - t * v[0]) ** 2 + (Y - a[1] - t * v[1]) ** 2)
            q = np.sqrt(best); s = (slice(y0, y1), slice(x0, x1)); d[s] = np.minimum(d[s], q); m[s] = np.maximum(m[s], np.clip(half - q + 0.5, 0, 1))
        return m, d
    def nuancer(self, corps, temps=0.0, brut=False, **uniformes):
        cst = "\n".join(f"const int {n}={i};" for i, n in enumerate(self.obj["sols"])) + "\n" + "\n".join(f"const int {n}={i};" for i, n in enumerate(self.obj["saisons"]))
        prog = ctx().program(vertex_shader=_VERT, fragment_shader=ENTETE.replace("CONSTANTES", cst) + corps + FIN)
        def put(k, val):
            if k in prog: prog[k].value = val
        for i, (k, x) in enumerate(self.tex.items()): x.use(i); put(k, i)
        put("temps", temps); put("casePx", self.case_px * SS); put("taille", tuple(map(float, self.size))); put("joueur", float(self.obj["joueur"]["zone"]))
        for k, val in uniformes.items(): put(k, val)
        vao = ctx().vertex_array(prog, [(self.quad, "2f", "pos")]); self.fbo.use(); ctx().finish(); q = ctx().query(time=True)
        with q: vao.render(moderngl.TRIANGLE_STRIP)
        self.ms = round(q.elapsed / 1e6, 2)
        a = np.frombuffer(self.fbo.read(components=3), np.uint8).reshape(self.size[1], self.size[0], 3)[::-1]
        if brut: return a
        a = a.astype(np.uint16); a = ((a[::2, ::2] + a[1::2, ::2] + a[::2, 1::2] + a[1::2, 1::2] + 2) // 4).astype(np.uint8)
        s = pygame.Surface((W, H)); pygame.surfarray.blit_array(s, a.transpose(1, 0, 2)); return s
def jeu_theme():
    """La charte du jeu (theme.font, theme.icon, theme.C...) pour les objets et l'interface."""
    sys.path.insert(0, ".")
    from src.kora import theme
    return theme
