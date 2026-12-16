#!/usr/bin/env python3
"""Sanity-check a downloaded TB331FC boot image before flashing.

Usage:
    python verify_artifact.py boot_tb331fc_custom.img [out/arch/arm64/boot/Image]
"""
import hashlib
import struct
import sys

PARTITION_SIZE = 100663296  # 96 MiB, boot_a on TB331FC


def main():
    if len(sys.argv) < 2:
        sys.exit(
            "usage: python verify_artifact.py "
            "boot_tb331fc_custom.img [out/arch/arm64/boot/Image]"
        )
    path = sys.argv[1]
    data = open(path, "rb").read()
    fails = []

    def check(cond, msg):
        print(("OK   " if cond else "FAIL ") + msg)
        if not cond:
            fails.append(msg)

    check(len(data) == PARTITION_SIZE, f"file size {len(data)} == {PARTITION_SIZE}")
    if len(data) < 4096:
        sys.exit("file is too small to contain a boot header")
    check(data[:8] == b"ANDROID!", "ANDROID! magic")
    kernel_size, ramdisk_size, os_version, header_size = struct.unpack_from(
        "<IIII", data, 8
    )
    header_version = struct.unpack_from("<I", data, 40)[0]
    sig_size = struct.unpack_from("<I", data, 1580)[0]
    check(header_version == 4, f"header_version == 4 (got {header_version})")
    check(ramdisk_size == 0, f"ramdisk_size == 0 (got {ramdisk_size})")
    check(header_size >= 1584, f"header_size >= 1584 (got {header_size})")
    check(sig_size == 0, f"signature_size == 0 (got {sig_size})")

    kernel = data[4096:4096 + kernel_size]
    check(len(kernel) == kernel_size, f"kernel_size {kernel_size} bytes present")
    if len(kernel) >= 0x40:
        check(kernel[0x38:0x3C] == b"ARMd", "raw arm64 Image magic ARMd at 0x38")
        text_offset = struct.unpack_from("<Q", kernel, 0x08)[0]
        image_size = struct.unpack_from("<Q", kernel, 0x10)[0]
        print(f"     text_offset=0x{text_offset:x} image_size=0x{image_size:x}")
        check(image_size <= 0x10000000, "image_size looks sane (<256 MiB)")
    check(4096 + kernel_size <= PARTITION_SIZE, "kernel fits in boot_a")
    print(f"     sha256 boot = {hashlib.sha256(data).hexdigest()}")
    print(f"     sha256 kern = {hashlib.sha256(kernel).hexdigest()}")

    if len(sys.argv) > 2:
        img = open(sys.argv[2], "rb").read()
        check(img == kernel, "external Image is byte-identical to embedded kernel")
        print(f"     sha256 img  = {hashlib.sha256(img).hexdigest()}")

    if fails:
        print(f"\n{len(fails)} check(s) FAILED - do not flash")
        return 1
    print("\nAll checks passed.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
