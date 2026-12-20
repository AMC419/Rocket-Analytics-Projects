# FBS Defensive Line Production, 2026 Season

Scatterplots of college football defensive line production for the 2026-27 season to date, using **sacks** and **QB hurries** from FBS defensive linemen. Team and player points are drawn as team logos.

The analysis lives in a single R script, `DL Production Analysis.R`.

## What it produces

| Output | Description |
|---|---|
| `dl_sacks_vs_hurries.png` | **Team plot.** Each logo is one FBS team. X = total QB hurries by the team's defensive linemen, Y = total sacks. |
| `dl_players_sacks_vs_hurries.png` | **Player plot.** Each logo is one of the top defensive linemen (ranked by sacks + hurries combined), labeled with first initial and last name (e.g. `A. Zock`). X = QB hurries, Y = sacks. |

Both plots use a light gray trend line and a logo-as-point style. On the player plot, the trend line is a linear regression (`sacks ~ hurries`) fit on **all** FBS defensive linemen in the data, not just the players shown. Points above the line have more sacks than their hurry total would predict, and points below it have fewer.

## Data

- **Source:** [collegefootballdata.com](https://collegefootballdata.com) (CFBD), accessed through the [`cfbfastR`](https://github.com/sportsdataverse/cfbfastR) R package.
- **Endpoints used:**
  - `cfbd_stats_season_player()` for player defensive stats (`defensive_sacks`, `defensive_qb_hur`, `position`, `team`)
  - `cfbd_team_info()` for the FBS team list and team logo URLs
- **Season:** 2026, season to date (set with the `season` variable).

## Requirements

- R
- A free CFBD API key: <https://collegefootballdata.com/key>
- R packages:

```r
install.packages(c("cfbfastR", "tidyverse", "ggimage", "ggrepel"))
```

If `cfbfastR` isn't available for your R version from CRAN, install the development version:

```r
install.packages("pak")
pak::pak("sportsdataverse/cfbfastR")
```

`ggrepel` 0.9.0 or newer is needed for the white text outline on player labels. An internet connection is required when plotting, because team logos are downloaded from URLs.

## Setup

Add your API key to your `~/.Renviron` file and restart R (recommended):

```
CFBD_API_KEY=your-key-here
```

Or set it for the current session only:

```r
Sys.setenv(CFBD_API_KEY = "your-key-here")
```

## Usage

1. Open `DL Production Analysis.R` in R or RStudio.
2. Confirm your API key is set (see above).
3. Run the script. It pulls the data, builds both plots, prints them, and saves the PNGs to your working directory.

## How it works

1. **Pull** all 2026 defensive player stats from CFBD.
2. **Filter to FBS.** Keep only players whose team appears in `cfbd_team_info(only_fbs = TRUE)`, removing FCS schools.
3. **Filter to defensive linemen** by position: `DL`, `DE`, `DT`, `NT`, `EDGE`.
4. **Team plot:** sum sacks and QB hurries by team and plot with logos.
5. **Player plot:**
   - Fit a linear regression of sacks on hurries across all FBS linemen.
   - Keep the top `top_n` players by sacks + hurries.
   - Convert names to `F. Lastname` format.
   - Apply a small random offset (jitter) so players with identical stats don't sit on top of each other.
   - Draw logos, then white-outlined name labels on top.

## Settings you can change

| Setting | Where | Effect |
|---|---|---|
| `season` | top of script | Season to pull |
| `dl_positions` | cleaning section | Which position labels count as defensive linemen |
| `top_n` | player plot section | How many players to show (the script defaults to 40) |
| `jitter_x`, `jitter_y` | player plot section | How far overlapping points are spread apart |
| `geom_image(size = ...)` | plot code | Logo size |
| `ggsave(width, height)` | end of each plot | Output image size |

## Notes and limitations

- **Hurries are subjective.** QB hurries are charted by people watching film, so counting standards can vary. Sacks are more reliable.
- **Totals, not rates.** Teams have played different numbers of games and players take different numbers of snaps, so totals favor players with more playing time.
- **No strength-of-schedule adjustment.** A sack against a weaker opponent counts the same as one against a stronger one.
- **Position labels depend on CFBD.** Edge rushers listed as `LB` or `OLB` aren't included unless you add those labels to `dl_positions`.
- **Regression population.** The data only includes players who recorded at least one defensive stat, so the trend line is fit on those players, not every lineman on a roster.
- **Jittered points.** On the player plot, points are slightly offset from their true values to reduce overlap. The caption on the image says so.
- **Missing logos.** A team whose name in the stats data doesn't match CFBD's `school` name will draw no logo. Check with `filter(dl_players, is.na(logo))`.

## Credits

- Data: [CollegeFootballData.com](https://collegefootballdata.com)
- R wrapper: [cfbfastR](https://github.com/sportsdataverse/cfbfastR) (SportsDataverse)
