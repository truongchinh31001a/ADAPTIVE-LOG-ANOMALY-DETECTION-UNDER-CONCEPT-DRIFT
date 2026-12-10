"""Verify the complete HDFS_v1 archive and create block sessions."""

from pathlib import Path

from adaptive_lad.config import load_yaml
from adaptive_lad.data.hdfs import extract_hdfs, prepare_hdfs

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    config = load_yaml(ROOT / "configs/experiments/hdfs_baseline_v1.yaml")
    print("VERIFY and EXTRACT HDFS_v1", flush=True)
    extract_hdfs(ROOT / config["archive"], config["archive_md5"])
    prepare_hdfs(
        ROOT / config["raw_log"],
        ROOT / config["labels"],
        ROOT / config["sessions"],
        train_fraction=config["train_time_fraction"],
        validation_fraction=config["validation_time_fraction"],
        parser_config=config["parser"],
    )
    print("PREPARED HDFS blocks", flush=True)


if __name__ == "__main__":
    main()
