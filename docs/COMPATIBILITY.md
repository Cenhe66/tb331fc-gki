# 兼容性与适配说明

## 1. 当前已验证的基线与适用范围

本仓库的 `boot_tb331fc_custom.img` **不是通用内核镜像**，而是针对一台具体 TB331FC 的内核与 vendor 模块基线构建的 `boot_a` 镜像。

| 项目 | 已验证值 |
| --- | --- |
| 设备型号 | Lenovo TB331FC（联想小新 Pad 2024，骁龙 685 / SM6225） |
| 系统 | 移植 HyperOS 2.0.4.0 + ZUI 16 vendor |
| 运行内核 | `5.15.123-android13-8-00044-g5682afbff3e0-ab11501453` |
| 内核源码 | AOSP ACK `android13-5.15`，commit `5682afbff3e05dd498ad1323704730374ef95383` |
| 内核配置来源 | 设备原系统 `/proc/config.gz`（保存为 `configs/stock_running.config.txt`） |
| vendor 模块 | 从该设备收集的 454 个 vendor `.ko`（vendor_boot / vendor_dlkm / system_dlkm 等） |
| 分区布局 | `boot_a` 96 MiB，boot header v4，ramdisk_size=0，空 cmdline |
| Bootloader | 已解锁（`unlocked: yes`），无 AVB footer |

### 为什么不能直接当作通用“原厂小新刷机包”

内核本身是 GKI，**并不绑定 HyperOS 应用层**。loop 凭据修复和 Droidspaces 所需配置也都是通用内核改动。但一个 `boot_a` 镜像能否在另一台机器上正常启动，取决于以下设备/固件相关因素：

1. **boot header 与分区布局**：header 页、cmdline、os_version、分区大小。
2. **vendor 模块 kABI/CRC**：`vendor_boot`、`vendor_dlkm`、`system_dlkm` 中各 `.ko` 的 vermagic、导入符号及其 CRC 必须与新内核匹配。
3. **内核配置与结构体布局**：某些配置（如 `NF_TABLES`、`BRIDGE_NETFILTER`）即使不影响符号 CRC，也会改变结构体偏移，从而破坏 vendor 模块运行期行为。
4. **内核版本字符串与源码基线**：本项目固定为上述 commit 与 `CONFIG_LOCALVERSION`。

## 2. 不同目标设备/固件的判断

| 场景 | 是否可直接使用本产物 | 说明 |
| --- | --- | --- |
| 其他联想平板 / 其他小新型号 | **否** | 硬件平台、分区和 vendor 模块均不同 |
| TB331FC，同为移植 HyperOS 2.0.4.0 + ZUI 16 vendor，且内核字符串完全一致 | 可能可用，但仍需自行先备份原厂 `boot_a` | 仍需确认 vendor 模块版本一致；本仓库仅在一台设备上实测 |
| TB331FC，纯原厂 ZUI，内核字符串同样是 `5.15.123-android13-8-00044-g5682afbff3e0-ab11501453` | **未验证，不保证** | 需进一步比对其 `/proc/config.gz`、boot header 与 vendor 模块；可能兼容，也可能因模块版本不同而异常 |
| TB331FC，原厂 ZUI 或其他系统，内核版本/commit 不同 | **否** | 需要按第 3 节基于该固件重新校验并构建 |
| TB331FC，不同地区/版本的 ZUI 固件 | **否（未验证）** | 即使 Android/vendor 版本号相近，kernel commit 或 vendor `.ko` 也可能不同 |

### 刷前快速确认

在目标 TB331FC 上运行：

```bash
adb shell uname -a
```

只有当内核 release 字符串同样为 `5.15.123-android13-8-00044-g5682afbff3e0-ab11501453` 时才具备最基本的匹配条件。仅凭这一项仍不能完全保证 vendor 模块兼容，建议同时保留目标机原厂 `boot_a.img` 并准备回滚。

更多注意事项：

- 必须解锁 Bootloader。
- **只刷 `boot_a`**，不要动 `init_boot`、`vendor_boot`、`vendor_dlkm`、`system_dlkm`、`dtbo`、`vbmeta`。
- 本镜像不含 KernelSU；目标机若要 root，需要它自己已有的 KernelSU 方案。
- 若目标机安装了需要不同内核基线/配置的模块（例如 `lkm4ctr`），刷前应禁用/卸载。

## 3. 为其他固件基线重新适配

如果目标机器不是当前基线，需要以目标机自己的原厂资料重新生成配置与校验数据，再运行 GitHub Actions 构建。大致步骤如下：

### 3.1 收集目标机资料

1. **原厂 `boot_a.img`**：备份完整分区镜像，同时提取前 4096 字节 boot header（v4）。
2. **`/proc/config.gz`**：解压后作为新的 `configs/stock_running.config.txt`。
3. **vendor 内核模块**：从目标机固件/分区提取全部 `.ko`（包括 `vendor_boot` 中的模块以及 `vendor_dlkm`、`system_dlkm` 模块）。

### 3.2 更新仓库输入

1. **源码提交**：若目标机内核字符串里的 commit 不同，更新 `.github/workflows/build.yml` 的 `KERNEL_SHA` 以及 config 中的 `CONFIG_LOCALVERSION`。
2. **配置**：
   - 用目标机原厂配置替换 `configs/stock_running.config.txt`；
   - 以其为基础更新 `configs/tb331fc_defconfig`，保留相同的 Droidspaces 能力和 kABI 保护项；
   - 检查 `patches/001...sysvipc_kabi_*.patch` 是否与目标内核版本的 `struct task_struct` kABI padding 匹配（Droidspaces 官方针对不同版本提供了不同 RESERVE 组合）。
3. **boot header**：用目标机原厂 `boot_a` 前 4096 字节替换 `boot/boot_v4_header.bin`，并确认 `ramdisk_size=0`、`signature_size=0`、分区大小与 `--partition-size` 一致。
4. **CRC 期望数据**：
   - 从目标机原厂内核 Image 重新提取导出符号表，替换 `crc_expected/stock_kernel_exports.json`；
   - 从目标机 vendor 模块重新提取依赖与导出符号表，替换 `crc_expected/symbols.json` 和 `crc_expected/module_exports.json`。
5. **保留补丁 002**：`patches/002.loop-use-backing-file-creds.patch` 是通用的 loop 凭据修复，不依赖具体固件，可继续使用（需确认目标 `loop.c` 上下文可应用）。

### 3.3 重新构建与验证

推送修改或手动触发 workflow，确认：

- `Apply kernel patches` 成功；
- `Prepare and check kernel config` 通过；
- `Validate kABI CRC against all device vendor modules` 显示 stock 导出缺失 0、CRC 不匹配 0，vendor kernel 符号 CRC 不匹配 0；
- `Pack boot_a boot image` 成功并生成 `boot_tb331fc_custom.img`。

随后仍需先在目标机上备份原厂 `boot_a`，再按 README 的刷入流程验证。

## 4. 获取方式

优先从 [GitHub Releases](https://github.com/Cenhe66/tb331fc-gki/releases/latest) 下载精简刷机包；完整构建产物可从 Actions artifact 获取。详见 [`ARTIFACT.md`](ARTIFACT.md)。

## 5. 回滚

刷机前始终保留目标机自己的原厂 `boot_a.img`。出现无法开机、模块加载失败或外设异常时：

```powershell
fastboot flash boot_a boot_a.img
fastboot reboot
```

回滚后如有需要，再重新启用原先禁用的模块。
