"""Optional alternate Miso design; does not replace the original app sprites."""
from math import pi, sin, cos, tau
from pathlib import Path
from PIL import Image
from render_character_sprites import Canvas, arc, CLIPS, ONE_SHOTS

CELL = 144
OUTPUT = Path(__file__).resolve().parents[1] / "dist" / "miso-reference-sprites"
INK = "#21191b"
ORANGE = "#ffbd63"
SHADE = "#ee8e43"
STRIPE = "#f18738"
WHITE = "#fffaf5"
WHITE_SHADE = "#ead3d1"
PINK = "#ff968b"

def path(start, *segments):
    points = [start]
    for controls in segments:
        points.extend(list(arc((points[-1], *controls), 20))[1:])
    return points

def shape(c, pts, color, width=2.4):
    c.shape(pts, color, border=False)
    if width:
        c.line(pts + [pts[0]], INK, width)

def oval(c, xy, rx, ry, color, border=True):
    c.oval(xy, rx, ry, color, border=False)
    if border:
        pts = [(xy[0]+rx*cos(tau*i/64),xy[1]+ry*sin(tau*i/64)) for i in range(65)]
        c.line(pts, INK, 2.2)

def tail(c, x, y, seated, sway):
    if seated:
        pts = path((x,y), ((x+9,y+10),(x+32,y+12),(x+36,y-5+sway)),
                   ((x+39,y-20+sway),(x+22,y-23+sway),(x+15,y-10+sway)))
    else:
        pts = path((x,y), ((x-23,y+5),(x-31,y-11),(x-25,y-24+sway)),
                   ((x-20,y-35+sway),(x-9,y-30+sway),(x-12,y-22+sway)))
    c.stroke(pts, ORANGE, 13)
    for i in (int(len(pts)*.45),int(len(pts)*.72),int(len(pts)*.90)):
        px,py = pts[i]
        dx,dy = pts[i+1][0]-pts[i-1][0],pts[i+1][1]-pts[i-1][1]
        d = (dx*dx+dy*dy)**.5 or 1
        c.line([(px-dy/d*5.8,py+dx/d*5.8),(px+dy/d*5.8,py-dx/d*5.8)], STRIPE, 4)

def limb(c, root, foot, far=False, bend=0):
    mid = ((root[0]+foot[0])/2+bend,(root[1]+foot[1])/2)
    c.stroke(list(arc((root,mid,mid,foot), 16)), SHADE if far else ORANGE, 11)
    oval(c, (foot[0]+1,foot[1]+1), 9, 6, WHITE_SHADE if far else WHITE)

def head(c, x,y, angle=0, blink=1, happy=False, surprised=False):
    # One fixed coat pattern and facial construction for every pose.
    def tr(points):
        return [(x+a*cos(angle)-b*sin(angle), y+a*sin(angle)+b*cos(angle)) for a,b in points]
    def hshape(start, *segs, color, width=0):
        shape(c,tr(path(start,*segs)),color,width)
    def hoval(a,b,rx,ry,color,border=False):
        oval(c,tr([(a,b)])[0],rx,ry,color,border)
    def stroke(points,col,width):
        c.line(tr(points),col,width)

    for s in (-1,1):
        hshape((s*16,-22),((s*22,-32),(s*31,-38),(s*38,-37)),
               ((s*42,-25),(s*40,-13),(s*34,-7)),((s*29,-10),(s*22,-16),(s*16,-22)),color=ORANGE,width=2.6)
        hshape((s*22,-22),((s*27,-28),(s*31,-30),(s*34,-31)),
               ((s*37,-24),(s*36,-17),(s*32,-12)),((s*29,-16),(s*25,-20),(s*22,-22)),color=PINK,width=1.7)
    outline = path((-38,-2),((-39,-20),(-23,-29),(0,-29)),((23,-29),(39,-19),(39,-2)),
                   ((43,17),(25,30),(0,30)),((-25,30),(-43,17),(-38,-2)))
    shape(c,tr(outline),ORANGE,0)
    hshape((-36,13),((-20,8),(-6,1),(0,-17)),((4,1),(19,8),(36,13)),
           ((30,27),(13,30),(0,30)),((-17,30),(-31,24),(-36,13)),color=WHITE)
    hshape((-35,17),((-21,26),(19,27),(35,16)),((28,27),(13,30),(0,30)),
           ((-17,30),(-31,24),(-35,17)),color=WHITE_SHADE)
    for a in (-13,8):
        hshape((a-5,-28),((a+3,-28),(a+7,-27),(a+5,-24)),
               ((a+3,-17),(a-1,-10),(a-4,-12)),((a-8,-13),(a-6,-22),(a-5,-28)),color=STRIPE)
    c.line(tr(outline+[outline[0]]),INK,2.7)
    for s in (-1,1):
        for dy in (0,6):
            stroke(path((s*28,dy+5),((s*30,dy+3),(s*34,dy+3),(s*37,dy+6))),"#a44c2b",2.1)
        ex,ey=s*16,-1
        if blink<.25 or happy:
            stroke(path((ex-7,ey+1),((ex-3,ey-5),(ex+3,ey-5),(ex+7,ey+1))),INK,2.4)
        else:
            hoval(ex,ey,9.0,9.8*blink,INK)
            hoval(ex-2.6,ey-3,3.2,3.2*blink,WHITE)
            hoval(ex+2,ey+4,1.4,1.4*blink,WHITE)
    hshape((-3.2,9),((-5,6),(5,6),(3.2,9)),((2,12),(-2,12),(-3.2,9)),color=INK)
    if surprised:
        hoval(0,16,3.4,4.1,INK)
    else:
        stroke(path((0,10),((0,18),(-9,19),(-6,14))),INK,2.3)
        stroke(path((0,10),((0,18),(9,19),(6,14))),INK,2.3)

def render(clip,t):
    c = Canvas(INK)
    moving = clip in ("walking","running","jumping")
    wave=sin(tau*t)
    joy=sin(pi*t)**2 if clip in ("happy","celebrate","surprised") else 0
    if not moving:
        bob = 1.0*wave - 3*joy
        x=63
        tail(c,x+12,113,True,2*wave)
        oval(c,(x+3,100+bob),25,31,ORANGE)
        oval(c,(x-13,116),17,13,ORANGE)
        oval(c,(x+16,116),18,13,ORANGE)
        oval(c,(x-19,124),8,5,WHITE)
        oval(c,(x+23,124),8,5,WHITE)
        oval(c,(x+1,94+bob),14,25,WHITE,False)
        limb(c,(x-9,100+bob),(x-10,125),bend=2)
        lift = 11*joy if clip=="happy" else 0
        limb(c,(x+9,100+bob),(x+11,125-lift),bend=-1)
        head(c,x,50+bob, .045*wave, 1-.95*max(0,1-abs(t-.73)/.075),
             happy=clip in ("happy","celebrate") and joy>.35,surprised=clip=="surprised" and joy>.4)
    else:
        run=clip=="running"
        jump=sin(pi*t)**2 if clip=="jumping" else 0
        bob=-(3 if run else 1.8)*abs(wave)-12*jump
        hip=(46,96+bob)
        shoulder=(84,91+bob)
        tail(c,hip[0]-7,hip[1],False,3*wave)
        for i,root in enumerate(((49,100+bob),(87,99+bob))):
            stride=0 if clip=="jumping" else (14 if run else 9)*sin(tau*t+(i+1)*pi)
            lift=jump*13 if clip=="jumping" else max(0,cos(tau*t+(i+1)*pi))*(9 if run else 5)
            limb(c,root,(root[0]+stride,125-lift+bob*.25),True)
        oval(c,((hip[0]+shoulder[0])/2,99+bob),32,21,ORANGE)
        # White chest follows the shoulder, independent of the gait cycle.
        oval(c,(83,99+bob),15,19,WHITE,False)
        for pos in (46,57):
            c.line([(pos,81+bob),(pos+3,88+bob),(pos+6,92+bob)],STRIPE,5)
        for i,root in enumerate(((43,102+bob),(80,101+bob))):
            stride=0 if clip=="jumping" else (14 if run else 9)*sin(tau*t+i*pi)
            lift=jump*19 if clip=="jumping" else max(0,cos(tau*t+i*pi))*(9 if run else 5)
            limb(c,root,(root[0]+stride,125-lift+bob*.25),bend=2 if i==0 else -2)
        head(c,91,55+bob+5*jump, .055*wave-.12*jump)
    return c.image.resize((CELL,CELL),Image.Resampling.LANCZOS)

def render_pack(output=OUTPUT):
    for clip,count in CLIPS.items():
        folder=output/clip
        folder.mkdir(parents=True,exist_ok=True)
        strip=Image.new("RGBA",(CELL*count,CELL))
        for i in range(count):
            frame=render(clip,i/(count-1 if clip in ONE_SHOTS else count))
            b=frame.getbbox()
            if not b or min(b[:2])<1 or max(b[2:])>CELL-1:
                raise ValueError(f"{clip} {i}: clipped artwork {b}")
            strip.paste(frame,(i*CELL,0))
        strip.save(folder/"strip.png",compress_level=6)

if __name__=="__main__":
    render_pack()


