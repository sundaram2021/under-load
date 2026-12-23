"""Copy the committed evidence into the independently buildable viewer."""

import argparse
from pathlib import Path

SOURCE = Path("results")
DEST = Path("viewer/src/data")


def sync(check=False):
    files = sorted(SOURCE.glob("*.json"))
    if not files:
        raise SystemExit("No results found. Run from the repository root.")
    if not check:
        DEST.mkdir(parents=True, exist_ok=True)
    for p in files:
        target = DEST / p.name
        if check:
            if not target.exists() or target.read_bytes() != p.read_bytes():
                raise ValueError(f"Missing or stale snapshot {target}")
        else:
            target.write_bytes(p.read_bytes())
    extra = {p.name for p in DEST.glob("*.json")} - {p.name for p in files}
    if extra:
        raise ValueError(f"Unexpected snapshots in {DEST}: {sorted(extra)}")


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--check", action="store_true")
    sync(p.parse_args().check)
