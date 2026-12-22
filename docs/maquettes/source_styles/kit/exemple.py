"""Le plus petit style : verifie que le banc marche."""
import sys; sys.path.insert(0, str(__import__("pathlib").Path(__file__).parent))
from rendu import *
v = Vue(sys.argv[1] if len(sys.argv) > 1 else "debut")
im = v.nuancer("""
vec3 style(ivec2 p){ int s=sol(p); if(s==255||brume(p)==0) return vec3(.02,.02,.03);
 float e=3.0; vec2 g=vec2(hauteur(p+ivec2(4,0))-hauteur(p-ivec2(4,0)),hauteur(p+ivec2(0,4))-hauteur(p-ivec2(0,4)))*60.; float l=clamp(.7-g.x-g.y,.2,1.3);
 vec3 c=mix(vec3(.75,.66,.4),vec3(.3,.45,.25),smoothstep(.4,1.6,humidite(p))); if(s==EAU) c=mix(vec3(.2,.4,.5),vec3(.08,.16,.26),clamp(-dCote(p)/190.,0.,1.));
 c*=l*(.85+.3*fbm(monde(p)/CASE*2.,4)); c=mix(c,vec3(.25,.45,.6),riviere(p)); if(zone(p)>=0) c=mix(c,zoneCouleur(zone(p)),dZone(p)<6.?.7:.15); return brume(p)==1?c*.45:c; }""")
pygame.image.save(im, str(ICI / "vues" / f"exemple_{v.nom}.png")); print(v.nom, v.ms, "ms", v.obj["sols"])
