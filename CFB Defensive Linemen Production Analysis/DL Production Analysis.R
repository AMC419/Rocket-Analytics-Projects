# Defensive line production, 2026 season to date
# X = QB hurries, Y = sacks (both summed over each team's defensive linemen)

# ---- 1. Packages ------------------------------------------------------------
# install.packages(c("cfbfastR", "tidyverse", "ggimage", "ggrepel"))
library(cfbfastR)
library(ggimage)    # draws images (team logos) as plot points
library(ggrepel)    # non-overlapping text labels
library(tidyverse)

# ---- 2. API key -------------------------------------------------------------
# Free key: https://collegefootballdata.com/key
# Best practice: put CFBD_API_KEY=yourkey in your ~/.Renviron, then restart R.
# Or, for this session only:
# Sys.setenv(CFBD_API_KEY = "paste-your-key-here")

season <- 2026

# ---- 3. Pull data -----------------------------------------------------------
# Wide format: one row per player, with columns like defensive_sacks and
# defensive_qb_hur, plus a position column
def_stats <- cfbd_stats_season_player(year = season, category = "defensive")

# FBS teams only (the stats data also includes FCS schools)
teams <- cfbd_team_info(only_fbs = TRUE)
def_stats <- def_stats |> filter(team %in% teams$school)

# Check position labels once: count(def_stats, position, sort = TRUE)

# ---- 4. Clean and combine ---------------------------------------------------
dl_positions <- c("DL", "DE", "DT", "NT", "EDGE")

dl_team <- def_stats |>
  filter(position %in% dl_positions) |>
  group_by(team) |>
  summarise(
    sacks   = sum(as.numeric(defensive_sacks),  na.rm = TRUE),
    hurries = sum(as.numeric(defensive_qb_hur), na.rm = TRUE),
    .groups = "drop"
  )

# ---- 4b. Attach team logos --------------------------------------------------

# Newer cfbfastR versions return a list-column `logos`; older ones return `logo`
if ("logos" %in% names(teams)) {
  teams <- teams |> mutate(logo = map_chr(logos, \(x) x[[1]]))
}

dl_team <- dl_team |>
  left_join(select(teams, team = school, logo), by = "team")

# Teams with no logo match (check these):
# filter(dl_team, is.na(logo))

# ---- 5. Plot ----------------------------------------------------------------
p <- ggplot(dl_team, aes(x = hurries, y = sacks)) +
  # light grey trend line behind the logos, like the example
  geom_smooth(method = "lm", se = FALSE,
              color = "grey92", linewidth = 2.5, fullrange = TRUE) +
  geom_image(aes(image = logo), size = 0.035, asp = 1.5) +
  labs(
    title = "Defensive Line Pressure, 2026 Season to Date",
    x = "QB Hurries (Defensive Linemen)",
    y = "Sacks (Defensive Linemen)",
    caption = "Data: collegefootballdata.com via cfbfastR"
  ) +
  theme_minimal(base_size = 14) +
  theme(
    plot.title   = element_text(face = "bold", color = "grey45",
                                size = 20, hjust = 0.5),
    axis.title   = element_text(face = "bold"),
    panel.grid.minor = element_blank(),
    panel.grid.major = element_line(color = "grey80"),
    plot.background  = element_rect(fill = "white", color = NA),
    plot.caption = element_text(color = "grey50", size = 9)
  )

print(p)

ggsave("dl_sacks_vs_hurries.png", p, width = 12, height = 8, dpi = 300,
       bg = "white")

# =============================================================================
# PLOT 2: Individual defensive linemen
# =============================================================================

# How many players to show. Hundreds of logos + names is unreadable, so we keep
# the top N by sacks + hurries. Raise or lower to taste.
top_n <- 50

dl_players_all <- def_stats |>
  filter(position %in% dl_positions) |>
  transmute(
    player,
    team,
    sacks   = as.numeric(defensive_sacks),
    hurries = as.numeric(defensive_qb_hur)
  ) |>
  mutate(across(c(sacks, hurries), \(x) replace_na(x, 0))) |>
  left_join(select(teams, team = school, logo), by = "team") |>
  mutate(
    # "Andrew Zock" -> "A. Zock"; "Mike Smith Jr." -> "M. Smith Jr."
    label = str_replace(str_squish(player), "^(\\S)\\S*\\s+", "\\1. ")
  )

# Trend line: fit on ALL FBS defensive linemen in the data (not just the top N).
# Note: the data only includes players who recorded at least one defensive stat.
fit <- lm(sacks ~ hurries, data = dl_players_all)
cat("Trend line fit on", nrow(dl_players_all), "FBS linemen\n")
print(summary(fit)$coefficients)

# Then keep only the top N players to display
dl_players <- dl_players_all |>
  slice_max(sacks + hurries, n = top_n, with_ties = FALSE)

# Players shown without a logo (a missing logo draws nothing at all):
# filter(dl_players, is.na(logo))

# Sacks and hurries are whole numbers, so many players share the exact same
# spot. A small random offset spreads them out. Increase jitter_x / jitter_y for
# more separation (points then drift further from their true values).
jitter_x <- 0.5
jitter_y <- 0.4
set.seed(42)
dl_players <- dl_players |>
  mutate(
    x_plot = hurries + runif(n(), -jitter_x, jitter_x),
    y_plot = sacks   + runif(n(), -jitter_y, jitter_y)
  )

p2 <- ggplot(dl_players, aes(x = x_plot, y = y_plot)) +
  # trend line from the regression on all FBS linemen
  geom_abline(intercept = coef(fit)[1], slope = coef(fit)[2],
              color = "grey92", linewidth = 2.5) +
  geom_image(aes(image = logo), size = 0.03, asp = 1.5) +
  # Labels are added AFTER the logos so they are drawn on top of them.
  # bg.color / bg.r add a white outline so names stay readable over logos.
  # direction = "y": labels may only shift up/down, so each name stays right
  # next to its own logo instead of drifting away
  geom_text_repel(aes(label = label),
                  size = 3, fontface = "bold", color = "grey15",
                  bg.color = "white", bg.r = 0.2,
                  direction = "y", hjust = 0, nudge_x = 0.3,
                  box.padding = 0.15, point.padding = 0,
                  force = 0.5, min.segment.length = Inf,
                  max.overlaps = Inf, seed = 1) +
  labs(
    title = paste0("Top ", top_n, " FBS Defensive Linemen: Pass Rush Production (2026)"),
    x = "QB Hurries",
    y = "Sacks",
    caption = "Data: collegefootballdata.com via cfbfastR. Trend line fit on all FBS linemen. Points slightly offset to avoid overlap."
  ) +
  theme_minimal(base_size = 14) +
  theme(
    plot.title   = element_text(face = "bold", color = "grey45",
                                size = 20, hjust = 0.5),
    axis.title   = element_text(face = "bold"),
    panel.grid.minor = element_blank(),
    panel.grid.major = element_line(color = "grey80"),
    plot.background  = element_rect(fill = "white", color = NA),
    plot.caption = element_text(color = "grey50", size = 9)
  )

print(p2)

ggsave("dl_players_sacks_vs_hurries.png", p2, width = 14, height = 9.5, dpi = 300,
       bg = "white")

# ---- Notes ------------------------------------------------------------------
# * If a logo is missing, that team name in the stats didn't match `school` in
#   cfbd_team_info(). Inspect with: filter(dl_team, is.na(logo))
# * Adjust `size` in geom_image() if logos are too big or small; `asp` should
#   roughly match width/height of the plot (12/8 = 1.5) so logos aren't stretched.