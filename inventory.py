"""Inventory COMSOL files without starting the solver or changing the source tree."""
import argparse
import csv
import hashlib
import json
import os
import stat
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path

FIELDS = ("path", "role", "bytes", "modified_utc", "same_name_count", "sha256")
PAIR = ("input", "expected_output", "state")


def role(path):
    if path.suffix.lower() != ".mph":
        return "support"
    if path.stem.lower().endswith("_finished"):
        return "finished"
    return "blank" if path.parent.name.lower() == "blank" else "other"


def snapshot(info):
    return info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns


def digest(path, original):
    value = hashlib.sha256()
    with path.open("rb") as stream:
        before = os.fstat(stream.fileno())
        if snapshot(before) != snapshot(original):
            raise OSError("File changed before hashing")
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            value.update(chunk)
        if snapshot(os.fstat(stream.fileno())) != snapshot(before):
            raise OSError("File changed during hashing")
    if snapshot(path.lstat()) != snapshot(before):
        raise OSError("File replaced during hashing")
    return value.hexdigest()


def spreadsheet_cell(value):
    if isinstance(value, str) and value.lstrip().startswith(("=", "+", "-", "@")):
        return "'" + value
    return value


def report(folder, name, fields, rows):
    with (folder / name).open("x", newline="", encoding="utf-8-sig") as stream:
        writer = csv.writer(stream)
        writer.writerow(fields)
        for row in rows:
            writer.writerow(spreadsheet_cell(row[key]) for key in fields)


def inventory(root, output, hashes=False, recursive=True):
    root = Path(root).resolve(strict=True)
    output = Path(output).resolve()
    if not root.is_dir():
        raise ValueError("Choose an existing source directory.")
    if output == root or root in output.parents:
        raise ValueError("Choose an output directory outside the source tree.")
    output.mkdir(parents=True, exist_ok=False)
    rows, issues = [], []
    stats = {}

    def issue(path, reason):
        issues.append(dict(path=path.relative_to(root).as_posix(), reason=reason))

    pending = [root]
    while pending:
        folder = pending.pop()
        try:
            entries = sorted(folder.iterdir(), key=lambda x: x.name)
        except OSError as exc:
            issue(folder, type(exc).__name__)
            continue
        for path in entries:
            try:
                info = path.lstat()
                if stat.S_ISLNK(info.st_mode) or getattr(info, "st_file_attributes", 0) & 1024:
                    issue(path, "Skipped link or reparse point")
                    continue
                if stat.S_ISDIR(info.st_mode):
                    if recursive:
                        pending.append(path)
                    continue
                if not stat.S_ISREG(info.st_mode):
                    issue(path, "Skipped special file")
                    continue
                rel = path.relative_to(root).as_posix()
                stamp = datetime.fromtimestamp(info.st_mtime, timezone.utc).isoformat()
                rows.append(dict(path=rel, role=role(Path(rel)), bytes=info.st_size,
                                 modified_utc=stamp, same_name_count="", sha256=""))
                stats[rel] = info
            except (OSError, OverflowError, ValueError) as exc:
                issue(path, type(exc).__name__)

    rows.sort(key=lambda row: row["path"])
    models = [r for r in rows if r["role"] != "support"]
    names = Counter(Path(r["path"]).name.casefold() for r in models)
    sizes = Counter(r["bytes"] for r in models)
    for row in models:
        path = root / row["path"]
        row["same_name_count"] = names[path.name.casefold()]
        if hashes and row["bytes"] and sizes[row["bytes"]] > 1:
            try:
                row["sha256"] = digest(path, stats[row["path"]])
            except OSError as exc:
                issue(path, "Hash failed or file changed: " + type(exc).__name__)
    counts = Counter(r["sha256"] for r in models if r["sha256"])
    duplicates = [r for r in models if counts[r["sha256"]] > 1]
    duplicates.sort(key=lambda r: r["sha256"])
    candidates = [r for r in models if r["same_name_count"] > 1]
    index = {Path(r["path"]): r for r in models}
    pairs = []
    for rel, row in index.items():
        if row["role"] == "blank":
            expected = rel.parent.parent / (rel.stem + "_finished.mph")
            match = index.get(expected)
            state = "not_observed" if match is None else (
                "present" if match["bytes"] else "empty")
            pairs.append(dict(input=rel.as_posix(), expected_output=expected.as_posix(),
                              state=state))
    summary = dict(files=len(rows), models=len(models), model_bytes=sum(r["bytes"] for r in models),
                   roles=dict(Counter(r["role"] for r in rows)),
                   outputs=dict(Counter(p["state"] for p in pairs)),
                   same_name_files=len(candidates), empty_models=sum(not r["bytes"] for r in models),
                   hash_check=hashes, hashed_files=sum(counts.values()),
                   duplicate_groups=sum(n > 1 for n in counts.values()) if hashes else None,
                   recursive=recursive, issues=len(issues))
    for filename, data in [("all_files.csv", rows), ("mph_models.csv", models),
                           ("same_name_candidates.csv", candidates),
                           ("matching_hashes.csv", duplicates)]:
        report(output, filename, FIELDS, data)
    report(output, "pairs.csv", PAIR, pairs)
    report(output, "issues.csv", ("path", "reason"), issues)
    (output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n", encoding="utf-8")
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--out", type=Path, required=True, help="New folder outside source")
    parser.add_argument("--hash", action="store_true", help="Hash nonempty equal-size models")
    parser.add_argument("--shallow", action="store_true", help="Scan top level only")
    args = parser.parse_args()
    try:
        result = inventory(args.source, args.out, args.hash, not args.shallow)
    except (OSError, ValueError) as exc:
        parser.error(str(exc))
    print(json.dumps(result, indent=2))
    return 1 if result["issues"] else 0


if __name__ == "__main__":
    sys.exit(main())
