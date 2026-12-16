# TB331FC (Lenovo XiaoXin Pad 2024) Droidspaces GKI kernel build

Target device: Lenovo TB331FC, running ported HyperOS 2.0.4.0 + ZUI 16 vendor.
Kernel source: AOSP ACK `android13-5.15`, exact commit
`5682afbff3e05dd498ad1323704730374ef95383` (same as stock running kernel
`5.15.123-android13-8-00044-g5682afbff3e0-ab11501453`).

## What the workflow does

1. Fetches `aosp-mirror/kernel_common` at the exact stock commit (tarball).
2. Fetches AOSP clang r450784e (14.0.7) from the LeafOS mirror.
3. Applies all `patches/0*.patch` in order:
   - `001.GKI-below-6.12-fix_sysvipc_kabi_6_7_8.patch`: Droidspaces official
     GKI SYSVIPC kABI padding patch.
   - `002.loop-use-backing-file-creds.patch`: runs loop backing-file I/O with
     the backing file opener's credentials (`file->f_cred`) instead of the
     kworker's kernel credentials. Without it, SELinux `security_file_permission`
     rejects buffered loop reads/writes in kworker context (`u:r:kernel:s0`)
     with `-EACCES` -> `-EIO`, breaking ext4/f2fs container image mounts.
     Only internal `loop.c` request handling changes; no exported symbol or
     struct layout is affected.
4. Uses `configs/tb331fc_defconfig` = the stock device `/proc/config.gz`
   (also committed as `configs/stock_running.config.txt`) plus the official
   Droidspaces GKI option list. `LTO_CLANG_FULL` is switched to Thin and
   `TRIM_UNUSED_KSYMS` is disabled. `DEBUG_INFO`/`DEBUG_INFO_DWARF4`/BTF
   (including `DEBUG_INFO_BTF_MODULES`) stay ON: they add `btf_data_size` and
   `btf_data` to `struct module`, which is reachable from many exported
   symbols' type graphs and would otherwise change thousands of kABI CRCs.
   `CONFIG_LOCALVERSION` reproduces the stock uname string, and
   `LOCALVERSION=""` is exported during the build so `setlocalversion` does
   not append a spurious `+`. `config_diff.txt` in the artifact shows every
   single change versus the running stock kernel.
5. Builds raw `arch/arm64/boot/Image` with `make O=out ... Image`.
6. Validates `out/vmlinux.symvers` against the full stock kernel export table
   (`crc_expected/stock_kernel_exports.json`, 7750 symbols extracted from the
   stock Image) and every symbol imported by the 454 vendor kernel modules
   (also 1040 symbols provided by other vendor `.ko` files and 10 `zs_*`
   symbols absent from both the stock kernel and all vendor modules are
   reported as informational).
   **The boot image is only packed if 0 stock exports are missing/changed
   and 0 vendor-required kernel symbols have a different CRC.**
7. Packs the stock boot header v4 (no ramdisk, empty cmdline) + new Image
   into `boot_tb331fc_custom.img` (96 MiB, same as boot_a partition).
8. Uploads artifacts: boot image, raw Image, `out/vmlinux.symvers`, `.config`
   copies, CRC report, config diff, build log.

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
