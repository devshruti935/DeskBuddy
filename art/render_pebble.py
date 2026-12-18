"""Render Pebble's transparent DeskBuddy penguin sprites."""

from math import cos, pi, sin, tau
from pathlib import Path

from PIL import Image

from render_character_sprites import CELL, CLIPS, ONE_SHOTS, ROOT, Canvas, arc

INK = "#13151b"
COAT = "#28313d"
WHITE = "#fffdf6"
PINK = "#fa8798"
GOLD = "#ffbf47"


def curve(start, *segments):
    points = [start]
    for controls in segments:
        points.extend(list(arc((points[-1], *controls), 16))[1:])
    return points


def render(clip, t):
    wave, sway = sin(tau*t), cos(tau*t)
    pulse, hops = sin(pi*t)**2, sin(2*pi*t)**2
    traveling = clip in ("walking", "running")
    running = clip == "running"
    sleepy, sitting = clip == "sleeping", clip == "sit"
    joyful = clip in ("happy", "celebrate") and pulse > .17
    startled = clip == "surprised" and pulse > .18
    lift, lean, compress = -.9*wave, .023*wave, 1
    if traveling:
        lift = (2.9 if running else 1.6)*abs(wave)+.65*sway
        lean = .075*wave + (.11 if running else .03)
    elif clip == "jumping":
        lift = 7*pulse-1.5*wave
        lean = -.16*wave
        compress = 1+.045*wave
    elif sleepy:
        lift, lean, compress = -5.5+.65*wave, .28, .86
    elif sitting:
        lift, lean, compress = -4+.65*wave, -.035, .92
    elif clip == "look":
        lean, lift = -.17*pulse, 2*pulse
    elif clip == "celebrate":
        lean, lift = .15*wave, 6*hops
    elif clip in ("happy", "surprised"):
        lean, lift = -.08*pulse+.035*wave, 3*pulse

    canvas = Canvas(INK)

    def move(points):
        return [(x+(78-y)*lean, 79+(y-79)*compress-lift) for x,y in points]

    def fill(points, color, border=True):
        canvas.shape(move(points),color,border)

    def trace(points, color, width):
        canvas.line(move(points),color,width)

    def oval(x,y,rx,ry,color):
        cx,cy = move([(x,y)])[0]
        canvas.oval((cx,cy),rx,ry*compress,color,border=False)

    for side in (-1,1):
        dx = side*wave*(7.2 if running else 4.6) if traveling else 0
        dy = -max(0,side*wave)*(6 if running else 3.5) if traveling else 0
        dx += side*3*pulse if clip=="jumping" else 0
        dy -= 3*pulse if clip=="jumping" else 0
        x,y = 72+side*20+dx,122+dy
        toe = curve((x-9,y),((x-7,y-5),(x+6,y-6),(x+9,y-1)),
                    ((x+15,y+3),(x+12,y+7),(x+6,y+7)),
                    ((x+2,y+10),(x-3,y+8),(x-6,y+7)),
                    ((x-13,y+7),(x-14,y+4),(x-9,y)))
        fill(toe,GOLD)
        trace([(x-5,y+4),(x+2,y+5),(x+7,y+4)],"#db8636",.8)

    # Each flipper has an anchored shoulder and its own swing path.
    for side in (-1,1):
        sx, sy = 72+side*28,77
        spread, drop = 12,24
        if traveling:
            spread += 3+1.7*sway
            drop += side*wave*(8 if running else 5)
        if sleepy or sitting:
            spread,drop = 9,20
        if clip in ("happy","celebrate","surprised","jumping"):
            spread+=11*pulse
            drop-=24*pulse
        if clip=="look" and side==1:
            spread+=3*pulse
            drop-=12*pulse
        x,y = sx+side*spread,sy+drop
        wing = curve((sx,sy-5),((sx+side*6,sy-6),(x+side*4,y-9),(x+side*2,y-2)),
                    ((x+side*2,y+5),(x-side*5,y+6),(x-side*8,y)),
                    ((sx+side*2,sy+10),(sx-side*3,sy+4),(sx,sy-5)))
        fill(wing,COAT)

    body = curve((39,79),((30,73),(27,60),(30,46)),((34,28),(47,19),(64,16)),
                 ((87,12),(106,25),(112,41)),((119,59),(117,72),(106,80)),
                 ((107,84),(112,94),(109,106)),((106,122),(92,125),(72,125)),
                 ((54,125),(39,122),(35,108)),((32,97),(35,87),(39,79)))
    fill(body,COAT)
    trace([*body, body[0]],INK,2.0)

    bib = curve((52,81),((41,76),(37,68),(37,59)),((37,44),(45,36),(55,37)),
                ((65,38),(70,47),(72,59)),((73,47),(79,37),(89,37)),
                ((101,35),(109,46),(109,60)),((109,70),(103,77),(94,81)),
                ((99,90),(103,104),(97,113)),((89,122),(57,122),(47,112)),
                ((41,104),(46,89),(52,81)))
    fill(bib,WHITE,False)

    # The bow has its own small wobble on quicker movements.
    bow_x = -.85*wave if traveling or clip=="celebrate" else 0
    bow_y = -.6*sway
    def bow(points):
        return [(x+bow_x,y+bow_y) for x,y in points]

    left = curve((49,24),((44,20),(36,18),(35,20)),((31,23),(36,34),(40,34)),
                 ((44,33),(48,27),(49,24)))
    right = curve((49,24),((50,17),(54,11),(58,12)),((62,13),(66,22),(64,25)),
                  ((62,28),(53,26),(49,24)))
    fill(bow(left),PINK)
    fill(bow(right),PINK)
    oval(49+bow_x,24+bow_y,5.5,5.5,INK)
    oval(49+bow_x,24+bow_y,3.7,3.7,PINK)
    trace(bow([(39,22),(42,23),(44,24)]),"#ffb8ba",.75)

    eye_y = 60 + (2*pulse if clip=="look" else 0)
    gaze = 2.7*pulse if clip=="look" else 0
    blink = clip in ("idle", "sit") and abs(t-.73) < .037
    for x in (55+gaze,90+gaze):
        if blink or sleepy or joyful:
            arch = -4 if joyful else 4
            trace(curve((x-4.7,eye_y),((x-2,eye_y+arch),(x+2,eye_y+arch),(x+4.7,eye_y))),INK,1.65)
        else:
            ext = 1.1*pulse if clip=="surprised" else 0
            oval(x,eye_y,5.6+ext,6.0+ext,INK)
            oval(x-1.7,eye_y-2.0,1.65,1.65,"#ffffff")
            oval(x+2,eye_y+1,1,1,"#ffffff")

    if sleepy or startled or joyful:
        oval(72+gaze,68,7.2,6.3 if startled else 4.7,INK)
        oval(72+gaze,70.5,4.4,2.0,"#f5a142")
    else:
        oval(72+gaze,68.7,5.5,4.2,INK)
        oval(72+gaze,70.9,2.6,1.0,"#f5a142")
    beak = curve((64+gaze,66),((65+gaze,62),(78+gaze,62),(80+gaze,66)),
                 ((78+gaze,69.5),(74+gaze,71),(72+gaze,71)),
                 ((68+gaze,71),(66+gaze,68),(64+gaze,66)))
    fill(beak,GOLD)
    return canvas.image.resize((CELL,CELL),Image.Resampling.LANCZOS)


def render_pack(output=ROOT / "pebble"):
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
    render("idle",0).save(output / "Pebble_Preview.png")


if __name__ == "__main__":
    render_pack()
