########################################################
# Description
########################################################
# Script to plot logical error rate per round vs physical error rate
# one curve per distance
# Usage:
#   uv run python scripts/plot.py data/uniform_depolarizing.csv
########################################################


########################################################
# Imports, Settings, Constants
########################################################
import argparse
from pathlib import Path

import matplotlib.pyplot as plt
import sinter

########################################################


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv", type=Path, help="results file written by collect.py")
    args = parser.parse_args()

    stats = sinter.read_stats_from_csv_files(args.csv)

    fig, ax = plt.subplots(figsize=(6, 4.5))
    sinter.plot_error_rate(
        ax=ax,
        stats=stats,
        x_func=lambda s: s.json_metadata["p"],
        group_func=lambda s: f"d = {s.json_metadata['d']}",
        failure_units_per_shot_func=lambda s: s.json_metadata["r"],
    )
    ax.set_xscale("log")
    ax.set_yscale("log")
    ax.set_xlabel("physical error rate p")
    ax.set_ylabel("logical error rate per round")
    ax.set_title("Rotated surface code, Z memory, uniform depolarizing, MWPM")
    ax.grid(which="both", alpha=0.3)
    ax.legend()

    out = Path("figures") / f"{args.csv.stem}.png"
    out.parent.mkdir(exist_ok=True)
    fig.savefig(out, dpi=200, bbox_inches="tight")
    print(f"saved {out}")


if __name__ == "__main__":
    main()
