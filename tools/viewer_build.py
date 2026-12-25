"""Recompute the open studies into a NEW directory and package their checked fields."""

import argparse
import os
from pathlib import Path

from cae_lanes import calculix as cc, plate
from cae_lanes.viewer.pack import build
from tools.beam_review import review


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("raw", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.raw.mkdir(parents=True, exist_ok=False)
    os.environ.pop("CAE_NASTRAN_REFERENCE", None)
    review(args.raw / "audit")
    cc.run(
        args.raw / "beam", cc.Beam(load=1, nx=10, ny=1, nz=1), levels=5, charts=False
    )
    plate.study(args.raw / "plate", plate.Plate(), levels=7)
    plate.study(args.raw / "wide", plate.Plate(length=1200, width=400), levels=5)
    build(args.raw, args.output)


if __name__ == "__main__":
    main()
