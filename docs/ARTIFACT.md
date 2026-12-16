# 产物格式与刷前校验

项目每次成功构建都会上传 artifact `tb331fc-gki-build`，其中最终刷入设备的是 `boot_tb331fc_custom.img`。

## 产物规格

- 大小：`100,663,296` 字节（96 MiB，与 TB331FC 的 `boot_a` 分区大小一致）
- 格式：Android boot image header v4
- header：继承自原厂 `boot_a` 的前 4096 字节，仅更新 `kernel_size`
- kernel：新编译的原始 ARM64 `Image`（`ARMd` 魔数位于 0x38 偏移）
- `ramdisk_size`：0（ramdisk 位于设备的 `init_boot_a` / `vendor_boot_a`，本镜像不包含）
- `cmdline`：空
- `signature_size`：0，不含 AVB footer，依赖已解锁的 Bootloader

## 校验命令

`verify_artifact.py` 位于仓库的 `scripts/` 目录（不在构建 artifact 内）。解压 artifact 后，在仓库根目录运行：

```powershell
python scripts\verify_artifact.py <解压目录>\boot_tb331fc_custom.img <解压目录>\out\arch\arm64\boot\Image
```

或把 `scripts/verify_artifact.py` 复制到解压后的 artifact 根目录后运行：

```powershell
python verify_artifact.py boot_tb331fc_custom.img out/arch/arm64/boot/Image
```

脚本会检查：

- 文件大小是否等于 96 MiB
- `ANDROID!` 魔数与 header v4
- `ramdisk_size == 0`、`signature_size == 0`
- 内核魔数 `ARMd` 与 `image_size` 是否合理
- 外部 `Image` 与内嵌内核是否逐字节一致

同时可在解压后的 artifact 根目录核对 SHA-256：

```powershell
Get-FileHash boot_tb331fc_custom.img -Algorithm SHA256
Get-Content checksums.txt
```

在 Linux/macOS 的 artifact 根目录下：

```bash
sha256sum -c checksums.txt
```
