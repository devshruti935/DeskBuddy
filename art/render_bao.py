"""Draw Bao's waving-panda look as DeskBuddy sprite strips."""

from math import cos, pi, sin, tau
from pathlib import Path

from PIL import Image

from render_character_sprites import CELL, CLIPS, ONE_SHOTS, ROOT, Canvas, arc

BLACK = "#1a1720"
WHITE = "#fffdf8"
PINK = "#f6b9c4"


def transform(points, origin, angle):
    c, s = cos(angle), sin(angle)
    return [(origin[0]+x*c-y*s, origin[1]+x*s+y*c) for x,y in points]


def ellipse(canvas, origin, rx, ry, angle, color, border=False):
    points = transform([(rx*cos(i*tau/64),ry*sin(i*tau/64)) for i in range(64)],origin,angle)
    canvas.shape(points,color,border)


def path(start,*segments):
    points = [start]
    for controls in segments:
        points.extend(list(arc((points[-1],*controls),16))[1:])
    return points


def render(clip,t):
    wave = sin(tau*t)
    pulse = sin(pi*t)**2
    double = sin(2*pi*t)**2
    travel = clip in ("walking","running")
    sprint = clip == "running"
    sleepy = clip == "sleeping"
    sitting = clip == "sit"
    smile = clip in ("happy","celebrate") and pulse>.20
    gasp = clip == "surprised" and pulse>.22
    crouch = 0.7*wave
    pitch = .27+.035*wave
    lean = 0
    if travel:
        crouch += .85*cos(tau*t) - (4 if sprint else 2)*abs(wave)
        pitch = .12+(.19 if sprint else .09)*wave+.028*cos(tau*t)
        lean = 3 if sprint else 1
    elif clip == "jumping":
        crouch -= 7*pulse
        pitch -= .17*wave
        lean = 2*wave
    elif sleepy:
        crouch += 11
        pitch = .57+.015*wave
        lean = 7
    elif sitting:
        crouch += 6
        pitch = .18+.05*wave
    elif clip == "look":
        pitch = .28-.45*pulse
        lean = 3*pulse
    elif clip == "celebrate":
        crouch -= 6*double
        pitch = .21+.21*wave
    elif clip == "happy":
        crouch -= 4*pulse
        pitch = .24+.11*wave
    elif clip == "surprised":
        crouch -= 5*pulse
        pitch = .24-.27*pulse+.035*wave

    canvas = Canvas(BLACK)
    body = (70+lean,87+crouch)
    head = (77+lean+(4 if sleepy else 0),54+crouch+(13 if sleepy else 0))
    # Alternate which foot is planted, and lean the head towards the leading paw.
    for side in (-1,1):
        stride = side*wave*(10 if sprint else 6) if travel else 0
        lift = max(0,side*wave)*(10 if sprint else 6) if travel else 0
        if clip == "jumping":
            stride += side*4*pulse
            lift += 6*pulse
        if sitting or sleepy:
            stride += side*4
            lift += 4
        foot_y = 113+crouch-lift-(2*double if clip=="celebrate" else 0)
        ellipse(canvas,(body[0]+side*13+stride,foot_y),10,14 if not sleepy else 8,
                -.13*side+stride*.025,BLACK)
    ellipse(canvas,body,27,29 if not sleepy else 20,.20,BLACK)
    ellipse(canvas,(body[0]-1,body[1]+5),24,21 if not sleepy else 15,.20,WHITE)
    # Paws attach at the shoulder. The raised left paw reproduces the reference pose.
    for side in (1,-1):
        shoulder = (body[0]+side*21,body[1]-10)
        if sleepy or sitting:
            end = (body[0]+side*20,body[1]+(9 if sleepy else 15))
        elif travel:
            end = (shoulder[0]+side*(5-5*wave), shoulder[1]+11+side*wave*(10 if sprint else 6))
        elif clip == "jumping":
            end = (shoulder[0]+side*(9+6*pulse), shoulder[1]+6-17*pulse)
        elif clip in ("celebrate","happy"):
            end = (shoulder[0]+side*(15+2*wave), shoulder[1]+1-27*pulse)
        elif clip == "surprised":
            end = (shoulder[0]+side*(9+8*pulse), shoulder[1]+10-17*pulse)
        elif side == -1:
            end = (shoulder[0]-11-4*wave,shoulder[1]-18+4*wave)
        else:
            end = (shoulder[0]+5,shoulder[1]+20)
        sx,sy = shoulder
        ex,ey = end
        points = path(shoulder,((sx,sy+1),((sx+ex)/2,(sy+ey)/2+2),end))
        canvas.stroke(points,BLACK,13)

    def at(x,y):
        return transform([(x,y)],head,pitch)[0]

    for x,y in ((-26,-23),(25,-23)):
        ellipse(canvas,at(x,y),10,10,pitch,BLACK)
    ellipse(canvas,head,34,28,pitch,WHITE,True)
    for side in (-1,1):
        ellipse(canvas,at(21*side,11),6.2,5.8,pitch,PINK)
        ellipse(canvas,at(14.1*side,2),7.0,8.5,pitch-side*.27,BLACK)
        blink = clip == "idle" and abs(t-.70)<.045
        if sleepy or smile or blink:
            x = side*14.1
            bend = 3 if sleepy or blink else -3
            canvas.line(transform(path((x-3.8,2),((x-2,2+bend),(x+2,2+bend),(x+3.8,2))),head,pitch),WHITE,1.2)
        else:
            ellipse(canvas,at(side*14.1+(1.3 if side<0 else -1.3),1.5),1.45,1.6,pitch,WHITE)
    nose = path((-3.8,7.5),((-3.6,6),(3.6,6),(3.8,7.5)),((3.7,9.0),(1.8,10),(0,10.2)),
               ((-1.8,10),(-3.7,9.0),(-3.8,7.5)))
    canvas.shape(transform(nose,head,pitch),BLACK,False)
    if gasp or sleepy:
        ellipse(canvas,at(.4,14.6),3 if gasp else 1.8,3.4 if gasp else 1.7,pitch,BLACK)
    else:
        mouth = path((-5.8,11.2),((-5.5,14.4),(-.8,14.9),(0,10.4)),((.8,14.9),(5.5,14.4),(5.8,11.2)))
        canvas.line(transform(mouth,head,pitch),BLACK,1.65)
        if smile:
            ellipse(canvas,at(.3,14.2),2.35,1.2,pitch,PINK)
    return canvas.image.resize((CELL,CELL),Image.Resampling.LANCZOS)


def render_pack(output=ROOT / "bao"):
    for clip,count in CLIPS.items():
        folder = output / clip
        folder.mkdir(parents=True,exist_ok=True)
        strip = Image.new("RGBA",(CELL*count,CELL))
        for index in range(count):
            frame = render(clip,index/(count-1 if clip in ONE_SHOTS else count))
            bounds = frame.getbbox()
            if not bounds or min(bounds[:2]) < 2 or max(bounds[2:]) > CELL-2:
                raise ValueError(f"{clip} frame {index+1} has clipped art: {bounds}")
            strip.paste(frame,(index*CELL,0))
        strip.save(folder / "strip.png",compress_level=6)
    render("idle",0).save(output / "Bao_Preview.png")


if __name__ == "__main__":
    render_pack()
