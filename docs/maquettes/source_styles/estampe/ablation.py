import estampe as M, sys, math, rendu
src=(M.MOI/"encre.glsl").read_text(encoding="utf-8")
R = {"tout": [], "sans poncifs": [("r=RX;r>=-RY;r--","r=RX;r>=RX+1;r--")], "sans hauteurs": [("r=X2;r>=-Y2;r--","r=X2;r>=X2+1;r--")], "bruit constant": [("float br(vec3 x){","float br(vec3 x){ return .5;")], "sans betes": [("h.z<.36&&abs(lc)<1.25","false")], "sans copeaux": [("if(d<S*1.25){","if(false){")], "poncif vide": [("poncif(c,t,g.r,h2,dVue(ip)>4.?2:1,0.,vec2(0.));","c.r+=.01;")]}
for n, e in ((sys.argv[1], int(sys.argv[2])),):
    v = M.Vue(n, M.MOI if (M.MOI / "vues" / f"{n}.npz").exists() else None); M.carte(v, -1, e); c = v.obj["camera"]; S=M.SS
    cst = "\n".join(f"const int {a}={i};" for i, a in enumerate(v.obj["sols"])) + "\n" + "\n".join(f"const int {a}={i};" for i, a in enumerate(v.obj["saisons"]))
    for nom, l in R.items():
        t0 = src
        for a, b in l: assert a in t0, a; t0 = t0.replace(a, b)
        prog = M.ctx().program(vertex_shader=rendu._VERT, fragment_shader=rendu.ENTETE.replace("CONSTANTES", cst) + t0 + rendu.FIN)
        U = dict(temps=0.0, casePx=v.case_px*S, taille=tuple(map(float, v.size)), joueur=0.0, cam=(c["cx"]*S, c["cy"]*S, c["focal"]*S, c["dist"]), rot=(math.cos(c["yaw"]), math.sin(c["yaw"]), math.cos(c["pitch"]), math.sin(c["pitch"])), tirage=-1, epoque=e)
        for i, (k, x) in enumerate(v.tex.items()): x.use(i); U[k] = i
        for k, x in U.items():
            if k in prog: prog[k].value = x
        vao = M.ctx().vertex_array(prog, [(v.quad, "2f", "pos")]); v.fbo.use(); t = []
        for i in range(60):
            q = M.ctx().query(time=True)
            with q: vao.render(M.moderngl.TRIANGLE_STRIP)
            t.append(q.elapsed / 1e6)
        print(n, nom, round(sorted(t[-20:])[10], 2), flush=True)
