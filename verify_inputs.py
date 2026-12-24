"""Validate the fixed Songdo L manifest and optionally hash the extracted CSVs."""

import argparse
import csv
import hashlib
import re
from collections import Counter
from pathlib import Path


EXPECTED_FILES = {"train": 17, "val": 2, "test": 1}
EXPECTED_WINDOWS = {"train": 903921, "val": 116261, "test": 86258}
HELD_OUT = {
    "2022-10-04_L_PM5.csv": "val",
    "2022-10-07_L_AM5.csv": "val",
    "2022-10-07_L_PM5.csv": "test",
}


def load_manifest(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        rows = list(csv.DictReader(stream))
    if len(rows) != sum(EXPECTED_FILES.values()):
        raise ValueError("Expected exactly 20 recording rows")
    files, windows = Counter(), Counter()
    names, hashes = set(), set()
    for index, row in enumerate(rows):
        name = row["filename"]
        date, session = row["date"], row["session"]
        if (date not in {"2022-10-04", "2022-10-07"}
                or not re.fullmatch(r"[AP]M[1-5]", session)
                or name != f"{date}_L_{session}.csv"
                or row["scene_id"] != "L"
                or row["relative_path"] != f"trajectories/{date}_L/{name}"):
            raise ValueError(f"Incorrect Songdo L recording metadata: {name}")
        if name in names or int(row["manifest_index"]) != index or row["drone_ids"] != "6,7":
            raise ValueError(f"Incorrect recording ID, order or drone scope: {name}")
        names.add(name)
        digest = row["sha256"]
        if not re.fullmatch(r"[0-9a-f]{64}", digest) or digest in hashes:
            raise ValueError(f"Missing, invalid or duplicated SHA-256: {name}")
        hashes.add(digest)
        role = HELD_OUT.get(name, "train")
        if row["role"] != role or row["is_fixed_test"].lower() != str(role == "test").lower():
            raise ValueError(f"Incorrect split assignment: {name}")
        drone_counts = [int(row[f"windows_drone_{drone}"]) for drone in (6, 7)]
        if min(*drone_counts, int(row["row_count"]), int(row["file_size_bytes"])) <= 0:
            raise ValueError(f"Invalid counts or byte size: {name}")
        files[role] += 1
        windows[role] += sum(drone_counts)
    if dict(files) != EXPECTED_FILES or dict(windows) != EXPECTED_WINDOWS:
        raise ValueError(f"Unexpected totals: recordings={dict(files)}, windows={dict(windows)}")
    return rows


def check_files(rows, root):
    failures = []
    for row in rows:
        path = root / (row["date"] + "_L") / row["filename"]
        if not path.is_file():
            failures.append(f"missing: {path}")
            continue
        if path.stat().st_size != int(row["file_size_bytes"]):
            failures.append(f"size mismatch: {path}")
            continue
        digest = hashlib.sha256()
        with path.open("rb") as stream:
            for block in iter(lambda: stream.read(8 * 1024 * 1024), b""):
                digest.update(block)
        if digest.hexdigest() != row["sha256"]:
            failures.append(f"SHA-256 mismatch: {path}")
    if failures:
        raise ValueError("\n".join(failures))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--trajectory-root", type=Path,
                        help="Directory directly containing 2022-10-04_L and 2022-10-07_L; "
                             "omit for a manifest-only check")
    args = parser.parse_args()
    try:
        rows = load_manifest(Path(__file__).with_name("songdo_L_splits.csv"))
        for role, count in EXPECTED_FILES.items():
            print(f"{role}: {count} recordings, {2 * count} shards, {EXPECTED_WINDOWS[role]} windows")
        if args.trajectory_root is not None:
            check_files(rows, args.trajectory_root)
            print(f"CSV sizes and SHA-256 verified: {len(rows)}/{len(rows)}")
    except (OSError, ValueError, KeyError) as error:
        parser.exit(1, f"Verification failed: {error}\n")


if __name__ == "__main__":
    main()
