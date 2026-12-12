# Sprite strips

Place the transparent PNGs in this directory, or point `--sprites` at another directory. Each image is a single horizontal strip, with consecutive 144 × 144 pixel frames and zero padding between cells.

| Filename | Frames | Sheet dimensions | Playback |
| --- | ---: | --- | --- |
| `idle.png` | 36 | 5184 × 144 | 18 fps, looping |
| `walk.png` | 16 | 2304 × 144 | 24 fps, looping |
| `run.png` | 12 | 1728 × 144 | 30 fps, looping |
| `jump.png` | 18 | 2592 × 144 | 24 fps, one shot |
| `look.png` | 26 | 3744 × 144 | 20 fps, one shot |

Draw the pet facing right, with its feet near y=132 when grounded and its body centered near x=72. Keep that anchor across clips to prevent visible shifts. Include takeoff, midair, and landing poses in the jump strip. The app handles whole-window travel, jump height, and left-facing mirroring.

Missing or incorrectly sized strips use Mochi’s original frames for the affected behavior. Installing all five valid strips also switches the speech bubbles to include “Pika Pika!”, “Pikaaa!”, and “Pika Chu!”.
