#!/usr/bin/env python3
"""Self-Incriminating Bug Lines — make.fun entry.

Writes one bug-report subject line to entry.txt in the output directory
(MAKEFUN_OUTPUT_DIR if set, otherwise /output). Deterministic: the same
bytes on every run.
"""

import os
import sys
from pathlib import Path

ENTRY = (
    "App keeps calling my landlord since I saved him as 'Pizza' "
    "and I order every Friday"
)


def output_dir() -> Path:
    raw = os.environ.get("MAKEFUN_OUTPUT_DIR", "").strip()
    return Path(raw) if raw else Path("/output")


def validate(text: str) -> bytes:
    """Enforce the gate exactly: one line, 1-200 chars, clean UTF-8."""
    if text != text.strip():
        raise ValueError("entry has leading/trailing whitespace")
    if not 1 <= len(text) <= 200:
        raise ValueError(f"entry length {len(text)} outside gate 1-200")
    bad = [c for c in text if ord(c) < 0x20 or ord(c) == 0x7F]
    if bad:
        raise ValueError(f"entry contains control characters: {bad!r}")
    data = text.encode("utf-8")  # raises on lone surrogates
    if data.decode("utf-8") != text:
        raise ValueError("entry does not round-trip as UTF-8")
    return data


def write_atomically(target: Path, data: bytes) -> None:
    """Write via a pid-unique temp file in the same directory, fsync, rename.

    The output directory itself is never removed — on the grader it is a
    mount point, so only its contents may change.
    """
    tmp = target.with_name(f".{target.name}.{os.getpid()}.tmp")
    try:
        with open(tmp, "wb") as fh:
            fh.write(data)
            fh.flush()
            os.fsync(fh.fileno())
        os.replace(tmp, target)
    except BaseException:
        tmp.unlink(missing_ok=True)
        raise
    # Best-effort directory fsync so the rename itself is durable.
    try:
        dir_fd = os.open(target.parent, os.O_RDONLY)
        try:
            os.fsync(dir_fd)
        finally:
            os.close(dir_fd)
    except OSError:
        pass


def main() -> int:
    try:
        data = validate(ENTRY)
    except ValueError as exc:
        print(str(exc), file=sys.stderr)
        return 1

    out = output_dir()
    out.mkdir(parents=True, exist_ok=True)
    target = out / "entry.txt"
    write_atomically(target, data)

    read_back = target.read_bytes()
    if read_back != data:
        print("read-back mismatch", file=sys.stderr)
        return 1
    # Re-validate what actually landed on disk, not just what we meant to write.
    validate(read_back.decode("utf-8"))
    print(f"wrote {target} ({len(ENTRY)} chars, {len(data)} bytes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
