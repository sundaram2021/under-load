"""An actual rule change on private source copies, with a boundary assertion."""

from pathlib import Path
from tempfile import TemporaryDirectory
import shutil
import subprocess as sp
import time

from .run import COMMANDS, BUILDS, SOURCES, save, system

PROBE = b"T 1 1\n0 250 200 /dispatch/trip\n"


def main():
    results = dict(machine=system(), changes=[], complete=False)
    with TemporaryDirectory(dir="build") as folder:
        root = Path(folder).resolve()
        (root / "build").mkdir()
        shutil.copytree(
            "src", root / "src", ignore=shutil.ignore_patterns(".blood", "__pycache__")
        )
        for name, file in zip(COMMANDS, SOURCES):
            path = root / "src" / file
            original = path.read_text()
            if original.count(">= 250") != 1:
                raise ValueError(f"Unknown cutoff in {file}")
            for cutoff in (250, 251, 252, 253):
                path.write_text(original.replace(">= 250", f">= {cutoff}"))
                t0 = time.monotonic()
                if name in BUILDS:
                    sp.run(
                        BUILDS[name],
                        check=True,
                        cwd=root / "src/blood" if name == "Blood" else root,
                    )
                build_ms = (time.monotonic() - t0) * 1000 if name in BUILDS else None
                before = PROBE.replace(b" 250 ", f" {cutoff - 1} ".encode())
                edge = PROBE.replace(b" 250 ", f" {cutoff} ".encode())
                out = sp.check_output(
                    COMMANDS[name], input=before + edge, cwd=root, timeout=30
                )
                total = (time.monotonic() - t0) * 1000
                expected = (
                    f"0 1 {cutoff - 1} {cutoff - 1} 0 0\n.\n"
                    f"0 1 {cutoff} {cutoff} 1 1\n.\n"
                ).encode()
                if out != expected:
                    raise ValueError((name, cutoff, out))
                results["changes"].append(
                    dict(
                        language=name,
                        cutoff=cutoff,
                        buildMs=build_ms,
                        buildAndTestMs=total,
                    )
                )
            print(name, "boundary checks passed", flush=True)
    results["complete"] = True
    save(Path("build/edit.json"), results)


if __name__ == "__main__":
    main()
