########################################################
# Description
########################################################
# Script to plot logical error rate per round vs physical error rate
# One panel per noise model, one curve per distance. Give one CSV for a single
# panel, or several to compare noise models side by side.
# Usage:
#    uv run python scripts/plot.py data/uniform_depolarizing.csv
#    uv run python scripts/plot.py data/uniform_depolarizing.csv data/si1000.csv --out figures/noise_comparison.png
########################################################


########################################################
# Imports, Settings, Constants
########################################################
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import sinter

TITLES = {"uniform": "Uniform depolarizing", "si1000": "SI1000"}
########################################################


def noise_of(stat: sinter.TaskStats) -> str:
    # older rows written before "noise" was added to metadata
    return stat.json_metadata.get("noise", "uniform")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "csv", type=Path, nargs="+", help="results files written by collect.py"
    )
    parser.add_argument(
        "--out", type=Path, help="output image (default: figures/<csv name>.png)"
    )
    args = parser.parse_args()

    stats = sinter.read_stats_from_csv_files(*args.csv)
    noise_models = sorted({noise_of(s) for s in stats}, key=list(TITLES).index)

    fig, axes = plt.subplots(
        1,
        len(noise_models),
        figsize=(5.5 * len(noise_models), 4.5),
        sharex=True,
        sharey=True,
        squeeze=False,
    )
    for ax, noise in zip(axes[0], noise_models):
        sinter.plot_error_rate(
            ax=ax,
            stats=[s for s in stats if noise_of(s) == noise],
            x_func=lambda s: s.json_metadata["p"],
            group_func=lambda s: f"d = {s.json_metadata['d']}",
            failure_units_per_shot_func=lambda s: s.json_metadata["r"],
        )
        ax.set_xscale("log")
        ax.set_yscale("log")
        ax.set_xlabel("physical error rate p")
        ax.set_title(TITLES.get(noise, noise))
        ax.grid(which="both", alpha=0.3)
        ax.legend()
    axes[0][0].set_ylabel("logical error rate per round")
    fig.suptitle("Rotated surface code, Z memory, MWPM decoding")

    out = args.out or Path("figures") / f"{args.csv[0].stem}.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
