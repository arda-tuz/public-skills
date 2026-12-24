"""Everything measured so far on one time axis: movement, events, sound, camera, tracked objects."""

from __future__ import annotations

from pathlib import Path

import numpy as np

INK, GRID = "#1f2933", "#d9dee4"
HUES = ("#2563eb", "#d9480f", "#0f8a5f", "#8b3fc7")
SHADE = {"hitstop": "#f59f00", "flash": "#ffd43b", "shake": "#ff8787", "pause": "#ced4da", "cut": INK}


def draw(path: Path, fps: float, signal: dict, tracks: dict[str, tuple[list[str], np.ndarray]]) -> None:
    """signal: first, changed, light, camera {name: values}, events [{kind,start,end}], sounds [{frame,db}]"""
    import matplotlib

    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    panels: list[tuple[str, list[tuple[str, np.ndarray, np.ndarray]]]] = []
    f = np.arange(len(signal["changed"])) + signal["first"]
    panels.append(("change per frame [%]", [("", f, np.array(signal["changed"]) * 100)]))
    panels += [(name, [("", f, np.array(v))]) for name, v in signal["camera"].items()]
    for name, (cols, t) in tracks.items():
        at = {c: t[:, i] for i, c in enumerate(cols)}
        panels.append((f"{name}: place [px]", [("x", at["frame"], at["cx"]), ("y (down)", at["frame"], at["cy"])]))
        w, h = at["right"] - at["left"], at["bottom"] - at["top"]
        panels.append(
            (
                f"{name}: size [%]",
                [("width", at["frame"], w / np.nanmedian(w) * 100), ("height", at["frame"], h / np.nanmedian(h) * 100)],
            )
        )
    fig, axes = plt.subplots(len(panels), 1, figsize=(13, 1.3 + 1.35 * len(panels)), sharex=True, squeeze=False)
    seen: dict[str, object] = {}
    for ax, (title, lines) in zip(axes[:, 0], panels, strict=True):
        for e in signal["events"]:
            seen.setdefault(
                e["kind"],
                ax.axvspan(e["start"] - 0.5, e["end"] + 0.5, color=SHADE.get(e["kind"], GRID), alpha=0.45, lw=0),
            )
        for k, (label, x, y) in enumerate(lines):
            ax.plot(x, y, color=HUES[k], lw=1.6, label=label)
        if len(lines) > 1:
            ax.legend(
                loc="lower right", bbox_to_anchor=(1, 0.98), ncols=len(lines), fontsize=8, frameon=False, borderpad=0
            )
        ax.set_title(title, loc="left", fontsize=9, color=INK, pad=3)
        ax.grid(True, color=GRID, lw=0.6)
        ax.tick_params(labelsize=8, colors=INK)
        for side in ("top", "right"):
            ax.spines[side].set_visible(False)
    for o in signal["sounds"]:
        axes[0, 0].plot(o["frame"], axes[0, 0].get_ylim()[1], marker="v", color=INK, ms=5, clip_on=False)
    axes[-1, 0].set_xlabel(f"frame ({fps:.4g} per second)", fontsize=9, color=INK)
    if seen or signal["sounds"]:
        names = [*seen, *(["sound attack"] if signal["sounds"] else [])]
        marks = [*seen.values(), *([plt.Line2D([], [], marker="v", color=INK, ls="")] if signal["sounds"] else [])]
        fig.legend(marks, names, loc="upper right", ncols=len(names), fontsize=8, frameon=False)
    fig.tight_layout(rect=(0, 0, 1, 0.98))
    for kind in (".png", ".svg"):
        fig.savefig(path.with_suffix(kind), dpi=110)
    plt.close(fig)
