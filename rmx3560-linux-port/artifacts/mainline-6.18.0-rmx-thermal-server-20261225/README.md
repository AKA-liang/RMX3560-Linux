# Linux 6.18.0 RMX3560 热区与 Debian 服务器候选

2026-12-25 在 Windows 的 MSYS2 环境编译。使用 [MT6895 Linux 6.18 源码基线](../../docs/MAINLINE_BASELINE.md)及此前的兼容性修订。这个目录的 Image 是裸 ARM64 内核，不能作为手机刷机包。手机启动授权仍未知，Android F.40 仍是该机已验证的启动系统。

## 本次实测

| 项目 | 结果与证据 |
|---|---|
| 构建 | [SHA256SUMS](SHA256SUMS) 记录 53,479,936 字节的 Image、内核配置、符号表和测试文件。Image 的 SHA-256 为 `1954e8b891c0346b51c4ff2e57e566e9ed05a909b4730ba894ec41894368b5a0`。已核对内嵌配置和驱动符号 |
| 主板描述 | [板级验证](../../dts/mainline/BUILD_VALIDATION.md)覆盖 F.40 40 个温区中的 39 个。26 个 LVTS 通道只核对了静态配置，其余 13 个还有模拟输入测试。无线 consys 仍未启用 |
| 温度对照 | [旧内核](THERMAL_CONTROL.json)在同一 QEMU 测试设备树上没有这三个温区。[新内核](THERMAL_QEMU.json)从模拟寄存器读出 25000、52479、−2060 毫摄氏度，无效采样没有产生温度 |
| 双 PMIC | [13 个附加通道](THERMAL_PMIC.json)都通过实际内核温度接口返回预期值。两颗虚拟 PMIC 采用不同输入。强制 [VIN5 超时](THERMAL_TIMEOUT.json) 后仅充电 IC 读数变成不可用，其他 12 路保持不变 |
| Debian | [安装回执](DEBIAN_INSTALL.json)与[连续两轮启动](DEBIAN_VALIDATION.json)记录 Debian 13.8 ARM64、systemd、OpenSSH 10.0p1、Nginx 1.26.3 和 Docker 26.1.5 的软件包版本及检查。两次均运行桥接网络容器并正常关机，第二次读回第一次的文件 |
| USB 与登录 | 两轮中 ECM、NCM 都通过独立 Linux 网络命名空间的 HTTP 内容和 SSH 主机公钥验证。完整登录另经 virtio 完成。[交互测试](INTERACTIVE.json)使用独立持久磁盘，实测普通账户登录、三个服务状态、网页和退出关机 |

[启动入口](../../arm64-lab/Start-Debian.cmd)用于当前电脑。[运行说明](../../arm64-lab/README.md)介绍本机磁盘、验证脚本和网络隔离。测试磁盘内保留主机身份，不随此目录分发。

## 驱动来源和取舍

[温度驱动](../../drivers/thermal/mediatek/rmx3560_temp.c)与[换算代码](../../drivers/thermal/mediatek/rmx3560_temp_math.h)依据 F.40 实际设备树、项目 21641 配置和 [Realme AndroidU 参考源码](../../docs/SOURCE_BASELINE.md) 中的 `board_temp.c`、`realme_temp.c`、`pmic_temp.c` 适配。参考源码版本 5.10.168 与运行中的 5.10.209 存在差异。保留附件通道的十分之一度截断规则，计算采用 64 位中间值。采样无效、缺少校准或校准超范围时不填充默认温度。

[内核差异](../../patches/mt6895-6.18/0001-rmx3560-thermal.patch)为两颗 PMIC 各自分配可变 ADC 通道配置。两颗芯片的通道 5–8 使用相同寄存器偏移，无法据此认定原机测温已经出错。修订还保留测量失败时的错误码，避免恢复上拉状态时覆盖超时。实验使用内核中的实际 ADC、IIO、NVMEM 和测温代码。[内存输入源](../../arm64-lab/lab_adc.c)仅在 QEMU virt 注册，虚拟校准值由内存 NVMEM 提供，未读取手机校准值、模拟真实 SPMI 时序或验证物理熔丝控制器。

## 复现范围

以下为从[服务器基线](../mainline-6.18.0-rmx-server-20261225/README.md)继续构建的步骤。使用新的源码工作副本，保留原来 MSYS2 编译所需的主机修订。当前电脑的工作副本已应用补丁，原样重跑应跳过应用补丁这一步。不要对手机执行这些命令。

在 Windows PowerShell 的移植仓库根目录对尚未应用的副本操作。

```powershell
$src = "../sources/mt6895-mainline-6.18"
$patch = (Resolve-Path "patches/mt6895-6.18/0001-rmx3560-thermal.patch").Path
git -c core.autocrlf=false -C $src apply --check $patch
if ($LASTEXITCODE) { throw "Check source revision or existing patch first" }
git -c core.autocrlf=false -C $src apply $patch
Copy-Item drivers/thermal/mediatek/rmx3560_temp* "$src/drivers/thermal/mediatek/"
```

在 MSYS2 的移植仓库根目录运行以下命令。基线的输出目录为 `../sources/mt6895-mainline-build`。配置也可对照 [kernel.config](kernel.config) 复核。使用编译环境实际的构建时间和编号，重新构建时摘要可能改变。

```sh
export PATH=/usr/bin KBUILD_BUILD_USER=rmx3560-port KBUILD_BUILD_HOST=offline
ob="$(cd ../sources/mt6895-mainline-build && pwd)"
cd ../sources/mt6895-mainline-6.18
scripts/config --file "$ob/.config" -d MEDIATEK_MT6359_AUXADC \
    -e MEDIATEK_SPMI_PMIC_ADC -e MT635X_EFUSE -e MTK_RMX3560_THERMAL
make O="$ob" ARCH=arm64 LLVM=1 LD="ld.lld -m aarch64linux" olddefconfig
make -j10 O="$ob" ARCH=arm64 LLVM=1 LD="ld.lld -m aarch64linux" Image
```

在当前环境，运行 `bash scripts/build-lab-modules.sh` 对照本目录 Image 和配置，只编译与此构建匹配的虚拟实验模块。归档了 [6 个模块的摘要](LAB_MODULES.sha256)。只构建 Image 时内核产生 vmlinux.symvers，外部模块的构建系统提示缺少汇总 Module.symvers，脚本显式加载 vmlinux.symvers。未放宽未解析符号检查。所有六个模块都在隔离的测试虚拟机中实测加载，外部模块标记仅出现在测试内核日志中。

## 仍需验证

- 手机能否按可信的启动流程加载这套内核。未进行解锁、刷写或手机内核启动。
- 实际运行时内存分区、UFS、USB 角色切换、供电、充电、温控保护和长期稳定性。
- QEMU 按虚拟硬件启动。日志中仍有缺少连接芯片配置、无线初始化超时、触控节点和模拟闪存挂起提示。没有用其他机型的固件、MAC 地址、电池曲线或预留内存位置填补这些缺口。
