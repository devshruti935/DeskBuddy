"""Draw Puff's lantern animations as transparent DeskBuddy sprite strips."""

from math import cos, pi, sin, tau
from pathlib import Path

from PIL import Image, ImageDraw, ImageFilter

from render_character_sprites import CELL, CLIPS, ONE_SHOTS, ROOT, SCALE, Canvas, arc

INK = "#22232e"
WHITE = "#fffdf8"
BLUE = "#bdd9ec"
AMBER = "#ffc95f"
BRASS = "#95633e"


def outline(start, *segments):
    points = [start]
    for next_c, last_c, end in segments:
        points.extend(list(arc((points[-1], next_c, last_c, end), 16))[1:])
    return points


def disc(canvas, x, y, rx, ry, color):
    canvas.oval((x, y), rx, ry, color, border=False)


def lantern(canvas, grip, angle, intensity, bend):
    c, s = cos(angle), sin(angle)

    def turn(points):
        return [(grip[0]+x*c-y*s, grip[1]+x*s+y*c) for x, y in points]

    def path(start,*segments):
        return turn(outline(start,*segments))

    def fill(start,*segments, color):
        canvas.shape(path(start,*segments), color)

    def stroke(points,color,width):
        canvas.line(turn(points),color,width)

    gx,gy = turn([(0,25)])[0]
    glow_mask = Image.new("L", canvas.image.size)
    ImageDraw.Draw(glow_mask).ellipse(
        tuple(round(n*SCALE) for n in (gx-12,gy-12,gx+12,gy+12)), fill=round(118*intensity)
    )
    glow = Image.new("RGBA",canvas.image.size,"#ffbd49")
    glow.putalpha(glow_mask.filter(ImageFilter.GaussianBlur(5*SCALE)))
    canvas.image.alpha_composite(glow)
    handle = path((-9,13),((-15,7),(-10,-1),(0,-1)),((10,-1),(14,7),(9,13)))
    canvas.line(handle,INK,2.2)
    canvas.line(handle,"#ac7548",.85)

    fill((-9,15),((-12,18),(-15,28),(-14,34)),((-13,42),(-6,42),(-4,40)),
         ((-12,37),(-11,27),(-6,17)),((-6,16),(-7,15),(-9,15)),color=BRASS)
    fill((9,15),((12,18),(15,28),(14,34)),((13,42),(6,42),(4,40)),
         ((12,37),(11,27),(6,17)),((6,16),(7,15),(9,15)),color=BRASS)
    fill((-7,16),((-4,13),(5,13),(7,16)),((10,21),(11,34),(6,38)),
         ((3,41),(-4,41),(-7,37)),((-10,30),(-10,22),(-7,16)), color="#ffe4a9")
    canvas.shape(path((-6,19),((-4,16),(3,16),(5,19)),((7,23),(8,33),(4,35)),
                      ((1,37),(-3,37),(-5,33)),((-8,29),(-7,22),(-6,19))),"#fff5d1",False)
    flame = path((-3.8,34),((-6,29),(-1+bend,26),(.4+bend,21.8)),
                 ((1.1+bend,27),(6,29),(4,34)),((2.5,36),(-1.7,36),(-3.8,34)))
    canvas.shape(flame,AMBER,False)
    canvas.shape(path((-1.3,34),((-2.9,32),(-.4+bend,29),(.1+bend,28)),
                      ((1.4+bend,30),(3,32),(1.8,34.5)),((.9,35.2),(-.6,35),(-1.3,34))),"#fff2a0",False)
    fill((-10,15),((-10,12),(-6,11),(-5,11)),((-4,7),(4,7),(5,11)),
         ((8,11),(10,12),(10,15)),((7,18),(-7,18),(-10,15)), color="#774a38")
    stroke([(-6,14),(6,14)],"#d6a26a",.75)
    fill((-10,37),((-7,36),(7,36),(10,37)),((11,38),(10,40),(9,41)),
         ((7,43),(-7,43),(-9,41)),((-10,40),(-11,38),(-10,37)), color="#7c503b")
    fill((-9,41),((-7,41),(7,41),(9,41)),((11,44),(11,46),(10,46.5)),
         ((6,48),(-6,48),(-10,46.5)),((-11,46),(-11,44),(-9,41)),color="#634539")
    stroke([(-7,43.8),(0,44.4),(7,43.8)],"#d0a06c",.72)


def render(clip,t):
    wave = sin(tau*t)
    celebration = sin(2*pi*t)**2
    accent = sin(pi*t)**2
    advance = 1.0 if clip == "running" else .55 if clip == "walking" else 0
    rise = -3.2*wave if advance else -1.5*wave
    lean = .13*advance + .05*advance*wave
    hem = 1.9*wave + 1.6*advance
    reach = 0
    if clip == "jumping":
        rise -= 4*accent
        lean -= .17*wave
        hem += 4*wave
    elif clip == "sleeping":
        rise += 4.5
        lean -= .075
        reach = 1
    elif clip == "sit":
        rise += 4
        lean -= .06
    elif clip == "look":
        reach = -8*accent
        lean += .08*accent
    elif clip == "celebrate":
        rise -= 3.8*celebration
        reach = -7*celebration
        lean += .10*wave
    elif clip == "surprised":
        rise -= 3*accent
        lean -= .10*accent
        reach = -3*accent
    elif clip == "happy":
        reach = -4*accent
        rise -= 2.5*accent

    def shift(points):
        return [(x+(63-y)*lean,y+rise) for x,y in points]

    def path(start,*segments):
        return shift(outline(start,*segments))

    canvas = Canvas(INK)
    arm_y = 0.8*wave + reach
    grip = shift([(106,75+arm_y)])[0]
    lantern(canvas,grip,.13*wave+.18*advance*sin(tau*t-.7)+.09*lean,
            .82+.15*sin(3*tau*t),1.1*sin(2*tau*t))

    # The holding paw is layered above the handle and behind the cloak.
    paw = path((96,60+arm_y),((101,55+arm_y),(113,59+arm_y),(113,68+arm_y)),
               ((113,77+arm_y),(107,81+arm_y),(104,76+arm_y)),
               ((101,73+arm_y),(102,71+arm_y),(98,73+arm_y)))
    canvas.shape(paw,BLUE)
    canvas.shape(path((98,61+arm_y),((104,58+arm_y),(112,61+arm_y),(111,69+arm_y)),
                      ((110,74+arm_y),(108,76+arm_y),(106,74+arm_y)),
                      ((103,71+arm_y),(103,67+arm_y),(99,69+arm_y))),WHITE,False)

    base = path((17,78),
        ((19,71),(26,67),(32,52)),((37,36),(48,19),(66,17)),
        ((80,15),(96,25),(100,39)),((105,53),(102,70),(97,83)),
        ((94,94),(90,103+hem),(85,103+hem)),
        ((79,104+hem),(79,94-hem*.35),(73,97-hem*.35)),
        ((68,99),(62,106+hem*.4),(56,104+hem*.4)),
        ((48,103),(50,94-hem*.6),(42,95-hem*.6)),
        ((34,96),(31,94),(29,88)),((28,83),(25,82),(21,83)),
        ((17,84),(15,82),(17,78)))
    canvas.shape(base,BLUE,False)
    bright = path((30,74),
        ((39,64),(39,53),(46,40)),((52,27),(60,21),(66,17)),
        ((80,15),(96,25),(100,39)),((105,53),(102,70),(97,83)),
        ((93,93),(88,97+hem),(84,95+hem)),
        ((79,93+hem),(83,85),(77,86)),((72,87),(64,99+hem*.4),(59,98+hem*.4)),
        ((54,97),(58,87),(54,85)),((47,81),(39,93),(35,88)),((34,85),(36,80),(30,74)))
    canvas.shape(bright,WHITE,False)
    canvas.line([*base,base[0]],INK,1.65)

    free_arm = -8*accent if clip in ("happy","celebrate") else 2.3*wave
    sweep = path((41,54),((37,57),(32,59+free_arm),(29,62+free_arm)),
                 ((24,69+free_arm),(36,74+free_arm),(44,70+free_arm)))
    canvas.line(sweep,INK,1.45)
    disc(canvas,*sweep[0],.72,.72,INK)
    disc(canvas,*sweep[-1],.72,.72,INK)

    sleepy = clip == "sleeping"
    joyful = (clip in ("happy","celebrate") and accent > .26)
    eyelid = max(.09,1-.94*max(0,1-abs(t-.72)/.065)) if clip in ("idle","sit") else 1
    gaze = 2*accent if clip == "look" else 0
    for x,y in ((63,51),(84,52)):
        x += gaze
        if sleepy or joyful or eyelid<.19:
            dip = 4 if sleepy or eyelid<.19 else -5
            canvas.line(path((x-4.1,y),( (x-2,y+dip),(x+2,y+dip),(x+4.1,y))),INK,1.9)
        else:
            x,y = shift([(x,y)])[0]
            enlarge = 1+(.16*accent if clip=="surprised" else 0)
            disc(canvas,x,y,6.55*enlarge,7.8*eyelid*enlarge,INK)
            disc(canvas,x+2.8,y-1.35*eyelid,2.25,2.8*eyelid,"#ffffff")
            disc(canvas,x-2,y+3.9*eyelid,1.5,1.05*eyelid,"#8496ad")

    x = 74+gaze*.6
    if sleepy or (clip=="surprised" and accent>.18):
        mx,my = shift([(x,65)])[0]
        disc(canvas,mx,my,2.8+1.65*accent,2.3+1.65*accent,INK)
    elif joyful:
        mouth = path((x-5,63),((x-2,65),(x+3,65),(x+5,63)),
                     ((x+4,71),(x-4,72),(x-5,63)))
        canvas.shape(mouth,INK,False)
        mx,my = shift([(x,67.6)])[0]
        disc(canvas,mx,my,2.55,1.22,"#ef9b8d")
    else:
        mouth = path((x-4.2,62.3),((x-4.1,69),(x+3.9,69),(x+4.2,62.3)))
        canvas.line(mouth,INK,1.66)
        disc(canvas,*mouth[0],.83,.83,INK)
        disc(canvas,*mouth[-1],.83,.83,INK)
    return canvas.image.resize((CELL,CELL),Image.Resampling.LANCZOS)


def render_pack(output=ROOT / "puff"):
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
    render("idle",0).save(output / "Puff_Preview.png")


if __name__ == "__main__":
    render_pack()
