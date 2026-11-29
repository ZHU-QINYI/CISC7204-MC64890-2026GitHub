# CISC7204 — Suggested Exercises 01–10

**Student:** ZHU QINYI
**Student ID:** MC64890
**Course:** CISC7204 (Class C)

Archive of the ten weekly suggested exercises, kept together so the weekly lab work is
browsable in one place. Each folder is self-contained: the notebooks, the datasets they
read, and screenshots of the code and output for every step.

> This repository is a study archive. The graded **Data Science Portfolio** submission is
> made up of the portfolio website and the project repository — see
> [zhu-qinyi.github.io/data-science-portfolio](https://zhu-qinyi.github.io/data-science-portfolio/)
> and [ZHU-QINYI/data-science-project](https://github.com/ZHU-QINYI/data-science-project).
> Assignment 01 and 02 live in
> [CISC7204-MC64890-2026GitHub](https://github.com/ZHU-QINYI/CISC7204-MC64890-2026GitHub).

## Weeks

| Week | Folder | Focus |
|---|---|---|
| 01 | `cisc7204-sugex01-MC64890/` | Python environment and first scripts |
| 02 | `cisc7204-sugex02-MC64890/` | Python fundamentals — types, containers, control flow, classes, files, NumPy |
| 03 | `cisc7204-sugex03-MC64890/` | NumPy descriptive statistics — mean, median, variance, standard deviation |
| 04 | `cisc7204-sugex04-MC64890/` | pandas — loading, summary statistics, `loc`/`iloc`, filtering, sorting, pivot tables |
| 05 | `cisc7204-sugex05-MC64890/` | Exploratory data analysis on five datasets |
| 06 | `cisc7204-sugex06-MC64890/` | Matplotlib — chart catalogue, subplots, GridSpec, radar chart, image grids |
| 07 | `cisc7204-sugex07-MC64890/` | seaborn and advanced charts — heatmaps, melt/pivot, violin, treemap, FacetGrid |
| 08 | `cisc7204-sugex08-MC64890/` | Geospatial visualisation — dot density, Voronoi, choropleths, custom layers |
| 09 | `cisc7204-sugex09-MC64890/` | Bokeh — plotting and models interfaces, widgets, tabs, linked plots |
| 10 | `cisc7204-sugex10-MC64890/` | Statistics — descriptive statistics, normal distribution, CLT and CIs, hypothesis testing, p-hacking |

## Layout

Two layouts appear, matching how each week's work was set:

- `practiceNN/` — one folder per practice with notebook and screenshots (weeks 01–05, 10);
- `PN_folder/Jupyter Notebooks/` + `PN_folder/Screen Shots/` — notebooks and captures in
  separate folders (weeks 06–09).

Week 08 originally arrived with an extra nested folder and week 10 as loose topic files;
both have been flattened to the same structure as the other weeks. Notebook checkpoints
are excluded by `.gitignore`.

## Running

```bash
python -m pip install jupyter pandas numpy matplotlib seaborn plotly bokeh folium pywaffle wordcloud squarify
jupyter notebook
```

Open a notebook from inside its own folder — the data files it reads sit next to it.
