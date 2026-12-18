"""Render the original Desktop Buddy roster as articulated transparent sprite strips.

Run from the project environment with Pillow installed. The application reads only the PNGs.
"""
from math import hypot, pi, sin, tau
from pathlib import Path

from PIL import Image, ImageColor, ImageDraw

ROOT = Path(__file__).resolve().parents[1] / "assets" / "characters"
SCALE = 3
CELL = 288
CLIPS = {"idle": 36, "walking": 16, "running": 12, "jumping": 18, "happy": 26,
         "surprised": 18, "celebrate": 48}
ONE_SHOTS = {"jumping", "happy", "surprised", "celebrate"}
# Main coat, shadow, bib, contour, and accessory.
COLORS = {
    "miso": ("#e69a60", "#ae4f3c", "#ffeac9", "#543358", "#5ba7af"),
    "bao": ("#eee8d8", "#9a9eaf", "#fff8e8", "#29364d", "#578662"),
    "puff": ("#b8b0ee", "#7473bf", "#f6eaff", "#48457e", "#ffb0bf"),
    "beep": ("#66cabb", "#32717d", "#cef6e6", "#263c56", "#f1bd58"),
    "nori": ("#8da9c8", "#4c628b", "#f0f7fc", "#303d61", "#e5a46c"),
}


def blend(a, b, ratio):
    a, b = ImageColor.getrgb(a), ImageColor.getrgb(b)
    return tuple(round(x + (y-x)*ratio) for x, y in zip(a, b))


def arc(points, count=20):
    a, b, c, d = points
    for i in range(count + 1):
        t = i / count
        u = 1 - t
        yield tuple(u**3*x + 3*u*u*t*y + 3*u*t*t*z + t**3*w for x,y,z,w in zip(a,b,c,d))


class Canvas:
    def __init__(self, ink):
        self.image = Image.new("RGBA", (144*SCALE, 144*SCALE))
        self.draw = ImageDraw.Draw(self.image)
        self.ink = ink

    @staticmethod
    def points(values):
        return [tuple(round(value*SCALE) for value in point) for point in values]

    def line(self, points, color, width=1.4):
        self.draw.line(self.points(points), color, round(width*SCALE), joint="curve")

    def shape(self, points, color, border=True):
        self.draw.polygon(self.points(points), color)
        if border:
            self.line([*points, points[0]], self.ink)

    def oval(self, center, rx, ry, color, shade=None, border=True):
        x, y = center
        box = tuple(round(value*SCALE) for value in (x-rx,y-ry,x+rx,y+ry))
        if not shade:
            self.draw.ellipse(box, color, self.ink if border else None, round(1.35*SCALE))
            return
        width, height = box[2]-box[0]+1, box[3]-box[1]+1
        mask = Image.new("L", (width,height))
        ImageDraw.Draw(mask).ellipse((0,0,width-1,height-1), fill=255)
        color_ramp = Image.new("RGB", (1,height))
        color_ramp.putdata([blend(color, shade, (index/(height-1))**1.7) for index in range(height)])
        self.image.paste(color_ramp.resize((width,height)), box[:2], mask)
        if border:
            self.draw.ellipse(box, outline=self.ink, width=round(1.35*SCALE))

    def stroke(self, points, color, width):
        self.line(points, self.ink, width + 2.5)
        for point in (points[0], points[-1]):
            self.oval(point, width/2+1.25, width/2+1.25, self.ink, border=False)
        self.line(points, color, width)
        for point in (points[0], points[-1]):
            self.oval(point, width/2, width/2, color, border=False)

    def limb(self, root, end, color, radius, bend, paw=None):
        dx, dy = end[0]-root[0], end[1]-root[1]
        distance = hypot(dx, dy) or 1
        mid = ((root[0]+end[0])/2 + dy/distance*bend, (root[1]+end[1])/2 - dx/distance*bend)
        self.stroke(list(arc((root, mid, mid, end), 9)), color, 2*radius)
        if paw:
            self.oval(end, *paw, color, self.ink)
            x,y = end
            if paw[0] > paw[1]:
                self.line([(x+2,y+1),(x+3,y+3)], self.ink, .85)


def gait(phase, stride, height):
    phase %= 1
    if phase < .60:
        return stride * (1-2*phase/.60), 0
    swing = (phase-.60)/.40
    return stride * (-1+2*swing), height * sin(pi*swing)


def frame(name, clip, t):
    coat, shadow, bib, ink, accessory = COLORS[name]
    c = Canvas(ink)
    quad = name in ("miso", "nori")
    robot, ghost, panda = name == "beep", name == "puff", name == "bao"
    sleeping, sitting = clip == "sleeping", clip == "sit"
    happy, surprised = clip in ("happy", "celebrate"), clip == "surprised"
    moving = clip in ("walking", "running")
    stride = (12 if clip == "walking" else 19) if moving else 0
    phase = t + (.08 if name in ("nori", "beep") else 0)
    wave = sin(tau*t)
    launch = sin(pi*t)**2 if clip == "jumping" else 0
    cheer = sin(pi*t)**2 if clip == "happy" else (sin(tau*t)**2 if happy else 0)
    alert = sin(pi*t)**2 if surprised else 0
    crouch = max(0, -sin(tau*t*2)) * 5 if clip == "jumping" else 0
    bob = (2.6 if moving else 1.3) * wave
    if moving:
        bob = -abs(sin(tau*phase))* (4 if stride > 12 else 2)
    body_y = (95 if quad else 92) + bob + crouch - 9*launch - 3*cheer - 4*alert + 10*sitting
    if sleeping:
        body_y += 14 if quad else 20
    face_x = (94 if quad else 82) + (2 if moving else 0) + (2.0*wave if ghost else 0)
    face_y = (73 if quad else 65) + bob + crouch - 8*launch - 4*cheer - 6*alert + (24 if sleeping else 0)
    if clip == "look":
        face_x += 4 * sin(pi*t)
        face_y -= 5 * sin(pi*t)
    blink = .72 < t < .80 and clip == "idle"
    eye_closed = sleeping or blink
    ground = 125

    if ghost:
        float_y = -4*wave - 8*launch - 4*alert + (10 if sleeping else 5 if sitting else 0)
        face_y = 64 + float_y
        contour = [*arc(((32,110+float_y),(36,91+float_y),(29,39+float_y),(58,31+float_y))),
                   *arc(((58,31+float_y),(91,17+float_y),(115,46+float_y),(114,78+float_y))),
                   *arc(((114,78+float_y),(114,96+float_y),(112,106+float_y),(123,110+float_y))),
                   *arc(((123,110+float_y),(112,124+float_y),(105,105+float_y),(94,115+float_y))),
                   *arc(((94,115+float_y),(81,128+float_y),(75,108+float_y),(63,117+float_y))),
                   *arc(((63,117+float_y),(47,128+float_y),(43,108+float_y),(32,110+float_y)))]
        c.shape(contour, coat)
        c.oval((72,69+float_y), 33,33, bib, coat, False)
        c.limb((44,79+float_y),(37+5*wave,92+float_y-10*cheer),coat,5,-2)
        c.limb((103,75+float_y),(116,87+float_y-16*cheer+3*wave),coat,5,2)
    else:
        if name in ("miso","nori","mochi"):
            start = (54 if quad else 58,body_y-1)
            flick = wave*4
            if name in ("miso", "beep"):
            # Miso uses the original PNGs. Beep is retired from the roster.
            continue
        if name == "bao":
            from render_bao import render_pack

            render_pack()
            print(name, flush=True)
            continue
        if name == "puff":
            from render_puff import render_pack

            render_pack()
            print(name, flush=True)
            continue
        if name == "nori":
            from render_nori import render_pack

            render_pack()
            print(name, flush=True)
            continue
        for clip, count in CLIPS.items():
            path = ROOT / name / clip / "strip.png"
            path.parent.mkdir(parents=True, exist_ok=True)
            strip = Image.new("RGBA", (CELL*count,CELL))
            for index in range(count):
                cell = frame(name,clip,index/(count-1 if clip in ONE_SHOTS else count))
                bounds = cell.getbbox()
                assert bounds and min(bounds[:2]) > 0 and max(bounds[2:]) < CELL, (name,clip,index,bounds)
                strip.paste(cell,(index*CELL,0))
            strip.save(path,compress_level=5)
        print(name, flush=True)
    from render_pebble import render_pack

    render_pack()
    print("pebble", flush=True)


if __name__ == "__main__":
    main()

