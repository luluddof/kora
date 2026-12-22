"""Le temps de la carte graphique, horloge chaude, a 3072x1728 (4 fois les pixels de son ecran) : 120 images de suite, la mediane des 40 dernieres.
   python mesure.py [v1] [vues...]"""
import estampe as M, sys, math, rendu
v1 = "v1" in sys.argv; L = [a for a in sys.argv[1:] if a != "v1"]
for n, e in (("pays",1),("debut",0),("royaume",1),("royaume",2),("planete",1),("montagne",1),("ilsen",1),("zoom_15",1)):
    if L and n not in L: continue
    v = M.Vue(n, M.MOI if (M.MOI / "vues" / f"{n}.npz").exists() else None); M.carte(v, -1, e); src=(M.MOI/("encre_v1.glsl" if v1 else "encre.glsl")).read_text(encoding="utf-8")
    c = v.obj["camera"]; S=M.SS
    cst = "\n".join(f"const int {a}={i};" for i, a in enumerate(v.obj["sols"])) + "\n" + "\n".join(f"const int {a}={i};" for i, a in enumerate(v.obj["saisons"]))
    prog = M.ctx().program(vertex_shader=rendu._VERT, fragment_shader=rendu.ENTETE.replace("CONSTANTES", cst) + src + rendu.FIN)
    U = dict(temps=0.0, casePx=v.case_px*S, taille=tuple(map(float, v.size)), joueur=0.0, cam=(c["cx"]*S, c["cy"]*S, c["focal"]*S, c["dist"]), rot=(math.cos(c["yaw"]), math.sin(c["yaw"]), math.cos(c["pitch"]), math.sin(c["pitch"])), tirage=-1, epoque=e)
    for i, (k, x) in enumerate(v.tex.items()):
        x.use(i); U[k] = i
    for k, x in U.items():
        if k in prog: prog[k].value = x
    vao = M.ctx().vertex_array(prog, [(v.quad, "2f", "pos")]); v.fbo.use(); t = []
    for i in range(120):
        q = M.ctx().query(time=True)
        with q: vao.render(M.moderngl.TRIANGLE_STRIP)
        t.append(q.elapsed / 1e6)
    print(n, "age", e, "ms: premiere", round(t[0], 2), "mediane chaude", round(sorted(t[-40:])[20], 2), "x", round(v.size[0] * v.size[1] / 3072 / 1728, 2), flush=True)
