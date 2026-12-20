# Rocket-Analytics-Projects
A collection of independent projects that I've worked on for my X account, RocketAnalytics. This account focuses on analyzing statistical trends and analytics to examine player and team performance, as well communicating data-driven insights through visualization. Mainly focuses on Toledo Rockets football, as well as men's and women's basketball.

**Projects**

***CBB 3D Animated Shot Chart***

- Generates a 3D animated shot map in a .GIF or .HTML file for any men's or women's college basketball player. Generates based on historical data (via sportsdataverse), or by extracting shot map data via ESPN's API.
  - Languages: Python, JavaScript, HTML and CSS.
  - Libraries and Tools: polars, sportsdataverse, playwright, pillow, and standard libraries (io, json, math, re, webbrowser and pathlib).
  
***CFB Defensive Linemen Production Analysis***

- Creates a scatterplot that plots QB hurries on the x-axis and sacks on the y-axis to evaluate the production of the top defensive lineman in college football. Data is provided by cfbfastR.
  - Languages: R.
  - Libraries and Tools: cfbfastR, ggimage, ggrepel and tidyverse. 

***Toledo Football Double 100-yard Rushers Analysis***

- A simple file that finds every game in which two Toledo running backs had over 100-yards rushing, and filters it into a new table. Data is provided by cfbfastR.
  - Languages: R.
  - Libraries and Tools: cfbfastR and dpylr.

***Toledo vs Rest of the MAC Offensive Line Comparison***

- Imports an excel file of offensive linemen data (data provided by profootballnetwork), and creates a scatterplot, which compares Toledo offensive linemen's pressures allowed compared to the rest of the MAC.
  - Languages: R.
  - Libraries and Tools: readxl, dplyr, ggplot2 and ggrepel.

***MAC Basketball Rating Distribution Comparison***

- Generates a parallel boxplot chart that examines the difference in rating distributions of MAC men's and women's basketball teams via live data from Kenpom, Bart Torvik, EvanMiya, Haslametrics, Massey, ESPN BPI, ShootyHoops, Talisman Red, and Omni Rankings.
  - Languages: Python.
  - Libraries and Tools: matplotlib, numpy, pandas, playwright, and standard libraries (argpause, os, re, sys, datetime, io).
