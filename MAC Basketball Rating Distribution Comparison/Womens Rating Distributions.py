
# MAC women's basketball: aggregate rankings from several analytics sites and
# draw one box plot per team. (Companion to mac_rankings_boxplot.py, which does
# the men's side. This file is fully standalone.)

# Sources: Bart Torvik (women's), Massey, Talisman Red, Omni Rankings

# Setup
# -----
#    pip install pandas lxml matplotlib playwright
#    playwright install chromium

# Usage
# -----
#    python mac_women_rankings_boxplot.py                 # scrape everything live, plot
#    python mac_women_rankings_boxplot.py --show-browser  # watch the browser (debugging)
#    python mac_women_rankings_boxplot.py --sources torvik massey
#    python mac_women_rankings_boxplot.py --from-csv output/mac_women_rankings_2026-12-10.csv
#    python mac_women_rankings_boxplot.py --no-logos      # skip team logos

# Every run scrapes the live pages (nothing is cached), so you always get the
# current rankings. A source that fails is skipped with a warning (and its raw
# page is saved to output/debug_<source>.html/.txt so it can be inspected).

#How pages are read, in order of preference:
#  1. any real <table> on the page (pandas.read_html; no html5lib needed)
#  2. div-based "tables" (role="row"/"cell" grids)
#  3. plain text lines where the rank and team share a line


import argparse
import os
import re
import sys
from datetime import datetime
from io import StringIO

import matplotlib.patheffects as pe
import matplotlib.pyplot as plt
from matplotlib.ticker import MultipleLocator
import numpy as np
import pandas as pd

# --------------------------------------------------------------------------
# Teams and name matching
# --------------------------------------------------------------------------

MAC_TEAMS = {
    "Akron": ["akron", "akron zips"],
    "Ball State": ["ball state", "ball state cardinals"],
    "Bowling Green": ["bowling green", "bowling green state", "bgsu", "bowling green falcons",
                      "bowling grn", "bowling grn state"],
    "Buffalo": ["buffalo", "buffalo bulls"],
    "Central Michigan": ["central michigan", "c michigan", "cent michigan", "cmu",
                         "central michigan chippewas"],
    "Eastern Michigan": ["eastern michigan", "e michigan", "emu", "eastern michigan eagles"],
    "Kent State": ["kent state", "kent", "kent state golden flashes"],
    "Miami (OH)": ["miami oh", "miami ohio", "miami of ohio", "miami university",
                   "miami oh redhawks", "miami redhawks"],
    "Ohio": ["ohio", "ohio university", "ohio bobcats"],
    "Toledo": ["toledo", "toledo rockets"],
    "UMass": ["massachusetts", "umass", "umass amherst", "massachusetts amherst",
              "massachusetts minutemen", "umass minutemen"],
    "Western Michigan": ["western michigan", "w michigan", "wmu", "western michigan broncos"],
}

ALIAS_TO_TEAM = {a: team for team, aliases in MAC_TEAMS.items() for a in aliases}
for _team, _extra in {"Central Michigan": ["central mich", "c mich", "cent mich"],
                      "Eastern Michigan": ["eastern mich", "e mich"],
                      "Western Michigan": ["western mich", "w mich"]}.items():
    for _a in _extra:
        ALIAS_TO_TEAM[_a] = _team

# Conference tags some sites append to the team name (Massey: "Toledo / Mid-American")
CONF_SUFFIXES = sorted([
    "mid american", "mac", "horizon", "america east", "acca", "atlantic coast", "atlantic sun",
    "atlantic 10", "big east", "big sky", "big south", "big 10", "big 12", "big west", "coastal",
    "conference usa", "ivy league", "metro", "mid eastern ac", "missouri val", "mountain west",
    "northeast", "oh valley", "patriot league", "southeastern", "southern", "southland",
    "southwestern ac", "sun belt", "west coast", "summit lg", "pac 12", "american", "united ac",
    "independent", "ind", "ncaa", "atlantic", "big", "pac"],  # digits are dropped by _norm
    key=len, reverse=True)


def _norm(name: str) -> str:
    # Some sites print the next game under the team name, e.g. "Buffalo (A) 238 Detroit Mercy"
    name = re.sub(r"\s*\((?:[HAN])\).*$", "", str(name), flags=re.I | re.S)
    s = name.lower().replace("&", " and ")
    s = re.sub(r"[.'’]", "", s)
    s = re.sub(r"[^\w\s]|_", " ", s)  # punctuation, emoji, icons -> spaces
    tokens = [t for t in s.split() if not any(c.isdigit() for c in t)]  # drop seeds/records
    tokens = ["state" if t == "st" else t for t in tokens]
    return " ".join(tokens)


def canonical(name):
    """Map a site's team label to our canonical MAC name (or None)."""
    n = _norm(name)
    if n in ALIAS_TO_TEAM:
        return ALIAS_TO_TEAM[n]
    for suffix in CONF_SUFFIXES:  # "toledo mid american" -> "toledo"
        if n.endswith(" " + suffix):
            base = n[: -len(suffix)].strip()
            if base in ALIAS_TO_TEAM:
                return ALIAS_TO_TEAM[base]
    for suffix in ("mid american", "mac"):  # glued on: "toledomid american"
        if n.endswith(suffix) and n[: -len(suffix)].strip() in ALIAS_TO_TEAM:
            return ALIAS_TO_TEAM[n[: -len(suffix)].strip()]
    return None


# --------------------------------------------------------------------------
# Parsing: tables -> {team: rank}
# --------------------------------------------------------------------------

DEFAULT_RANK_NAMES = {"rk", "rank", "rnk", "#", "rk.", "bpi rk", "bpi rank"}
MIN_TEAMS = 6  # a table must contain at least this many MAC teams to be trusted
RANK_METHOD = ""  # how the last ranking was derived (printed for verification)
EVIDENCE = ""  # one example row used for the last ranking


def _flatten_columns(df: pd.DataFrame) -> pd.DataFrame:
    if isinstance(df.columns, pd.MultiIndex):
        df = df.copy()
        df.columns = [str(c[-1]) for c in df.columns]
    return df


def _header_matches(text, names, loose):
    clean = " ".join(re.sub(r"[^a-z0-9# ]", " ", str(text).lower()).split())
    if clean in names:
        return True
    # loose: tolerate sort arrows or extra words, e.g. "PR Rank ▲" or "Rat Rank"
    return loose and any(clean.startswith(n + " ") for n in names)


def _find_rank_col(df, names, loose=False):
    """Column whose header (or one of the first few rows, if the header was read
    as data) matches one of `names`."""
    for j, name in enumerate(df.columns):
        if _header_matches(name, names, loose):
            return j
    for j in range(df.shape[1]):
        if any(_header_matches(v, names, loose) for v in df.iloc[:5, j].astype(str)):
            return j
    return None


def _ranks_from_tables(tables, sort_by=None, rank_col=None) -> dict:
    """
    Pick the table with the most MAC teams. Rank comes from (in order):
    the named rank column (rank_col), a generic Rk/Rank column, `sort_by`
    (e.g. KenPom's NetRtg, higher = better), an increasing integer column left
    of the team column, and finally row order.
    """
    global RANK_METHOD, EVIDENCE
    best = None  # (n_matches, df, col_idx, matched_series)
    for df in tables:
        df = _flatten_columns(df)
        for i in range(df.shape[1]):
            matched = df.iloc[:, i].astype(str).map(canonical)
            n = matched.nunique()  # NaN not counted
            if best is None or n > best[0]:
                best = (n, df, i, matched)

    if best is None or best[0] < MIN_TEAMS:
        return {}
    _, df, col_idx, matched = best
    is_team = matched.notna()

    def numeric(col):
        return pd.to_numeric(df.iloc[:, col].astype(str).str.replace("+", "", regex=False)
                             .str.extract(r"(-?\d+\.?\d*)")[0], errors="coerce")

    rank, method = None, None
    name_sets = ([({rank_col.lower()}, True)] if rank_col else []) + [(DEFAULT_RANK_NAMES, False)]
    for names, loose in name_sets:
        j = _find_rank_col(df, names, loose)
        if j is not None and j != col_idx:
            cand = numeric(j)
            if cand[is_team].notna().all():
                rank, method = cand, f"rank column '{df.columns[j]}'"
                break
    if rank is None and sort_by:
        for j, name in enumerate(df.columns):
            if str(name).strip().lower() == sort_by.lower():
                vals = numeric(j)
                if vals[is_team].notna().all():
                    rank, method = vals.rank(ascending=False, method="min"), f"sorted by {sort_by}"
                    break
    if rank is None:  # an increasing integer column to the left of the team column
        for j in range(col_idx):
            vals = numeric(j)
            m = vals[is_team]
            if m.notna().all() and m.min() >= 1 and m.is_monotonic_increasing:
                rank, method = vals, f"increasing integer column {j}"
                break
    if rank is None:  # sites list teams sorted by rank, so row order works
        team_cells = df.iloc[:, col_idx].astype(str).str.strip()
        valid = ~team_cells.str.lower().isin({"team", "nan", ""})
        rank, method = valid.cumsum().where(valid), "ROW ORDER (verify)"

    RANK_METHOD = method
    pos = next((k for k, (t, r) in enumerate(zip(matched, rank)) if pd.notna(t) and pd.notna(r)), None)
    if pos is not None:
        cells = [str(c)[:16] for c in df.iloc[pos]][:9]
        heads = [str(c)[:10] for c in df.columns][:9]
        EVIDENCE = f"{matched.iloc[pos]} -> rank {int(rank.iloc[pos])}; header {heads}; row {cells}"
    out = {}
    for team, r in zip(matched, rank):
        if pd.notna(team) and pd.notna(r) and team not in out:
            out[team] = int(r)
    return out


def parse_html(html, sort_by=None, rank_col=None) -> dict:
    try:
        tables = pd.read_html(StringIO(html))
    except (ValueError, ImportError):  # no <table> found / parser unavailable
        return {}
    return _ranks_from_tables(tables, sort_by, rank_col)


def parse_rows(rows, sort_by=None, rank_col=None) -> dict:
    """rows = list of lists of cell text from <tr> or role="row" elements."""
    if not rows:
        return {}
    width = max(len(r) for r in rows)
    names = DEFAULT_RANK_NAMES | ({rank_col.lower()} if rank_col else set())
    header_idx = next((i for i, r in enumerate(rows)
                       if any(c.strip().lower() in names or c.lower() == "team" for c in r)),
                      None)
    if header_idx is None:
        columns, body = list(range(width)), rows
    else:
        columns = rows[header_idx] + [""] * (width - len(rows[header_idx]))
        body = rows[:header_idx] + rows[header_idx + 1:]
    body = [r + [""] * (width - len(r)) for r in body]
    return _ranks_from_tables([pd.DataFrame(body, columns=columns)], sort_by, rank_col)


def parse_text(text) -> dict:
    """Last resort: lines like '12<TAB>Toledo<TAB>...' (rank is the first cell)."""
    global RANK_METHOD
    out = {}
    for line in text.splitlines():
        cells = [c.strip() for c in re.split(r"\t+|\s{2,}", line) if c.strip()]
        if len(cells) < 2 or not cells[0].isdigit():
            continue
        team = next((canonical(c) for c in cells[1:3] if canonical(c)), None)
        if team and team not in out:
            out[team] = int(cells[0])
    RANK_METHOD = "first number on each text line (verify)"
    return out if len(out) >= MIN_TEAMS else {}


def page_to_ranks(page_data, sort_by=None, rank_col=None, prefer_rows=False) -> dict:
    html_attempts = [("html tables", lambda h=h: parse_html(h, sort_by, rank_col))
                     for h in page_data["html"]]
    row_attempt = ("div rows", lambda: parse_rows(page_data["rows"], sort_by, rank_col))
    attempts = ([row_attempt] + html_attempts) if prefer_rows else (html_attempts + [row_attempt])
    attempts.append(("page text", lambda: parse_text(page_data["text"])))
    for label, fn in attempts:
        ranks = fn()
        if ranks:
            print(f"    (parsed from {label}; rank from {RANK_METHOD})")
            if EVIDENCE:
                print(f"    e.g. {EVIDENCE}")
            return ranks
    return {}


# --------------------------------------------------------------------------
# Browser helpers (Playwright)
# --------------------------------------------------------------------------

UA = ("Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
      "(KHTML, like Gecko) Chrome/124.0 Safari/537.36")

LAST_PAGE = {}  # most recent page, kept so failures can be dumped for debugging

ROWS_JS = """() => Array.from(document.querySelectorAll('tr, [role="row"]')).map(r =>
    Array.from(r.querySelectorAll('th, td, [role="cell"], [role="gridcell"], [role="columnheader"], [role="rowheader"]'))
         .map(c => c.innerText.trim().replace(/\\s+/g, ' ')))
    .filter(r => r.length > 1)"""


def wait_for_stable_rows(page, polls=4, interval=700, max_wait=25_000):
    """Pages often add table rows progressively; wait until the row count stops changing."""
    last, stable, waited = -1, 0, 0
    while waited < max_wait and stable < polls:
        n = page.evaluate("() => document.querySelectorAll('tr, [role=row]').length")
        stable = stable + 1 if n == last else 0
        last = n
        page.wait_for_timeout(interval)
        waited += interval


NEXT_SELECTOR = ('button:has-text("Next"), a:has-text("Next"), [aria-label="Next page"], '
                 '[aria-label="Next"], .paginate_button.next')


def collect_paginated(page, max_pages=60):
    """For paginated grids: read rows, click Next, repeat until nothing new appears."""
    all_rows, seen = [], set()
    for i in range(max_pages):
        wait_for_stable_rows(page, polls=2, interval=400, max_wait=6000)
        new = []
        for r in page.evaluate(ROWS_JS):
            if tuple(r) not in seen:
                seen.add(tuple(r))
                new.append(r)
        all_rows += new
        if i > 0 and not new:
            break
        nxt = page.locator(NEXT_SELECTOR)
        if nxt.count() == 0:
            break
        btn = nxt.first
        cls = (btn.get_attribute("class") or "").lower()
        if (not btn.is_enabled()) or "disabled" in cls or btn.get_attribute("aria-disabled") == "true":
            break
        btn.click()
        page.wait_for_timeout(500)
    return all_rows


CELL_WAIT_JS = """t => Array.from(document.querySelectorAll(
    'td, th, [role="cell"], [role="gridcell"]')).some(c => c.innerText && c.innerText.includes(t))"""


def get_page(ctx, url, wait_text="Toledo", expand=None, paginate=False, timeout=60_000,
             cell_wait=20_000):
    """Load a page, wait for real data to render, and return html (per frame), div rows, text."""
    from playwright.sync_api import TimeoutError as PWTimeout

    page = ctx.new_page()
    try:
        page.goto(url, wait_until="domcontentloaded", timeout=timeout)
        try:  # wait for the team inside a table cell; also rides out "verifying your browser" pages
            page.wait_for_function(CELL_WAIT_JS, arg=wait_text, timeout=cell_wait)
        except PWTimeout:
            try:  # some pages aren't built from table cells; accept the text anywhere
                page.wait_for_function(
                    "t => document.body && document.body.innerText.includes(t)",
                    arg=wait_text, timeout=timeout)
            except PWTimeout:
                print(f"    (warning: never saw '{wait_text}' on {url})")
        if expand:
            expand(page)
        wait_for_stable_rows(page)

        htmls, rows, texts = [], [], []
        for fr in page.frames:  # include iframes, where some sites put their tables
            try:
                htmls.append(fr.content())
                texts.append(fr.inner_text("body"))
                if not paginate:
                    rows += fr.evaluate(ROWS_JS)
            except Exception:
                pass
        if paginate:
            rows = collect_paginated(page)
            htmls = []  # only the last page would be visible in the html; use the rows
        data = {"html": htmls, "rows": rows, "text": "\n".join(texts)}
        LAST_PAGE.clear()
        LAST_PAGE.update(data)
        return data
    finally:
        page.close()


def expand_scroll(page):
    """For lazily rendered tables: scroll to the bottom a few times."""
    for _ in range(8):
        page.mouse.wheel(0, 6000)
        page.wait_for_timeout(400)


# --------------------------------------------------------------------------
# Sources: each returns {team: rank}
# --------------------------------------------------------------------------

TORVIK_URL = ("https://barttorvik.com/ncaaw/trank.php?year={season}&sort=&hteam=&t2value="
              "&conlimit={con}&state=All&begin={begin}&end={end}&top=0&revquad=0&quad=5"
              "&venue=All&type=All&mingames=0")


def parse_torvik_csv(text) -> dict:
    df = pd.read_csv(StringIO(text))
    cols = [str(c).strip().lower() for c in df.columns]
    if "team" in cols:
        team_i = cols.index("team")
        rank_i = cols.index("rank") if "rank" in cols else 0
    else:  # headerless file: column 0 = rank, column 1 = team
        df = pd.read_csv(StringIO(text), header=None)
        team_i, rank_i = 1, 0
    ranks = pd.to_numeric(df.iloc[:, rank_i], errors="coerce")
    out = {}
    for name, r in zip(df.iloc[:, team_i], ranks):
        team = canonical(name)
        if team and pd.notna(r) and 0 < r < 500 and team not in out:
            out[team] = int(r)
    return out


def reconcile_torvik(csv_ranks: dict, page_ranks: dict):
    """Prefer Torvik's own CSV; cross-check it against what was read off the web page."""
    if len(csv_ranks) >= MIN_TEAMS:
        notes = []
        if page_ranks:
            diffs = {t: (csv_ranks[t], page_ranks[t]) for t in page_ranks
                     if t in csv_ranks and csv_ranks[t] != page_ranks[t]}
            if diffs:
                notes.append("cross-check: CSV and web page DISAGREE (csv, page): " +
                             ", ".join(f"{t} {a}/{b}" for t, (a, b) in diffs.items()))
            else:
                notes.append("cross-check: CSV and web page agree")
        return csv_ranks, ["using team_results.csv"] + notes
    return page_ranks, ["csv unavailable; using the web page"]


def scrape_torvik(ctx, season):
    # 1) the web page (clears Torvik's browser check, and gives us a cross-check).
    #    Read visible cell text only (prefer_rows) so hidden sort keys can't leak into ranks.
    def load(con):
        url = TORVIK_URL.format(season=season, con=con, begin=f"{season - 1}1015",
                                end=f"{season}0501")
        return page_to_ranks(get_page(ctx, url, cell_wait=45_000), prefer_rows=True)

    page_ranks = load("MAC")
    if page_ranks and max(page_ranks.values()) <= 15:  # counted within the MAC, not nationally
        print("    (ranks looked conference-only; reloading the full national table)")
        page_ranks = load("All")

    # 2) Torvik's own data file: one row per team, no table layout to misread.
    csv_ranks = {}
    try:
        resp = ctx.request.get(f"https://barttorvik.com/ncaaw/{season}_team_results.csv",
                               timeout=60_000)
        if resp.ok:
            csv_ranks = parse_torvik_csv(resp.text())
    except Exception as e:
        print(f"    (csv route failed: {e})")

    ranks, notes = reconcile_torvik(csv_ranks, page_ranks)
    for n in notes:
        print(f"    ({n})")
    return ranks


def scrape_massey(ctx, season):
    # Each stat cell holds "rank value" (e.g. "110 7.48"), so read per-cell text (prefer_rows)
    # and take the rank from the "Rat" column (Massey's own rating).
    return page_to_ranks(get_page(ctx, "https://masseyratings.com/cbw/ratings"),
                         rank_col="Rat", prefer_rows=True)


def scrape_talisman(ctx, season):
    return page_to_ranks(get_page(ctx, "https://talismanred.com/ratings/whoops/",
                                  expand=expand_scroll, paginate=True))


def scrape_omni(ctx, season):
    return page_to_ranks(get_page(ctx, "https://omnirankings.com/wcb/Macro/Team%20Ratings.htm"))


SOURCES = {
    "Bart Torvik": scrape_torvik,
    "Massey": scrape_massey,
    "Talisman Red": scrape_talisman,
    "Omni Rankings": scrape_omni,
}
SOURCE_KEYS = {
    "torvik": "Bart Torvik", "massey": "Massey", "talisman": "Talisman Red", "omni": "Omni Rankings",
}


def dump_debug(name, out_dir):
    if not LAST_PAGE:
        return
    slug = re.sub(r"\W+", "_", name.lower())
    with open(os.path.join(out_dir, f"debug_{slug}.html"), "w", encoding="utf-8") as f:
        f.write("\n<!-- ===== next frame ===== -->\n".join(LAST_PAGE["html"]))
    with open(os.path.join(out_dir, f"debug_{slug}.txt"), "w", encoding="utf-8") as f:
        f.write(LAST_PAGE["text"])
    print(f"    saved {out_dir}/debug_{slug}.html/.txt for inspection")
    sample = [r for r in LAST_PAGE["rows"] if any("toledo" in c.lower() for c in r)][:2]
    lines = [l.strip() for l in LAST_PAGE["text"].splitlines() if "toledo" in l.lower()][:2]
    print(f"    how 'Toledo' appears -> rows: {sample}  text lines: {lines}")


def scrape_all(selected, season, out_dir, headless=True) -> pd.DataFrame:
    from playwright.sync_api import sync_playwright

    rows = []
    with sync_playwright() as pw:
        browser = pw.chromium.launch(headless=headless)
        ctx = browser.new_context(user_agent=UA, viewport={"width": 1400, "height": 2000})
        for name in selected:
            print(f"Scraping {name} ...")
            LAST_PAGE.clear()
            try:
                ranks = SOURCES[name](ctx, season)
            except Exception as e:  # keep going if one site breaks
                print(f"    FAILED: {e}")
                dump_debug(name, out_dir)
                continue
            if not ranks:
                print("    FAILED: no MAC teams found")
                dump_debug(name, out_dir)
                continue
            if len(ranks) >= MIN_TEAMS and max(ranks.values()) <= 15:
                print("    FAILED: ranks look conference-only (all <= 15), not national; skipping")
                dump_debug(name, out_dir)
                continue
            missing = [t for t in MAC_TEAMS if t not in ranks]
            if missing:
                print(f"    warning: missing {', '.join(missing)}")
                dump_debug(name, out_dir)
            print("    " + ", ".join(f"{t} {r}" for t, r in sorted(ranks.items(),
                                                                   key=lambda x: x[1])))
            rows += [{"source": name, "team": t, "rank": r} for t, r in ranks.items()]
        browser.close()
    return pd.DataFrame(rows, columns=["source", "team", "rank"])


# --------------------------------------------------------------------------
# Plot styling: team colors and logos
# --------------------------------------------------------------------------

# Primary team colors (approximate brand colors).
TEAM_COLORS = {
    "Akron": "#041E42",
    "Ball State": "#BA0C2F",
    "Bowling Green": "#FE5000",
    "Buffalo": "#005BBB",
    "Central Michigan": "#6A0032",
    "Eastern Michigan": "#006633",
    "Kent State": "#002664",
    "Miami (OH)": "#B61E2E",
    "Ohio": "#00694E",
    "Toledo": "#15397F",
    "UMass": "#881C1C",
    "Western Michigan": "#6C4023",
}

# ESPN team IDs, used to download logos from ESPN's image CDN.
ESPN_IDS = {
    "Akron": 2006, "Ball State": 2050, "Bowling Green": 189, "Buffalo": 2084,
    "Central Michigan": 2117, "Eastern Michigan": 2199, "Kent State": 2309,
    "Miami (OH)": 193, "Ohio": 195, "Toledo": 2649, "UMass": 113,
    "Western Michigan": 2711,
}
LOGO_URL = "https://a.espncdn.com/i/teamlogos/ncaa/500/{id}.png"


def _slug(team: str) -> str:
    return re.sub(r"\W+", "_", team.lower()).strip("_")


def load_logo(team: str, logo_dir: str):
    """
    Return the team's logo as an image array, or None. Looks for
    <logo_dir>/<team>.png first (so you can drop in your own files), otherwise
    downloads it once from ESPN and saves it there.
    """
    import matplotlib.image as mpimg
    from urllib.request import Request, urlopen

    path = os.path.join(logo_dir, f"{_slug(team)}.png")
    if not os.path.exists(path):
        try:
            os.makedirs(logo_dir, exist_ok=True)
            req = Request(LOGO_URL.format(id=ESPN_IDS[team]), headers={"User-Agent": UA})
            with urlopen(req, timeout=20) as resp, open(path, "wb") as f:
                f.write(resp.read())
        except Exception as e:
            print(f"    (no logo for {team}: {e}; put a PNG at {path} to use your own)")
            return None
    try:
        return mpimg.imread(path)
    except Exception as e:
        print(f"    (could not read {path}: {e})")
        return None


def _blend_with_white(hex_color, alpha):
    r, g, b = matplotlib_to_rgb(hex_color)
    return (alpha * r + (1 - alpha), alpha * g + (1 - alpha), alpha * b + (1 - alpha))


def matplotlib_to_rgb(color):
    from matplotlib.colors import to_rgb
    return to_rgb(color)


def _is_light(rgb):
    r, g, b = rgb
    return 0.299 * r + 0.587 * g + 0.114 * b > 0.6


# --------------------------------------------------------------------------
# Plot
# --------------------------------------------------------------------------

def plot(df: pd.DataFrame, season: int, as_of: str, out_png: str, show: bool,
         logos: bool = True, logo_dir: str = "logos"):
    from matplotlib.offsetbox import AnnotationBbox, OffsetImage

    order = df.groupby("team")["rank"].median().sort_values().index.tolist()
    data = [df.loc[df.team == t, "rank"].values for t in order]

    fig, ax = plt.subplots(figsize=(11, 8))
    fig.subplots_adjust(left=0.25, right=0.97, top=0.9, bottom=0.08)
    try:
        bp = ax.boxplot(data, orientation="horizontal", widths=0.55, patch_artist=True,
                        showfliers=False)                          # matplotlib >= 3.10
    except TypeError:
        bp = ax.boxplot(data, vert=False, widths=0.55, patch_artist=True, showfliers=False)

    # Color each team's box with its team color.
    for k, team in enumerate(order):
        color = TEAM_COLORS.get(team, "#34495e")
        fill = _blend_with_white(color, 0.65)
        bp["boxes"][k].set(facecolor=fill, edgecolor=color, linewidth=1.8)
        for line in bp["whiskers"][2 * k:2 * k + 2] + bp["caps"][2 * k:2 * k + 2]:
            line.set(color=color, linewidth=1.8)
        bp["medians"][k].set(color="black" if _is_light(fill) else "white", linewidth=2.5)

    ax.set_yticks(range(1, len(order) + 1))
    ax.set_yticklabels(order, fontsize=11)
    ax.invert_yaxis()  # best-ranked team on top

    # Overlay each individual source's rank as a dot.
    rng = np.random.default_rng(0)
    colors = plt.get_cmap("tab10")
    points = {t: [] for t in order}  # team -> [(rank, y)] for labeling best / worst
    for k, src in enumerate(df["source"].unique()):
        sub = df[df.source == src]
        ys = [order.index(t) + 1 + rng.uniform(-0.18, 0.18) for t in sub.team]
        ax.scatter(sub["rank"], ys, s=38, color=colors(k), edgecolor="white",
                   linewidth=0.6, label=src, zorder=3)
        for t, r, y in zip(sub.team, sub["rank"], ys):
            points[t].append((r, y))

    # Label each team's best (green, right of the dot) and worst (red, left of the dot) rank.
    # The x axis is reversed (rank 1 on the right), so "best" sits toward the right.
    outline = [pe.withStroke(linewidth=3, foreground="white")]
    for team, pts in points.items():
        best, worst = min(pts, key=lambda p: p[0]), max(pts, key=lambda p: p[0])
        ax.annotate(f"{int(best[0])}", best, xytext=(7, 0), textcoords="offset points",
                    ha="left", va="center", fontsize=10, fontweight="bold",
                    color="#0b8a2a", path_effects=outline, zorder=5)
        if worst[0] != best[0]:
            ax.annotate(f"{int(worst[0])}", worst, xytext=(-7, 0), textcoords="offset points",
                        ha="right", va="center", fontsize=10, fontweight="bold",
                        color="#d11a2a", path_effects=outline, zorder=5)

    # X axis: reversed (counts down, so better-ranked teams are further right), a tick
    # every 25 ranks, padded so the end labels fit.
    lo, hi = df["rank"].min(), df["rank"].max()
    ax.set_xlim(np.ceil((hi + 15) / 25) * 25, np.floor((lo - 15) / 25) * 25)
    ax.xaxis.set_major_locator(MultipleLocator(25))

    ax.set_xlabel("National Rank")
    ax.set_title(f"MAC Women's Basketball: Range of Rankings Across Analytics Sites\n"
                 f"{season - 1}-{str(season)[2:]} season, as of {as_of}", fontsize=13)
    ax.grid(axis="x", alpha=0.3)
    ax.legend(title="Source", loc="upper left", fontsize=9)  # best teams are now on the right

    # Team logos just left of the team names.
    if logos:
        fig.canvas.draw()
        renderer = fig.canvas.get_renderer()
        for k, (team, lbl) in enumerate(zip(order, ax.get_yticklabels())):
            img = load_logo(team, logo_dir)
            if img is None:
                continue
            label_w_pts = lbl.get_window_extent(renderer).width * 72.0 / fig.dpi
            x_offset = -(label_w_pts + 12)  # tick length + pad (7pt) + a small gap
            zoom = 30.0 / max(img.shape[0], img.shape[1])  # ~30 pt tall/wide
            box = AnnotationBbox(OffsetImage(img, zoom=zoom), (0, k + 1),
                                 xycoords=("axes fraction", "data"),
                                 xybox=(x_offset, 0), boxcoords="offset points",
                                 box_alignment=(1, 0.5), frameon=False,
                                 annotation_clip=False)
            ax.add_artist(box)

    fig.savefig(out_png, dpi=200, bbox_inches="tight")
    print(f"Saved {out_png}")
    if show:
        plt.show()


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def default_season() -> int:
    """College basketball season is named for the year it ends (Dec 2026 -> 2027)."""
    now = datetime.now()
    return now.year + 1 if now.month >= 10 else now.year


def format_date(d: datetime) -> str:
    return f"{d:%B} {d.day}, {d.year}"  # e.g. December 10, 2026 (no platform-specific %-d)


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--season", type=int, default=default_season(),
                    help="season end year, e.g. 2027 for 2026-27 (default: auto)")
    ap.add_argument("--sources", nargs="+", choices=SOURCE_KEYS.keys(),
                    default=list(SOURCE_KEYS.keys()))
    ap.add_argument("--out", default="output", help="output directory")
    ap.add_argument("--logo-dir", default="logos", help="where team logos are cached")
    ap.add_argument("--no-logos", action="store_true", help="skip team logos")
    ap.add_argument("--show-browser", action="store_true", help="run browser visibly")
    ap.add_argument("--show", action="store_true", help="open the plot window too")
    ap.add_argument("--from-csv", help="skip scraping; re-plot a saved CSV")
    args = ap.parse_args()

    os.makedirs(args.out, exist_ok=True)
    now = datetime.now()
    as_of = format_date(now)

    if args.from_csv:
        df = pd.read_csv(args.from_csv)
        m = re.search(r"(\d{4})-(\d{2})-(\d{2})", os.path.basename(args.from_csv))
        when = (datetime(int(m[1]), int(m[2]), int(m[3])) if m
                else datetime.fromtimestamp(os.path.getmtime(args.from_csv)))
        as_of = format_date(when)  # the date the data was scraped
    else:
        selected = [SOURCE_KEYS[k] for k in args.sources]
        df = scrape_all(selected, args.season, args.out, headless=not args.show_browser)
        csv_path = os.path.join(args.out, f"mac_women_rankings_{now:%Y-%m-%d}.csv")
        df.to_csv(csv_path, index=False)
        print(f"Saved {csv_path}")

    if df["source"].nunique() < 3:
        sys.exit("Fewer than 3 sources succeeded; not enough for a meaningful box plot.")

    print("\nMedian rank by team:")
    print(df.groupby("team")["rank"].agg(["median", "min", "max", "count"])
            .sort_values("median").to_string())

    plot(df, args.season, as_of, os.path.join(args.out, f"mac_women_boxplot_{now:%Y-%m-%d}.png"),
         args.show, logos=not args.no_logos, logo_dir=args.logo_dir)


if __name__ == "__main__":
    main()