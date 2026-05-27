"""
MAKI Paper Figure Generator
Figure 1: Per-run token consumption (N=30, fixed task, Japanese)
Figure 2: Bilingual comparison JA vs EN (N=15 each)
"""

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.patches as mpatches
import numpy as np
from pathlib import Path

OUT = Path(__file__).parent
plt.rcParams.update({
    "font.family": "DejaVu Sans",
    "font.size": 11,
    "axes.titlesize": 12,
    "axes.labelsize": 11,
    "legend.fontsize": 10,
    "xtick.labelsize": 10,
    "ytick.labelsize": 10,
    "figure.dpi": 150,
    "axes.grid": True,
    "grid.alpha": 0.3,
    "grid.color": "#888888",
})

# ── Data ──────────────────────────────────────────────────────────
researcher_30 = [363,354,358,369,361,362,349,366,370,355,364,373,362,357,368,
                 366,348,366,362,371,364,360,368,355,358,362,360,359,349,368]
critic_30     = [549,437,524,503,427,513,505,556,498,562,494,537,491,475,499,
                 495,482,507,518,534,541,500,525,447,532,485,550,458,500,504]
total_30      = [r+c for r,c in zip(researcher_30, critic_30)]

ja_researcher = [374,357,353,369,368,366,356,365,354,355,366,359,358,350,375]
ja_critic     = [536,498,484,456,527,579,561,562,457,459,518,530,521,478,503]
ja_total      = [910,855,837,825,895,945,917,927,811,814,884,889,879,828,878]

en_researcher = [299,300,298,295,297,295,300,297,296,299,300,298,296,297,297]
en_critic     = [395,397,362,369,390,350,382,383,406,360,402,375,361,378,377]
en_total      = [694,697,660,664,687,645,682,680,702,659,702,673,657,675,674]


# ── Figure 1 ──────────────────────────────────────────────────────
fig1, ax1 = plt.subplots(figsize=(9, 4))
runs = list(range(1, 31))

ax1.plot(runs, researcher_30, color="#2563EB", marker="o", markersize=5,
         linewidth=1.4, label=f"researcher (CV = 1.8%)")
ax1.plot(runs, critic_30,     color="#EA580C", marker="s", markersize=5,
         linewidth=1.4, label=f"critic     (CV = 6.6%)")

r_mean = np.mean(researcher_30)
c_mean = np.mean(critic_30)
ax1.axhline(r_mean, color="#2563EB", linestyle="--", linewidth=0.9, alpha=0.7,
            label=f"researcher mean = {r_mean:.1f}")
ax1.axhline(c_mean, color="#EA580C", linestyle="--", linewidth=0.9, alpha=0.7,
            label=f"critic mean = {c_mean:.1f}")

ax1.set_xlabel("Run #")
ax1.set_ylabel("Token count")
ax1.set_title("Figure 1: Per-Run Token Consumption (N = 30, Fixed Task, Japanese)")
ax1.set_xlim(0.5, 30.5)
ax1.set_xticks(range(1, 31, 2))
ax1.legend(loc="lower right", framealpha=0.9)
fig1.tight_layout()
fig1.savefig(OUT / "figure1_fixed_task.png", dpi=150)
print("✅ figure1_fixed_task.png")


# ── Figure 2 ──────────────────────────────────────────────────────
fig2, (ax_box, ax_bar) = plt.subplots(1, 2, figsize=(11, 5),
                                       gridspec_kw={"width_ratios": [2, 1]})

# ---- Left: box plots ----
groups = [
    ("researcher", ja_researcher, en_researcher),
    ("critic",     ja_critic,     en_critic),
    ("total",      ja_total,      en_total),
]
positions_ja = [1, 4, 7]
positions_en = [2, 5, 8]
tick_positions = [1.5, 4.5, 7.5]
tick_labels    = ["researcher", "critic", "total"]

for (label, ja_data, en_data), pja, pen in zip(groups, positions_ja, positions_en):
    bp_ja = ax_box.boxplot(ja_data, positions=[pja], widths=0.7,
                           patch_artist=True, notch=False,
                           medianprops=dict(color="white", linewidth=2))
    bp_en = ax_box.boxplot(en_data, positions=[pen], widths=0.7,
                           patch_artist=True, notch=False,
                           medianprops=dict(color="white", linewidth=2))
    for patch in bp_ja["boxes"]:
        patch.set_facecolor("#3B82F6")
        patch.set_alpha(0.8)
    for patch in bp_en["boxes"]:
        patch.set_facecolor("#F97316")
        patch.set_alpha(0.8)

ax_box.set_xticks(tick_positions)
ax_box.set_xticklabels(tick_labels)
ax_box.set_ylabel("Token count")
ax_box.set_title("Token Distribution by Agent and Language")
ax_box.set_xlim(0, 9)
ja_patch = mpatches.Patch(color="#3B82F6", alpha=0.8, label="JA (N=15)")
en_patch = mpatches.Patch(color="#F97316", alpha=0.8, label="EN (N=15)")
ax_box.legend(handles=[ja_patch, en_patch], loc="upper right", framealpha=0.9)

# ---- Right: bar chart total tokens ----
ja_mean_tot, ja_sd_tot = 872.9, 42.8
en_mean_tot, en_sd_tot = 676.7, 17.5
x_pos = [0, 1]
means = [ja_mean_tot, en_mean_tot]
sds   = [ja_sd_tot,   en_sd_tot]
colors = ["#3B82F6", "#F97316"]

bars = ax_bar.bar(x_pos, means, yerr=sds, color=colors, alpha=0.85,
                  capsize=6, width=0.5, error_kw=dict(linewidth=1.5))
ax_bar.set_xticks(x_pos)
ax_bar.set_xticklabels(["JA", "EN"])
ax_bar.set_ylabel("Mean total tokens")
ax_bar.set_title("Total Tokens\n(Mean ± SD)")
ax_bar.set_ylim(0, 1050)

for i, (mean, sd) in enumerate(zip(means, sds)):
    ax_bar.text(i, mean + sd + 20, f"{mean:.1f}", ha="center", fontsize=10, fontweight="bold")

# annotation: −22.5%
ax_bar.annotate("", xy=(1, en_mean_tot + 60), xytext=(0, ja_mean_tot - 60),
                arrowprops=dict(arrowstyle="<->", color="#DC2626", lw=1.5))
ax_bar.text(0.5, (ja_mean_tot + en_mean_tot) / 2, "−22.5%",
            ha="center", va="center", color="#DC2626", fontsize=11, fontweight="bold",
            bbox=dict(boxstyle="round,pad=0.3", facecolor="white", edgecolor="#DC2626", alpha=0.9))

fig2.suptitle("Figure 2: Token Consumption — Japanese vs English (N = 15 each)",
              fontsize=12, y=1.01)
fig2.tight_layout()
fig2.savefig(OUT / "figure2_bilingual.png", dpi=150, bbox_inches="tight")
print("✅ figure2_bilingual.png")

print("\nDone. Figures saved to:", OUT)
