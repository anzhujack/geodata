#!/usr/bin/env python3
"""在 dist/assets 目录里生成 manifest.json（文件名 + sha256）。"""
import datetime, hashlib, json, os, sys

target = sys.argv[1] if len(sys.argv) > 1 else "."
os.chdir(target)
files = sorted(f for f in os.listdir(".") if f.endswith(".srs"))
man = {
    "generated_at": datetime.datetime.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ"),
    "count": len(files),
    "files": {f: hashlib.sha256(open(f, "rb").read()).hexdigest() for f in files},
}
with open("manifest.json", "w", encoding="utf-8") as fh:
    fh.write(json.dumps(man, indent=1, sort_keys=True))
print("manifest entries:", len(files))
