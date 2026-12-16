#!/usr/bin/env python3
"""Fail early if the generated .config lost any required option."""
import argparse
import re
import sys

REQUIRED_Y = [
    # Droidspaces GKI core list
    "CONFIG_SYSVIPC",
    "CONFIG_POSIX_MQUEUE",
    "CONFIG_IPC_NS",
    "CONFIG_PID_NS",
    "CONFIG_USER_NS",
    "CONFIG_DEVTMPFS",
    "CONFIG_NETFILTER_XT_MATCH_ADDRTYPE",
    "CONFIG_IP6_NF_NAT",
    "CONFIG_IP6_NF_TARGET_MASQUERADE",
    "CONFIG_MACVLAN",
    "CONFIG_IP_NF_TARGET_REJECT",
    "CONFIG_IP6_NF_TARGET_REJECT",
    "CONFIG_NETFILTER_XT_TARGET_LOG",
    "CONFIG_NETFILTER_XT_MATCH_RECENT",
    "CONFIG_IP_SET",
    "CONFIG_IP_SET_HASH_IP",
    "CONFIG_IP_SET_HASH_NET",
    "CONFIG_NETFILTER_XT_SET",
    "CONFIG_TMPFS_POSIX_ACL",
    "CONFIG_TMPFS_XATTR",
    # Existing required base pieces that must stay on
    "CONFIG_NAMESPACES",
    "CONFIG_UTS_NS",
    "CONFIG_NET_NS",
    "CONFIG_SECCOMP",
    "CONFIG_SECCOMP_FILTER",
    "CONFIG_CGROUPS",
    "CONFIG_MEMCG",
    "CONFIG_MEMCG_SWAP",
    "CONFIG_CPUSETS",
    "CONFIG_CGROUP_CPUACCT",
    "CONFIG_CGROUP_FREEZER",
    "CONFIG_CGROUP_SCHED",
    "CONFIG_FAIR_GROUP_SCHED",
    "CONFIG_OVERLAY_FS",
    "CONFIG_FUSE_FS",
    "CONFIG_TUN",
    "CONFIG_VETH",
    "CONFIG_BRIDGE",
    "CONFIG_BLK_DEV_LOOP",
    "CONFIG_EXT4_FS",
    "CONFIG_MODVERSIONS",
    "CONFIG_LTO_CLANG",
    "CONFIG_LTO_CLANG_THIN",
    "CONFIG_CFI_CLANG",
    # Must stay on to match the stock struct module layout: BTF_MODULES adds
    # btf_data_size/btf_data fields, and struct module is reachable from many
    # exported symbols' type graphs (device_driver, file_operations, ...).
    "CONFIG_DEBUG_INFO",
    "CONFIG_DEBUG_INFO_DWARF4",
    "CONFIG_DEBUG_INFO_BTF",
    "CONFIG_DEBUG_INFO_BTF_MODULES",
]

REQUIRED_NOT_SET = [
    # These break the GKI kABI and are intentionally left off
    "CONFIG_CFS_BANDWIDTH",
    "CONFIG_CGROUP_PIDS",
    # We must not auto-mount devtmpfs over Android's /dev
    "CONFIG_DEVTMPFS_MOUNT",
    # Do not let the build trim exports needed by vendor modules
    "CONFIG_TRIM_UNUSED_KSYMS",
    # NF_TABLES embeds struct netns_nftables inside struct net, shifting the
    # offsets of net->gen / net->bpf / net->xfrm. Vendor modules (cfg80211,
    # qcacld, ...) are compiled against the stock layout and call the inline
    # net_generic(), so enabling it corrupts their per-net lookups at runtime.
    # Module.symvers CRC checks cannot detect layout shifts like this.
    "CONFIG_NF_TABLES",
    "CONFIG_NF_TABLES_INET",
    "CONFIG_NF_TABLES_IPV4",
    "CONFIG_NF_TABLES_IPV6",
    "CONFIG_NF_TABLES_ARP",
    "CONFIG_NF_TABLES_BRIDGE",
    "CONFIG_NFT_COMPAT",
    "CONFIG_NFT_CT",
    "CONFIG_NFT_COUNTER",
    "CONFIG_NFT_LOG",
    "CONFIG_NFT_LIMIT",
    "CONFIG_NFT_NAT",
    "CONFIG_NFT_MASQ",
    "CONFIG_NFT_REDIR",
    "CONFIG_NFT_REJECT",
    "CONFIG_NFT_REJECT_INET",
    "CONFIG_NFT_HASH",
    "CONFIG_NFT_QUEUE",
    "CONFIG_NFT_QUOTA",
    "CONFIG_NFT_OBJREF",
    "CONFIG_NFT_NUMGEN",
    "CONFIG_NFT_FIB",
    "CONFIG_NFT_FIB_INET",
    # Same reasoning: inserts SKB_EXT_BRIDGE_NF at the head of enum skb_ext_id
    "CONFIG_BRIDGE_NETFILTER",
    "CONFIG_NF_CONNTRACK_BRIDGE",
]

# Optional knobs whose absence is reported but not fatal (for the first build
# we want them all on; this list is deliberately empty).
OPTIONAL = []


def load(path):
    values = {}
    with open(path, "r", encoding="utf-8", errors="replace") as f:
        for raw in f:
            line = raw.strip()
            m = re.match(r"^(CONFIG_[A-Z0-9_]+)=(.*)$", line)
            if m:
                values[m.group(1)] = m.group(2)
                continue
            m = re.match(r"^# (CONFIG_[A-Z0-9_]+) is not set$", line)
            if m:
                values[m.group(1)] = "n"
    return values


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("config")
    args = ap.parse_args()
    v = load(args.config)

    errors = []
    for k in REQUIRED_Y:
        if k in OPTIONAL:
            continue
        val = v.get(k)
        if val != "y":
            errors.append(f"required {k}=y, got {val!r}")
    for k in REQUIRED_NOT_SET:
        val = v.get(k, "n")
        if val not in ("n", None):
            errors.append(f"must NOT be enabled {k}, got {val!r}")

    print(f"Config file: {args.config} ({len(v)} symbols)")
    for k in (
        "CONFIG_SYSVIPC",
        "CONFIG_POSIX_MQUEUE",
        "CONFIG_IPC_NS",
        "CONFIG_PID_NS",
        "CONFIG_USER_NS",
        "CONFIG_DEVTMPFS",
        "CONFIG_MACVLAN",
        "CONFIG_IP6_NF_NAT",
        "CONFIG_IP6_NF_TARGET_MASQUERADE",
        "CONFIG_NETFILTER_XT_MATCH_ADDRTYPE",
        "CONFIG_NF_TABLES",
        "CONFIG_BRIDGE_NETFILTER",
        "CONFIG_NFT_COMPAT",
        "CONFIG_TMPFS_XATTR",
        "CONFIG_TMPFS_POSIX_ACL",
        "CONFIG_CFS_BANDWIDTH",
        "CONFIG_CGROUP_PIDS",
        "CONFIG_LTO_CLANG_THIN",
        "CONFIG_LTO_CLANG_FULL",
        "CONFIG_DEBUG_INFO",
        "CONFIG_TRIM_UNUSED_KSYMS",
        "CONFIG_LOCALVERSION",
    ):
        print(f"  {k}={v.get(k, 'n')}")

    if errors:
        print("\nCONFIG CHECK FAILED:")
        for e in errors:
            print("  - " + e)
        print(
            "\nNote: an option may have been silently disabled by Kconfig "
            "dependencies. Check the listed CONFIG symbols' dependencies in the "
            "kernel Kconfig and update configs/tb331fc_defconfig."
        )
        return 1
    print("OK: config check PASSED.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
