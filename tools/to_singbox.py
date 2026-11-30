#!/usr/bin/env python3
"""Convert built geosite.dat / geoip.dat into sing-box rule-sets.

Reads the V2Ray protobuf artifacts produced by build.py (same directory) and
writes sing-box rule-set sources plus, optionally, compiled binary rule-sets:

    dist/singbox/<category>.domain.json   sing-box source (version 3)
    dist/singbox/<category>.ip.json
    dist/singbox/<category>.domain.srs    binary, when --compile is given
    dist/singbox/singbox-manifest.json    counts, skipped entries, toolchain

Domain type mapping (V2Ray -> sing-box headless rule):
    FULL (3)        -> domain
    ROOT_DOMAIN (2) -> domain_suffix
    PLAIN (0)       -> domain_keyword
    REGEXP (1)      -> domain_regex

Entries carrying V2Ray attributes (e.g. @cn, @ads) are skipped: sing-box headless
rules have no attribute matching, keeping them would silently change semantics.
GeoIP categories marked inverse are skipped for the same reason. Both cases are
counted per category in the manifest instead of disappearing silently.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import shutil
import subprocess
import sys

sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent.parent))
from build import decode_geosite, decode_geoip, PLAIN, REGEXP, ROOT_DOMAIN, FULL  # noqa: E402

FIELD = {FULL: "domain", ROOT_DOMAIN: "domain_suffix", PLAIN: "domain_keyword", REGEXP: "domain_regex"}
ORDER = ["domain", "domain_suffix", "domain_keyword", "domain_regex", "ip_cidr"]


def convert_domains(entries):
    buckets = {k: [] for k in ORDER}
    seen = set()
    skipped_attrs = 0
    for typ, value, attrs in entries:
        if attrs:
            skipped_attrs += 1
            continue
        field = FIELD.get(typ)
        if not field or not value:
            continue
        key = (field, value)
        if key in seen:
            continue
        seen.add(key)
        buckets[field].append(value)
    rules = [{f: buckets[f]} for f in ORDER if buckets[f]]
    return rules, skipped_attrs


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--geosite", default="dist/geosite.dat")
    ap.add_argument("--geoip", default="dist/geoip.dat")
    ap.add_argument("--out", default="dist/singbox")
    ap.add_argument("--version", type=int, default=3, help="sing-box source version (3 = sing-box 1.11+)")
    ap.add_argument("--compile", action="store_true", help="also compile .srs with the sing-box binary on PATH")
    args = ap.parse_args(argv)

    out = pathlib.Path(args.out)
    if out.exists():
        shutil.rmtree(out)
    out.mkdir(parents=True)

    singbox = shutil.which("sing-box") if args.compile else None
    if args.compile and not singbox:
        sys.exit("--compile requested but sing-box is not on PATH")

    stats = {"version": args.version, "compiled": bool(singbox), "categories": {}}

    def emit(name, payload, kind):
        src = out / f"{name}.{kind}.json"
        src.write_text(json.dumps({"version": args.version, "rules": payload}, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        if singbox:
            subprocess.run([singbox, "rule-set", "compile", "-o", str(out / f"{name}.{kind}.srs"), str(src)],
                           check=True, stdout=subprocess.DEVNULL)

    geosite = decode_geosite(pathlib.Path(args.geosite).read_bytes())
    for tag, entries in sorted(geosite.items()):
        rules, skipped_attrs = convert_domains(entries)
        if not rules:
            continue
        emit(tag, rules, "domain")
        counts = {list(r)[0]: len(list(r.values())[0]) for r in rules}
        stats["categories"].setdefault(tag, {})["domain"] = {"counts": counts, "skipped_attrs": skipped_attrs}

    geoip = decode_geoip(pathlib.Path(args.geoip).read_bytes())
    for tag, (networks, inverse) in sorted(geoip.items()):
        if inverse:
            stats["categories"].setdefault(tag, {})["ip"] = {"skipped_inverse": True}
            continue
        if not networks:
            continue
        cidrs = sorted(str(n) for n in networks)
        emit(tag, [{"ip_cidr": cidrs}], "ip")
        stats["categories"].setdefault(tag, {})["ip"] = {"counts": {"ip_cidr": len(cidrs)}, "skipped_inverse": False}

    (out / "singbox-manifest.json").write_text(json.dumps(stats, ensure_ascii=False, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    dom = sum(1 for v in stats["categories"].values() if "domain" in v)
    ip = sum(1 for v in stats["categories"].values() if "ip" in v)
    print(f"sing-box rule-sets: {dom} domain + {ip} ip categories -> {out}")


if __name__ == "__main__":
    main()
