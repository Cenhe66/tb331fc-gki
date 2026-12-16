# Changelog

## v1.0.0 — 2026-12-16

对应提交 `affe6e1`，CI run `49766912404`。

### 新增 / 功能

- 基于 AOSP ACK `android13-5.15` commit `5682afbff3e05dd498ad1323704730374ef95383` 的 GitHub Actions 可复现构建流程。
- 固件配置补齐 Droidspaces 所需 GKI 能力（SYSVIPC、POSIX_MQUEUE、PID/IPC/USER/UTS/NET namespaces、DEVTMPFS、MACVLAN、IP6_NF_NAT/MASQUERADE、NETFILTER_XT_MATCH_ADDRTYPE、IP_SET、TMPFS_XATTR/POSIX_ACL 等）。
- 补丁 `001.GKI-below-6.12-fix_sysvipc_kabi_6_7_8.patch`：官方 SYSVIPC kABI padding，避免启用 SYSVIPC 破坏 kABI。
- 补丁 `002.loop-use-backing-file-creds.patch`：在 loop worker 执行 backing file I/O 时使用文件打开者凭据，修复 SELinux Enforcing 下 buffered loop 读写的 `-EACCES` → `-EIO`，解决 Droidspaces 稀疏镜像挂载失败。
- kABI/CRC 门禁：校验全部 7750 个 stock 内核导出符号及 454 个 vendor 模块依赖符号；校验失败则不打包、不上传可用镜像。
- 96 MiB `boot_a` 镜像打包脚本与刷前校验脚本 `scripts/verify_artifact.py`。
- 新增项目介绍与使用文档：`README.md`、`docs/ARTIFACT.md`、`docs/COMPATIBILITY.md`、`docs/VERIFICATION.md`。
- 发布 GitHub Releases 刷机包 `tb331fc-droidspaces-gki-v1.0.0.zip`，内含 boot 镜像、校验脚本、CRC 报告、配置差异与精简刷机说明。

### 配置与构建细节

- 保留 `DEBUG_INFO` / `DEBUG_INFO_DWARF4` / `DEBUG_INFO_BTF` / `DEBUG_INFO_BTF_MODULES`，维持 `struct module` 布局与 stock kABI CRC。
- `LTO_CLANG_FULL` → `LTO_CLANG_THIN`；关闭 `TRIM_UNUSED_KSYMS`。
- `CONFIG_LOCALVERSION` 精确复现原版 uname；构建时导出 `LOCALVERSION=""` 防止追加 `+`。
- 未启用 `CFS_BANDWIDTH`、`CGROUP_PIDS`、`NF_TABLES`、`BRIDGE_NETFILTER`，避免破坏 GKI 5.15 kABI 与 vendor 模块结构布局。

### 验证结果

- 参考产物 `boot_tb331fc_custom.img` SHA-256：`c952d23df772ab9b09ea822cad1bf926d0bc409007685a3ca48fd2cb20470f1c`。
- 实机启动成功，294 个模块加载无错误；Wi‑Fi、触摸、手写笔、extm/ZRAM 正常。
- `droidspaces check --json`：`requirements_met: 1`，仅 `cpu_limit`、`pids_limit` 不支持。
- loop ext4 镜像冷读/挂载/读写/卸载通过；Droidspaces 成功安装并运行 `Debian-xfce-1`（Debian 13），容器联网正常，Docker `26.1.5+dfsg1` / `overlay2` 可用。
- 已知未验证：纯原厂 ZUI 直接兼容性、容器内 XFCE 图形桌面（`enable_x11=0`）。
