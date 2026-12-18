# Character packs

Create a uniquely named folder under `assets/characters`. The folder name is the saved character ID. Keep it stable so the app can restore the selection. `miso` is the ID of the default pet.

Place a `config.json` at the top of the folder. Set `name`, `description`, and `speech`. The `idle` speech array is required and is used whenever an activity has no specific lines. `movement_speed` is optional and defaults to `1.0`. Values from `0.5` to `1.5` adjust walking and running speeds.

```json
{
  "name": "Fern",
  "description": "A quiet woodland friend who likes rainy afternoons.",
  "movement_speed": 0.9,
  "speech": {
    "idle": ["Hello!", "Quiet here today."],
    "walk": ["Off I go."]
  }
}
```

Save a transparent `strip.png` in each animation subfolder. Use consecutive 288 × 288 frames in a single horizontal row for high-resolution packs. Existing 144 × 144 frames also work. Match the frame counts below and draw the pet facing right with a consistent ground position. The app mirrors frames when moving left.

| Animation folder | Frames | Required |
| --- | ---: | --- |
| `idle` | 36 | Yes |
| `walking` | 16 | Yes |
| `running` | 12 | Yes |
| `jumping` | 18 | Yes |
| `happy` | 26 | Yes |
| `surprised` | 18 | Optional |
| `celebrate` | 48 | Optional |

If an optional animation is missing, the app uses a suitable animation from the same pet. Speech keys use the app's behavior names, including `idle`, `walk`, `run`, and `jump`.

Launch the app again to discover the new pack. Invalid packs are skipped. If the saved pack is missing, the app starts with Miso.
