
# Animated 3D shot chart for a college basketball players game
# Required packages: 'pip install sportsdataverse polars'

import io, json, math, re, webbrowser
from pathlib import Path
import polars as pl
import sportsdataverse as sdv

# ---------------- CONFIG ----------------
LEAGUE = "womens"     # "mens" or "womens" (women's college basketball)
SOURCE = "live"   # "season" = prebuilt release (fast, historical) | "live" = live ESPN API (recent games)
SEASON = 2027       # season = year it ends in: 2025-26 -> 2026 (2026-27 -> 2027). Used when SOURCE = "season"
LIVE_DATE = "20261208"   # live mode, GAME_ID=None: list games on this date (YYYYMMDD, or "YYYYMMDD-YYYYMMDD")
LIVE_TEAM = "Toledo"     # live mode: only list games involving this team ("" = all)
PLAYER = "Evalyse Cole"   # must match the name as ESPN writes it
GAME_ID = 401929196           # None -> list all of this player's games
EXPORT_GIF = True         # True -> also render the animation to a .gif (needs playwright + pillow)
GIF_WIDTH, GIF_HEIGHT = 960, 540   # bigger = sharper but a much larger file
GIF_FPS = 60              # GIFs store delays in 10 ms steps, so timing is matched to the nearest step
SHOT_SECONDS = 1.1        # seconds per shot at the slider's default speed (1x)
HEADSHOT_URL = None       # optional: your own image URL/path for the player card photo
DEBUG_GAME = None         # set to a game_id to print every play mentioning the player
OUT = "shot_chart.html"
# ----------------------------------------
_LG = {"mens": ("mbb", "mens-college-basketball"),
       "womens": ("wbb", "womens-college-basketball")}[LEAGUE]
MOD, SLUG = _LG                       # sportsdataverse module name / ESPN URL slug
SDV = getattr(sdv, MOD)

def period_label(p):
    # Men play two halves, women four quarters.
    try:
        p = int(p)
    except (TypeError, ValueError):
        return ""
    if LEAGUE == "womens":
        return f"Q{p}" if p <= 4 else f"OT{p - 4}"
    return f"{p}H" if p <= 2 else f"OT{p - 2}"

pl.Config.set_tbl_rows(-1)
pl.Config.set_tbl_cols(-1)

def to_polars(res):
    # Live endpoints may return a dict, a list of dicts, a pandas or a polars frame.
    if isinstance(res, dict):
        res = res.get("plays", res)
    if isinstance(res, pl.DataFrame):
        return res
    if isinstance(res, list):
        return pl.DataFrame(res, infer_schema_length=None)
    try:
        return pl.from_pandas(res)
    except Exception:
        return pl.DataFrame(res.to_dict("records"), infer_schema_length=None)

def dedupe(df):
    try:
        return df.unique(maintain_order=True)
    except Exception:  # nested columns can't be hashed
        keys = [c for c in ("game_id", "sequence_number", "id") if c in df.columns]
        return df.unique(subset=keys, maintain_order=True)

import urllib.request
ESPN = f"https://site.api.espn.com/apis/site/v2/sports/basketball/{SLUG}"

def espn_json(url):
    req = urllib.request.Request(url, headers={"User-Agent": "Mozilla/5.0"})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.load(r)

def list_live_games(date, team):
    # ESPN scoreboard; groups=50 = ALL Division I games (default is only featured games).
    data = espn_json(f"{ESPN}/scoreboard?dates={date}&groups=50&limit=500")
    rows = []
    for ev in data.get("events", []):
        comp = (ev.get("competitions") or [{}])[0]
        t = {c.get("homeAway"): c for c in comp.get("competitors", [])}
        g = lambda side, k: (t.get(side, {}).get("team", {}).get("displayName") if k == "n" else t.get(side, {}).get("score"))
        rows.append({"game_id": ev.get("id"), "date": (ev.get("date") or "")[:10],
                     "status": ev.get("status", {}).get("type", {}).get("description"),
                     "away": g("away", "n"), "away_score": g("away", "s"),
                     "home": g("home", "n"), "home_score": g("home", "s")})
    print(f"{len(rows)} Division I games on {date}")
    if team:
        rows = [r for r in rows if team.lower() in f"{r['away']} {r['home']}".lower()]
        print(f"{len(rows)} involving '{team}'")
    for r in rows:
        print(f"{r['game_id']}  {r['date']}  {r['away']} {r['away_score']} @ {r['home']} {r['home_score']}  [{r['status']}]")

_SUMMARY = {}
def summary(game_id):
    if game_id not in _SUMMARY:
        _SUMMARY[game_id] = espn_json(f"{ESPN}/summary?event={game_id}")
    return _SUMMARY[game_id]

def find_athlete_id(game_id, name):
    # Look the player up in the game's box score to get his ESPN athlete id.
    for team in summary(game_id).get("boxscore", {}).get("players", []):
        for grp in team.get("statistics", []):
            for a in grp.get("athletes", []):
                ath = a.get("athlete", {})
                if name.lower() in (ath.get("displayName") or "").lower():
                    return str(ath.get("id"))
    return None

def fetch_summary_pbp(game_id):
    # Fallback: read plays straight from ESPN's game summary and shape them like the season data.
    data = summary(game_id)
    rows = []
    for p in data.get("plays", []):
        co = p.get("coordinate") or {}
        parts = p.get("participants") or []
        rows.append({
            "sequence_number": str(p.get("sequenceNumber", "")),
            "text": p.get("text") or "",
            "type_text": (p.get("type") or {}).get("text") or "",
            "shooting_play": bool(p.get("shootingPlay")),
            "scoring_play": bool(p.get("scoringPlay")),
            "period_number": (p.get("period") or {}).get("number"),
            "clock_display_value": (p.get("clock") or {}).get("displayValue"),
            "athlete_id_1": str(((parts[0] if parts else {}).get("athlete") or {}).get("id") or ""),
            "coordinate_x_raw": float(co["x"]) if co.get("x") is not None else -214748340.0,
            "coordinate_y_raw": float(co["y"]) if co.get("y") is not None else -214748340.0,
        })
    return pl.DataFrame(rows)

LIVE_ATHLETE_ID = None
if SOURCE == "live":
    if GAME_ID is None:
        list_live_games(LIVE_DATE, LIVE_TEAM)
        raise SystemExit("Copy the game id into GAME_ID and rerun.")
    try:
        pbp = to_polars(getattr(SDV, f"espn_{MOD}_pbp")(game_id=GAME_ID))
        if pbp.height == 0 or not any(c in pbp.columns for c in ("coordinate_x_raw", "coordinate_x")):
            raise ValueError("no plays or no shot coordinates")
    except Exception as e:
        print(f"sportsdataverse live pbp unavailable ({e}); reading ESPN's game summary directly")
        pbp = fetch_summary_pbp(GAME_ID)
    pbp = pbp.with_columns(pl.lit(GAME_ID).alias("game_id"))
    print("live plays loaded:", pbp.height)
    LIVE_ATHLETE_ID = find_athlete_id(GAME_ID, PLAYER)
    print(f"box-score athlete id for {PLAYER}:", LIVE_ATHLETE_ID)
    for c, dflt in (("text", ""), ("type_text", ""), ("shooting_play", False), ("scoring_play", False)):
        if c not in pbp.columns:
            pbp = pbp.with_columns(pl.lit(dflt).alias(c))
    for c in ("coordinate_x_raw", "coordinate_y_raw"):
        if c not in pbp.columns and c.replace("_raw", "") not in pbp.columns:
            pbp = pbp.with_columns(pl.lit(-214748340.0).alias(c))
else:
    pbp = getattr(SDV, f"load_{MOD}_pbp")(seasons=[SEASON])
    for c, dflt in (("text", ""), ("type_text", ""), ("shooting_play", False), ("scoring_play", False)):
        if c not in pbp.columns:
            pbp = pbp.with_columns(pl.lit(dflt).alias(c))
cols = pbp.columns
print("pbp rows:", pbp.height, "| games:", pbp["game_id"].n_unique())

# --- 1. The player's OWN attempts: text must START with "<name> made/missed".
# (Matching the name anywhere also catches assists and blocks.)
txt = pl.col("text").fill_null("").str.replace_all(r"\s+", " ").str.strip_chars()
low = txt.str.to_lowercase()
pname = PLAYER.lower()
typ = pl.col("type_text").fill_null("").str.to_lowercase()
mine = pbp.filter(low.str.contains(pname + " made ", literal=True) | low.str.contains(pname + " missed ", literal=True)
                  )
mine = dedupe(mine)          # only drops fully identical rows
is_ft = low.str.contains("free throw") | typ.str.contains("free throw")
text_made = low.str.contains(pname + " made ", literal=True)

# Text formats vary across the season, so also find his plays by ESPN athlete ID (the shooter).
ath_id = None
if LIVE_ATHLETE_ID:
    ath_id = str(LIVE_ATHLETE_ID)
elif "athlete_id_1" in cols and mine.height:
    ath_id = str(mine["athlete_id_1"].drop_nulls().mode()[0])
if ath_id is not None:
    print("athlete_id used:", ath_id)
if ath_id is not None:
    by_id = pbp.filter((pl.col("athlete_id_1").cast(pl.Utf8) == ath_id) & (pl.col("shooting_play") == True))  # noqa: E712
    src = dedupe(pl.concat([mine, by_id]))
    scored = (pl.col("scoring_play") == True) if "scoring_play" in cols else pl.lit(False)  # noqa: E712
    made_expr = text_made | scored
else:
    src, made_expr = mine, text_made

fga = src.filter(~is_ft).with_columns(
    made_expr.alias("made"),
    (low.str.contains("three") | typ.str.contains("three")).alias("is3"))
ft = (src.filter(is_ft & made_expr).group_by("game_id").agg(pl.len().alias("FTM")))
loose = pbp.filter(low.str.contains(pname)).select("game_id").n_unique()
print(f"games where '{PLAYER}' appears anywhere in the play text: {loose}")
print(f"{PLAYER}: {fga.height} FGA, {fga['made'].sum()} FGM, {fga['game_id'].n_unique()} games")
if fga.height == 0:
    last = PLAYER.split()[-1].lower()
    show = [c for c in ("sequence_number", "text", "type_text", "shooting_play", "scoring_play",
                        "athlete_id_1", "coordinate_x_raw", "coordinate_y_raw") if c in cols]
    print(f"\nPlays whose text mentions '{last}':")
    print(pbp.filter(low.str.contains(last, literal=True)).select(show).head(25))
    raise SystemExit("No attempts found. Send me the plays printed above.")

# --- 2. Coordinates: prefer the *_raw columns; ignore ESPN's huge negative 'no location' sentinel
XC = "coordinate_x_raw" if "coordinate_x_raw" in cols else "coordinate_x"
YC = "coordinate_y_raw" if "coordinate_y_raw" in cols else "coordinate_y"
if SOURCE == "live":
    OX, OY = 0.0, 5.25   # same conversion the season data auto-detected (verified against ESPN's 2D chart)
    print(f"live data: using {XC}/{YC}, offsets x+{OX}, y+{OY}")
else:
    allc = (pbp.filter(pl.col("shooting_play") == True)  # noqa: E712
            .select(pl.col(XC).alias("x"), pl.col(YC).alias("y"))
            .filter((pl.col("x") > -1000) & (pl.col("y") > -1000)))
    xmin, xmax, ymin, ymax = allc["x"].min(), allc["x"].max(), allc["y"].min(), allc["y"].max()
    OX = 25.0 if xmin < -3 else 0.0                       # x centered on hoop -> shift to 0..50
    OY = 47.0 if ymin < -30 else (5.25 if ymin < -2 else 0.0)  # y centered on court / on hoop -> 0..94
    print(f"using {XC}/{YC}: x {xmin:.1f}..{xmax:.1f}, y {ymin:.1f}..{ymax:.1f} -> offsets x+{OX}, y+{OY}")


def court(x, y):
    x, y = x + OX, y + OY
    if y > 47:                      # fold far basket onto one half court
        x, y = 50 - x, 94 - y
    return x, y

# --- 3. Game table (counts EVERY attempt, even ones with no location)
info = [c for c in ("game_date", "home_team_name", "away_team_name") if c in cols]
fga = fga.with_columns(((pl.col(XC) > -1000) & (pl.col(YC) > -1000)).fill_null(False).alias("has"))
table = (fga.group_by("game_id")
         .agg([pl.len().alias("FGA"), pl.col("made").sum().alias("FGM"),
               (pl.col("made") & pl.col("is3")).sum().alias("3PM"),
               pl.col("has").sum().alias("with_location")]
              + [pl.col(c).first() for c in info])
         .join(ft, on="game_id", how="left")
         .with_columns(pl.col("FTM").fill_null(0))
         .with_columns((2 * (pl.col("FGM") - pl.col("3PM")) + 3 * pl.col("3PM") + pl.col("FTM")).alias("PTS_est"))
         .select(["game_id"] + info + ["FGM", "FGA", "3PM", "FTM", "PTS_est", "with_location"])
         .sort(info[0] if info else "game_id"))
table.write_csv("games_table.csv")

if DEBUG_GAME is not None:   # every play mentioning the player in one game, to see what's being counted
    dbg = (pbp.filter((pl.col("game_id") == DEBUG_GAME) & low.str.contains(pname))
           .select([c for c in ("sequence_number", "period_number", "clock_display_value", "text",
                                "type_text", "shooting_play", "scoring_play", XC, YC) if c in cols]))
    print(dbg)
    raise SystemExit


def show_table(df, page=15):
    """Plain-text table, paged so a short terminal window can't hide rows."""
    rows = df.rows(named=True)
    names = df.columns
    w = {c: max(len(c), *(len(str(r[c])) for r in rows)) for c in names}
    header = "  ".join(c.ljust(w[c]) for c in names)
    print(header)
    print("-" * len(header))
    for i, r in enumerate(rows, 1):
        print("  ".join(str(r[c]).ljust(w[c]) for c in names))
        if i % page == 0 and i < len(rows):
            input(f"-- {i} of {len(rows)} shown, press Enter for more --")

if GAME_ID is None:
    print(f"\n{table.height} games with at least one FGA (also saved to games_table.csv)\n")
    show_table(table)
    raise SystemExit("Copy a game_id into GAME_ID and rerun.")

shots = fga.filter(pl.col("game_id") == GAME_ID)
if shots.height == 0:
    raise SystemExit(f"No attempts for {PLAYER} in game {GAME_ID}. Set GAME_ID = None to list games.")
fts = src.filter(is_ft & (pl.col("game_id") == GAME_ID)).with_columns(made_expr.alias("made"))

def sort_key(r):
    secs = r.get("start_game_seconds_remaining")
    try:
        seq = float(r.get("sequence_number"))
    except (TypeError, ValueError):
        seq = 0.0
    return (-secs if secs is not None else 0, seq)

events = sorted([("fg", r) for r in shots.to_dicts()] + [("ft", r) for r in fts.to_dicts()],
                key=lambda e: sort_key(e[1]))

out, ftm, fta = [], 0, 0
for kind, r in events:
    if kind == "ft":                 # free throws count toward PTS / TS% after the shot before them
        fta += 1
        ftm += int(bool(r["made"]))
        if out:
            out[-1]["ftm"], out[-1]["fta"] = ftm, fta
        continue
    t = (r["text"] or "") + " " + (r["type_text"] or "")
    d = {"made": bool(r["made"]), "has": bool(r["has"]),
         "pts": 3 if "three" in t.lower() else 2,
         "label": re.sub(r"\s+(Assisted|Blocked) by.*$", "", (r["text"] or "").strip()),
         "clock": f'{period_label(r.get("period_number"))} {r.get("clock_display_value", "") or ""}'.strip(),
         "ftm": ftm, "fta": fta}
    if d["has"]:
        d["x"], d["y"] = court(float(r[XC]), float(r[YC]))
    else:
        d["x"] = d["y"] = 0
    out.append(d)

def box_check(game_id, athlete_id, out):
    fgm, fga_n = sum(d["made"] for d in out), len(out)
    ftm_t, fta_t = (out[-1]["ftm"], out[-1]["fta"]) if out else (0, 0)
    pts = sum(d["pts"] for d in out if d["made"]) + ftm_t
    print(f"chart totals : PTS {pts} | FG {fgm}-{fga_n} | FT {ftm_t}-{fta_t}")
    if not athlete_id:
        return
    try:
        for team in summary(game_id).get("boxscore", {}).get("players", []):
            for grp in team.get("statistics", []):
                labels = grp.get("labels") or grp.get("names") or []
                for a in grp.get("athletes", []):
                    if str((a.get("athlete") or {}).get("id")) == str(athlete_id):
                        st = dict(zip(labels, a.get("stats", [])))
                        espn = (st.get("PTS"), st.get("FG"), st.get("FT"))
                        print(f"ESPN box score: PTS {espn[0]} | FG {espn[1]} | FT {espn[2]}")
                        ours = (str(pts), f"{fgm}-{fga_n}", f"{ftm_t}-{fta_t}")
                        if tuple(map(str, espn)) != ours:
                            print("  !! MISMATCH with the box score. Set DEBUG_GAME to this game_id and send me the output.")
                        else:
                            print("  matches the box score")
                        return
        print("(player not found in the box score - check skipped)")
    except Exception as e:
        print(f"(box-score check skipped: {e})")

box_check(GAME_ID, ath_id, out)

IMG = HEADSHOT_URL or (f"https://a.espncdn.com/i/headshots/{SLUG}/players/full/{ath_id}.png" if ath_id else "")

HTML = r"""<!doctype html><html><head><meta charset="utf-8"><title>Shot Chart</title>
<link href="https://fonts.googleapis.com/css2?family=Delta+Gothic+One&display=swap" rel="stylesheet">
<style>
html,body{margin:0;height:100%;background:#0b2240;color:#fff;font-family:system-ui,sans-serif;overflow:hidden}
#card{z-index:2;position:absolute;top:2vh;right:1.5vw;width:16em;font-size:clamp(11px,2vh,18px);
 font-family:'Delta Gothic One','Arial Black',Impact,sans-serif;background:#fff;color:#111;box-shadow:0 .4em 1.2em rgba(0,0,0,.6)}
#hd{position:relative;height:13em;background:#0b2240;display:flex;align-items:flex-end;justify-content:center;overflow:hidden}
#nm{position:absolute;top:.35em;left:0;right:0;text-align:center;font-size:1.55em;white-space:nowrap;letter-spacing:.02em;
 color:#fff;text-shadow:0 .08em .25em rgba(0,0,0,.9);z-index:1}
#ph{height:10.6em;max-width:100%;object-fit:contain}
#sil{display:none;height:9.5em}
#st{padding:.45em 0 .3em;text-align:center;font-size:1.5em;line-height:1.25}
#st span{margin-left:.3em}
#leg{display:flex;justify-content:space-around;align-items:center;padding:.65em .4em;border-top:.15em solid #222;font-size:1em}
.dot{display:inline-block;width:1em;height:1em;border-radius:50%;margin-right:.4em;vertical-align:-.15em;border:.1em solid #222}
#noloc{font:.7em system-ui,sans-serif;text-align:center;color:#555;padding:0 .5em .6em}#noloc:empty{display:none}
body.export #ctl{display:none}
#ctl{z-index:2;position:absolute;bottom:16px;left:16px}
button{padding:8px 14px;font-size:14px;margin-right:8px}
#cap{z-index:2;position:absolute;bottom:16px;left:50%;transform:translateX(-50%);font-size:14px;opacity:.9;max-width:50%;text-align:center}
</style></head><body>
<div id="card"><div id="hd"><div id="nm">__PLAYER__</div>
<img id="ph" src="__IMG__" alt="" referrerpolicy="no-referrer">
<svg id="sil" viewBox="0 0 100 100"><circle cx="50" cy="36" r="18" fill="#2b4a78"/><path d="M12 100c0-26 17-40 38-40s38 14 38 40z" fill="#2b4a78"/></svg></div>
<div id="st"><div>PTS <span id="pts">0</span></div><div>FG <span id="fg">0-0</span></div>
<div>FG% <span id="pct">0%</span></div><div>FT <span id="ft">0-0</span></div><div>TS% <span id="ts">0%</span></div></div>
<div id="leg"><span><i class="dot" style="background:#17e517"></i>MADE</span><span><i class="dot" style="background:#ff1a1a"></i>MISSED</span></div>
<div id="noloc"></div></div>
<div id="ctl"><button id="play">&#9654; Replay</button><label>Speed <input id="spd" type="range" min="0.5" max="4" step="0.5" value="1"></label></div>
<div id="cap"></div>
<script src="https://cdnjs.cloudflare.com/ajax/libs/three.js/r128/three.min.js"></script>
<script>
const SHOTS=__DATA__;
const S=20, W=50, L=47, HX=25, HY=5.25;
const scene=new THREE.Scene(); scene.background=new THREE.Color(0x0b2240);
const cam=new THREE.PerspectiveCamera(55,innerWidth/innerHeight,.1,500);
const ren=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true}); ren.setSize(innerWidth,innerHeight); document.body.appendChild(ren.domElement); Object.assign(ren.domElement.style,{position:'absolute',top:0,left:0,zIndex:0,display:'block'});
scene.add(new THREE.AmbientLight(0xffffff,1));

// court texture (canvas x = court x, canvas y = distance from baseline, in feet*S)
const cv=document.createElement('canvas'); cv.width=W*S; cv.height=L*S; const g=cv.getContext('2d');
g.fillStyle='#d9b27c'; g.fillRect(0,0,cv.width,cv.height);
g.fillStyle='#facd40'; g.fillRect((HX-8)*S,0,16*S,19*S);
g.strokeStyle='#fff'; g.lineWidth=3;
const arc=(x,y,r,a,b)=>{g.beginPath();g.arc(x*S,y*S,r*S,a,b);g.stroke()};
g.strokeRect(0,0,W*S,L*S); g.strokeRect((HX-8)*S,0,16*S,19*S);
arc(HX,19,6,0,Math.PI*2); arc(HX,HY,4,0,Math.PI); arc(HX,L,6,Math.PI,0);
const r3=22.15, dx=21.75, cy3=HY+Math.sqrt(r3*r3-dx*dx);
g.beginPath(); g.moveTo((HX-dx)*S,0); g.lineTo((HX-dx)*S,cy3*S);
g.arc(HX*S,HY*S,r3*S,Math.PI-Math.acos(dx/r3),Math.acos(dx/r3),true); g.lineTo((HX+dx)*S,0); g.stroke();
g.beginPath(); g.arc(HX*S,HY*S,.75*S,0,7); g.strokeStyle='#ff7a00'; g.stroke();
const tex=new THREE.CanvasTexture(cv); tex.minFilter=THREE.LinearFilter; tex.generateMipmaps=false;
const court=new THREE.Mesh(new THREE.PlaneGeometry(W,L),new THREE.MeshBasicMaterial({map:tex}));
court.rotation.x=-Math.PI/2; court.position.set(0,0,L/2); scene.add(court);

// hoop + backboard
const hoop=new THREE.Vector3(0,10,HY);
const rim=new THREE.Mesh(new THREE.TorusGeometry(.75,.08,8,24),new THREE.MeshBasicMaterial({color:0xff7a00}));
rim.rotation.x=Math.PI/2; rim.position.copy(hoop); scene.add(rim);
const bb=new THREE.Mesh(new THREE.BoxGeometry(6,3.5,.2),new THREE.MeshBasicMaterial({color:0xffffff,transparent:true,opacity:.6}));
bb.position.set(0,11,HY-1.2); scene.add(bb);
const post=new THREE.Mesh(new THREE.CylinderGeometry(.2,.2,11,8),new THREE.MeshBasicMaterial({color:0x888888}));
post.position.set(0,5.5,-2); scene.add(post);
// arm joining the pole to the back of the backboard
const arm=new THREE.Mesh(new THREE.BoxGeometry(.5,.5,5.95),new THREE.MeshBasicMaterial({color:0x888888}));
arm.position.set(0,10.5,.975); scene.add(arm);
// net hanging from the rim
const net=new THREE.Mesh(new THREE.CylinderGeometry(.75,.45,1.5,16,4,true),new THREE.MeshBasicMaterial({color:0xffffff,wireframe:true}));
net.position.set(0,hoop.y-.75,HY); scene.add(net);
// dashed vertical border lines on the four court corners
const dashG=new THREE.BoxGeometry(.18,1,.18), dashM=new THREE.MeshBasicMaterial({color:0xffffff});
[[-W/2,0],[W/2,0],[-W/2,L],[W/2,L]].forEach(([x,z])=>{
  for(let y=.2;y<22;y+=1.8){const d=new THREE.Mesh(dashG,dashM);d.position.set(x,y+.5,z);scene.add(d)}
});

const RAD=8, TUBE=48;
const items=SHOTS.map((s,i)=>{
  if(!s.has) return {s,tube:null,ring:null,count:0};
  const col=s.made?0x2ecc40:0xff4136;
  const p=new THREE.Vector3(s.x-HX,.1,s.y);
  const end=hoop.clone(); if(!s.made){end.x+=(Math.random()-.5)*2.2;end.z+=(Math.random()-.5)*2.2;}
  const d=p.distanceTo(end), mid=p.clone().lerp(end,.5); mid.y=Math.max(12,d*.55+6);
  const geo=new THREE.TubeGeometry(new THREE.QuadraticBezierCurve3(p,mid,end),TUBE,.18,RAD,false);
  const mat=new THREE.MeshBasicMaterial({color:col,transparent:true,opacity:s.made?1:.55});
  const tube=new THREE.Mesh(geo,mat); scene.add(tube);
  let ring;
  if(s.made){
    ring=new THREE.Mesh(new THREE.RingGeometry(.9,1.3,32),new THREE.MeshBasicMaterial({color:col,side:THREE.DoubleSide}));
    ring.rotation.x=-Math.PI/2;
  } else {
    ring=new THREE.Group();
    [Math.PI/4,-Math.PI/4].forEach(a=>{const b=new THREE.Mesh(new THREE.BoxGeometry(3,.08,.5),new THREE.MeshBasicMaterial({color:col}));b.rotation.y=a;ring.add(b)});
  }
  ring.position.set(p.x,.15,p.z); scene.add(ring);
  return {s,tube,ring,count:geo.index.count};
});
const show=(it,f)=>{if(!it.tube)return;it.tube.geometry.setDrawRange(0,Math.floor(it.count*f/6)*6);it.tube.visible=f>0;it.ring.visible=f>0};

const DUR=__DUR__;
const prog=tt=>Math.min(items.length,tt/DUR+1e-6);   // epsilon: 14*1.3/1.3 is 13.999999999999998 in floating point let t=0, playing=false;
function reset(){ items.forEach(i=>show(i,0)); t=0; playing=true; ui(0); }
function ui(n){
  const m=items.slice(0,n).filter(i=>i.s.made), l=n?items[n-1].s:null;
  const fta=l?(l.fta||0):0, pts=m.reduce((a,b)=>a+b.s.pts,0)+(l?(l.ftm||0):0);
  const pc=v=>Math.round(100*v)+'%', den=2*(n+.44*fta), set=(id,v)=>document.getElementById(id).textContent=v;
  set('pts',pts); set('fg',m.length+'-'+n); set('ft',(l?(l.ftm||0):0)+'-'+fta);
  set('pct',n?pc(m.length/n):'0%'); set('ts',den?pc(pts/den):'0%');
  const pv=n>1?items[n-2].s:{ftm:0,fta:0}, dA=l?fta-(pv.fta||0):0, dM=l?(l.ftm||0)-(pv.ftm||0):0;
  set('cap',l?(l.clock+' \u2014 '+l.label+(l.has?'':' (no location data)')+(dA>0?'   |   then free throws: '+dM+'/'+dA:'')):'');
}
document.getElementById('play').onclick=reset;

// Viewer sweeps along the 3PT line, corner to corner, finishing exactly when the last shot lands
const A3=Math.atan2(21.75,4.18);                 // angle of the 3PT corners as seen from the hoop (~79 deg)
const CAM_R=50, CAM_H=27, LOOK=new THREE.Vector3(0,4,18), DIR=1;  // DIR=-1 starts from the other corner
function place(){
  const total=items.length*DUR, u=total?Math.min(1,t/total):1;
  const th=DIR*(-A3+2*A3*u);
  cam.position.set(CAM_R*Math.sin(th),CAM_H,HY+CAM_R*Math.cos(th)); cam.lookAt(LOOK);
}
// render the 3D scene in the area left of the stats card so the card never covers the court
function fit(){
  const Wd=innerWidth,Ht=innerHeight,d=Wd>=800?Math.round(document.getElementById('card').offsetWidth+Wd*.03):0;
  cam.aspect=(Wd+d)/Ht; cam.setViewOffset(Wd+d,Ht,d,0,Wd,Ht); cam.updateProjectionMatrix(); ren.setSize(Wd,Ht);
}
function fitName(){const n=document.getElementById('nm');let f=1.55;n.style.fontSize=f+'em';
  while(n.scrollWidth>n.clientWidth-8&&f>.8){f-=.05;n.style.fontSize=f+'em'}}
const ph=document.getElementById('ph'), sil=document.getElementById('sil');
const noImg=()=>{ph.style.display='none';sil.style.display='block'};
ph.onerror=noImg; if(!ph.getAttribute('src'))noImg();
addEventListener('resize',fit); fit(); fitName(); document.fonts&&document.fonts.ready.then(()=>{fitName();fit()});

let last=performance.now();
function loop(now){
  const dt=Math.max(0,(now-last)/1000); last=now;
  if(playing){
    t+=dt*document.getElementById('spd').value;
    const k=prog(t); items.forEach((it,i)=>show(it,Math.min(1,Math.max(0,k-i))));
    ui(Math.min(items.length,Math.floor(k)));
    if(k>=items.length){playing=false;ui(items.length)}
  }
  place(); ren.render(scene,cam); requestAnimationFrame(loop);
}
const nl=SHOTS.filter(s=>!s.has).length; if(nl)document.getElementById('noloc').textContent=nl+' shot(s) have no location data (counted, not drawn)';
// export mode (?export): the Python script drives time frame-by-frame instead of the live clock
const EXPORT=/[?&]export/.test(location.search); if(EXPORT)document.body.classList.add('export');
window.renderAt=tt=>{playing=false;t=tt;const k=prog(t);
  items.forEach((it,i)=>show(it,Math.min(1,Math.max(0,k-i))));
  ui(Math.min(items.length,Math.floor(k)));place();ren.render(scene,cam)};
if(EXPORT)renderAt(0); else reset();
requestAnimationFrame(loop);
</script></body></html>"""

html = HTML.replace("__DATA__", json.dumps(out)).replace("__DUR__", str(SHOT_SECONDS)).replace("__PLAYER__", PLAYER).replace("__IMG__", IMG)
open(OUT, "w", encoding="utf-8").write(html)
made = sum(d["made"] for d in out)
print(f"{made}-{len(out)} FG, {sum(d['has'] for d in out)} drawn -> {OUT}")

def export_gif(html_path, n_shots, gif_path):
    from playwright.sync_api import sync_playwright
    from PIL import Image

    step = max(20, round(1000 / GIF_FPS / 10) * 10)      # ms per frame (GIF delay unit is 10 ms)
    dt = step / 1000
    total = n_shots * SHOT_SECONDS                        # whole animation at the default 1x speed
    times = [i * dt for i in range(int(total / dt))] + [total]
    print(f"rendering {len(times)} frames ({total:.1f}s of animation) at {GIF_WIDTH}x{GIF_HEIGHT} ...")

    def grab(page, tt):
        page.evaluate("tt => window.renderAt(tt)", tt)
        return Image.open(io.BytesIO(page.screenshot(type="png"))).convert("RGB")

    with sync_playwright() as p:
        browser = p.chromium.launch(args=["--use-gl=angle", "--use-angle=swiftshader",
                                          "--enable-unsafe-swiftshader", "--ignore-gpu-blocklist"])
        page = browser.new_page(viewport={"width": GIF_WIDTH, "height": GIF_HEIGHT})
        page.goto(Path(html_path).resolve().as_uri() + "?export=1")
        page.wait_for_function("typeof window.renderAt === 'function'", timeout=60000)
        try:   # wait for the web font and the player photo
            page.wait_for_function("(()=>{const i=document.getElementById('ph');"
                                   "return document.fonts.status==='loaded'&&(!i||i.style.display==='none'||i.complete)})()",
                                   timeout=20000)
        except Exception:
            print("warning: font/photo may not have finished loading")
        page.evaluate("fitName(); fit();")
        page.wait_for_timeout(400)

        last = grab(page, total)                          # final frame has every colour -> shared palette
        quant = getattr(Image, "Quantize", Image)
        pal = last.quantize(colors=256, method=getattr(quant, "MEDIANCUT", 0))
        frames = []
        for i, tt in enumerate(times):
            im = last if tt == total else grab(page, tt)
            frames.append(im.quantize(palette=pal, dither=0))
            if i % 25 == 0:
                print(f"  frame {i + 1}/{len(times)}")
        browser.close()

    durations = [step] * (len(frames) - 1) + [2500]       # hold the finished chart before looping
    frames[0].save(gif_path, save_all=True, append_images=frames[1:], duration=durations,
                   loop=0, optimize=True, disposal=1)
    print(f"saved {gif_path} ({Path(gif_path).stat().st_size / 1e6:.1f} MB)")


def install_browser():
    import subprocess, sys
    print("Downloading Chromium for Playwright (one-time, ~150 MB) ...")
    subprocess.run([sys.executable, "-m", "playwright", "install", "chromium"], check=True)

if EXPORT_GIF:
    gif_path = f"{PLAYER.replace(' ', '_')}_{GAME_ID}.gif"
    try:
        try:
            export_gif(OUT, len(out), gif_path)
        except Exception as e:
            if "Executable doesn't exist" not in str(e):
                raise
            install_browser()                      # browser missing -> download it, then retry once
            export_gif(OUT, len(out), gif_path)
        webbrowser.open(Path(gif_path).resolve().as_uri())
    except ImportError:
        print("\nGIF export needs two packages. Run:\n  pip install playwright pillow")
    except Exception as e:
        print(f"\nGIF export failed: {e}\n(the interactive page was still saved as {OUT})")
else:
    webbrowser.open(OUT)