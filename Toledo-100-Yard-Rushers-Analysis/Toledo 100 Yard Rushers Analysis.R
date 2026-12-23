install.packages("cfbfastR")
install.packages("dplyr")

library(cfbfastR)
library(dplyr)


# Load all available player box scores
stats <- load_espn_cfb_player_box(seasons = TRUE)

results <- stats |> 
  mutate(rushingYards = as.numeric(rushingYards)) |>
  filter(
    team_id == 2649,
    category == "rushing",
    rushingYards >= 100
  ) |> 
  group_by(season, game_id) |> 
  filter(n_distinct(athlete_name) >= 2) |> 
  ungroup() |> 
  arrange(season, game_id, desc(rushingYards)) |> 
  select(season, game_id, athlete_name, rushingYards)

print(results, n = Inf)

top_games <- results |>
  group_by(season, game_id) |>
  summarise(
    total_rushing_yards = sum(rushingYards, na.rm = TRUE),
    number_of_rushers = n_distinct(athlete_name),
    .groups = "drop"
  ) |>
  arrange(desc(total_rushing_yards))

print(top_games, n = Inf)

