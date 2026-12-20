# 3D College Basketball Shot Charts

Turns a college basketball player's game into an **animated 3D shot chart**. Every field-goal attempt is drawn on a 3D half court at its recorded location, replayed in game order while a camera sweeps along the three-point line. Applicable for **men's and women's** Division I games, and exports to an interactive web page and a **GIF**.

## Features

- **3D court** built with three.js: gold paint, hoop with net, backboard and support arm, dashed corner borders
- **Every shot, in order:** a green arc and **O** for each make, a red arc and **X** for each miss, drawn from the shot location to the rim
- **Live stats card** with the player's ESPN headshot, updating after each attempt: PTS, FG, FG%, FT, TS%
- **Free throws included** in points and TS%, with a caption noting when they happen
- **Scripted camera** that sweeps corner to corner along the 3-point line and finishes as the last shot lands
- **Men's and women's** college basketball, from historical seasons (via sportsdataverse) or ESPN's live API (recent games)
- **GIF export** rendered frame by frame, so the GIF matches the live animation timing
- **Box-score validation:** each run compares the chart's totals against ESPN's box score and warns on any mismatch

## Requirements

- Python 3.10+
- An internet connection

```bash
pip install sportsdataverse polars playwright pillow
```

The first GIF export downloads a Chromium browser for Playwright automatically. If you want to install it manually instead:

```bash
python -m playwright install chromium
```

## Quick start

1. Open `CBB 3D Animated Shot Chart.py` and edit the settings at the top (see [Configuration](#configuration)).
2. Set `GAME_ID = None` and run it to **list the player's games**:

   ```bash
   python CBB 3D Animated Shot Chart.py
   ```

   It prints each game's ID, date, teams, FGM/FGA, 3PM, FTM and estimated points, and saves the same table to `games_table.csv`.
3. Copy a `game_id` into `GAME_ID` and run it again. It builds the chart, prints a box-score check, and writes the outputs.

### Recent games (live ESPN data)

Season releases can lag behind recent games. For those, set `SOURCE = "live"`:

1. Set `LIVE_DATE` (for example `"20261102"`, or a range like `"20261101-20261103"`) and `LIVE_TEAM`, keep `GAME_ID = None`, and run. It lists that day's games with their ESPN IDs.
2. Put the ID in `GAME_ID` and run again.

## Configuration

All settings are constants at the top of `CBB 3D Animated Shot Chart.py`.

| Setting | Description |
|---|---|
| `LEAGUE` | `"mens"` or `"womens"` |
| `SOURCE` | `"season"` for prebuilt season data, `"live"` for ESPN's live API |
| `SEASON` | The year the season **ends** in (2025-26 is `2026`). Used when `SOURCE = "season"` |
| `LIVE_DATE`, `LIVE_TEAM` | Date (`YYYYMMDD` or a range) and team filter for listing live games |
| `PLAYER` | Player name as ESPN writes it (e.g. `"Austin Parks"`) |
| `GAME_ID` | ESPN game ID. `None` lists the player's games instead |
| `EXPORT_GIF` | `True` to also render a `.gif` |
| `GIF_WIDTH`, `GIF_HEIGHT` | GIF size in pixels (default 960x540) |
| `GIF_FPS` | GIF frame rate. Timing is matched to GIF's 10 ms steps |
| `SHOT_SECONDS` | Seconds per shot |
| `HEADSHOT_URL` | Optional custom image for the player card |
| `DEBUG_GAME` | A game ID: prints every play mentioning the player, then exits |

## Output

| File | Description |
|---|---|
| `shot_chart.html` | Interactive page with Replay and speed controls |
| `<Player>_<GameID>.gif` | The exported animation (default speed, loops, holds the final chart briefly) |
| `games_table.csv` | Every game found for the player with FGM, FGA, 3PM, FTM, estimated PTS |

## How it works

1. **Load data** with [`sportsdataverse`](https://github.com/sportsdataverse/sportsdataverse-py) (season play-by-play) or ESPN's public game endpoints (live), into Polars.
2. **Find the player's plays** by ESPN athlete ID, separating field goals from free throws.
3. **Convert coordinates** from ESPN's court coordinate system to feet on a half court. The script detects which coordinate format the data uses and folds both baskets onto one.
4. **Generate a self-contained HTML page** that uses three.js to draw the court and animate each shot in order.
5. **Export the GIF** by opening the page in headless Chromium (Playwright), stepping the animation to exact timestamps, capturing frames, and assembling them with Pillow using a shared color palette.

## Notes on the numbers

- **TS%** is `PTS / (2 x (FGA + 0.44 x FTA))`. Free throws count toward PTS and TS% after the shot that precedes them.
- **Shots without a location** (ESPN doesn't record one for every shot) still count in the stats but can't be drawn. The card says how many there are.
- **Validation:** after each run the script prints the chart's totals next to ESPN's box score and flags any mismatch.
- **Women's courts:** the drawn three-point line uses the current distance (22 ft 1.75 in), which both leagues have used since 2021-22. Earlier women's seasons used a shorter line.

## Troubleshooting

- **No games listed / 0 attempts:** check the `PLAYER` spelling and `SEASON` (it is the year the season ends in). Recent games may not be in the season release yet, so try `SOURCE = "live"`.
- **A game's stats look wrong:** set `DEBUG_GAME` to that game's ID and run it to see exactly how ESPN recorded the plays.
- **GIF export fails with a missing browser:** run `python -m playwright install chromium`.
- **GIF file is very large:** lower `GIF_WIDTH`/`GIF_HEIGHT` or `GIF_FPS`. A panning 3D scene compresses poorly as a GIF.
- **Player photo missing:** ESPN doesn't have a photo for every player. A silhouette is shown instead, or set `HEADSHOT_URL`.

## Data and credits

- Play-by-play data comes from ESPN through [`sportsdataverse`](https://github.com/sportsdataverse/sportsdataverse-py) and ESPN's public endpoints.
- Player photos are loaded from ESPN's image server.
- This project is not affiliated with or endorsed by ESPN or the NCAA. It is intended for personal and educational use.
