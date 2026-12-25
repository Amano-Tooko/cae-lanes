"""Source checkout entry point for the packaged two-load review."""

from cae_lanes.viewer.audit import review

if __name__ == "__main__":
    import argparse
    from pathlib import Path

    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("--check", action="store_true")
    args = parser.parse_args()
    review(args.root, args.check)
