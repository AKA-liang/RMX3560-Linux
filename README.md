# 真我 GT Neo 3 原生 Linux 服务器移植研究

**RMX3560 · 国行 80W · RE5489 · 主板 21641 · MediaTek MT6895 · Android 14 F.40**

目标是让这台闲置手机独立启动 ARM64 Linux，用 Debian 提供 SSH、Web 和容器服务。本文记录 2026 年 12 月 24 至 25 日的实验，供继续移植和核对历史结果使用。

> **当前阶段为板级适配与离线验证。** 实机最后一次检查仍为原厂 Android，Bootloader 锁定。已编译 Linux 内核，Debian 服务在电脑的 QEMU 虚拟硬件上通过测试。没有证明手机可以启动这些内核，仓库不提供刷机包。

[硬件基线](rmx3560-linux-port/target/rmx3560-f40.json) · [板级 DTS](rmx3560-linux-port/dts/mainline/mt6895-oplus-rmx3560.dts) · [温度驱动](rmx3560-linux-port/drivers/thermal/mediatek/rmx3560_temp.c) · [服务器测试](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/DEBIAN_VALIDATION.json) · [研究时间线](docs/PROJECT_STATE.md)

## 从哪里开始

| 你想了解的事 | 建议先看 |
| --- | --- |
| 手机到底能做到哪一步 | [启动状态与证据边界](docs/F40_BOOTLOADER_AUDIT.md) |
| 同为 MT6895 的开发板能复用多少 | [主线源码基线](rmx3560-linux-port/docs/MAINLINE_BASELINE.md)和[板级差异](rmx3560-linux-port/dts/mainline/README.md) |
| 哪些节点来自 F.40 | [原厂设备树](rmx3560-linux-port/dts/README.md)和[编译检查](rmx3560-linux-port/dts/mainline/BUILD_VALIDATION.md) |
| 如何验证已有成果 | 下文的两条 Python 命令。只读本地文件，无需 ADB、手机或管理员权限 |
| Debian 和容器是否真的启动过 | [两次启动的原始回执](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/DEBIAN_VALIDATION.json)及[交互式测试](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/INTERACTIVE.json) |

## 怎样读这些结果

| 层级 | 已确认 | 仍缺少的证据 |
| --- | --- | --- |
| 手机实测 | RMX3560_14.0.0.932(CN01)，A 槽，locked / green。OEM 选项曾打开，能进入用户空间 Fastbootd | 引导级 Fastboot 未建立连接，解锁资格未获得有效返回值 |
| 原厂与厂商源码 | 从 F.40 提取基础设备树，实机选用叠加层 1。公开厂商树 5.10.168 编译成功 | 实际内核为 5.10.209，不能假定两个版本完全一致 |
| Linux 6.18 | 已建立 21641 专属板级文件，验证 UFS 三组供电、USB 2.0 候选配置、温区和驱动符号 | 实际启动时内存布局、UFS 读写、USB 枚举和供电稳定性 |
| 温度与电源 | 40 个原厂温区中有 39 个进入静态对照。26 个 LVTS 通道只做静态核查，另外 13 路执行了模拟输入测试 | 原机传感器标定、真实总线时序、充电保护和长期温控 |
| 服务 | ARM64 Debian 13.8 在 QEMU virt 中连续启动两次，SSH、Nginx、Docker 和 ext4 跨启动读回通过 | 手机上的网络、散热、功耗与无人值守运行 |

### 为什么为 21641 单独写设备树

设备树描述硬件怎样接线、如何供电以及驱动应该使用哪些资源。参考机型 qqcandy 的 GPIO90/91 分配给串口，21641 将它们用于充电通信。GPIO119 在两块板上的用途也不同。这个项目只移植已经找到板级依据的部分，运行时内存保留区、充电管理、无线和显示的未完成项分别列在板级文档中。

### 两个值得复核的实验

- **温度通道故障隔离。** 对照[双 PMIC 正常输入](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/THERMAL_PMIC.json)和[强制超时](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/THERMAL_TIMEOUT.json)。模拟 VIN5 超时后，充电 IC 的温度变为不可用，其余 12 路保持原值。无效样本单独记录，不能当成 0°C。
- **服务器跨重启读回。** 第一轮写入标记文件，第二轮从同一个 ext4 文件系统读回。两轮都检查了 SSH 会话、HTTP 内容、Docker 容器和正常关机。ECM、NCM 测试使用虚拟 USB，核对 HTTP 和 SSH 主机公钥，完整登录走 virtio。没有把虚拟网卡的结果计入手机验收。

## 在自己的电脑上复核

使用 Python 3.10 或更新版本，在仓库根目录运行。Windows 如果使用 Python 启动器，可以用 `py -3` 替换 `python`。

```sh
python -I -B tools/verify_research.py
```

该脚本只使用标准库。它检查设备树内容和摘要、8 套构建清单中的配置与回执、两份源码差异，以及上面两个实验的记录。默认跳过裸内核和符号表。输出中的 `PASS` 表示保留的材料匹配，脚本不会重新启动虚拟机或连接手机。

只关心板级描述时可以运行更小的检查。

```sh
python -I -B rmx3560-linux-port/scripts/verify_mainline_dtb.py
```

正常结束时会出现 `PASS: RMX3560 mainline compile-check DTB invariants`。若哈希不匹配，先还原原始换行符并核对分支，避免用重新生成的摘要覆盖历史证据。

## 源码和构建依据

| 组成 | 内容 |
| --- | --- |
| [厂商参考树](rmx3560-linux-port/docs/SOURCE_BASELINE.md) | realme AndroidU，固定提交 [84cca309](https://github.com/realme-kernel-opensource/realme_gt-neo3-AndroidU-kernel-source/commit/84cca309d8e695cbe9eebc2bc9c0fcf5d851e57e) |
| [主线参考树](rmx3560-linux-port/docs/MAINLINE_BASELINE.md) | MT6895-Mainline Linux 6.18，固定提交 [3e9df2e4](https://github.com/MT6895-Mainline/linux/commit/3e9df2e462107fcd597f00fdbdc8d9b8f40f36b1) |
| [源码差异](docs/archive/source-deltas/verified.json) | 保留两份实际工作树差异、归档哈希与文件摘要。清理前在基线上回放了主线 7 个和厂商 4 个文件 |
| [内核配置](rmx3560-linux-port/configs/) | 分为基础板级、服务器和温控配置。每次构建采用的完整配置保存在对应产物目录 |
| [实验脚本](rmx3560-linux-port/arm64-lab/) | 记录 QEMU、Debian 构建、USB、容器与模拟采样的测试过程。外部工具、磁盘和依赖需要另外准备 |

复现编译前先核对源码版本和[历史构建日志](rmx3560-linux-port/docs/BUILD_JOURNAL.md)。历史补丁与最终源码差异有重合，不能全部顺序叠加。仓库没有打包外部内核源码树、MSYS2、QEMU、Debian 系统盘或完整 OTA。原环境的启动脚本依赖这些输入。

## 下一步的验收顺序

1. 明确该机可用的启动和恢复条件，记录真实的运行时内存与保留区。当前停在这里。
2. 具备条件后先独立验证最小内核和用户空间，再核对 UFS、USB 设备模式、供电、温度、充电与关机行为。
3. 确认上述硬件表现后，在手机上重新测试 SSH、Nginx、容器网络、断电恢复和持续负载。虚拟机结果仅供对照。

## 构建文件与分支

[主分支](https://github.com/AKA-liang/RMX3560-Linux/tree/main)收录移植源码、板级数据、历史配置、构建摘要和精简后的验证记录。[构建分支](https://github.com/AKA-liang/RMX3560-Linux/tree/builds-20261225/builds)额外存放 8 个 ZIP，按构建目录同名对应。每包含 ARM64 裸内核 `Image` 和本次编译生成的符号表 `System.map`。这些文件**不能直接刷入手机**。

| 建议查看的构建 | 用途 |
| --- | --- |
| [vendor 5.10.168](rmx3560-linux-port/artifacts/vendor-5.10.168-f40cfg-20261224/) | 对照厂商源码与 F.40 配置的版本差异 |
| [mainline 6.18 QEMU](rmx3560-linux-port/artifacts/mainline-6.18.0-qemu-baseline-20261224/) | 虚拟硬件的基础启动对照 |
| [server](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-server-20261225/) | 查看 Debian 和容器服务的首次验证 |
| [thermal-server](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/) | 对照新增温度驱动后的两轮服务和故障测试 |

在构建分支根目录运行下面的命令，逐个读取压缩包中的两份文件，与对应的 `SHA256SUMS` 核对，无需先解压。

```sh
python -I -B tools/verify_research.py --archives builds
```

主分支按原样保留历史校验清单，清单里的 `Image` 和 `System.map` 在构建分支的 ZIP 内。若只想取源码，可在 GitHub 下载主分支 ZIP，或使用 `git clone --single-branch --branch main` 加仓库地址。

## 资料边界

仓库使用经过筛选的研究快照。原始 GPT、设备分区、个人标识、手机界面截图、原始串口日志、登录材料和电脑清理记录留在本地。固件来源的静态设备树与运行时硬件状态分开记录。涉及外部源码的部分保留上游出处和原有许可说明。

历史实验脚本中记录了当时的工具目录。重新编译需要准备兼容的源码、交叉工具链和依赖。请勿据此把历史测试记录当作当前正在运行的服务器。
