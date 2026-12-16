# 发布包与刷前校验

项目提供两种下载方式：

1. **GitHub Releases 刷机包（推荐）**：`tb331fc-droidspaces-gki-v1.0.0.zip`，解压后即可校验并刷机。
2. **Actions artifact（完整构建输出）**：`tb331fc-gki-build`，包含原始 Image、`vmlinux.symvers`、`.config`、编译日志等，用于开发排查。

## 一、Release 刷机包

从 [Releases](https://github.com/Cenhe66/tb331fc-gki/releases/latest) 下载最新 zip 并解压，目录内包含：

```text
boot_tb331fc_custom.img     最终刷机镜像（刷入 boot_a）
checksums.txt               boot / Image / vmlinux.symvers 的 SHA-256
verify_artifact.py          刷前校验脚本
crc_report.txt              kABI/CRC 校验报告
config_diff.txt             相对原厂配置的差异
README.md                   项目完整说明
刷机说明.txt                精简刷机、验证与回滚步骤
```

### 校验命令（在解压目录内运行）

```powershell
python verify_artifact.py boot_tb331fc_custom.img
Get-FileHash boot_tb331fc_custom.img -Algorithm SHA256
Get-Content checksums.txt
```

`verify_artifact.py` 会检查：

- 文件大小是否等于 `100,663,296` 字节（96 MiB，即 TB331FC 的 `boot_a` 分区大小）
- `ANDROID!` 魔数与 Android boot header v4
- `ramdisk_size == 0`、`signature_size == 0`
- ARM64 Image 魔数 `ARMd`（偏移 0x38）与 `image_size` 是否合理
- 内核是否完整落在 `boot_a` 分区内

预期 `boot_tb331fc_custom.img` 的 SHA-256：

```text
c952d23df772ab9b09ea822cad1bf926d0bc409007685a3ca48fd2cb20470f1c  boot_tb331fc_custom.img
```

Linux/macOS 下也可直接在解压目录执行：

```bash
sha256sum -c checksums.txt
```

> `checksums.txt` 中另外两行对应 `out/arch/arm64/boot/Image` 和 `out/vmlinux.symvers`，它们不包含在 Release 精简刷机包中，校验时出现“文件不存在”可忽略；重点关注 `boot_tb331fc_custom.img` 一行。

### 产物规格

- 大小：`100,663,296` 字节（96 MiB）
- 格式：Android boot image header v4
- header：继承自原厂 `boot_a` 的前 4096 字节，仅更新 `kernel_size`
- kernel：新编译的原始 ARM64 `Image`
- `ramdisk_size`：0（ramdisk 位于设备的 `init_boot_a` / `vendor_boot_a`，本镜像不包含）
- `cmdline`：空
- `signature_size`：0，不含 AVB footer，依赖已解锁的 Bootloader

## 二、Actions artifact

在仓库 Actions 页面选择成功的 `Build TB331FC Droidspaces GKI kernel` 运行，下载 artifact `tb331fc-gki-build`。它包含完整构建产物：

```text
boot_tb331fc_custom.img
checksums.txt
crc_report.txt
crc_report.txt.json
config_diff.txt
out/arch/arm64/boot/Image
out/vmlinux.symvers
out/.config
out/.config.after_olddefconfig
out_config.txt
out_config.after_olddefconfig.txt
build.log
```

`verify_artifact.py` 位于仓库的 `scripts/` 目录（不在 artifact 内）。解压 artifact 后，在仓库根目录运行：

```powershell
python scripts\verify_artifact.py <解压目录>\boot_tb331fc_custom.img <解压目录>\out\arch\arm64\boot\Image
```

或把 `scripts/verify_artifact.py` 复制到解压后的 artifact 根目录后运行：

```powershell
python verify_artifact.py boot_tb331fc_custom.img out/arch/arm64/boot/Image
```

在 artifact 根目录校验全部文件：

```powershell
Get-FileHash boot_tb331fc_custom.img -Algorithm SHA256
Get-Content checksums.txt
```

Linux/macOS：

```bash
sha256sum -c checksums.txt
```
