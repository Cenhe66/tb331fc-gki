#!/usr/bin/env python3
"""Pack a raw arm64 Image into the TB331FC boot_a boot image format.

The stock boot_a image is Android boot header v4 with:
  - kernel at page offset 4096
  - ramdisk_size = 0 (ramdisk lives in init_boot_a / vendor_boot_a)
  - empty cmdline
  - no signature
We keep the stock header page (updating kernel_size) and append the newly
built Image, padded to the full 96 MiB boot_a partition size.
"""
import argparse
import hashlib
import struct
import sys

PAGE = 4096


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--header", required=True, help="first 4096 bytes of stock boot_a.img")
    ap.add_argument("--kernel", required=True, help="raw arm64 Image")
    ap.add_argument("--output", required=True)
    ap.add_argument("--partition-size", type=int, default=100663296)
    args = ap.parse_args()

    with open(args.header, "rb") as f:
        hdr = bytearray(f.read())
    if len(hdr) < 4096:
        hdr += b"\x00" * (4096 - len(hdr))
    hdr = hdr[:4096]
    if hdr[:8] != b"ANDROID!":
        sys.exit("bad header: missing ANDROID! magic")
    header_version = struct.unpack_from("<I", hdr, 40)[0]
    if header_version != 4:
        sys.exit(f"unexpected header_version {header_version}, expected 4")
    stock_ramdisk = struct.unpack_from("<I", hdr, 12)[0]
    if stock_ramdisk != 0:
        sys.exit(f"unexpected stock ramdisk_size {stock_ramdisk}, expected 0")
    sig_size = struct.unpack_from("<I", hdr, 1580)[0]
    if sig_size != 0:
        sys.exit(f"unexpected header signature_size {sig_size}")

    with open(args.kernel, "rb") as f:
        kernel = f.read()
    if len(kernel) < 0x40:
        sys.exit("kernel Image too short")
    if kernel[0x38:0x3C] != b"ARMd":
        sys.exit(
            "kernel does not look like a raw arm64 Image "
            f"(expected ARMd magic at 0x38, got {kernel[0x38:0x3C]!r})"
        )
    # Sanity: ARM64 Image load offset/size fields are little-endian at 0x08/0x10
    text_offset = struct.unpack_from("<Q", kernel, 0x08)[0]
    image_size = struct.unpack_from("<Q", kernel, 0x10)[0]
    flags = struct.unpack_from("<Q", kernel, 0x18)[0]
    print(f"kernel: {len(kernel)} bytes, text_offset=0x{text_offset:x}, "
          f"image_size=0x{image_size:x}, flags=0x{flags:x}")

    struct.pack_into("<I", hdr, 8, len(kernel))
    # os_version stays as stock (0), cmdline stays empty, ramdisk_size stays 0,
    # reserved fields untouched.

    out = bytearray(hdr)
    out += kernel
    if len(out) % PAGE:
        out += b"\x00" * (PAGE - (len(out) % PAGE))
    if len(out) > args.partition_size:
        sys.exit(
            f"boot image {len(out)} exceeds partition size {args.partition_size}"
        )
    out += b"\x00" * (args.partition_size - len(out))

    with open(args.output, "wb") as f:
        f.write(out)
    sha = hashlib.sha256(out).hexdigest()
    print(f"wrote {args.output}: {len(out)} bytes")
    print(f"sha256: {sha}")


if __name__ == "__main__":
    main()
