#!/usr/bin/env python3
"""Validate that a freshly built kernel's Module.symvers CRCs match every
exported symbol required by the device's vendor modules (vendor_boot,
vendor_dlkm, system_dlkm).

The expected symbol -> CRC table was extracted from the __versions section
of all 454 modules present on the device. If any required symbol is missing
or has a different CRC, vendor modules will refuse to load, so the build must
not be flashed.
"""
import argparse
import json
import sys


def parse_symvers(path):
    syms = {}
    bad = 0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                parts = line.split()
            if len(parts) < 3:
                bad += 1
                continue
            crc_s, _module, sym = parts[0], parts[1], parts[2]
            try:
                crc = int(crc_s, 0) & 0xFFFFFFFF
            except ValueError:
                bad += 1
                continue
            syms[sym] = crc
    return syms, bad


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("symvers")
    ap.add_argument("expected_json")
    ap.add_argument("--report", default=None)
    ap.add_argument("--max-print", type=int, default=60)
    args = ap.parse_args()

    with open(args.expected_json, "r", encoding="utf-8") as f:
        expected = json.load(f)["symbols"]

    built, bad_lines = parse_symvers(args.symvers)
    missing = sorted(s for s in expected if s not in built)
    mismatched = sorted(
        (s, expected[s], built[s])
        for s in expected
        if s in built and built[s] != expected[s]
    )

    lines = []
    lines.append(f"Module.symvers exported symbols : {len(built)}")
    lines.append(f"bad symvers lines              : {bad_lines}")
    lines.append(f"required symbols (vendor)      : {len(expected)}")
    lines.append(f"missing symbols                : {len(missing)}")
    lines.append(f"CRC mismatches                 : {len(mismatched)}")
    if mismatched:
        lines.append("")
        lines.append("First mismatches (symbol expected=0x... built=0x...):")
        for s, e, b in mismatched[: args.max_print]:
            lines.append(f"  {s}: expected=0x{e:08x} built=0x{b:08x}")
    if missing:
        lines.append("")
        lines.append("First missing symbols:")
        for s in missing[: args.max_print]:
            lines.append(f"  {s} (expected CRC 0x{expected[s]:08x})")

    report = "\n".join(lines) + "\n"
    print(report)
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        with open(args.report + ".json", "w", encoding="utf-8", newline="\n") as f:
            json.dump(
                {
                    "built_symbols": len(built),
                    "required_symbols": len(expected),
                    "missing": missing,
                    "mismatched": [
                        {"symbol": s, "expected": e, "built": b}
                        for s, e, b in mismatched
                    ],
                },
                f,
                indent=2,
                sort_keys=True,
            )

    if missing or mismatched:
        print(
            "ERROR: kABI/CRC check FAILED. Do NOT flash this kernel.",
            file=sys.stderr,
        )
        return 1
    print("OK: kABI/CRC check PASSED (0 missing, 0 mismatched).")
    return 0


if __name__ == "__main__":
    sys.exit(main())
