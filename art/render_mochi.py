"""Render Mochi's pastel rabbit artwork as transparent sprite strips."""

from math import cos, pi, sin, tau

from PIL import Image

from render_character_sprites import CELL, CLIPS, ONE_SHOTS, ROOT, Canvas, arc

INK = "#552d23"
COAT = "#edbb97"
SHADE = "#cd8966"
CREAM = "#fff2df"
PINK = "#ffbeb2"
HEART = "#ea857f"


def contour(start, *segments):
    points = [start]
    for controls in segments:
        points.extend(list(arc((points[-1], *controls), 16))[1:])
    return points


def render(clip, t):
    wave, beat = sin(tau*t), cos(tau*t)
    pulse, hops = sin(pi*t)**2, sin(2*pi*t)**2
    running = clip == "running"
    traveling = clip in ("walking", "running")
    seated = not traveling and clip != "jumping"
    rise, tilt = -.9*wave, .023*wave
    if traveling:
        rise = (3 if running else 1.7)*abs(wave)+.65*beat
        tilt = .06+.047*wave
    elif clip == "jumping":
        rise, tilt = 3.7*pulse-1.7*wave, -.13*wave
    elif clip == "look":
        rise, tilt = 1.2*pulse, -.11*pulse
    elif clip == "celebrate":
        rise, tilt = 3.6*hops, .08*wave
    elif clip in ("happy", "surprised"):
        rise, tilt = 2.5*pulse+.5*beat, -.05*pulse+.036*wave
    elif clip == "sit":
        rise, tilt = -1.8+.55*wave, -.025
    canvas = Canvas(INK)

    def move(points):
        return [(x+(87-y)*tilt,y-rise) for x,y in points]

    def fill(points, color, edge=True):
        canvas.shape(move(points),color,False)
        if edge:
            canvas.line(move([*points,points[0]]),INK,1.5)

    def line(points,color=INK,width=1.0):
        canvas.line(move(points),color,width)

    def oval(x,y,rx,ry,color,shade=None,edge=False):
        canvas.oval(move([(x,y)])[0],rx,ry,color,shade=shade,border=edge)

    tail_y = 105+1.5*beat
    tail = contour((98,tail_y+8),((102,tail_y-2),(105,tail_y-10),(111,tail_y-9)),
                   ((116,tail_y-10),(119,tail_y-5),(117,tail_y-2)),
                   ((122,tail_y-1),(123,tail_y+5),(120,tail_y+8)),
                   ((120,tail_y+14),(110,tail_y+19),(103,tail_y+14)))
    fill(tail,CREAM)
    fill(contour((106,tail_y+12),((111,tail_y+12),(116,tail_y+11),(120,tail_y+7)),
                 ((119,tail_y+13),(113,tail_y+16),(108,tail_y+15))),"#efd0b7",False)

    def foot(x,y,far=False):
        paw = contour((x-7,y-3),((x-7,y-10),(x+3,y-10),(x+7,y-5)),
                       ((x+11,y-2),(x+9,y+2),(x+5,y+2)),((x,y+3),(x-7,y+2),(x-7,y-3)))
        fill(paw,"#eddbc9" if far else CREAM)
        line([(x+3,y-2),(x+3.6,y+.65)],"#a97460",.65)

    if traveling:
        feet = []
        for index,(center,phase) in enumerate(zip((61,91,56,84),(.50,.75,0,.25))):
            phase = (t+phase)%1.0
            contact = .58 if running else .66
            if phase <= contact:
                travel_step = .5-phase/contact
                lift = 0
            else:
                swing = (phase-contact)/(1-contact)
                travel_step = swing*swing*(3-2*swing)-.5
                lift = sin(pi*swing)*(9 if running else 5)
            feet.append((center+travel_step*(20 if running else 13),126-lift+rise))
    elif clip == "jumping":
        feet = [(55-3*pulse,125-7*pulse),(98+3*pulse,126-7*pulse),
                (64+2*pulse,128-9*pulse),(84+8*pulse,128-12*pulse)]
    else:
        lift = 10*hops if clip=="celebrate" else 6*pulse if clip in ("look","happy") else 9*pulse if clip=="surprised" else 0
        feet = [(53,126),(99,126),(66,128),(83+3*pulse,128-lift)]

    foot(*feet[0],far=True)
    foot(*feet[1],far=True)
    body = contour((46,115),((43,102),(48,87),(65,82)),((79,77),(92,80),(103,91)),
                   ((112,100),(111,117),(103,125)),((91,131),(57,131),(46,115))) if seated else contour(
                   (46,105),((42,92),(51,84),(64,84)),((79,79),(97,83),(105,94)),
                   ((111,105),(101,117),(89,118)),((71,119),(51,119),(46,105)))
    fill(body,COAT)
    shade = contour((49,97),((51,113),(58,119),(77,121)),((91,122),(102,116),(107,109)),
                     ((107,122),(99,127),(88,128)),((64,129),(48,123),(49,97))) if seated else contour(
                     (47,101),((54,112),(73,113),(91,111)),((97,110),(102,107),(106,101)),
                     ((105,112),(96,117),(88,117)),((71,118),(48,116),(47,101)))
    fill(shade,"#dfa484",False)
    bib = contour((59,85),((65,88),(76,89),(84,85)),((88,89),(88,95),(84,100)),
                  ((86,101),(84,106),(80,106)),((80,111),(76,116),(73,115)),
                  ((70,113),(64,106),(63,102)),((59,103),(60,97),(58,96)),
                  ((56,95),(58,89),(59,85)))
    fill(bib,CREAM,False)
    if seated:
        line(contour((96,103),((90,103),(89,113),(88,117))),"#8d5541",1)
    for index,(x,y) in enumerate(feet[2:]):
        root_x = (65,83)[index] if seated else (60,87)[index]
        root_y = 98 if seated else 102
        leg = contour((root_x-4,root_y),((root_x-6,root_y+6),(x-5,y-8),(x-5,y-4)),
                      ((x-5,y-2),(x+4,y-1),(x+5,y-5)),
                      ((x+6,y-8),(root_x+5,root_y+4),(root_x+5,root_y)))
        fill(leg,COAT,False)
        line(leg[7:-7],INK,1.1)
        foot(x,y)

    # Tall ears have their own sway, so the folded tips lag behind a hop.
    ear_lag = wave*(2.3 if traveling else 1.3)
    first = contour((59,49),((48,44),(42,33),(45,19)),((48,8),(57,5),(61,11+ear_lag)),
                    ((67,20),(66,39),(64,48)))
    second = contour((78,50),((77,37),(86,22),(95,17+ear_lag)),
                     ((102,12),(111,13),(110,22)),((109,36),(95,49),(86,52)))
    for ear in (first,second):
        fill(ear,COAT)
    fill(contour((59,44),((51,40),(48,30),(51,20)),((54,13),(58,12),(60,17+ear_lag)),
                 ((64,25),(62,37),(59,44))),PINK,False)
    fill(contour((83,48),((83,38),(91,27),(97,22+ear_lag)),((102,19),(106,19),(105,25)),
                 ((103,34),(94,45),(83,48))),PINK,False)
    fill(contour((58,38),((56,37),(58,30),(62,24)),((64,31),(61,39),(59,44))),"#f4a18e",False)

    head = contour((40,68),((40,59),(48,49),(59,45)),((61,43),(66,42),(67,44)),
                   ((67,41),(72,40),(76,44)),((76,41),(83,41),(85,46)),
                   ((93,48),(101,55),(104,66)),((112,67),(115,73),(111,77)),
                   ((114,81),(109,87),(105,87)),((101,95),(90,98),(73,97)),
                   ((56,97),(44,90),(39,84)),((36,80),(36,72),(40,68)))
    fill(head,COAT)
    cheek_mask = contour((40,68),((44,65),(49,66),(54,68)),((60,72),(65,71),(70,69)),
                         ((76,65),(83,68),(87,72)),((92,75),(99,69),(104,70)),
                         ((111,70),(112,74),(111,77)),((113,83),(107,86),(104,88)),
                         ((99,94),(87,96),(73,95)),((56,95),(44,89),(39,83)),
                         ((37,78),(37,72),(40,68)))
    fill(cheek_mask,CREAM,False)
    blush = ("#ffcdc0","#f5a39c")
    for x,y in ((49,77),(101,79)):
        oval(x,y,7.1,5.2,*blush)
    for x,y in ((57,65),(90,66)):
        blink = clip in ("idle","sit") and abs(t-.72)<.045
        if blink or (clip=="celebrate" and pulse>.35):
            dip = 2.2 if blink else -3.4
            line(contour((x-4,y),((x-1.8,y+dip),(x+2,y+dip),(x+4,y))),INK,1.38)
        else:
            height = 6.5+(1.2*pulse if clip=="surprised" else 0)
            oval(x,y,4.6,height,"#4b291f","#663a30")
            oval(x+1.25,y-2.2,1.53,1.56,"#fffaf5")
            oval(x-2.05,y+2.55,.85,1.28,"#ecae9a")
    line(contour((52,53),((54,51),(57,51),(59,53))),INK,.85)
    line(contour((87,53),((89,52),(92,53),(94,55))),INK,.85)
    oval(74.5,72,2.4,1.5,INK)
    if clip=="surprised" and pulse>.22:
        oval(75,79,3.5,4.0,INK)
    else:
        mouth = contour((69.5,76),((72,78),(74,77),(75,75)),((77,78),(80,78),(82,76)),
                        ((80,83),(78,85),(75.6,85)),((73,85),(71,81),(69.5,76)))
        fill(mouth,"#b75d53")
        oval(75.5,81.7,2.9,1.8,"#ff9f97")
    for side in (-1,1):
        x = 43 if side<0 else 106
        line(contour((x,75),((x+3*side,74),(x+6*side,74),(x+9*side,75))),"#835040",.78)
        line(contour((x,78),((x+4*side,78),(x+6*side,79),(x+8*side,81))),"#835040",.78)

    if clip in ("happy","celebrate") and pulse>.07:
        for x,y,scale in ((114,54,1),(29,56,.64)):
            r = scale*(3.8+1.5*pulse)
            y -= pulse*6
            heart = contour((x,y+r),((x-r,y+.2),(x-r,y-r),(x-.3,y-r*.37)),
                            ((x+r,y-r*1.7),(x+r*1.45,y-.4),(x,y+r)))
            fill(heart,HEART,False)
    return canvas.image.resize((CELL,CELL),Image.Resampling.LANCZOS)


def render_pack(output=ROOT / "mochi"):
    for clip,count in CLIPS.items():
        path = output / clip / "strip.png"
        path.parent.mkdir(parents=True,exist_ok=True)
        strip = Image.new("RGBA",(CELL*count,CELL))
        for index in range(count):
            frame = render(clip,index/(count-1 if clip in ONE_SHOTS else count))
            bounds = frame.getbbox()
            if not bounds or min(bounds[:2]) < 2 or max(bounds[2:]) > CELL-2:
                raise ValueError(f"{clip} frame {index+1} has clipped art: {bounds}")
            strip.paste(frame,(index*CELL,0))
        strip.save(path,compress_level=6)
    render("happy",.5).save(output / "Mochi_Preview.png")


if __name__ == "__main__":
    render_pack()
