import socle; socle.H = 916
from donnees import *
from src.kora import bands as B, points, globe
from src.kora.render import view_params, HUD_HEIGHT
st,play,r=jeu("an20"); s,v=village(st); n=st.bands[63]; play.selected=63
carte(st,play,r,s,900,522); g=view_params(play.zoom,W,916,HUD_HEIGHT)
for x,y in ((610,352),(600,430),(900,750)):
    hx=globe.pixel_to_hex_globe(x,y+52,st.world,play.globe_yaw,play.globe_pitch,play.globe_roll,*g); q=B._at(n,(hx,(0,0))); p=B._provisions(st,q)
    k=(n.order,n.path,n.aim_u,n.aim_v); B.set_goto(st,63,hx); w=len(B.route_of(st,n)); n.order,n.path,n.aim_u,n.aim_v=k
    print((x,y),"collecte",round(B.forage_now(st,q)),"hiver",round(p["winter"]),"semaines",w,"lieues",points.lieux(st.world,n,hx),"au plus bas",round(p["low"]))
