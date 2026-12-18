"""Draw Nori's charcoal husky sprites and export the DeskBuddy strips."""

from math import cos, pi, sin, tau

from PIL import Image

from render_character_sprites import CELL, CLIPS, ONE_SHOTS, ROOT, Canvas, arc

INK = "#161820"
COAT = "#454954"
SHADOW = "#343946"
WHITE = "#fcfbf5"
BLUE = "#2794fb"


def path(start, *segments):
    points = [start]
    for controls in segments:
        points.extend(list(arc((points[-1], *controls), 16))[1:])
    return points


def stride(phase, reach, height, contact):
    phase %= 1
    if phase < contact:
        return reach*(.5-phase/contact), 0
    swing = (phase-contact)/(1-contact)
    return reach*(swing*swing*(3-2*swing)-.5), height*sin(pi*swing)


def render(clip,t):
    wave, beat = sin(tau*t), cos(tau*t)
    pulse, bounce = sin(pi*t)**2, sin(2*pi*t)**2
    travel = clip in ("walking","running")
    running = clip == "running"
    seated = not travel and clip != "jumping"
    bob, lean, head_reach = .8*wave, .018*wave, 0
    if travel:
        bob = -(3 if running else 1.75)*abs(wave)+.55*beat
        lean = .05+.032*wave
        head_reach = (4 if running else 2)+1.25*wave
    elif clip == "jumping":
        bob, lean = -7*pulse+2*wave, -.16*wave
        head_reach = 2*pulse
    elif clip == "look":
        lean, head_reach = -.14*pulse, 3*pulse
    elif clip == "celebrate":
        bob, lean = -5*bounce, .09*wave
    elif clip in ("surprised","happy"):
        bob, lean = -3*pulse+.55*wave, -.055*pulse+.022*wave
    elif clip == "sit":
        bob, lean = 2+.6*wave, -.03

    painter = Canvas(INK)

    def shift(points):
        return [(x+(90-y)*lean,y+bob) for x,y in points]

    def fill(points,color,edge=True):
        painter.shape(shift(points),color,False)
        if edge:
            painter.line(shift([*points,points[0]]),INK,1.65)

    def line(points,color,width=1.05):
        painter.line(shift(points),color,width)

    def oval(x,y,rx,ry,color):
        origin = shift([(x,y)])[0]
        painter.oval(origin,rx,ry,color,border=False)

    # A curled white tip sweeps independently of the body.
    wag = (5 if clip in ("happy","celebrate") else 2.6)*wave
    tail = path((47,107),((34,108),(25,103),(20,95)),
                ((14,86),(18,78+wag),(24,74+wag)),
                ((30,67+wag),(36,67+wag),(36,73+wag)),
                ((35,81+wag),(34,87),(38,94)),((40,98),(43,100),(49,99)))
    fill(tail,WHITE)
    tail_coat = path((45,105),((34,105),(26,100),(23,93)),
                     ((25,94),(27,95),(28,94)),((25,89),(26,86),(28,83)),
                     ((29,85),(31,88),(33,88)),((32,84),(33,81),(35,79)),
                     ((34,89),(38,98),(46,101)))
    fill(tail_coat,COAT,False)

    hip = (56,103 if seated else 92)
    shoulder = (87,95 if seated else 88)
    feet = [(58,120),(96,123),(52,124),(83,125)]
    if travel:
        for index,(x,offset) in enumerate(zip((57,90,49,83),(.50,.65,0,.26))):
            dx, dy = stride(t+offset,24 if running else 15,10 if running else 6,.53 if running else .63)
            feet[index] = (x+dx,124-dy-bob)
    elif clip == "jumping":
        feet = [(57-6*pulse,121-7*pulse),(92+8*pulse,121-6*pulse),
                (49+4*pulse,124-9*pulse),(83+10*pulse,123-10*pulse)]
    elif clip == "celebrate":
        feet[3] = (83+7*bounce,125-17*bounce)
    elif clip in ("look","happy"):
        feet[3] = (83+3*pulse,125-8*pulse)
    elif clip == "surprised":
        feet[3] = (83+3*pulse,125-12*pulse)

    def leg(root, foot, *, hind=False, far=False, seated_front=False):
        rx, ry = root
        x, y = foot
        dx, dy = x-rx, y-ry
        joint_x = rx+.41*dx+(5 if hind else -3)
        joint_y = ry+.44*dy
        hock_x, hock_y = rx+.76*dx+(-3 if hind else 0), ry+.72*dy
        width = 6.4 if hind else 4.7
        if seated_front:
            width = 7.0 if not far else 5.15
        left_cuff = (x-3.7,y-7)
        right_cuff = (x+3.1,y-7)
        leading = path((rx-width,ry),((rx-width-1,ry+4),(joint_x-width,joint_y-2),(joint_x-width+1,joint_y)),
                       ((joint_x-width+2,joint_y+4),(hock_x-3.8,hock_y+1),left_cuff))
        toes = path(left_cuff,((x-5.2,y-5),(x-6.2,y-3),(x-5.8,y-.3)),
                    ((x-5.4,y+2.5),(x-1.4,y+3.1),(x+2,y+2.8)),
                    ((x+7,y+2.7),(x+7,y-.5),(x+5.7,y-2.2)),
                    ((x+4.3,y-4),(x+3.2,y-4.4),right_cuff))
        trailing = path(right_cuff,((hock_x+3.1,hock_y-1),(joint_x+width-1,joint_y+3),(joint_x+width,joint_y-1)),
                        ((joint_x+width,joint_y-4),(rx+width,ry+3),(rx+width,ry)))
        outer = leading + toes[1:] + trailing[1:]
        pale = "#dce1e7" if far else WHITE
        # Fur belongs to the leg, never to the animation pose.
        # Both front legs are white; both hind legs are charcoal with white paws.
        # Keep far-side shading fixed by side, independent of gait or pose.
        white_leg = not hind
        fill(outer,pale if white_leg else SHADOW if far else COAT,False)
        if not white_leg:
            cuff = path(left_cuff,((x-1,y-8.5),(x+1.6,y-8.2),right_cuff))
            fill(toes+cuff[::-1],pale,False)
        # Trace the exposed sides and toes, leaving the upper leg joined to the chest.
        line(outer[9:-9],INK,1.45)
        line(path((x+1.9,y-.4),((x+2.5,y),(x+2.8,y+.6),(x+2.7,y+1.0))),"#a6a9b1",.65)

    if not seated:
        leg((hip[0]+7,hip[1]),feet[0],hind=True,far=True)
    leg((92,89) if seated else (shoulder[0]+6,shoulder[1]),feet[1],far=True,seated_front=seated)
    if seated:
        torso = path((47,112),((42,104),(47,89),(59,80)),((68,72),(83,70),(91,79)),
                     ((97,87),(96,99),(92,109)),((90,118),(82,124),(72,124)),
                     ((61,126),(50,123),(47,112)))
    else:
        torso = path((46,96),((43,85),(53,79),(66,78)),((77,77),(88,74),(94,79)),
                     ((100,85),(96,97),(88,103)),((78,110),(65,103),(59,103)),
                     ((53,104),(47,102),(46,96)))
    fill(torso,COAT)
    if seated:
        chest = path((78,77),((85,75),(93,79),(94,86)),((96,92),(92,99),(89,103)),
                     ((87,108),(82,108),(79,102)),((77,97),(75,94),(73,92)),
                     ((70,89),(69,86),(72,86)),((75,87),(78,91),(80,90)),
                     ((82,86),(79,81),(78,77)))
    else:
        chest = path((81,78),((88,76),(94,81),(93,89)),((95,95),(91,105),(86,108)),
                     ((81,113),(77,106),(76,101)),((74,94),(70,91),(72,88)),
                     ((75,89),(77,91),(78,88)),((78,84),(81,81),(81,78)))
    fill(chest,WHITE,False)
    if seated:
        fold = path((63,103),((66,104),(69,109),(67,114)),((66,117),(64,118),(61,119)))
        line(fold,INK,1.2)
        paw = path((58,119),((63,117),(69,118),(70,121)),((71,125),(62,125.5),(56,124)),
                   ((52,123),(53,120),(58,119)))
        fill(paw,WHITE)
        line([(63,121),(64.1,122.2)],"#a6a9b1",.65)
    else:
        leg(hip,feet[2],hind=True)
    leg((84,93) if seated else shoulder,feet[3],seated_front=seated)

    # Three-quarter face with a white blaze, cheek mask and blue eyes.
    def head(points):
        return [(x+head_reach,y) for x,y in points]
    skull = path((54,65),((52,59),(54,54),(56,49)),
                 ((55,43),(56,33),(58,24)),((60,12),(65,10),(71,18)),
                 ((75,23),(77,28),(80,29)),((84,28),(88,28),(92,29)),
                 ((96,21),(101,11),(105,16)),((111,23),(113,34),(112,45)),
                 ((114,51),(118,58),(115,64)),((112,73),(103,79),(91,81)),
                 ((76,83),(60,76),(54,65)))
    fill(head(skull),COAT)
    inner_left = path((61,43),((61,34),(62,25),(65,21)),((69,23),(73,29),(75,32)),
                      ((69,31),(64,38),(61,43)))
    inner_right = path((96,32),((98,27),(102,21),(104,21)),((108,26),(108,35),(108,41)),
                       ((105,37),(100,34),(96,32)))
    for inside in (inner_left,inner_right):
        fill(head(inside),WHITE,False)
    mask = path((64,65),((63,58),(67,53),(73,53)),
                 ((74,49),(76,44),(79,44)),((84,44),(84,51),(86,54)),
                 ((88,54),(88,50),(88,47)),((89,37),(93,37),(93,48)),
                 ((93,50),(94,54),(96,55)),((97,48),(99,44),(103,45)),
                 ((106,47),(105,52),(109,54)),((114,57),(113,64),(110,68)),
                 ((105,75),(100,79),(91,79)),((82,80),(67,74),(64,65)))
    fill(head(mask),WHITE,False)
    blink = clip in ("idle","sit") and .69<t<.77
    pleased = clip in ("happy","celebrate") and pulse>.26
    for x,y in ((79.5,54),(102.2,53)):
        x += head_reach
        if blink or pleased:
            arch = -2.4 if pleased else 2.2
            line(path((x-3.5,y),((x-2,y+arch),(x+2,y+arch),(x+3.5,y))),INK,1.5)
        else:
            oval(x,y,4.25,4.6,BLUE)
            oval(x+.65,y-.14,2.65,3.05,INK)
            oval(x-.8,y-1.55,1.2,1.12,"#ffffff")
            oval(x+1.65,y+1.15,.52,.52,"#ffffff")
    nose = path((93,60),((94,57),(103,57),(103,60)),((103,62),(100,64),(98,63.8)),
                ((96,63.7),(92.7,62),(93,60)))
    fill(head(nose),INK,False)
    if clip=="surprised" and pulse>.19:
        oval(98+head_reach,67,3.2,3.9,INK)
    elif pleased:
        fill(head(path((89,65),((93,67),(100,67),(105,64)),((103,74),(94,74),(89,65)))),INK,False)
        oval(98+head_reach,70,2.8,1.1,"#f5a0a4")
    else:
        smile = path((89,66),((92,69),(96,70),(98,64)),((99,69),(105,67),(105,63)))
        line(head(smile),INK,1.42)

    return painter.image.resize((CELL,CELL),Image.Resampling.LANCZOS)


def render_pack(output=ROOT / "nori"):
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
    render("idle",0).save(output / "Nori_Preview.png")


if __name__ == "__main__":
    render_pack()
