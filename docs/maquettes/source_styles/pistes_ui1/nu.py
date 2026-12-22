from donnees import *
st,play,r=jeu("an20"); s,b=village(st); play.selected=63
sp=carte(st,play,r,s,800,470); print("an20",play.zoom,{st.bands[i].leader.name:(round(x),round(y)) for i,(x,y,_) in sp.items()})
pygame.image.save(r.screen,str(ICI/"nu_an20.png"))
st,play,r=jeu("an48"); s,b=village(st)
sp=carte(st,play,r,s,1000,450); print("an48",play.zoom,sp.get(b.id)); pygame.image.save(r.screen,str(ICI/"nu_an48.png"))
z=play.zoom
sp=carte(st,play,r,s,768,440,zoom=z*4); print("zoom",play.zoom,sp.get(b.id)); pygame.image.save(r.screen,str(ICI/"nu_an48_z.png"))
