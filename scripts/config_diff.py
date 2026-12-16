#!/usr/bin/env python3
"""Print the diff between the stock device config and the generated build config.

Useful for reviewing exactly what changed versus the kernel that shipped on the
tablet (captured from /proc/config.gz).
"""
import argparse
import re
import sys


def load(path):
    v = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            m = re.match(r"^(CONFIG_[A-Z0-9_]+)=(.*)$", line)
            if m:
                v[m.group(1)] = m.group(2)
                continue
            m = re.match(r"^# (CONFIG_[A-Z0-9_]+) is not set$", line)
            if m:
                v[m.group(1)] = "n"
    return v


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("stock")
    ap.add_argument("built")
    args = ap.parse_args()

    stock = load(args.stock)
    built = load(args.built)

    enabled, disabled, changed = [], [], []
    for k in sorted(set(stock) | set(built)):
        a = stock.get(k)
        b = built.get(k)
        if a == b:
            continue
        if a == "n" and b == "y":
            enabled.append(k)
        elif a == "y" and b == "n":
            disabled.append(k)
        elif a is None and b == "y":
            enabled.append(k)
        elif b is None:
            changed.append((k, a, "(removed)"))
        elif a is None:
            changed.append((k, "(absent)", b))
        else:
            changed.append((k, a, b))

    print(f"stock symbols: {len(stock)}  built symbols: {len(built)}")
    print(f"newly enabled : {len(enabled)}")
    print(f"newly disabled: {len(disabled)}")
    print(f"value changed : {len(changed)}")
    print()
    print("== newly enabled ==")
    for k in enabled:
        print(f"+ {k}=y")
    print()
    print("== newly disabled ==")
    for k in disabled:
        print(f"- {k}=n")
    print()
    print("== value changed ==")
    for k, a, b in changed:
        print(f"~ {k}: {a} -> {b}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
