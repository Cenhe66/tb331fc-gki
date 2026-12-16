#!/usr/bin/env python3
"""Validate a freshly built kernel's exported symbol CRCs against the device.

Two independent checks are performed:

1. Every symbol exported by the stock TB331FC kernel Image must still be
   exported by our kernel with the exact same CRC.  The stock kernel had
   CONFIG_TRIM_UNUSED_KSYMS=y, so its 7750 exports are the full set of symbols
   that any module built for the stock kernel can possibly import from it.
   Our build disables the trimming (so it is a superset), but every stock
   export must remain present and CRC-identical.

2. Every symbol imported by the 454 vendor modules (3587 unique symbols) that
   is supplied by the kernel must match the CRC in the module's __versions
   section.  Symbols whose provider is another vendor module, or that are not
   exported by either vmlinux or any discovered vendor module, are reported
   but are not kernel ABI obligations.

The script exits non-zero if any stock kernel export is missing or has a
different CRC, or if any vendor-required symbol present in vmlinux has a
different CRC.
"""
import argparse
import json
import sys
from pathlib import Path


def parse_symvers(path):
    """Parse a symvers dump.

    Two field orders exist in the wild:
      standard 5.15 modpost:  crc <TAB> module <TAB> symbol <TAB> export <TAB> ns
      Android ACK variant:    crc <TAB> symbol <TAB> module <TAB> export <TAB> ns
    Detect per line: the vmlinux module name is the giveaway.
    """
    syms = {}
    bad = 0
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for line in f:
            line = line.rstrip("\r\n")
            if not line.strip() or line.lstrip().startswith("#"):
                continue
            parts = line.split("\t")
            if len(parts) < 3:
                parts = line.split()
            if len(parts) < 3:
                bad += 1
                continue
            crc_s = parts[0]
            if parts[1] in ("vmlinux", ""):
                sym = parts[2]
            else:
                sym = parts[1]
            try:
                crc = int(crc_s, 0) & 0xFFFFFFFF
            except ValueError:
                bad += 1
                continue
            syms[sym] = crc
    return syms, bad


def main():
    default_dir = Path(__file__).resolve().parent.parent / "crc_expected"
    ap = argparse.ArgumentParser()
    ap.add_argument("symvers")
    ap.add_argument("expected_json")
    ap.add_argument(
        "--stock-exports",
        default=str(default_dir / "stock_kernel_exports.json"),
        help="symbol -> CRC table extracted from the stock kernel Image",
    )
    ap.add_argument(
        "--module-exports",
        default=str(default_dir / "module_exports.json"),
        help="symbols exported by the vendor modules themselves",
    )
    ap.add_argument("--report", default=None)
    ap.add_argument("--max-print", type=int, default=60)
    args = ap.parse_args()

    with open(args.expected_json, "r", encoding="utf-8") as f:
        expected = json.load(f)["symbols"]
    with open(args.stock_exports, "r", encoding="utf-8") as f:
        stock = json.load(f)["symbols"]
    with open(args.module_exports, "r", encoding="utf-8") as f:
        mod_export_list = json.load(f)
    module_exports = set(mod_export_list)

    built, bad_lines = parse_symvers(args.symvers)

    # 1. Full stock-kernel ABI surface.
    stock_missing = sorted(s for s in stock if s not in built)
    stock_mismatched = sorted(
        (s, stock[s], built[s])
        for s in stock
        if s in built and built[s] != stock[s]
    )

    # 2. Vendor module requirements.
    vendor_present = sorted(s for s in expected if s in built)
    vendor_missing = sorted(s for s in expected if s not in built)
    vendor_mismatched = sorted(
        (s, expected[s], built[s])
        for s in expected
        if s in built and built[s] != expected[s]
    )
    vendor_missing_module = [
        s for s in vendor_missing if s in module_exports
    ]
    vendor_missing_other = [
        s for s in vendor_missing if s not in module_exports
    ]

    lines = []
    lines.append(f"symvers exported symbols        : {len(built)}")
    lines.append(f"bad symvers lines               : {bad_lines}")
    lines.append(f"stock kernel exported symbols   : {len(stock)}")
    lines.append(f"stock symbols missing           : {len(stock_missing)}")
    lines.append(f"stock symbol CRC mismatches     : {len(stock_mismatched)}")
    lines.append(f"vendor required symbols         : {len(expected)}")
    lines.append(f"vendor symbols present in kern  : {len(vendor_present)}")
    lines.append(f"vendor kernel CRC mismatches    : {len(vendor_mismatched)}")
    lines.append(f"vendor symbols from other .ko   : {len(vendor_missing_module)}")
    lines.append(
        f"vendor symbols not in kern/.ko  : {len(vendor_missing_other)}"
    )

    if stock_mismatched:
        lines.append("")
        lines.append("First stock symbol CRC mismatches:")
        for s, e, b in stock_mismatched[: args.max_print]:
            lines.append(f"  {s}: stock=0x{e:08x} built=0x{b:08x}")
    if stock_missing:
        lines.append("")
        lines.append("First missing stock kernel exports:")
        for s in stock_missing[: args.max_print]:
            lines.append(f"  {s} (stock CRC 0x{stock[s]:08x})")
    if vendor_mismatched:
        lines.append("")
        lines.append("First vendor kernel CRC mismatches:")
        for s, e, b in vendor_mismatched[: args.max_print]:
            lines.append(f"  {s}: expected=0x{e:08x} built=0x{b:08x}")
    if vendor_missing_other:
        lines.append("")
        lines.append(
            "Vendor symbols not exported by vmlinux or vendor modules "
            "(also absent from stock kernel):"
        )
        for s in vendor_missing_other[: args.max_print]:
            lines.append(f"  {s} (expected CRC 0x{expected[s]:08x})")

    failed = bool(stock_missing or stock_mismatched or vendor_mismatched)

    report = "\n".join(lines) + "\n"
    print(report)
    if args.report:
        with open(args.report, "w", encoding="utf-8", newline="\n") as f:
            f.write(report)
        data = {
            "built_symbols": len(built),
            "stock_symbols": len(stock),
            "stock_missing": stock_missing,
            "stock_mismatched": [
                {"symbol": s, "stock": e, "built": b}
                for s, e, b in stock_mismatched
            ],
            "required_symbols": len(expected),
            "vendor_missing_from_kernel": vendor_missing,
            "vendor_missing_from_kernel_module_exported": vendor_missing_module,
            "vendor_missing_from_kernel_other": vendor_missing_other,
            "vendor_mismatched": [
                {"symbol": s, "expected": e, "built": b}
                for s, e, b in vendor_mismatched
            ],
        }
        with open(args.report + ".json", "w", encoding="utf-8", newline="\n") as f:
            json.dump(data, f, indent=2, sort_keys=True)

    if failed:
        print(
            "ERROR: kABI/CRC check FAILED. Do NOT flash this kernel.",
            file=sys.stderr,
        )
        return 1
    print(
        "OK: kABI/CRC check PASSED (all stock exports and all "
        "kernel-provided vendor symbols match)."
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
