# MAC Basketball Rating Distributions

Different analytics sites rank the same team very differently. This project scrapes the current national rankings of every Mid-American Conference (MAC) basketball team from several of those sites and draws one **box plot per team**, so you can see at a glance where the models agree and where they don't.

There are two standalone scripts:

| Script | Covers | Sources |
|---|---|---|
| `Mens Rating Distributions.py` | MAC men's basketball | KenPom, Bart Torvik, EvanMiya, Haslametrics, Massey, ESPN BPI, ShootyHoops |
| `Womens Rating Distributions.py` | MAC women's basketball | Bart Torvik (women's), Massey, Talisman Red, Omni Rankings |

They are separate because the men's and women's analytics sites are different. Each file is fully self-contained and can be run on its own.

## What the chart shows

- One box plot per team, sorted by median rank (the best-ranked team is at the top).
- Each source's ranking as a colored dot over the box, so you can see which site is high or low on a team.
- Each team's best rank labeled in green and worst rank labeled in red, with an outline for readability.
- Boxes colored in each team's colors, with the team logo next to its name.
- A reversed x-axis, with a tick every 25 spots: teams further to the right are ranked higher.
- A title ending in "as of" the current date.

## Teams

Akron, Ball State, Bowling Green, Buffalo, Central Michigan, Eastern Michigan, Kent State, Miami (OH), Ohio, Toledo, UMass and Western Michigan.

If conference membership changes, edit `MAC_TEAMS` (and `TEAM_COLORS` and `ESPN_IDS` for colors and logos) near the top of each script.

## Requirements

- Python 3.9 or newer
- [pandas](https://pandas.pydata.org/), [lxml](https://lxml.de/), [Matplotlib](https://matplotlib.org/) and [Playwright](https://playwright.dev/python/)

```bash
pip install pandas lxml matplotlib playwright
playwright install chromium
```

No accounts or API keys are needed. KenPom's ratings table is read from its public page, with no login.

## Usage

Run either script from the project folder. The file names contain spaces, so keep the quotes.

```bash
# Men's
python "Mens Rating Distributions.py"

# Women's
python "Womens Rating Distributions.py"
```

Every run scrapes the live pages (nothing is cached), so you always get current rankings.

### Options

Both scripts take the same options:

| Option | What it does |
|---|---|
| `--sources a b ...` | Only scrape some sources (see the keys below). |
| `--season YEAR` | Season end year, e.g. `2027` for 2026-27. Defaults to the current season. |
| `--out DIR` | Output folder. Default: `output`. |
| `--no-logos` | Skip team logos. |
| `--logo-dir DIR` | Where logos are cached. Default: `logos`. |
| `--show-browser` | Show the browser window while scraping (useful for debugging). |
| `--show` | Also open the plot in a window. |
| `--from-csv FILE` | Skip scraping and re-plot a previously saved CSV. |

Source keys:

- **Men's:** `kenpom`, `torvik`, `evanmiya`, `haslametrics`, `massey`, `espn`, `shootyhoops`
- **Women's:** `torvik`, `massey`, `talisman`, `omni`

Example:

```bash
python "Mens Rating Distributions.py" --sources torvik massey espn --no-logos
python "Womens Rating Distributions.py" --from-csv output/mac_women_rankings_2026-12-10.csv
```

## Output

Everything is written to `output/`:

| File | Contents |
|---|---|
| `mac_rankings_YYYY-MM-DD.csv` / `mac_women_rankings_YYYY-MM-DD.csv` | Raw ranks: one row per source and team. |
| `mac_boxplot_YYYY-MM-DD.png` / `mac_women_boxplot_YYYY-MM-DD.png` | The finished chart. |
| `debug_<source>.html` and `.txt` | Saved only when a source fails or is missing teams, so you can inspect the raw page. |

The script also prints each source's ranks as it goes, and a summary table of median, min and max rank per team.

## Which ranking each source uses

| Source | Ranking read |
|---|---|
| KenPom | `Rk` column (ranked by NetRtg) |
| Bart Torvik | National T-Rank (`RK`). Women's uses Torvik's published `team_results.csv` and cross-checks it against the web page. Men's does the same with the men's CSV. |
| EvanMiya | `Rank` column on the MAC-filtered team ratings page |
| Haslametrics | `Rk` column |
| Massey | National rank from the `Rat` column (Massey's own rating) |
| ESPN BPI | BPI order (rows are listed by BPI rank) |
| ShootyHoops | `PR Rank` column |
| Talisman Red | Table rank order |
| Omni Rankings | Table rank order |

## How it works

1. **Load:** Playwright opens each site in headless Chromium, waits until the MAC teams actually appear in a table cell (which also gets past "verifying your browser" pages), clicks through paginated tables, and reads iframes.
2. **Parse:** it tries real HTML tables first, then div-based grids, then plain text lines where the rank and team share a line.
3. **Match team names:** each site's label is mapped to one canonical team name. This handles abbreviations ("Kent St.", "N. Illinois", "Eastern Mich."), conference tags ("Toledo Mid-American", "Toledo NCAA"), emoji next to names, and next-game text ("Buffalo (A) 238 Detroit Mercy"). Non-MAC schools such as Ohio State and Miami (FL) are not matched.
4. **Pick the rank:** it uses the named rank column for that site, then a generic `Rk`/`Rank` column, then falls back to other cues. If it falls back to plain row order, it prints a `verify` warning.
5. **Sanity checks:** a source is rejected if every team's rank is 15 or lower, which means the site counted within the conference instead of nationally. A source that finds no MAC teams is skipped, and the plot needs at least 3 successful sources.
6. **Plot:** Matplotlib draws the boxes, dots, labels and logos.

For each source, the script prints which parsing method and rank column it used and one example row. Compare that to the site if anything looks off.

## Logos

Logos are downloaded once from ESPN's image server and cached in `logos/`. To use your own, put PNG files in that folder named by team, for example `toledo.png`, `kent_state.png` or `miami_oh.png`. Existing files are used before anything is downloaded. If a logo can't be loaded, the chart still draws without it.

## Troubleshooting

- **A source says "no MAC teams found":** open `output/debug_<source>.html` (or `.txt`) to see what the script actually received. Sites change their layouts, and the fix is usually in that source's small `scrape_...` function.
- **A team is missing from one source:** the script prints which teams it couldn't match. Add the site's spelling to that team's list in `MAC_TEAMS`.
- **Ranks look wrong for one site:** check the printed example row for that source against the site.
- **Everything times out:** try `--show-browser` to see whether a site is showing a bot check or consent page.

## Notes and limitations

- The scrapers depend on each site's current page layout, so one may break when a site redesigns.
- Be considerate with how often you run it, and check each site's terms of use.
- The women's chart has only four sources, so the box plots are rougher than the men's.
- Team logos belong to their respective schools and are used for identification only.
