"""Build optional offline lookup from Google's Apache-2.0 geocoding resource."""
import base64
import hashlib
import json
from pathlib import Path
import struct
import urllib.request

ROOT = Path(__file__).resolve().parent
SOURCE = "https://raw.githubusercontent.com/google/libphonenumber/master/resources/geocoding/zh/86.txt"


def generate(text):
    cities, rows = {}, {}
    for line in text.splitlines():
        if not line.startswith("86"):
            continue
        prefix, city = line.split("|")
        if not city or not prefix.isdigit() or not 4 <= len(prefix) <= 9:
            raise ValueError("Unsupported geography record")
        rows[int(prefix)] = cities.setdefault(city, len(cities))
    data = b"".join(struct.pack(">IH", n, rows[n]) for n in sorted(rows))
    names = "\n".join(cities).encode("utf8")
    return {"geo": 1, "cities": list(cities), "index": base64.b64encode(data).decode(),
            "sha256": hashlib.sha256(names + b"\n" + data).hexdigest()}


if __name__ == "__main__":
    with urllib.request.urlopen(SOURCE, timeout=25) as response:
        db = generate(response.read().decode("utf8"))
    (ROOT / "regions.json").write_text(json.dumps(db, ensure_ascii=False), encoding="utf8")

