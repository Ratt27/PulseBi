# Power BI Python Visual Script: Top Business Drivers (Feature Importance)
# Setup in Power BI Desktop:
#   1. Add a "Python visual" to your report canvas.
#   2. Drag these fields from Dim_Feature_Importance into Values:
#        - Feature
#        - Importance_Pct
#        - Direction
#   3. Paste this entire script into the Python script editor and click Run.

import matplotlib.pyplot as plt
import pandas as pd

df = dataset.copy().drop_duplicates(subset=["Feature"])
df = df.sort_values("Importance_Pct", ascending=True).tail(10)

color_map = {
    "positive": "#0EA5E9",
    "negative": "#EF4444",
    "segment": "#8B5CF6",
    "neutral": "#64748B",
}
colors = [color_map.get(str(d).lower(), "#0EA5E9") for d in df["Direction"]]

fig, ax = plt.subplots(figsize=(8, 4.8), dpi=130)
fig.patch.set_facecolor("#FFFFFF")
ax.set_facecolor("#FFFFFF")

bars = ax.barh(df["Feature"], df["Importance_Pct"], color=colors, edgecolor="none", height=0.62)
for bar, val in zip(bars, df["Importance_Pct"]):
    ax.text(val + 0.4, bar.get_y() + bar.get_height() / 2, f"{val:.1f}%", va="center", fontsize=9, fontweight="bold", color="#0F172A")

ax.set_title("Top Business Drivers (Permutation Importance)", fontsize=12, fontweight="bold", color="#0F172A", loc="left", pad=12)
ax.set_xlabel("Relative Impact (%)", fontsize=9, color="#475569")
ax.spines["top"].set_visible(False)
ax.spines["right"].set_visible(False)
ax.spines["left"].set_color("#CBD5E1")
ax.spines["bottom"].set_color("#CBD5E1")
ax.grid(axis="x", linestyle="--", alpha=0.35, color="#94A3B8")
ax.set_axisbelow(True)

plt.tight_layout()
plt.show()
