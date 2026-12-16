# TB331FC (Lenovo XiaoXin Pad 2024) Droidspaces GKI kernel build

Target device: Lenovo TB331FC, running ported HyperOS 2.0.4.0 + ZUI 16 vendor.
Kernel source: AOSP ACK `android13-5.15`, exact commit
`5682afbff3e05dd498ad1323704730374ef95383` (same as stock running kernel
`5.15.123-android13-8-00044-g5682afbff3e0-ab11501453`).

## What the workflow does

1. Fetches `aosp-mirror/kernel_common` at the exact stock commit (tarball).
2. Fetches AOSP clang r450784e (14.0.7) from the LeafOS mirror.
3. Applies `patches/001.GKI-below-6.12-fix_sysvipc_kabi_6_7_8.patch`
   (Droidspaces official GKI SYSVIPC kABI padding patch).
4. Uses `configs/tb331fc_defconfig` = the stock device `/proc/config.gz`
   (also committed as `configs/stock_running.config.txt`) plus the official
   Droidspaces GKI option list; LTO is switched from Full to Thin,
   DEBUG_INFO/BTF and TRIM_UNUSED_KSYMS are off, and `CONFIG_LOCALVERSION`
   reproduces the stock uname string. `config_diff.txt` in the artifact shows
   every single change versus the running stock kernel.
5. Builds raw `arch/arm64/boot/Image` with `make O=out ... Image`.
6. Validates every exported symbol CRC required by all 454 kernel modules
   on the device (237 in vendor_boot ramdisk, 216 in vendor_dlkm, 1 in
   system_dlkm) against the freshly generated `out/Module.symvers`.
   **The boot image is only packed if 0 symbols are missing and 0 CRCs differ.**
7. Packs the stock boot header v4 (no ramdisk, empty cmdline) + new Image
   into `boot_tb331fc_custom.img` (96 MiB, same as boot_a partition).
8. Uploads artifacts: boot image, raw Image, Module.symvers, `.config`,
   CRC report, build log.

## Deliberately NOT enabled

- `CONFIG_CFS_BANDWIDTH` (CPU quota, `--cpus`)
- `CONFIG_CGROUP_PIDS` (process limit, `--pids-limit`)
- `CONFIG_NF_TABLES` / `CONFIG_NFT_*`
- `CONFIG_BRIDGE_NETFILTER` / `CONFIG_NF_CONNTRACK_BRIDGE`

The nftables and bridge-netfilter options were dropped on purpose even though
they build fine: `NF_TABLES` embeds `struct netns_nftables` in `struct net`,
which shifts `net->gen` and every field after it, and `BRIDGE_NETFILTER` adds
`SKB_EXT_BRIDGE_NF` at the head of `enum skb_ext_id`. Vendor modules
(cfg80211, qcacld, ...) are compiled against the stock layout and call the
inline `net_generic()`, so those layout shifts break them at runtime even
though every symbol CRC still matches - CRC checks only see type signatures.
Use the legacy iptables backend inside containers (`iptables-legacy`); modern
`iptables-nft` / `nft` will not work on this kernel.

Enabling either changes scheduler/cgroup struct layouts and breaks the CRC of
thousands of exported symbols on GKI 5.15; vendor modules then refuse to load.
Those two Droidspaces checks will remain unavailable; everything else is
expected to pass.

## Disable lkm4ctr before flashing

In KernelSU Manager disable/uninstall the `lkm4ctr` module before flashing the
new boot image. Keep `droidspaces`, `tb331fc-dt2w`, `tb331fc-extm` enabled.
Do NOT touch `init_boot`, `vendor_boot`, `vendor_dlkm`, `system_dlkm`, `dtbo`
or `vbmeta`.

## Flashing (after downloading the Actions artifact)

Unzip the artifact, then from a PC with fastboot:

```powershell
fastboot devices
fastboot getvar current-slot       # must be: a
fastboot flash boot_a boot_tb331fc_custom.img
fastboot reboot
```

After boot, verify:

```powershell
adb shell uname -r
adb shell /data/local/Droidspaces/bin/droidspaces check --json
```

Expected missing checks: only `cpu_limit` and `pids_limit` (0 -> expected 0).
Everything else (`devtmpfs`, `macvlan`, `ipv6_nat`, `user_ns`, ...) should be 1.

## Recovery

Original backup (kept on the PC): `diag/boot_a.img`. If the device does not
boot, enter fastboot (Vol Down + Power) and run:

```powershell
fastboot flash boot_a boot_a.img
fastboot reboot
```

Then re-enable lkm4ctr if you want to return to the old setup.
