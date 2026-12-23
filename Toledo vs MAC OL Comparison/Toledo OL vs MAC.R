# MAC Offensive Line: Snaps vs. Pressures Allowed
# Highlights Toledo against the rest of the conference

# install.packages(c("readxl", "dplyr", "ggplot2", "ggrepel"))  # run once if needed
library(readxl)
library(dplyr)
library(ggplot2)
library(ggrepel)

# ---- Load data ---------------------------------------------------------------
# Update the path depending on location of the file on your system
ol <- read_excel("OL_Pressures_and_Snaps.xlsx") %>%
  rename(Pressures = `PRS ALLOW`)

# ---- Group teams for highlighting -------------------------------------------
ol <- ol %>%
  mutate(
    Group = if_else(Team == "Toledo", "Toledo", "Rest of MAC"),
    Group = factor(Group, levels = c("Rest of MAC", "Toledo"))
  )

highlight <- filter(ol, Group == "Toledo")

team_colors <- c(
  "Rest of MAC" = "grey75",
  "Toledo"      = "#15397F"  # Toledo blue
)

# ---- Plot --------------------------------------------------------------------
p <- ggplot(ol, aes(x = Snaps, y = Pressures)) +
  # Rest of the conference sits in the background
  geom_point(data = filter(ol, Group == "Rest of MAC"),
             aes(color = Group), size = 2.5, alpha = 0.6) +
  # Toledo on top
  geom_point(data = highlight,
             aes(color = Group), size = 3.8, alpha = 0.95) +
  # Label only the Toledo linemen
  geom_text_repel(data = highlight,
                  aes(label = Player, color = Group),
                  size = 3.3, max.overlaps = Inf,
                  box.padding = 0.4, point.padding = 0.3,
                  segment.color = "grey60", show.legend = FALSE) +
  scale_color_manual(values = team_colors, name = NULL) +
  # Reversed y-axis: 0 pressures at the top, most pressures at the bottom
  scale_y_reverse(breaks = seq(0, 30, 5)) +
  labs(
    title    = "Pressures Allowed vs. Snaps",
    subtitle = "Every MAC offensive lineman; Toledo highlighted",
    x        = "Snaps",
    y        = "Pressures Allowed",
    caption  = "Source: Pro Football Network"
  ) +
  theme_minimal(base_size = 13) +
  theme(
    plot.title      = element_text(face = "bold"),
    plot.subtitle   = element_text(color = "grey30"),
    legend.position = "top",
    panel.grid.minor = element_blank()
  )

print(p)

# ---- Save --------------------------------------------------------------------
ggsave("ol_pressures_scatter.png", p, width = 10, height = 7, dpi = 300, bg = "white")
