# Toledo 100 Yard Rushers Analysis

Generates a table that contains every season since 2004, that has every occurrence in which two separate Toledo running backs rushed for 100 or more yards in the same game.

The analysis can be found within, 'Toledo 100 Yard Rushers Analysis.R"

## What it produces

| Output | Description |
|---|---|
| `results` | **Dataframe** that contains all of the times in the dataset in which two individual rushers eclipsed over 100 yards in a single game.
| `top_games` | **Dataframe** that sums up the total yards from every game in which two individual runners eclipsed over 100 yards in a single game.

## Data
- **Source:** [collegefootballdata.com](https://collegefootballdata.com) (CFBD), accessed through the [`cfbfastR`](https://github.com/sportsdataverse/cfbfastR) R package.

## Requirements

- R
- R packages:

```r
install.packages(c("cfbfastR", "dplyr"))
```

## Usage
1. Open `Toledo 100 Yard Rushers Analysis.R` in R or R Studio.
2. Change `team_id` to a different number for a different team or run as is to get results for Toledo.
3. Run the script. It will generate three different dataframes, two of which were highlighted in the output section.

## Credits

- Data: [CollegeFootballData.com](https://collegefootballdata.com)
- R wrapper: [cfbfastR](https://github.com/sportsdataverse/cfbfastR) (SportsDataverse)
