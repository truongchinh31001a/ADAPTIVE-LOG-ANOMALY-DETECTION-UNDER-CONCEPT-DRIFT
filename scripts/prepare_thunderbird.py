"""Verify the official Thunderbird archive and prepare the frozen bounded pilot."""

from __future__ import annotations

import argparse
from pathlib import Path

from adaptive_lad.config import load_yaml
from adaptive_lad.data.thunderbird import extract_prefix, prepare_thunderbird

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--archive", type=Path, required=True)
    parser.add_argument(
        "--config", type=Path, default=ROOT / "configs/experiments/thunderbird_pilot_v1.yaml"
    )
    args = parser.parse_args()
    config = load_yaml(args.config)
    source = args.archive.parent / f"Thunderbird_prefix_{config['max_source_lines']}.log"
    print("VERIFY archive and EXTRACT frozen prefix", flush=True)
    extract_prefix(
        args.archive,
        source,
        expected_md5=config["archive_md5"],
        member=config["archive_member"],
        max_lines=config["max_source_lines"],
    )
    events = prepare_thunderbird(
        source,
        ROOT / config["events"],
        max_lines=config["max_source_lines"],
        window_size=config["window_size"],
        train_fraction=config["train_fraction"],
        validation_fraction=config["validation_fraction"],
        parser_config=config["parser"],
    )
    print(f"PREPARED {len(events):,} events", flush=True)


if __name__ == "__main__":
    main()
