from donnees import *
st,play,r=jeu("an20"); s,b=village(st)
for plus in (0,300,400,450,500,550,700,923):
    a=serie(st,s,b,stock=b.stock+plus); print(plus,"creux",round(a["creux"],2),"vide",a["vide"],"perdus",a["perdus"])
