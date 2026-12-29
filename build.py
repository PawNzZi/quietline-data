"""Compile an independent, deterministic Quietline number feed. Standard library only."""
import argparse
import csv
import hashlib
import json
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent
TARGET = ROOT / "latest.json"
TYPES = {"service95": r"95[0-9]{3,10}", "mobile": r"1[3-9][0-9]{9}", "landline": r"0[1-9][0-9]{8,10}"}


def compile_feed(path, version):
    if type(version) is not int or not 1 <= version <= 2147483647:
        raise ValueError("版本号须为 1 到 2147483647 的整数")
    entries = {}
    with path.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.reader(f, strict=True)
        if next(reader, []) != ["number", "category", "source"]:
            raise ValueError("首行必须为 number,category,source")
        for row in reader:
            if not row:
                continue
            if len(row) != 3 or not row[2].strip():
                raise ValueError(f"第 {reader.line_num} 行列数错误或缺少审核来源")
            number, category, _ = row
            kind = next((k for k, pattern in TYPES.items() if re.fullmatch(pattern, number)), None)
            if number in ("12345","12320","96110"):
                kind = "trusted"
            if not kind or category not in (kind, "trusted"):
                raise ValueError(f"第 {reader.line_num} 行号码格式或分类不符")
            key = number.removeprefix("0")
            if key in entries:
                raise ValueError(f"第 {reader.line_num} 行与之前的号码重复或冲突")
            entries[key] = [number, category]
            if len(entries) > 50000:
                raise ValueError("超过 50000 条上限")
    rows = sorted(entries.values())
    content = f"quietline/1\n{version}\n" + "".join(f"{n},{k}\n" for n, k in rows)
    return dict(schema=1, version=version, entries=rows, sha256=hashlib.sha256(content.encode("ascii")).hexdigest())


def patch(old, new):
    a, b = dict(old["entries"]), dict(new["entries"])
    return dict(delta=1, base=old["sha256"], version=new["version"], sha256=new["sha256"],
                delete=sorted(a.keys()-b.keys()), put=[[k,v] for k,v in b.items() if a.get(k)!=v])


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--check", action="store_true", help="verify committed output")
    parser.add_argument("--base", type=Path, help="reject non-increasing revisions vs a previous feed")
    args = parser.parse_args()
    old = json.loads(TARGET.read_text("utf8")) if TARGET.exists() else None
    version = old["version"] if old else 1
    feed = compile_feed(ROOT / "numbers.csv", version)
    if args.check:
        if old != feed:
            raise ValueError("发布文件与 CSV 不一致，请先运行 python build.py")
        if args.base:
            base = json.loads(args.base.read_text("utf8"))
            if feed != base and version <= base["version"]:
                raise ValueError("版本号必须增加")
    elif feed != old:
        if old:
            feed = compile_feed(ROOT / "numbers.csv", version + 1)
        temp = TARGET.with_suffix(".tmp")
        temp.write_bytes((json.dumps(feed, separators=(",", ":")) + "\n").encode("ascii"))
        if old:
            delta = TARGET.with_name("delta.json")
            delta.write_bytes(json.dumps(patch(old, feed),separators=(",",":")).encode("ascii"))
        temp.replace(TARGET)
    print(f"v{feed['version']} / {len(feed['entries'])} entries / SHA-256 {feed['sha256']}")


if __name__ == "__main__":
    try:
        main()
    except (ValueError, KeyError, OSError, csv.Error) as error:
        sys.exit(str(error))

