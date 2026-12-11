"""Common style of the paper figures (IEEE conference, one column = 3.5 in, 8 pt text).

Channel configurations keep a fixed colour and marker (colour-blind safe palette, validated with
the dataviz skill; markers make the figures readable in black and white).
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

from common import RESULTS  # noqa: E402

FIGURES = RESULTS / "figures"
COLUMN_IN = 3.5

STYLE = {  # subset -> colour, marker, label
    "C72": ("#257de0", "o", "72 ch"),
    "C54": ("#f47230", "s", "54 ch"),
    "C36": ("#00b894", "^", "36 ch"),
    "C36sb": ("#6a4ce2", "D", "36 ch, sub-band"),
}
REF_COLOR = "#666666"
TEXT = "#191919"
GRID = "#e5e5e5"

plt.rcParams.update({
    "font.size": 8, "axes.labelsize": 8, "axes.titlesize": 8, "legend.fontsize": 7,
    "xtick.labelsize": 7, "ytick.labelsize": 7, "lines.linewidth": 1.2, "lines.markersize": 4,
    "axes.edgecolor": "#999999", "axes.labelcolor": TEXT, "xtick.color": TEXT, "ytick.color": TEXT,
    "axes.grid": True, "grid.color": GRID, "grid.linewidth": 0.6, "axes.axisbelow": True,
    "axes.spines.top": False, "axes.spines.right": False, "legend.frameon": False,
    "savefig.dpi": 300, "savefig.bbox": "tight", "pdf.fonttype": 42, "font.family": "DejaVu Sans",
})


def save(fig, name: str, folder=FIGURES) -> None:
    folder.mkdir(parents=True, exist_ok=True)
    fig.savefig(folder / f"{name}.pdf", metadata={"CreationDate": None})   # reproducible bytes
    fig.savefig(folder / f"{name}.png")
    plt.close(fig)
    print(f"figure: {folder / name}.pdf/.png")
