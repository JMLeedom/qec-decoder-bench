########################################################
# Description
########################################################
# Script to run a sweep with Sinter and save results to
# data/<name>.csv
# Usage:
#   uv run python scripts/collect.py configs/uniform_depolarizing.toml
########################################################


########################################################
# Imports, Settings, Constants
########################################################
import argparse
import os
import tomllib
from pathlib import Path

import sinter

from qec_bench.tasks import make_tasks

########################################################


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("config", type=Path, help="path to a sweep .toml file")
    parser.add_argument("--workers", type=int, default=os.cpu_count())
    args = parser.parse_args()

    with open(args.config, "rb") as f:
        config = tomllib.load(f)

    out = Path("data") / f"{config['name']}.csv"
    out.parent.mkdir(exist_ok=True)

    sinter.collect(
        num_workers=args.workers,
        tasks=make_tasks(config["distances"], config["p"], config["noise"]),
        decoders=[config["decoder"]],
        max_shots=config["max_shots"],
        max_errors=config["max_errors"],
        save_resume_filepath=out,
        print_progress=True,
    )
    print(f"results saved to {out}")


if __name__ == "__main__":
    main()
