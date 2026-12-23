# Toledo OL vs MAC

A scatterplot comparing Toledo's offensive linemen to every other offensive lineman in the MAC, using snaps played and pressures allowed.

## The Plot

- **X-axis:** Snaps
- **Y-axis:** Pressures allowed (Linemen near the top right played a lot and gave up few pressures)
- **Toledo linemen:** Blue circles, each labeled with the player's name
- **Rest of the MAC:** Gray circles in the background, unlabeled

## Files

| File | Description |
|------|-------------|
| `Toledo OL vs MAC.R` | R script that reads the data and builds the plot |
| `OL_Pressures_and_Snaps.xlsx` | Source data: one row per offensive lineman in the MAC |
| `ol_pressures_scatter.png` | Plot output (created when the script runs) |

## Data

**Source**: [https://www.profootballnetwork.com](https://www.profootballnetwork.com/cfb-hq/impact-rankings/offensive-line) (PFN), exported into an excel worksheet
- NOTE: The data contained within the excel file is not the latest data, it is simply used as an example for this project. The latest data can be found on the PFN website

The spreadsheet has one row per lineman. The script uses these columns:

| Column | Meaning |
|--------|---------|
| `Team` | School the lineman plays for |
| `Player` | Lineman's name |
| `Snaps` | Offensive snaps played |
| `PRS ALLOW` | Pressures allowed (renamed to `Pressures` in the script) |

### Data notes

- The data includes only linemen with roughly 150 or more snaps. The lowest snap count in the sheet is 157.
- Bowling Green has only five linemen listed, and together they account for about 82% of the snaps you would expect from a five-man line. Every other team is at 93% or higher. Some Bowling Green linemen may be missing, so treat their numbers with caution.

## Requirements

- R
- Packages: `readxl`, `dplyr`, `ggplot2`, `ggrepel`

Install them once with:

```r
install.packages(c("readxl", "dplyr", "ggplot2", "ggrepel"))
```

## How to run

1. Put `Toledo OL vs MAC.R` and `OL_Pressures_and_Snaps.xlsx` in the same folder.
2. Set that folder as your R working directory, or edit the path on the `read_excel()` line.
3. Run the script. The plot appears in your plot window and is saved as `ol_pressures_scatter.png` (10 x 7 inches, 300 dpi, white background).

## Customization

- **Highlight a different team:** change `"Toledo"` in the `Group` and `highlight` lines, and update the title and subtitle.
- **Colors:** edit the `team_colors` vector. Toledo uses `#15397F`.
- **Y-axis ticks:** edit `scale_y_reverse(breaks = seq(0, 30, 5))`. The highest value in the data is 31, so the axis extends slightly past 30.
- **Normal orientation:** remove the `scale_y_reverse()` line to put 0 at the bottom.

## Credits
https://www.profootballnetwork.com (PFN)
