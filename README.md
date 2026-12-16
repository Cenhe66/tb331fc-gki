# TB331FC Droidspaces GKI 内核

面向 **联想小新 Pad 2024（TB331FC / 骁龙 685 / SM6225）** 的 AOSP GKI 5.15 内核构建项目：为 Droidspaces 补齐所需内核能力，修复 SELinux 下 loop 稀疏镜像挂载失败，并在产出 `boot_a` 镜像前完成与设备原厂 vendor 模块的 kABI/CRC 校验。

- **目标设备**：Lenovo TB331FC（`boot_a` 分区 96 MiB，A/B 分区，当前验证为 `_a`）
- **验证系统基线**：移植 HyperOS 2.0.4.0 + ZUI 16 vendor
- **内核基线**：AOSP ACK `android13-5.15`，commit `5682afbff3e05dd498ad1323704730374ef95383`（Makefile 5.15.123）
- **内核版本字符串**：`5.15.123-android13-8-00044-g5682afbff3e0-ab11501453`
- **发布包（推荐）**：[GitHub Releases](https://github.com/Cenhe66/tb331fc-gki/releases/latest) 下载 `tb331fc-droidspaces-gki-v1.0.0.zip`，解压即可校验并刷机
- **构建方式**：GitHub Actions 云端构建，无需本地交叉编译环境
- **刷入内容**：仅替换 `boot_a`，不改 `system` / `vendor` / `init_boot`

> **本项目是什么**：一套可复现的 GKI 内核补丁、配置、kABI 校验和 `boot_a` 打包方案，产出 `boot_tb331fc_custom.img`。
>
> **本项目不是什么**：不是通用第三方 ROM / 刷机包，不包含 KernelSU 本体（仍使用设备 `init_boot` 中的 KernelSU LKM），也不保证适用于其他机型或其他固件版本。

---

## 一、项目解决什么问题

| 问题 | 解决方式 | 验证结果 |
| --- | --- | --- |
| Droidspaces 所需内核特性缺失，容器、命名空间、网络 NAT、loop 等不可用 | 以设备原厂 `/proc/config.gz` 为基线，补齐 Droidspaces 所需 GKI 配置，同时保持 kABI 兼容 | `droidspaces check --json` 返回 `requirements_met: 1`，仅 `cpu_limit`、`pids_limit` 为 0 |
| SELinux Enforcing 下 loop 稀疏镜像挂载报 `Failed to mount sparse image`（`-EACCES` → `-EIO`），容器安装失败 | 补丁 `002`：在 loop worker 执行 backing file I/O 时临时切换到文件打开者的凭据 `file->f_cred` | 手动 ext4 loop 冷读、挂载、读写通过；Droidspaces 成功安装并启动 Debian 容器 |
| 自编内核与设备 vendor 模块 kABI/CRC 不一致会导致模块拒绝加载、Wi‑Fi/显示/音频失效 | 精确固定上游 commit 与工具链，保留 BTF 相关配置，并用 `out/vmlinux.symvers` 校验全部原厂导出符号和 vendor 模块依赖符号 | 7750 个 stock 导出缺失 0、CRC 不匹配 0；vendor kernel 符号 CRC 不匹配 0 |
| 手工编译、配置、打包步骤繁琐且难复现 | 全部流程放进 GitHub Actions：拉源码 → 打补丁 → 检查配置 → 编译 → CRC 校验 → 打包 → 上传 artifact | CI 可重复运行，产物带校验和、日志与配置差异 |

---

## 二、验证状态

当前版本（见 [`CHANGELOG.md`](CHANGELOG.md)）已在该 TB331FC 实机验证：

- **内核启动**：`uname -a` 显示 `5.15.123-android13-8-00044-g5682afbff3e0-ab11501453`，无多余 `+`。
- **模块兼容**：`/proc/modules` 加载 294 个模块，`dmesg` 无 `disagrees about version` / `Unknown symbol` / `Invalid module format`。
- **外设状态**：Wi‑Fi 正常启用；触摸、手写笔、按键等输入设备存在；ZRAM/extm 模块正常（`loop40` 绑定 `/data/extm/extm_backing`）。
- **Droidspaces 能力**：`droidspaces check --json` 为 `requirements_met: 1`，除 `cpu_limit`、`pids_limit` 外全部通过。
- **loop 修复**：64 MiB ext4 镜像在 `/data/local/Droidspaces` 下可绑定 loop、`drop_caches` 后冷读、`mount -t ext4 -o rw`、读写文件、卸载，`dmesg` 无 loop/ext4 I/O 错误。
- **容器实测**：通过 Droidspaces 应用安装并启动 `Debian-xfce-1`（Debian 13 trixie，8 GB 稀疏镜像），容器内访问 `http://deb.debian.org/debian/` 返回 `HTTP/1.1 200 OK`，Docker `26.1.5+dfsg1` / `overlay2` 可用。

完整记录见 [`docs/VERIFICATION.md`](docs/VERIFICATION.md)。

当前参考构建（CI run `49766912404`，commit `affe6e1`）产物：

```text
boot_tb331fc_custom.img   100,663,296 bytes (96 MiB)
SHA-256                   c952d23df772ab9b09ea822cad1bf926d0bc409007685a3ca48fd2cb20470f1c
out/arch/arm64/boot/Image SHA-256 7b2febddce5760486bb5fd1ac2f09af226cc1808c08d5db750283816b02bcbca
out/vmlinux.symvers       SHA-256 b7c6b258914fc224d4b10c89a8b843bfd65d44f89d789bf3d51ce9051e16b733
```

> 由于内核版本字符串包含构建时间，重新运行 Actions 生成的镜像 SHA-256 可能变化；每次下载 artifact 后请以其自带的 `checksums.txt` 为准。

---

## 三、适用范围（刷前必读）

本产物**只针对 TB331FC 且绑定当前验证的内核/固件基线**：

- **硬件**：仅 Lenovo TB331FC（小新 Pad 2024，SM6225）。其他联想平板、其他小新型号均不适用。
- **已验证环境**：移植 HyperOS 2.0.4.0 + ZUI 16 vendor，原运行内核为 `5.15.123-android13-8-00044-g5682afbff3e0-ab11501453`。
- **内核与系统解耦**：补丁与配置不依赖 HyperOS 应用层；只要是同一内核基线且 vendor 模块兼容即可生效。
- **原厂 ZUI 能否直接刷**：仅当目标原厂 TB331FC 的内核版本、源码提交、配置和 vendor 模块集合与上述基线完全一致时才可能兼容；目前**未在纯原厂 ZUI 上实测**，直接刷不保证成功。若固件版本不同，需要基于目标机器的原厂 `boot_a`、`/proc/config.gz` 和 vendor 模块重新校验/构建。

详细兼容性判断与适配其他固件基线的步骤见 [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md)。

---

## 四、如何使用

### 1. 获取发布包（推荐）

1. 打开 [GitHub Releases](https://github.com/Cenhe66/tb331fc-gki/releases/latest) 页面。
2. 下载最新版本刷机包，例如 `tb331fc-droidspaces-gki-v1.0.0.zip`。
3. 解压到任意目录，包内包含：
   - `boot_tb331fc_custom.img`
   - `checksums.txt`
   - `verify_artifact.py`
   - `crc_report.txt`
   - `config_diff.txt`
   - `README.md`、`刷机说明.txt`
4. 在解压目录内校验刷机包（可选但建议）：

```powershell
python verify_artifact.py boot_tb331fc_custom.img
Get-FileHash boot_tb331fc_custom.img -Algorithm SHA256
Get-Content checksums.txt
```

预期 `boot_tb331fc_custom.img` 的 SHA-256 为 `c952d23df772ab9b09ea822cad1bf926d0bc409007685a3ca48fd2cb20470f1c`。

### 备选：从 Actions artifact 获取完整构建输出

如需查看原始 Image、`vmlinux.symvers`、`.config`、`build.log` 等完整构建产物：

1. 打开本仓库的 **Actions** 页面。
2. 选择最新的成功运行：`Build TB331FC Droidspaces GKI kernel`。
3. 在页面底部下载 artifact **`tb331fc-gki-build`** 并解压（artifact 有保留期限，过期后重新运行即可）。
4. 用仓库根目录的脚本校验（将 `<解压目录>` 替换为实际路径）：

```powershell
python scripts/verify_artifact.py <解压目录>\boot_tb331fc_custom.img <解压目录>\out\arch\arm64\boot\Image
```

### 2. 刷入前准备

1. 确认 Bootloader 已解锁，设备处于 `_a` 槽位。
2. **先备份原厂 `boot_a.img`**，用于失败回滚。
3. 在 KernelSU 管理器中**禁用或卸载 `lkm4ctr` 模块**（它需要的 cgroup/namespace 能力与 GKI 内核冲突）。
4. 保留 `droidspaces`、`tb331fc-dt2w`、`tb331fc-extm` 模块启用。
5. **不要**刷写或修改 `init_boot`、`vendor_boot`、`vendor_dlkm`、`system_dlkm`、`dtbo`、`vbmeta`。
6. 确保 ADB / fastboot 可用，并保持电量充足。

### 3. 刷入 `boot_a`

```powershell
adb reboot bootloader
fastboot devices
fastboot getvar current-slot       # 必须是 a
fastboot flash boot_a boot_tb331fc_custom.img
fastboot reboot
```

> 新 boot 镜像不再带原厂 AVB footer；Bootloader 已解锁时不影响启动，开机可能出现橙/黄色 verified boot 警告，属正常现象。

### 4. 开机后验证

```powershell
adb shell uname -a
adb shell /data/local/Droidspaces/bin/droidspaces check --json
```

预期结果：

- `uname -r` 为 `5.15.123-android13-8-00044-g5682afbff3e0-ab11501453`
- `droidspaces check --json`：`requirements_met` 为 1；仅 `cpu_limit` 和 `pids_limit` 为 0，其余要求项为 1
- 检查 Wi‑Fi、屏幕触摸/手写笔、声音、充电和 KernelSU 模块状态

### 5. 失败回滚

如果无法开机，进入 fastboot（通常为音量下 + 电源）后刷回自己的原厂备份：

```powershell
fastboot flash boot_a boot_a.img
fastboot reboot
```

回滚后可按需重新启用 `lkm4ctr` 模块。

---

## 五、发布包与 Artifact 内容

### Release 刷机包（推荐）

`tb331fc-droidspaces-gki-v1.0.0.zip` 内包含：

| 文件 | 说明 |
| --- | --- |
| `boot_tb331fc_custom.img` | **刷入 `boot_a` 的最终镜像**（96 MiB，原厂 boot header v4 + 新 Image，ramdisk_size=0，零填充） |
| `checksums.txt` | boot 镜像、Image、`vmlinux.symvers` 的 SHA-256 |
| `verify_artifact.py` | 解压目录内可直接运行的刷前校验脚本 |
| `crc_report.txt` | stock 导出符号与 vendor 模块符号的 kABI/CRC 校验报告 |
| `config_diff.txt` | 生成配置相对设备原厂配置的全部差异 |
| `README.md` | 项目说明与完整使用文档 |
| `刷机说明.txt` | 精简刷机、验证与回滚步骤 |

### Actions Artifact（完整构建产物）

| 文件 | 说明 |
| --- | --- |
| `boot_tb331fc_custom.img` | **刷入 `boot_a` 的最终镜像**（96 MiB，原厂 boot header v4 + 新 Image，ramdisk_size=0，零填充） |
| `checksums.txt` | boot 镜像、Image、`vmlinux.symvers` 的 SHA-256 |
| `crc_report.txt` / `crc_report.txt.json` | stock 导出符号与 vendor 模块符号的 kABI/CRC 校验报告 |
| `config_diff.txt` | 生成配置相对设备原厂配置的全部差异 |
| `out/.config`、`out/.config.after_olddefconfig`、`out_config.txt` 等 | 构建使用的最终 `.config` 副本 |
| `out/arch/arm64/boot/Image` | 编译得到的原始 ARM64 内核 Image |
| `out/vmlinux.symvers` | 新内核导出符号 CRC 表（供校验/排查） |
| `build.log` | 完整编译日志 |

---

## 六、构建流程与关键设计

1. **固定上游源码**：拉取 `aosp-mirror/kernel_common` 的精确 commit `5682afbff3e05dd498ad1323704730374ef95383`，与设备原运行内核同源。
2. **固定工具链**：AOSP clang `r450784e`（14.0.7），来自 LeafOS 镜像；Git LFS 指针由 `scripts/fetch_lfs.py` 拉取真实编译器文件。
3. **按序应用 `patches/0*.patch`**：
   - `001.GKI-below-6.12-fix_sysvipc_kabi_6_7_8.patch`：Droidspaces 官方 GKI SYSVIPC kABI padding 补丁（使用 `ANDROID_KABI_RESERVE(6/7/8)` 容纳 `sysvsem`/`sysvshm`）。
   - `002.loop-use-backing-file-creds.patch`：在 `loop_handle_cmd()` 执行 backing file I/O 时使用 `lo->lo_backing_file->f_cred`，结束后恢复原凭据。仅改动 `loop.c` 内部请求处理，不改变导出符号或结构体布局。
4. **内核配置**：以设备 `/proc/config.gz` 为基础（`configs/tb331fc_defconfig`，并保存原始配置 `configs/stock_running.config.txt`），再启用 Droidspaces 所需选项。
   - `LTO_CLANG_FULL` 改为 `LTO_CLANG_THIN`；关闭 `TRIM_UNUSED_KSYMS`。
   - 保留 `DEBUG_INFO` / `DEBUG_INFO_DWARF4` / `DEBUG_INFO_BTF` / `DEBUG_INFO_BTF_MODULES`，维持 `struct module` 布局与 kABI CRC 一致。
   - `CONFIG_LOCALVERSION` 复现原版 uname 字符串，构建时设置 `LOCALVERSION=""` 避免 `setlocalversion` 追加 `+`。
5. **编译**：`make O=out ARCH=arm64 LLVM=1 Image` 生成 `out/arch/arm64/boot/Image` 与 `out/vmlinux.symvers`。
6. **kABI/CRC 门禁**：`scripts/validate_crc.py` 对比：
   - 7750 个原厂内核导出符号：缺失 0、CRC 不匹配 0；
   - 454 个 vendor 模块依赖的 3587 个符号：其中 2537 个由内核提供且 CRC 全部匹配；1040 个由其他 vendor `.ko` 提供；10 个 `zs_*` 在 stock 内核与 vendor 模块中均未导出，仅作信息报告。
   - 校验失败时 workflow 失败，不会产出可刷镜像。
7. **打包 `boot_a`**：`scripts/make_bootimg.py` 保留原厂 boot 镜像前 4096 字节 header（仅更新 `kernel_size`），追加新 Image 并零填充到 96 MiB；不生成 AVB footer。
8. **上传 artifact**：仅当 CRC 步骤通过才打包并上传。

### 故意不启用的配置

| 配置 | 不启用原因 |
| --- | --- |
| `CONFIG_CFS_BANDWIDTH`（对应 `--cpus` / `cpu_limit`） | 改变 5.15 scheduler/cgroup 结构布局，导致数千导出符号 CRC 变化，vendor 模块无法加载 |
| `CONFIG_CGROUP_PIDS`（对应 `--pids-limit` / `pids_limit`） | 同样破坏 5.15 GKI kABI 与 vendor 模块 CRC |
| `CONFIG_NF_TABLES` / `CONFIG_NFT_*` | `struct netns_nftables` 嵌入 `struct net`，改变 `net->gen` 及后续字段偏移；vendor 模块调用内联 `net_generic()` 会在运行期损坏 per-net 数据，且 CRC 校验无法发现此类布局偏移 |
| `CONFIG_BRIDGE_NETFILTER` / `CONFIG_NF_CONNTRACK_BRIDGE` | 在 `enum skb_ext_id` 头部插入 `SKB_EXT_BRIDGE_NF`，同样破坏 vendor 模块对结构布局的假设 |

因此容器内如需防火墙/NAT 规则，请使用 **`iptables-legacy`**，不要使用 `nft` / `iptables-nft`。

---

## 七、已知限制

- `cpu_limit`（CPU 配额）与 `pids_limit`（进程数限制）不可用，这是为保住 GKI kABI 的有意取舍。
- 不支持 `nftables` / `iptables-nft` / bridge netfilter；请在容器内使用 `iptables-legacy`。
- 容器 `Debian-xfce-1` 仅验证了命令行、网络与 Docker；该容器默认 `enable_x11=0`，**XFCE 图形桌面与 Termux:X11 对接尚未实测**。
- 仅适用于已验证的 TB331FC 固件基线；纯原厂 ZUI 及其他固件版本需按 [`docs/COMPATIBILITY.md`](docs/COMPATIBILITY.md) 重新确认/构建。
- 仅替换 `boot_a`，不包含 KernelSU、Droidspaces 应用或模块；这些仍需设备原有安装与配置。
- 仅支持 `_a` 槽位刷写流程。

---

## 八、仓库结构

```text
.
├─ .github/workflows/build.yml       # GitHub Actions 构建、CRC 门禁与 artifact 上传
├─ boot/boot_v4_header.bin           # 原厂 boot_a 前 4096 字节 header（v4）
├─ configs/
│  ├─ stock_running.config.txt       # 设备原运行内核配置（来自 /proc/config.gz）
│  └─ tb331fc_defconfig              # 本项目构建配置
├─ crc_expected/
│  ├─ stock_kernel_exports.json      # 原厂内核 7750 个导出符号 CRC
│  ├─ module_exports.json            # vendor .ko 自身导出符号表
│  └─ symbols.json                   # 454 个 vendor 模块依赖符号 CRC
├─ patches/
│  ├─ 001.GKI-below-6.12-fix_sysvipc_kabi_6_7_8.patch
│  └─ 002.loop-use-backing-file-creds.patch
├─ scripts/
│  ├─ fetch_lfs.py                   # 拉取 clang 的 Git LFS 实体文件
│  ├─ check_config.py                # 配置门禁检查
│  ├─ config_diff.py                 # 输出配置差异
│  ├─ validate_crc.py                # stock/vendor kABI CRC 校验
│  ├─ make_bootimg.py                # 打包 96 MiB boot_a 镜像
│  └─ verify_artifact.py             # 刷前校验 boot 镜像格式与内容
├─ docs/
│  ├─ ARTIFACT.md                    # artifact 内容与刷前校验
│  ├─ COMPATIBILITY.md               # 适配范围、兼容性判断与其他固件适配方法
│  └─ VERIFICATION.md                # CI、实机、loop 修复与容器验证记录
├─ README.md
└─ CHANGELOG.md
```

---

## 九、致谢与声明

- 内核源码：AOSP ACK [`android13-5.15`](https://github.com/aosp-mirror/kernel_common)
- Droidspaces 与 GKI SYSVIPC kABI 补丁：[`ravindu644/Droidspaces-OSS`](https://github.com/ravindu644/Droidspaces-OSS)
- 预编译 clang：AOSP clang `r450784e`，通过 LeafOS experimental 镜像获取

> **风险提示**：刷机有风险，可能导致无法开机、数据丢失或设备变砖。请务必先备份原厂 `boot_a.img` 并确认设备型号与固件基线匹配。本项目按现状提供，不对因使用本产物造成的任何损失负责。第三方代码与补丁版权归各自原作者所有。
