"""Inspect the exact Figshare ZIP without extracting files. Python 3.9+."""
import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
import zipfile

EXPECTED_SHA = "c0ccebea568612f5445b70c3baa7ce659935a949e5cc8f345a0af907739fa6f3"
EXPECTED_SIZE = 209685111

def inspect(path):
    path = Path(path)
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    size, sha = path.stat().st_size, digest.hexdigest()
    if size != EXPECTED_SIZE or sha != EXPECTED_SHA:
        raise ValueError(f"Not the exact repository LFS object: bytes={size}, sha256={sha}. Run git lfs pull and retry.")
    entries = []
    with zipfile.ZipFile(path) as archive:
        bad = archive.testzip()
        if bad is not None:
            raise ValueError(f"ZIP CRC verification failed for {bad}")
        for info in archive.infolist():
            if info.is_dir():
                continue
            item = {"path": info.filename, "bytes": info.file_size,
                    "compressed_bytes": info.compress_size, "crc32": f"{info.CRC:08x}"}
            ext = Path(info.filename).suffix.lower()
            if ext in {".csv", ".tsv", ".txt"}:
                try:
                    with archive.open(info) as f:
                        # Only read a small prefix; do not expose complete raw rows.
                        raw = f.read(65536)
                    sample = raw.decode("utf-8-sig", errors="strict")
                    lines = sample.splitlines()
                    if lines:
                        if ext == ".txt":
                            item["first_line_preview"] = lines[0][:300]
                        else:
                            delimiter = "\t" if ext == ".tsv" else ","
                            try:
                                delimiter = csv.Sniffer().sniff(sample[:8192], delimiters=",;\t").delimiter
                            except csv.Error:
                                pass
                            item["delimiter"] = delimiter
                            item["header"] = next(csv.reader(io.StringIO(sample), delimiter=delimiter))
                except (UnicodeError, csv.Error) as exc:
                    item["header_error"] = str(exc)
            entries.append(item)
    return {"archive": path.name, "sha256": sha, "bytes": size,
            "crc_check": "passed", "file_count": len(entries),
            "total_uncompressed_bytes": sum(e["bytes"] for e in entries),
            "entries": entries,
            "note": "Inventory and header inspection only; no units, session counts, or power calibration inferred from filenames."}

if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("archive")
    parser.add_argument("--out", default="ai_power_inventory.json")
    args = parser.parse_args()
    result = inspect(args.archive)
    Path(args.out).write_text(json.dumps(result, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")
    print(f"Verified {result['file_count']} files. Inventory: {args.out}")
