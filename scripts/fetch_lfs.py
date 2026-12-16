#!/usr/bin/env python3
"""Replace Git LFS pointer files in an extracted prebuilt toolchain.

The LeafOS mirror of the AOSP clang r450784e prebuilt stores a few large
binaries with Git LFS. GitHub's source archive contains only the pointer
files, so the compiler (`bin/clang-14`) and `libclang-cpp.so.14git` must be
downloaded from the repository's LFS endpoint.
"""
import argparse
import hashlib
import json
import os
import shutil
import sys
import urllib.request

UA = "tb331fc-gki-build/1.0"


def http_json(url, payload):
    data = json.dumps(payload).encode()
    req = urllib.request.Request(
        url,
        data=data,
        headers={
            "Accept": "application/vnd.git-lfs+json",
            "Content-Type": "application/vnd.git-lfs+json",
            "User-Agent": UA,
        },
        method="POST",
    )
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.load(r)


def parse_pointer(path):
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        text = f.read(500)
    if not text.startswith("version https://git-lfs.github.com/spec/v1"):
        return None
    oid = size = None
    for line in text.splitlines():
        if line.startswith("oid sha256:"):
            oid = line.split(":", 1)[1].strip()
        elif line.startswith("size "):
            size = int(line.split(" ", 1)[1].strip())
    if not oid or size is None:
        raise SystemExit(f"unparsable LFS pointer: {path}")
    return oid, size


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True, help="owner/name")
    ap.add_argument("--dest", required=True)
    ap.add_argument("paths", nargs="+")
    args = ap.parse_args()

    wanted = []
    for rel in args.paths:
        p = os.path.join(args.dest, *rel.split("/"))
        if not os.path.exists(p):
            raise SystemExit(f"missing file after extraction: {p}")
        ptr = parse_pointer(p)
        if ptr is None:
            print(f"already real file, leaving alone: {rel}")
            continue
        oid, size = ptr
        print(f"LFS pointer: {rel} oid={oid[:12]}... size={size}")
        wanted.append((rel, p, oid, size))

    if not wanted:
        print("No LFS objects to fetch.")
        return 0

    url = f"https://github.com/{args.repo}.git/info/lfs/objects/batch"
    resp = http_json(
        url,
        {
            "operation": "download",
            "transfers": ["basic"],
            "objects": [{"oid": oid, "size": size} for _, _, oid, size in wanted],
        },
    )
    by_oid = {o["oid"]: o for o in resp.get("objects", [])}
    for rel, path, oid, size in wanted:
        obj = by_oid.get(oid)
        if not obj or "download" not in obj.get("actions", {}):
            raise SystemExit(f"LFS batch response has no download for {rel}: {obj}")
        href = obj["actions"]["download"]["href"]
        tmp = path + ".lfs-download"
        print(f"downloading {rel} ({size} bytes)...")
        req = urllib.request.Request(href, headers={"User-Agent": UA})
        sha = hashlib.sha256()
        got = 0
        with urllib.request.urlopen(req, timeout=300) as r, open(tmp, "wb") as f:
            while True:
                chunk = r.read(1024 * 1024)
                if not chunk:
                    break
                f.write(chunk)
                sha.update(chunk)
                got += len(chunk)
        if got != size:
            raise SystemExit(f"size mismatch for {rel}: got {got}, want {size}")
        if sha.hexdigest() != oid:
            raise SystemExit(f"sha256 mismatch for {rel}")
        os.replace(tmp, path)
        if rel.startswith("bin/"):
            os.chmod(path, 0o755)
        else:
            os.chmod(path, 0o644)
        print(f"OK {rel}")

    return 0


if __name__ == "__main__":
    sys.exit(main())
