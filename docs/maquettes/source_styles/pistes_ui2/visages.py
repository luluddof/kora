"""Les visages du conseil : une tete large de 84 et haute de 106 unites, dessinee autour de (0, 0)."""
from dessin import *
GENS = {
 "gardienne": dict(peau=(190, 132, 92), cheveux=(58, 38, 28), habit=(176, 92, 58), fond=(238, 214, 160), joue=1.05, menton=.92, humeur="inquiet"),
 "chasseur": dict(peau=(206, 150, 106), cheveux=(70, 44, 28), habit=(122, 128, 84), fond=(206, 218, 182), joue=.96, menton=.96, humeur="calme"),
 "guerrier": dict(peau=(168, 112, 76), cheveux=(38, 28, 26), habit=(112, 76, 52), fond=(222, 200, 178), joue=1.06, menton=1.22, humeur="ferme"),
 "ancienne": dict(peau=(204, 154, 116), cheveux=(236, 230, 220), habit=(98, 120, 136), fond=(204, 216, 222), joue=.98, menton=.86, humeur="doux"),
 "nera": dict(peau=(184, 128, 88), cheveux=(122, 106, 96), habit=(172, 58, 48), fond=(240, 206, 178), joue=1.0, menton=1.0, humeur="calme"),
 "tadita": dict(peau=(206, 156, 112), cheveux=(60, 38, 26), habit=(190, 132, 64), fond=(240, 206, 178), joue=1.0, menton=.9, humeur="doux"),
 "emaemae": dict(peau=(150, 100, 68), cheveux=(36, 28, 26), habit=(110, 126, 90), fond=(240, 206, 178), joue=1.04, menton=1.0, humeur="calme"),
 "arare": dict(peau=(214, 164, 122), cheveux=(150, 92, 50), habit=(96, 116, 132), fond=(240, 206, 178), joue=.96, menton=1.04, humeur="calme"),
 "illi": dict(peau=(172, 118, 82), cheveux=(80, 60, 50), habit=(150, 92, 74), fond=(240, 206, 178), joue=1.05, menton=.95, humeur="doux")}
def epi(t, f, x, y, ang, s, h=46):
    dx, dy = math.sin(ang), -math.cos(ang); t.trait((178, 134, 56), [f(x, y), f(x + dx * h, y + dy * h)], 2.2 * s)
    for q in range(7):
        for c in (-1, 1): a, b = x + dx * (h - 24 + q * 5), y + dy * (h - 24 + q * 5); g = (a + c * 4 * -dy, b + c * 4 * dx); t.poly((232, 186, 84), [f(a, b), f(g[0] + dx * 2, g[1] + dy * 2), f(a + dx * 9 + c * 2 * -dy, b + dy * 9 + c * 2 * dx)], (160, 112, 40), .9 * s)
def visage(t, x, y, s, qui, cadre=None):
    """cadre : (x, y, w, h) d'un rectangle, ou ("rond", rayon) : tout se coupe a ses bords."""
    g = GENS[qui]; pe, ch, ha = g["peau"], g["cheveux"], g["habit"]; f = lambda a, b: (x + a * s, y + b * s); L = lambda pts, n=8, ferme=False: courbe([f(*p) for p in pts], ferme, n); bp = fonce(pe, .5); bc = fonce(ch, .45) if qui != "ancienne" else (150, 142, 132); net = s > .6
    if cadre: m = ovale(x, y + 10 * s, cadre[1], cadre[1]) if cadre[0] == "rond" else coins(cadre, 14); t.poly(g["fond"], m); t.masque = m
    # derriere
    if qui == "gardienne":
        for a, b, k in ((66, 104, .12), (74, 108, .3), (58, 100, -.06), (82, 114, .48)): epi(t, f, a, b, k, s, 96)
    if qui == "chasseur": t.trait((120, 78, 44), L([(-58, -78), (-88, -20), (-84, 60), (-50, 118)]), 5 * s); t.trait((236, 226, 204), [f(-58, -78), f(-50, 118)], 1.3 * s)
    if qui == "guerrier":
        t.trait((122, 82, 48), [f(74, 120), f(74, -40)], 5 * s); t.poly((140, 138, 134), [f(66, -36), f(74, -72), f(82, -36), f(74, -28)], (70, 68, 66), 1.4 * s)
        t.poly((182, 128, 74), ovale(*f(-82, 88), 42 * s, 50 * s), (92, 60, 36), 3 * s); t.poly((206, 74, 48), ovale(*f(-82, 88), 15 * s, 18 * s), (92, 60, 36), 1.6 * s)
    if qui == "ancienne": t.trait((126, 90, 58), L([(80, 130), (78, 20), (80, -40), (72, -58), (60, -52)]), 6 * s)
    # les cheveux du fond
    fondch = {"gardienne": [(-46, -20), (-50, 16), (-40, 40), (40, 40), (50, 16), (46, -20), (0, -58)], "chasseur": [(-47, -16), (-48, 20), (-36, 48), (36, 48), (48, 20), (47, -16), (0, -62)], "guerrier": [(-43, -24), (-42, 0), (42, 0), (43, -24), (0, -58)], "ancienne": [(-50, -14), (-54, 26), (-46, 60), (46, 60), (54, 26), (50, -14), (0, -64)], "nera": [(-50, -18), (-58, 24), (-54, 62), (-30, 72), (30, 72), (54, 62), (58, 24), (50, -18), (0, -66)]}.get(qui, [(-49, -16), (-52, 22), (-44, 54), (44, 54), (52, 22), (49, -16), (0, -64)])
    t.poly(ch if qui == "ancienne" else fonce(ch, .2), L(fondch, 8, True), bc, 1.3 * s)
    # le buste
    t.poly(ha, L([(-24, 62), (-60, 76), (-88, 96), (-98, 150)], 8) + L([(98, 150), (88, 96), (60, 76), (24, 62)], 8), fonce(ha, .45), 1.6 * s); t.poly(fonce(ha, .35), L([(40, 74), (74, 88), (88, 150), (56, 150)], 6, True), a=90)
    t.poly(fonce(pe, .16), L([(-17, 34), (-17, 60), (-30, 70), (0, 90), (30, 70), (17, 60), (17, 34)], 6, True), bp, 1.2 * s); t.poly(fonce(pe, .42), L([(-17, 42), (0, 60), (17, 42), (17, 56), (0, 70), (-17, 56)], 6, True), a=110)
    if qui == "chasseur":
        for i in range(15): a = math.pi * (i + .5) / 15; t.rond((196, 164, 122) if i % 2 else (180, 146, 104), *f(-50 * math.cos(a), 74 + 26 * math.sin(a) - 8), 13 * s, 12 * s, (112, 84, 56), 1.1 * s)
    if qui == "guerrier": t.poly((78, 52, 38), [f(-66, 76), f(-48, 70), f(66, 150), f(44, 150)], (44, 28, 20), 1.2 * s); [t.rond((206, 190, 150), *f(-46 + i * 24, 82 + i * 17), 3.4 * s) for i in range(4)]
    if qui == "ancienne": t.poly(clair(ha, .25), L([(-26, 58), (-62, 74), (-92, 100), (-60, 104), (-14, 96), (6, 118), (20, 94), (60, 104), (92, 100), (62, 74), (26, 58), (0, 88)], 6, True), fonce(ha, .4), 1.4 * s)
    if qui in ("nera", "emaemae"):
        for i in range(13): a = math.pi * (i + .5) / 13; t.rond((226, 208, 178) if i % 2 else (208, 186, 152), *f(-48 * math.cos(a), 72 + 24 * math.sin(a) - 8), 12 * s, 11 * s, (140, 112, 82), 1.1 * s)
    if qui in ("gardienne", "ancienne", "tadita"):
        for i in range(11): a = math.pi * (i + .5) / 11; t.rond(((214, 172, 74), (190, 60, 44))[i % 2] if qui != "ancienne" else (240, 230, 208), *f(-25 * math.cos(a), 66 + 21 * math.sin(a)), 4 * s, 4.4 * s, (96, 64, 36), .9 * s)
    # la tete
    j, k = g["joue"], g["menton"]
    for d in (-1, 1): t.poly(pe, ovale(*f(d * 42 * j, 4), 7 * s, 11 * s), bp, 1.2 * s); t.poly(fonce(pe, .3), ovale(*f(d * 42.5 * j, 5), 3 * s, 6 * s), a=120)
    tete = L([(0, -54), (30, -46), (42 * j, -16), (41 * j, 10), (31 * k, 36), (13 * k, 52), (0, 55), (-13 * k, 52), (-31 * k, 36), (-41 * j, 10), (-42 * j, -16), (-30, -46)], 8, True)
    t.poly(pe, tete, bp, 1.5 * s); garde = t.masque; t.masque = tete
    t.poly(fonce(pe, .4), L([(24, -60), (32, -20), (27, 20), (10, 60), (60, 60), (60, -60)], 6, True), a=52); t.poly((214, 84, 60), ovale(*f(-24, 17), 10 * s, 7 * s), a=52); t.poly((214, 84, 60), ovale(*f(24, 17), 10 * s, 7 * s), a=52); t.masque = garde
    barbe = qui in ("chasseur", "guerrier")
    if barbe:
        q = 1 if qui == "guerrier" else .82
        t.poly(ch, L([(-41 * j, 2), (-37 * j, 16), (-24, 22), (-10, 21), (0, 23), (10, 21), (24, 22), (37 * j, 16), (41 * j, 2), (35 * k, 38), (15 * k, 56 + 6 * q), (0, 60 + 8 * q), (-15 * k, 56 + 6 * q), (-35 * k, 38)], 7, True), bc, 1.1 * s)
    # les yeux
    hum = g["humeur"]
    for d in (-1, 1):
        ex, ey = d * 17, -4; am = L([(ex - 9.5, ey + 1), (ex - 3, ey - 5.4), (ex + 5, ey - 4.6), (ex + 9.5, ey + .6), (ex + 4, ey + 4.6), (ex - 4, ey + 4.8)], 5, True); t.poly((252, 248, 240), am); gm = t.masque; t.masque = am if net else gm
        t.poly((74, 46, 30), ovale(*f(ex + .6, ey - .4), 4.9 * s, 5.2 * s)); t.poly((22, 16, 14), ovale(*f(ex + .6, ey - .4), 2.4 * s, 2.6 * s)); t.masque = gm; t.poly((255, 255, 255), ovale(*f(ex + 2.4, ey - 2.4), 1.4 * s, 1.4 * s))
        t.trait((44, 28, 22), L([(ex - 10, ey + .8), (ex - 3, ey - 5.6), (ex + 5, ey - 4.8), (ex + 10, ey + .8)], 5), 2.1 * s)
        so = {"inquiet": [(7, -21), (16, -20), (28, -13)], "calme": [(8, -16), (18, -20.5), (28, -16)], "ferme": [(7, -13), (17, -18), (29, -17)], "doux": [(8, -17), (18, -21), (28, -15)]}[hum]
        t.trait(ch if qui != "ancienne" else (206, 198, 186), L([(d * a, b) for a, b in so], 6), (4.4 if qui != "guerrier" else 5.8) * s)
    t.trait(fonce(pe, .42), L([(4, -4), (7.4, 9), (8, 14), (1, 17.4), (-6, 15)], 6), 1.9 * s)
    my = 32 if not barbe else 33.5
    if barbe: t.poly(ch, L([(-17, 28), (-7, 22), (0, 24), (7, 22), (17, 28), (8, 27.6), (-8, 27.6)], 5, True))
    bouche = {"inquiet": [(-11, my + 4), (-4, my + .6), (4, my + .6), (11, my + 4)], "calme": [(-11, my - 1), (-3, my + 2), (4, my + 2), (12, my - 2)], "ferme": [(-11, my), (0, my + .6), (11, my)], "doux": [(-13, my - 2.6), (-5, my + 2.4), (5, my + 2.4), (13, my - 2.6)]}[hum]
    t.trait((132, 56, 44) if not barbe else (196, 112, 88), L(bouche, 6), 2.8 * s)
    if hum == "inquiet": [t.trait(fonce(pe, .34), L([(-7, y0), (0, y0 - 1.4), (7, y0)], 4), 1.3 * s) for y0 in (-26, )]
    if qui in ("ancienne", "nera"):
        r_ = fonce(pe, .3)
        for d in (-1, 1): t.trait(r_, L([(d * 11, 17), (d * 17, 24), (d * 18, 31)], 5), 1.4 * s); t.trait(r_, [f(d * 29, -3), f(d * 34, -6)], 1.2 * s); t.trait(r_, [f(d * 29, 0), f(d * 35, 0)], 1.2 * s); t.trait(r_, L([(d * 10, 6), (d * 17, 8.6), (d * 25, 6)], 5), 1.2 * s)
    if qui == "ancienne": [t.trait(fonce(pe, .26), L([(-16, a), (0, a - 2), (16, a)], 4), 1.3 * s) for a in (-28, -33)]
    if qui == "guerrier": t.trait((214, 158, 130), L([(27, 4), (30, 11), (31, 18)], 5), 2 * s)
    # les cheveux de devant, les coiffes
    if qui == "gardienne":
        foulard = (214, 160, 56); t.poly(ch, L([(-43, 2), (-41, -28), (-20, -38), (0, -36), (20, -38), (41, -28), (43, 2), (38, -14), (24, -29), (0, -31), (-24, -29), (-38, -14)], 6, True)); t.poly(foulard, L([(-45, -18), (-46, -44), (-26, -70), (6, -76), (34, -64), (47, -40), (45, -18), (24, -34), (0, -38), (-24, -34)], 7, True), fonce(foulard, .5), 1.5 * s)
        for a in ([(-42, -28), (-14, -50), (20, -70)], [(-34, -28), (0, -46), (40, -52)]): t.trait(fonce(foulard, .3), L(a, 6), 1.5 * s)
        t.poly(fonce(foulard, .1), L([(40, -34), (56, -50), (64, -38), (54, -28)], 6, True), fonce(foulard, .5), 1.4 * s); t.poly(foulard, L([(42, -30), (62, -26), (60, -10), (46, -20)], 6, True), fonce(foulard, .5), 1.4 * s); [t.rond((226, 182, 78), *f(d * 45, 18), 4 * s, 4 * s, (120, 80, 30), 1 * s) for d in (-1, 1)]
    elif qui == "chasseur":
        t.poly(ch, L([(-46, 0), (-49, -34), (-30, -62), (2, -68), (32, -60), (48, -34), (46, 0), (39, -20), (22, -34), (2, -30), (-16, -38), (-38, -20)], 7, True), bc, 1.3 * s)
        for a in ([(-34, -30), (-22, -50), (0, -60)], [(8, -36), (22, -48), (30, -54)]): t.trait(clair(ch, .22), L(a, 6), 1.5 * s)
        t.poly((240, 234, 222), L([(38, -50), (54, -82), (70, -96), (66, -72), (48, -44)], 6, True), (110, 100, 88), 1.2 * s); t.poly((190, 60, 40), L([(62, -86), (70, -96), (67, -80)], 4, True)); t.trait((110, 100, 88), [f(42, -48), f(68, -94)], 1.1 * s); t.trait((150, 96, 52), L([(-46, -30), (0, -46), (47, -32)], 8), 5 * s)
    elif qui == "guerrier":
        t.poly(ch, L([(-42, -14), (-43, -40), (-24, -60), (0, -64), (24, -60), (43, -40), (42, -14), (34, -36), (0, -44), (-34, -36)], 7, True), bc, 1.3 * s); t.poly(ch, L([(-13, -58), (-17, -78), (0, -90), (17, -78), (13, -58)], 7, True), bc, 1.3 * s); t.trait((196, 74, 48), L([(-12, -62), (0, -66), (12, -62)], 5), 5 * s)
    elif qui == "ancienne":
        for d in (-1, 1): t.poly(ch, L([(0, -48), (d * 14, -40), (d * 32, -24), (d * 40, 0), (d * 46, 20), (d * 52, 4), (d * 50, -34), (d * 28, -62), (0, -66)], 7, True), bc, 1.3 * s)
        for d in (-1, 1):
            for i in range(6): t.poly(ch, ovale(*f(d * (49 + (i % 2) * 3), 28 + i * 15), 9.5 * s, 10 * s), bc, 1.2 * s)
            t.trait((190, 66, 44), [f(d * 41, 112), f(d * 60, 112)], 5 * s)
        for a in ([(-8, -58), (-26, -44), (-42, -14)], [(8, -58), (26, -44), (42, -14)]): t.trait((196, 188, 176), L(a, 6), 1.5 * s)
    elif qui == "nera":
        t.poly(ch, L([(-46, 4), (-51, -34), (-30, -64), (0, -70), (32, -62), (51, -32), (46, 4), (41, -16), (28, -34), (6, -40), (-20, -32), (-40, -14)], 7, True), bc, 1.3 * s)
        for a in ([(-42, -10), (-34, -40), (-12, -60)], [(12, -46), (30, -40), (42, -14)], [(2, -44), (10, -58), (20, -62)]): t.trait((206, 196, 184), L(a, 6), 2 * s)
        t.trait((178, 52, 40), L([(-49, -26), (-26, -40), (4, -45), (30, -41), (50, -25)], 8), 6.4 * s); [t.rond((240, 226, 196), *f(a, b), 2.2 * s) for a, b in ((-26, -40), (4, -45), (30, -41))]
        for d in (-1, 1): t.poly(ch, L([(d * 44, -4), (d * 52, 20), (d * 56, 48), (d * 47, 66), (d * 40, 44), (d * 44, 20)], 6, True), bc, 1.2 * s)
    else:
        fr = {"tadita": [(-47, 2), (-50, -34), (-30, -62), (0, -68), (30, -62), (50, -34), (47, 2), (38, -22), (10, -40), (-30, -26)], "emaemae": [(-46, -6), (-50, -36), (-30, -66), (0, -72), (30, -66), (50, -36), (46, -6), (36, -32), (0, -38), (-36, -32)], "arare": [(-46, 4), (-52, -30), (-32, -62), (0, -66), (34, -62), (50, -30), (46, 4), (34, -26), (-6, -30), (-36, -20)], "illi": [(-46, 0), (-50, -30), (-28, -64), (0, -68), (28, -64), (50, -30), (46, 0), (40, -18), (24, -32), (0, -42), (-24, -32), (-40, -18)]}[qui]
        t.poly(ch, L(fr, 7, True), bc, 1.3 * s)
    t.masque = None
    if cadre and cadre[0] != "rond": t.trait(ENCRE, coins(cadre, 14) + [coins(cadre, 14)[0]], 2.4)
if __name__ == "__main__":
    t = Toile(1120, 700, PAPIER)
    for i, q in enumerate(("gardienne", "chasseur", "guerrier", "ancienne")): visage(t, 145 + i * 275, 160, 1.3, q, (15 + i * 275, 20, 260, 300))
    visage(t, 145, 490, 1.3, "nera", (15, 350, 260, 300))
    for i, q in enumerate(("tadita", "emaemae", "arare", "illi", "nera")): visage(t, 360 + i * 80, 500, .34, q, ("rond", 26))
    pygame.image.save(t.rendre(), str(ICI / "essai_visages.png"))
