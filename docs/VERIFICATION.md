# 验证记录

本文记录当前版本在 CI 与实机上的验证结果。对应构建：GitHub Actions run `49766912404`，commit `affe6e1`。

## 1. CI 构建与 kABI/CRC 校验

- workflow：`Build TB331FC Droidspaces GKI kernel`
- 运行结果：全部步骤成功（补丁应用、配置检查、`Build kernel Image`、kABI/CRC 校验、打包 boot、上传 artifact）
- 产物 artifact：`tb331fc-gki-build`

`crc_report.txt` 关键输出：

```text
symvers exported symbols        : 14983
bad symvers lines               : 0
stock kernel exported symbols   : 7750
stock symbols missing           : 0
stock symbol CRC mismatches     : 0
vendor required symbols         : 3587
vendor symbols present in kern  : 2537
vendor kernel CRC mismatches    : 0
vendor symbols from other .ko   : 1040
vendor symbols not in kern/.ko  : 10
OK: kABI/CRC check PASSED
```

说明：

- 7750 个原厂内核导出符号全部存在且 CRC 一致；
- 454 个 vendor 模块共依赖 3587 个符号：
  - 2537 个由新内核提供，CRC 全部匹配；
  - 1040 个由其他 vendor `.ko` 提供，非内核 kABI 义务；
  - 10 个 `zs_*` 符号在 stock 内核与 vendor 模块导出中均不存在，属于信息项（与原始基线一致）。

`check_config.py` 通过；`verify_artifact.py` 检查全部 OK：96 MiB、`ANDROID!`、header v4、`ramdisk_size=0`、`signature_size=0`、`ARMd` 位于 0x38、内嵌内核与外部 `Image` 逐字节一致。

产物校验和：

```text
c952d23df772ab9b09ea822cad1bf926d0bc409007685a3ca48fd2cb20470f1c  boot_tb331fc_custom.img
7b2febddce5760486bb5fd1ac2f09af226cc1808c08d5db750283816b02bcbca  out/arch/arm64/boot/Image
b7c6b258914fc224d4b10c89a8b843bfd65d44f89d789bf3d51ce9051e16b733  out/vmlinux.symvers
```

## 2. 刷机与系统健康检查

刷入方式：`fastboot flash boot_a boot_tb331fc_custom.img`（当前槽位 `_a`，Bootloader 已解锁）。

| 检查项 | 结果 |
| --- | --- |
| 内核版本 | `Linux localhost 5.15.123-android13-8-00044-g5682afbff3e0-ab11501453 #1 SMP PREEMPT ... aarch64 Toybox`（无多余 `+`） |
| 已加载模块 | `/proc/modules` 共 294 个 |
| 模块加载错误 | `dmesg` 无 `disagrees about version`、`Unknown symbol`、`Invalid module format` |
| Wi‑Fi | 正常启用 |
| 输入设备 | `himax-touchscreen`、`himax-stylus`、`gpio-keys` 等存在 |
| Droidspaces 守护进程 | `droidspacesd` 正常运行（`u:r:droidspacesd:s0`） |
| extm / ZRAM | `zram0` 绑定 `/dev/block/loop40` → `/data/extm/extm_backing` |
| `droidspaces check --json` | `requirements_met: 1`；除 `cpu_limit: 0`、`pids_limit: 0` 外各项为 1 |

## 3. loop 修复专项验证

在设备 `/data/local/Droidspaces/` 下创建 64 MiB ext4 测试镜像，绑定空闲 loop 设备（测试时为 `loop41`），随后执行：

1. 写入 `drop_caches` 后冷读 `dd if=/dev/block/loop41 bs=4096 count=1`：成功读出 4096 字节。
2. `mount -t ext4 -o rw /dev/block/loop41 <挂载点>`：挂载成功。
3. 写入 `hello.txt` 并读回：内容正确。
4. 再次执行 `drop_caches` 后读取：正常。
5. `umount`：成功，之后 loop autoclear 自动释放。
6. `dmesg`：无 loop 权限拒绝、ext4 错误或 I/O error。

测试临时镜像、挂载点和脚本均已在验证后清理。

## 4. Droidspaces 容器验证

通过 Droidspaces v7.3.0 应用安装并启动容器 `Debian-xfce-1`：

| 项目 | 结果 |
| --- | --- |
| 容器目录 | `/data/local/Droidspaces/Containers/Debian-xfce-1` |
| 根文件系统 | 8 GB 稀疏 ext4 镜像，正常挂载为 loop 设备（无 `Failed to mount sparse image`） |
| 容器状态 | 运行中（`droidspaces show` 可见） |
| 发行版 | Debian GNU/Linux 13 (trixie) |
| 主机名 | `Debian-xfce-1` |
| 网络 | NAT 模式获取 `172.28.43.190/16`；容器内 `curl -I http://deb.debian.org/debian/` 返回 `HTTP/1.1 200 OK` |
| Docker | `docker info` 可用：Server `26.1.5+dfsg1`，存储驱动 `overlay2` |

## 5. 已验证边界

已验证：

- 内核编译、CRC 门禁与 boot 镜像打包
- 当前 TB331FC 基线（移植 HyperOS 2.0.4.0 + ZUI 16 vendor）上的启动、外设、Droidspaces 能力
- loop buffered read 修复
- Droidspaces 容器安装、启动、网络与 Docker 基础功能

尚未验证：

- 纯原厂 ZUI 及其他固件版本的直接兼容性
- 容器内 XFCE 图形桌面启动及 Termux:X11 对接（容器默认 `enable_x11=0`）
- `cpu_limit`、`pids_limit`（已明确不支持）
- `nftables` / `iptables-nft` / bridge netfilter（已明确不启用）
