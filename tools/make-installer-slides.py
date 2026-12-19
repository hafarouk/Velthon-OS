from PIL import Image, ImageDraw, ImageFont, ImageFilter
import sys
SH="/tmp/shots/s/"; BR="/home/claude/vdesk/config/includes.chroot/etc/calamares/branding/velthon/"
SRC=BR+"welcome.png"     # the official logo (transparent); it is only ever shown in its own colours, on a light tile
F="/usr/share/fonts/opentype/inter/"
W,H=1280,720
GOLD=(242,194,48)
def font(name,size): return ImageFont.truetype(F+name,size)
def bg():
    im=Image.new("RGB",(W,H))
    d=ImageDraw.Draw(im)
    for y in range(H):   # navy, slightly lighter towards the bottom-right
        t=y/H; d.line([(0,y),(W,y)],fill=(int(9+8*t),int(15+12*t),int(34+22*t)))
    glow=Image.new("L",(W,H),0); g=ImageDraw.Draw(glow)
    g.ellipse([W*0.45,H*0.55,W*1.35,H*1.7],fill=120)
    glow=glow.filter(ImageFilter.GaussianBlur(140))
    warm=Image.new("RGB",(W,H),(120,80,20))
    im=Image.composite(warm,im,glow.point(lambda v:int(v*0.55)))
    return im
def tile(size):
    """The VELTHON logo on its light tile (white, thin gold edge): black and gold stay readable on any background."""
    k=4; S=size*k
    t=Image.new("RGBA",(S,S),(0,0,0,0)); d=ImageDraw.Draw(t)
    d.rounded_rectangle([0,0,S-1,S-1],int(S*0.22),fill=(255,255,255,255),outline=(248,196,0,255),width=max(2,int(S*0.02)))
    lg=Image.open(SRC).convert("RGBA"); m=int(S*0.80); lg=lg.resize((m,int(m*lg.height/lg.width)),Image.LANCZOS)
    t.paste(lg,((S-lg.width)//2,(S-lg.height)//2),lg)
    return t.resize((size,size),Image.LANCZOS)
def rounded(img,r):
    m=Image.new("L",img.size,0); ImageDraw.Draw(m).rounded_rectangle([0,0,img.size[0]-1,img.size[1]-1],r,fill=255); return m
def slide(out,label,title,sub,shot,crop=None):
    im=bg(); d=ImageDraw.Draw(im)
    # screenshot, right side, bleeding off the right edge a little
    s=Image.open(SH+shot+".png").convert("RGB")
    if crop: s=s.crop(crop)
    sw=660; sh=int(s.height*sw/s.width)
    if sh>540: sh=540; sw=int(s.width*sh/s.height)
    s=s.resize((sw,sh),Image.LANCZOS)
    x=W-sw-48; y=(H-sh)//2+10
    sha=Image.new("L",(W,H),0); ImageDraw.Draw(sha).rounded_rectangle([x+8,y+18,x+sw+8,y+sh+18],18,fill=170)
    sha=sha.filter(ImageFilter.GaussianBlur(22)); im=Image.composite(Image.new("RGB",(W,H),(0,0,0)),im,sha)
    im.paste(s,(x,y),rounded(s,16)); d=ImageDraw.Draw(im)
    d.rounded_rectangle([x-1,y-1,x+sw,y+sh],17,outline=GOLD+(255,),width=2)
    # text column
    lx=72
    d.text((lx,190),label.upper(),font=font("Inter-Regular.otf",17),fill=GOLD,spacing=6)
    d.line([(lx,222),(lx+46,222)],fill=GOLD,width=2)
    yy=246
    for line in title.split("\n"):
        d.text((lx,yy),line,font=font("Inter-Light.otf",54),fill=(246,244,238)); yy+=66
    yy+=14
    for line in sub.split("\n"):
        d.text((lx,yy),line,font=font("Inter-Light.otf",21),fill=(176,186,210)); yy+=31
    # brand
    lg=tile(40)
    im.paste(lg,(lx,H-80),lg); d.text((lx+52,H-69),"VELTHON",font=font("Inter-Regular.otf",17),fill=(220,224,235))
    im.save(out,quality=90)
slides=[
 ("01.jpg","Today","Your day,\nat a glance.","Time, weather, what's next and the\nnote you mustn't forget, on your desktop.","01b_desktop_clock",(0,0,1280,800)),
 ("02.jpg","App Center","Every app.\nOne place.","Android, Windows and desktop apps from\nevery store, installed with one click.","25_app_center",(0,40,1000,720)),
 ("03.jpg","Start","Find anything\nin a second.","Pinned apps, recent files and your calendar,\nall one click away.","31b_start_menu",(70,20,760,640)),
 ("04.jpg","Assistant","Ask. Done.","Sign in with your ChatGPT account\nand ask from anywhere on the laptop.","52b_settings_ai_signed_in",(100,40,1080,680)),
 ("05.jpg","Your style","Make it\nyours.","Themes, wallpapers, icon sets and Docks\nthat change the whole look.","24_pack_ocean_desktop",(0,0,1280,800)),
 ("06.jpg","Organised","Everything\nin its place.","Colour folders, VIP apps and spaces\nfor Work, Study and Personal.","45_all_apps",(0,0,1000,720)),
 ("07.jpg","Protected","Safe by design.","Signed updates, a built-in firewall\nand private folders for everyone.","08_settings_security",(100,40,1080,680)),
]
for a in slides: slide(*a)
# final slide: logo
im=bg(); d=ImageDraw.Draw(im)
lg=tile(160)
im.paste(lg,((W-160)//2,180),lg)
t="Almost there."; f=font("Inter-Light.otf",58); w=d.textlength(t,font=f); d.text(((W-w)/2,380),t,font=f,fill=(246,244,238))
t="VELTHON is getting your laptop ready. It will restart when it's done."; f=font("Inter-Light.otf",22); w=d.textlength(t,font=f)
d.text(((W-w)/2,468),t,font=f,fill=(176,186,210))
t="© 2026 VELTHON"; f=font("Inter-Regular.otf",15); w=d.textlength(t,font=f); d.text(((W-w)/2,H-60),t,font=f,fill=(140,150,175))
im.save("08.jpg",quality=90)

# the installer's own logo (sidebar): the same light tile
tile(240).save(BR+"logo.png")
