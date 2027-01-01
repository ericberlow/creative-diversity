#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
Make the figures for the 2026 manuscript, labeled with the Creative Species names from Table 2.

To run: open this file in PyCharm and hit Run. No parameters needed.
Each figure is saved to figures/publication_2026 as a 600 dpi .tif and a vector .pdf.

  Fig1a  creative habits (% of people)
  Fig1b  Creative Species (% of people)
  Fig2   archetype network (a = everyone, b = people with a habit highlighted)
  Fig3   creative habits network
  Fig4   disciplines by Creative Species (a = percent difference, b = z-score)
  Fig5   gender by Creative Species (a = percent difference, b = z-score)
  FigS1  stability of the clusters (a = random sub-samples, b = link densities)
"""

import os
import sys
from pathlib import Path

# make imports and data paths work when this file is run directly
project_root = Path(__file__).resolve().parent
if __package__ in (None, ""):
    sys.path.insert(0, str(project_root))
    os.chdir(project_root)

import matplotlib
matplotlib.use("Agg")  # only write files, don't open plot windows
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from matplotlib import patheffects
from matplotlib.collections import LineCollection
from matplotlib.colors import to_rgb
from PIL import Image

import params

# inputs
network_file = params.datapath / "final_results" / "CreativeStyle_Network.xlsx"
# The numbers behind Figs 4, 5 and S1, copied from the charts in figures/*.html.
# They are saved, not recomputed, because the permutations are random and would shift slightly each run.
figure_data_path = params.datapath / "final_results" / "figure_data"
archetype_network_file = params.datapath / "final_results" / "CreativeStyle_Archetype_Network.xlsx"
habits_network_file = params.datapath / "final_results" / "Habits_Network.xlsx"

# outputs
out_path = params.figpath / "publication_2026"
DPI = 600

# species labels and colors, in order from Creative Species 1 to 8 (8 = the small clusters)
species_ids = list(params.creative_species_names.keys())
species_names = list(params.creative_species_names.values())
species_colors = dict(zip(species_names, params.cluster_colors))
# darker shade of each species color, for the outlines in Figure 2b (from the original image)
DARK_OUTLINES = ["#255c6d", "#932914", "#a16622", "#72140b", "#0a232f", "#360e56", "#1a4131"]

# chart style
GRID_COLOR = "#d9d9d9"
plt.rcParams.update({"font.family": "Arial",
                     "font.size": 8,
                     "axes.titlesize": 8,
                     "axes.labelsize": 8,
                     "axes.linewidth": 0.6,
                     "axes.axisbelow": True,    # grid lines go behind the bars
                     "xtick.major.width": 0.6,
                     "ytick.major.width": 0.6,
                     "pdf.fonttype": 42})       # keep text editable in the pdf


def save_figure(fig, name):
    """Save a chart as a high resolution .tif and a vector .pdf."""
    fig.savefig(out_path / f"{name}.pdf")
    # draw the chart to pixels, then drop the transparency layer, which journals often reject
    fig.set_dpi(DPI)
    fig.canvas.draw()
    pixels = np.asarray(fig.canvas.buffer_rgba())
    Image.fromarray(pixels).convert("RGB").save(out_path / f"{name}.tif", dpi=(DPI, DPI), compression="tiff_lzw")
    plt.close(fig)
    print("saved", name)


##############################################################
# Figure 1 - % of people with each habit, and in each species
##############################################################

def make_figure_1a(df_people):
    """Bar chart of the percent of people with each creative habit."""
    # habits are stored as one string per person, separated by "|". Split to one row per person per habit
    habits = df_people["Creative_Habits"].str.split("|").explode()
    percent = 100 * habits.value_counts() / len(df_people)  # sorted from most to least common

    # shade from light (most common) to dark (least common)
    shades = plt.get_cmap("Blues")(np.linspace(0.25, 0.95, len(percent)))

    fig, ax = plt.subplots(figsize=(4.8, 6.4), layout="constrained")
    ax.barh(percent.index, percent, height=0.6, color=shades)
    ax.set_xlim(0, 100)
    ax.set_xticks(range(0, 101, 10))
    ax.set_ylim(len(percent) - 0.4, -0.6)  # most common habit at the top
    format_percent_axis(ax)
    save_figure(fig, "Fig1a")


def make_figure_1b(df_people):
    """Bar chart of the percent of people in each Creative Species."""
    percent = 100 * df_people["Cluster"].value_counts() / len(df_people)
    percent = percent.reindex(species_ids)  # order from species 1 to 8

    fig, ax = plt.subplots(figsize=(3.6, 3.6), layout="constrained")
    ax.barh(species_names, percent, height=0.75, color=params.cluster_colors)
    ax.set_xlim(0, 25)
    ax.set_ylim(len(percent) - 0.4, -0.6)  # species 1 at the top
    format_percent_axis(ax)
    save_figure(fig, "Fig1b")


def format_percent_axis(ax):
    """Shared look for the two Figure 1 charts."""
    ax.xaxis.set_major_formatter("{x:.0f}%")
    ax.set_xlabel("Percent of People")
    ax.grid(axis="x", color=GRID_COLOR, linewidth=0.6, clip_on=False)
    ax.tick_params(axis="y", length=0)
    ax.spines[["top", "right"]].set_visible(False)


##############################################################
# Figure 2 - archetype network
##############################################################

def draw_archetype_network(ax, df_nodes, df_links, points_per_pixel):
    """Draw the panel a network on ax, where one unit = one pixel of the original image."""
    # convert the saved t-SNE positions to pixels, so the network sits where it did in the original image
    nodes = df_nodes[["id", "Cluster", "ClusterCentrality"]].copy()
    nodes["x"] = 1082 + 16.33 * df_nodes["x_tsne"]
    nodes["y"] = 423 - 14.40 * df_nodes["y_tsne"]
    # more archetypal people get larger nodes
    nodes["radius"] = 3.6 + 1.15 * nodes["ClusterCentrality"]
    color_by_id = dict(zip(species_ids, params.cluster_colors))
    node_colors = np.array([to_rgb(color_by_id[c]) for c in nodes["Cluster"]])

    # find the row of the person at each end of each link
    row_of_id = pd.Series(range(len(nodes)), index=nodes["id"])
    source = row_of_id[df_links["Source"]].to_numpy()
    target = row_of_id[df_links["Target"]].to_numpy()

    # each link is a gentle curve: it bends toward a point just off the middle of the straight line
    xy = nodes[["x", "y"]].to_numpy()
    start, end = xy[source], xy[target]
    dx, dy = (end - start).T
    bend = (start + end) / 2 + 0.266 * np.column_stack([dy, -dx])
    steps = np.linspace(0, 1, 16)[None, :, None]  # 16 points along each curve
    curves = ((1 - steps) ** 2 * start[:, None] + 2 * steps * (1 - steps) * bend[:, None] + steps ** 2 * end[:, None])
    # links get the color of the species they go to. Mix in some white so the nodes stand out
    light_colors = 0.65 * node_colors + 0.35
    link_colors = light_colors[target]

    ax.add_collection(LineCollection(curves, colors=link_colors, linewidths=0.625 * points_per_pixel, alpha=0.6))
    ax.scatter(nodes["x"], nodes["y"], s=(2 * nodes["radius"] * points_per_pixel) ** 2, c=node_colors,
               edgecolors=light_colors, linewidths=0.4167 * points_per_pixel, zorder=3)


def draw_habit_network(ax, df_nodes, df_links, habit, left, top, points_per_pixel):
    """Draw one panel b network: people with this habit stand out, everyone else is faded."""
    # convert the saved t-SNE positions to pixels, so each panel matches its original image
    nodes = df_nodes[["id", "Cluster", "ClusterCentrality"]].copy()
    nodes["x"] = left + 226.4 + 6.173 * df_nodes["x_tsne"]
    nodes["y"] = top + 169.6 - 6.342 * df_nodes["y_tsne"]
    nodes["radius"] = 1.23 + 0.79 * nodes["ClusterCentrality"]  # more archetypal people get larger nodes
    nodes["has_habit"] = [habit in habits.split("|") for habits in df_nodes["Creative_Habits"]]
    nodes["color"] = nodes["Cluster"].map(dict(zip(species_ids, params.cluster_colors)))
    nodes["outline"] = nodes["Cluster"].map(dict(zip(species_ids, DARK_OUTLINES)))

    # faded colors are 25% species color and 75% white
    faded_colors = 0.25 * np.array([to_rgb(c) for c in nodes["color"]]) + 0.75

    ### links: thin, faded straight lines behind everything
    xy = nodes[["x", "y"]].to_numpy()
    row_of_id = pd.Series(range(len(nodes)), index=nodes["id"])
    source = row_of_id[df_links["Source"]].to_numpy()
    target = row_of_id[df_links["Target"]].to_numpy()
    lines = np.stack([xy[source], xy[target]], axis=1)
    ax.add_collection(LineCollection(lines, colors=faded_colors[target], linewidths=0.3 * points_per_pixel,
                                     alpha=0.2))

    ### people without the habit
    has_habit = nodes["has_habit"].to_numpy()
    others = nodes[~has_habit]
    ax.scatter(others["x"], others["y"], s=(2 * others["radius"] * points_per_pixel) ** 2,
               c=faded_colors[~has_habit], edgecolors="white", linewidths=0.25 * points_per_pixel, zorder=3)

    ### people with the habit, on top, with a thick dark outline
    outline_width = 1.57
    people = nodes[has_habit]
    diameter = 2 * people["radius"] + outline_width  # the outline is centered on the edge of the circle
    ax.scatter(people["x"], people["y"], s=(diameter * points_per_pixel) ** 2, c=people["color"],
               edgecolors=people["outline"], linewidths=outline_width * points_per_pixel, zorder=4)


def make_figure_2(df_nodes, df_links):
    """Network figure: a = everyone, b = the same network with the people who have one habit highlighted."""
    # all positions are in pixels of the original image, plus white space on the left for the legend
    width, height = 1690, 1633
    inches_wide = 7.1  # full journal page width
    points_per_pixel = inches_wide * 72 / width
    fig = plt.figure(figsize=(inches_wide, inches_wide * height / width))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.axis("off")

    def write(text, x, y, size):
        # x = left edge of the text, y = middle of the text, size = text height in pixels
        # matplotlib places text by its baseline, which for Arial is 0.35 of the text size below the middle
        ax.text(x, y + 0.35 * size, text, fontsize=size * points_per_pixel, color="#404040", va="baseline", zorder=5)

    ### panel a
    draw_archetype_network(ax, df_nodes, df_links, points_per_pixel)
    write("a)", 538, 99, 29)

    ### panel b: habit, its label, where the network goes (left, top), and where the label goes (left, middle)
    write("b)", 528, 860, 29)
    panels = [("Monotasker", "Monotaskers", (545, 882), (528, 924)),
              ("Multitasker", "Multitaskers", (1001, 882), (1373, 924)),
              ("Routine-Seeker", "Routine Seekers", (541, 1230), (528, 1268)),
              ("Novelty-Seeker", "Novelty Seekers", (995, 1233), (1373, 1281))]
    for habit, label, (left, top), (label_left, label_middle) in panels:
        draw_habit_network(ax, df_nodes, df_links, habit, left, top, points_per_pixel)
        write(label, label_left, label_middle, 22)

    ### legend, with the number of people per species in this network
    counts = df_nodes["Cluster"].value_counts().reindex(species_ids[:7])
    row_height = 60
    for i, count in enumerate(counts):
        row_top = 277 + i * row_height
        ax.add_patch(plt.Rectangle((57, row_top + 0.7), 23, row_height - 1.4, color=params.cluster_colors[i],
                                   linewidth=0))
        write(f"({count})", 95, row_top + row_height / 2, 29)
        write(species_names[i], 172, row_top + row_height / 2, 29)
    save_figure(fig, "Fig2")


##############################################################
# Figure 3 - creative habits network
##############################################################

def make_figure_3(df_habits, df_habit_links):
    """Network of creative habits, linked if they tend to occur in the same people."""
    # each cluster of habits: its color, and its three most central habits for the legend
    # these colors are deliberately not the Creative Species colors, because these are groups of habits, not people
    habit_clusters = {"Cluster_1": ("#3d5fb3", "Risk-Friendly, Novelty-Seeker, Multitasker"),
                      "Cluster_2": ("#d9559c", "Solo Creator, Monotasker, Private Spaces"),
                      "Cluster_3": ("#a3ad2f", "Rational, Dislike Distractions, Stimulated By Constraints")}

    # convert the saved t-SNE positions to pixels, so the layout is the same as in the original image
    width, height = 1044, 718
    x = (528.5 + 3.863 * df_habits["x_tsne"]).to_numpy()
    y = (331 + 3.359 * df_habits["y_tsne"]).to_numpy()
    radius = (8.2 + 3.4 * df_habits["ClusterCentrality"]).to_numpy()  # more central habits get larger nodes
    colors = np.array([to_rgb(habit_clusters[c][0]) for c in df_habits["Cluster_ID"]])

    # one unit on the axes = one pixel of the original image
    fig = plt.figure(figsize=(7.1, 7.1 * height / width))
    ax = fig.add_axes([0, 0, 1, 1])
    ax.set_xlim(0, width)
    ax.set_ylim(height, 0)
    ax.axis("off")
    points_per_pixel = 7.1 * 72 / width

    ### links: thicker = habits that co-occur more strongly. Draw the strongest last, so they are on top
    links = df_habit_links.sort_values("weight")
    row_of_id = pd.Series(range(len(df_habits)), index=df_habits["id"])
    source = row_of_id[links["Source"]].to_numpy()
    target = row_of_id[links["Target"]].to_numpy()
    strength = (links["weight"] - links["weight"].min()) / (links["weight"].max() - links["weight"].min())
    line_widths = (0.2 + 1.5 * strength ** 1.5).to_numpy()

    # each link fades from the color of one habit to the color of the other.
    # To do that, draw it as 40 short pieces, each with a slightly different color
    n_pieces = 40
    link_colors = 0.8 * colors + 0.2  # mix in some white so the nodes stand out
    pieces, piece_colors = [], []
    for s, t in zip(source, target):
        for k in range(n_pieces):
            # how far along the link this piece starts and ends (0 to 1), with a small overlap to avoid gaps
            begin, finish = k / n_pieces, min((k + 1.3) / n_pieces, 1)
            pieces.append([(x[s] + begin * (x[t] - x[s]), y[s] + begin * (y[t] - y[s])),
                           (x[s] + finish * (x[t] - x[s]), y[s] + finish * (y[t] - y[s]))])
            mix = k / (n_pieces - 1)
            piece_colors.append((1 - mix) * link_colors[s] + mix * link_colors[t])
    ax.add_collection(LineCollection(pieces, colors=piece_colors, linewidths=np.repeat(line_widths, n_pieces),
                                     capstyle="butt"))

    ### nodes, with a darker outline, and their labels
    ax.scatter(x, y, s=(2 * radius * points_per_pixel) ** 2, c=colors, edgecolors=0.7 * colors,
               linewidths=0.6, zorder=3)
    white_edge = [patheffects.withStroke(linewidth=1.5, foreground="white")]  # keeps labels readable over links
    for i, habit in enumerate(df_habits["Creative Habit"]):
        # labels go to the right of the node, except three that would overlap a neighbor
        label_x, label_y, align = x[i] + radius[i] + 2, y[i], "left"
        if habit in ["Stifled By Constraints", "Self-Assured"]:
            label_x, label_y, align = x[i], y[i] + radius[i] + 9, "center"  # below the node
        if habit == "Risk-Friendly":
            label_y = y[i] - 13  # a bit higher
        ax.text(label_x, label_y, habit, fontsize=6.5, ha=align, va="center", zorder=4, path_effects=white_edge)

    ### legend, with the number of habits in each cluster
    for i, (cluster, (color, top_habits)) in enumerate(habit_clusters.items()):
        n_habits = (df_habits["Cluster_ID"] == cluster).sum()
        row_middle = 615 + 29 * i
        ax.add_patch(plt.Rectangle((49, row_middle - 14), 11, 28, color=color, linewidth=0))
        ax.text(67, row_middle, f"({n_habits})", fontsize=7, va="center")
        ax.text(97, row_middle, top_habits, fontsize=7, va="center")
    save_figure(fig, "Fig3")


##############################################################
# Figures 4 and 5 - disciplines and gender by species
##############################################################

def make_group_comparison(df, group_col, value_col, x_label, x_limit, x_ticks, name):
    """Bar charts of over- and under-representation by species, one panel per discipline or gender."""
    df = df.copy()
    df["species"] = df["Cluster"].map(params.creative_species_names)
    groups = sorted(df[group_col].unique())

    fig, axes = plt.subplots(1, len(groups), figsize=(7.1, 2.7), sharey=True, layout="constrained")
    for ax, group in zip(axes, groups):
        df_group = df[df[group_col] == group].sort_values("Cluster")  # species 1 to 7
        ax.barh(df_group["species"], df_group[value_col], height=0.85,
                color=df_group["species"].map(species_colors))
        ax.axvline(0, color="#888888", linewidth=0.6, zorder=0.9)  # behind the bars, so thin bars still show
        ax.set_title(group)
        ax.set_xlabel(x_label)
        ax.set_xlim(-x_limit, x_limit)
        ax.set_xticks(x_ticks)
        ax.set_ylim(6.55, -0.55)  # species 1 at the top
        ax.grid(axis="x", color=GRID_COLOR, linewidth=0.6, clip_on=False)
        ax.tick_params(axis="y", length=0)
        ax.spines[["top", "right"]].set_visible(False)
    save_figure(fig, name)


##############################################################
# Supplementary Figure 1 - stability of the clusters
##############################################################

def make_stability_figure(df, x_label, name):
    """Average similarity (+/- 1 standard deviation) of each cluster to its best match in other networks."""
    # the 7 stable clusters get their species name and color; the small ones keep their number, in grey
    labels = species_names[:7] + [f"Cluster {n}" for n in df["cluster_number"][7:]]
    colors = params.cluster_colors_30[:len(df)]
    # point area grows with cluster size
    sizes = 3 + 220 * df["cluster_fraction"] / df["cluster_fraction"].max()

    fig, ax = plt.subplots(figsize=(6.2, 5.2), layout="constrained")
    ax.hlines(df["cluster_number"], df["avg_similarity"] - df["std_similarity"],
              df["avg_similarity"] + df["std_similarity"], color=colors, linewidth=1.2)
    ax.scatter(df["avg_similarity"], df["cluster_number"], s=sizes, color=colors, alpha=0.85,
               linewidth=0, zorder=3, clip_on=False)
    ax.set_yticks(df["cluster_number"], labels)
    ax.set_ylim(30.7, 0)  # largest cluster at the top
    ax.set_xlim(0, 1)     # similarity can't be above 1, so longer error bars are cut off there
    ax.set_xticks(np.arange(0, 1.01, 0.1))
    ax.set_xlabel(x_label)
    ax.set_ylabel("Creative Species Cluster")
    ax.grid(axis="x", color=GRID_COLOR, linewidth=0.6, clip_on=False)
    ax.spines[["top", "right"]].set_visible(False)
    save_figure(fig, name)


##############################################################
if __name__ == "__main__":
    out_path.mkdir(parents=True, exist_ok=True)

    df_people = pd.read_excel(network_file, sheet_name="nodes", engine="openpyxl")  # one row per person
    df_nodes = pd.read_excel(archetype_network_file, sheet_name="nodes", engine="openpyxl")  # most archetypal people
    df_links = pd.read_excel(archetype_network_file, sheet_name="links", engine="openpyxl")
    df_habits = pd.read_excel(habits_network_file, sheet_name="nodes", engine="openpyxl")  # one row per habit
    df_habit_links = pd.read_excel(habits_network_file, sheet_name="links", engine="openpyxl")
    df_discipline = pd.read_csv(figure_data_path / "fig4_disciplines_by_species.csv")
    df_gender = pd.read_csv(figure_data_path / "fig5_gender_by_species.csv")
    df_subsample = pd.read_csv(figure_data_path / "figS1a_stability_subsampling.csv")
    df_link_density = pd.read_csv(figure_data_path / "figS1b_stability_link_density.csv")

    make_figure_1a(df_people)
    make_figure_1b(df_people)
    make_figure_2(df_nodes, df_links)
    make_figure_3(df_habits, df_habit_links)

    z_ticks = [-10, -5, 0, 5, 10]
    make_group_comparison(df_discipline, "Discipline", "Percent Difference", "Percent Difference",
                          50, [-40, -20, 0, 20, 40], "Fig4a")
    make_group_comparison(df_discipline, "Discipline", "zScore", "z-score", 12, z_ticks, "Fig4b")
    # the axis goes past 100 because one non-binary bar is 103%
    make_group_comparison(df_gender, "Gender", "Percent Difference", "Percent Difference",
                          110, [-100, -50, 0, 50, 100], "Fig5a")
    make_group_comparison(df_gender, "Gender", "zScore", "z-score", 12, z_ticks, "Fig5b")

    make_stability_figure(df_subsample, "Average Similarity to 100 Sampled Networks", "FigS1a")
    make_stability_figure(df_link_density, "Average Similarity to Networks with Different Link Densities", "FigS1b")
