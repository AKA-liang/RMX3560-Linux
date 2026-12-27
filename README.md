# 真我 GT Neo 3 原生 Linux 服务器移植研究

**realme GT Neo 3 国行 80W · RMX3560 · 主板 21641 · 天玑 8100（MT6895）**

目标是让闲置手机独立启动 ARM64 Linux，用 Debian 提供 SSH、Nginx 和容器服务。**目前手机仍运行原厂 Android 14 F.40，尚未启动自编内核。** 8 组内核构建已归档。Debian 服务和跨重启读回在电脑上的 QEMU 虚拟机通过，手机上没有部署这些服务。仓库不提供可刷写的系统包。

[English overview](rmx3560-linux-port/README.md) · [实验时间线](docs/PROJECT_STATE.md) · [真机启动记录](docs/F40_BOOTLOADER_AUDIT.md) · [复现实验](docs/REPRODUCE.md) · [研究路线图](ROADMAP.md) · [参与贡献](CONTRIBUTING.md)

## 为什么还没在手机上启动

- **真机停在启动权限和恢复验证。** 官方深度测试返回“该机型不支持深度测试”。Android 的 OEM 解锁选项曾打开，重置后复查仍为 `locked / green`。无法仅凭此次结果判断服务端政策或其他固件的适用性。
- **两种 Fastboot 要分开看。** 能进入的是 Android 用户空间的 Fastbootd。它不支持这次资格查询。请求进入引导程序时，两轮监测均未建立可查询的连接，手机回到了 Android。资格值仍未知。启动记录显示校验失败后发生复位，尚不能确定日志中的 `serial` 指什么。
- **有备份仍缺恢复实证。** 主、备 GPT 与 81 个分区的布局已核对，另保存了 18 个小分区。没有全盘镜像，也没有验证整机恢复。请勿将这些研究产物写入手机。

## 研究路线

| 研究线 | 取得的结果 | 下一步要拿到的证据 |
| --- | --- | --- |
| 真机 | 硬件与固件基线 → 分区表核验 → 启动日志 | 可重复的启动与恢复记录，运行时内存布局 |
| 板级适配 | 原厂设备树 → 21641 候选 → 存储、USB、温控和无线静态检查 | 真机驱动探测、供电、校准和故障保护 |
| 服务实验 | 内核构建 → QEMU 启动 → 两次 Debian 服务测试 | 同一组测试在手机上的日志、持久化和温度记录 |

**第一次来，先跑下面的一条验证命令。** 没有手机也能做[温区接线反例实验](docs/REPRODUCE.md)或复查[未覆盖的无线温区](ROADMAP.md)。如果已有同型号实测，按[贡献指南](CONTRIBUTING.md)说明版本、观察位置和证据范围。

## 先在电脑上验证

需要 Git 和 Python 3.10 或更高版本。检查只使用 Python 标准库，下载完成后可以离线运行，无需手机、ADB、QEMU 或管理员权限。

```sh
git clone --single-branch --branch main https://github.com/AKA-liang/RMX3560-Linux.git
cd RMX3560-Linux
python -I -B tools/verify_research.py
```

Windows 可以用 `py -3` 替换 `python`。也可以[下载主分支 ZIP](https://github.com/AKA-liang/RMX3560-Linux/archive/refs/heads/main.zip)，解压后在含有 `tools` 的目录执行最后一行。

脚本从公开输入重新计算板级清单，比较 26 路 LVTS 和 13 个辅助温区，检查无线节点仍处于禁用状态。它还会核对 8 套构建记录、两份源码差异和已保存的 Debian 与温度实验回执。主分支的预期末尾输出如下。

```text
PASS: device trees, 8 build manifests, source diffs, 2 saved Debian runs and thermal evidence
Image and System.map: skipped
```

主分支没有保存大型二进制包，因此最后一行的 `skipped` 属于预期结果。默认使用已验证的合并设备树，不启动虚拟机。[复现实验指南](docs/REPRODUCE.md)列出了如何从基础树重新合并、检查故障反例和验证内核符号。

## 研究进展

| 层级 | 已确认 | 仍缺少的证据 |
| --- | --- | --- |
| 手机实测 | RMX3560_14.0.0.932(CN01)，A 槽，locked / green。OEM 选项曾打开，能进入用户空间 Fastbootd | 引导级 Fastboot 未建立连接，解锁资格未获得有效返回值 |
| 原厂与厂商源码 | 从 F.40 提取基础设备树，实机选用叠加层 1。公开厂商树 5.10.168 编译成功 | 实际内核为 5.10.209，不能假定两个版本完全一致 |
| Linux 6.18 | 已建立 21641 专属板级文件，静态核对 UFS 三组供电、USB 2.0 候选配置、温区和驱动符号 | 实际启动时内存布局、UFS 读写、USB 枚举和供电稳定性 |
| 温度与电源 | 40 个原厂温区中有 39 个进入静态对照。26 个 LVTS 通道只做静态核查，另外 13 路执行了模拟输入测试 | 原机传感器标定、真实总线时序、充电保护和长期温控 |
| 服务 | ARM64 Debian 13.8 在 QEMU virt 中连续启动两次，SSH、Nginx、Docker 和 ext4 跨启动读回通过 | 手机上的网络、散热、功耗与无人值守运行 |

## 从硬件到服务

| 想复核的内容 | 入口 |
| --- | --- |
| 机型、内核能力与启动限制 | [结构化硬件基线](rmx3560-linux-port/target/rmx3560-f40.json) · [F.40 实机记录](docs/F40_BOOTLOADER_AUDIT.md) |
| 设备树如何从原厂数据迁移 | [原厂 DTB 与 DTBO](rmx3560-linux-port/dts/README.md) · [21641 板级源码](rmx3560-linux-port/dts/mainline/mt6895-oplus-rmx3560.dts) · [编译检查](rmx3560-linux-port/dts/mainline/BUILD_VALIDATION.md) |
| 温度测量与异常处理 | [驱动实现](rmx3560-linux-port/drivers/thermal/mediatek/rmx3560_temp.c) · [温度换算](rmx3560-linux-port/drivers/thermal/mediatek/rmx3560_temp_math.h) |
| Debian、网络和容器 | [实验环境](rmx3560-linux-port/arm64-lab/README.md) · [两次启动](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/DEBIAN_VALIDATION.json) · [交互登录](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/INTERACTIVE.json) |

### 为什么为 21641 单独写设备树

设备树描述硬件怎样接线、如何供电以及驱动应该使用哪些资源。参考机型 qqcandy 的 GPIO90/91 分配给串口，21641 将它们用于充电通信。参考板用 GPIO119 控制显示偏压，21641 用它控制电池运输模式。这个项目只移植已经找到板级依据的部分，运行时内存保留区、充电管理、无线和显示的未完成项分别列在板级文档中。

### 两个值得复核的实验

- **温度通道故障隔离。** 对照[双 PMIC 正常输入](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/THERMAL_PMIC.json)和[强制超时](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/THERMAL_TIMEOUT.json)。模拟 VIN5 超时后，充电 IC 的温度变为不可用，其余 12 路保持原值。无效样本单独记录，不能当成 0°C。
- **服务器跨重启读回。** 第一轮写入标记文件，第二轮从同一个 ext4 文件系统读回。两轮都检查了 SSH 会话、HTTP 内容、Docker 容器和正常关机。ECM、NCM 测试使用虚拟 USB，核对 HTTP 和 SSH 主机公钥，完整登录走 virtio。没有把虚拟网卡的结果计入手机验收。

## 核对内核压缩包

如需核对裸内核和符号表，请单独下载构建分支。在主分支目录之外运行以下命令，约需下载 146 MiB 的压缩包和配套资料。

```sh
git clone --single-branch --branch builds-20261225 https://github.com/AKA-liang/RMX3560-Linux.git RMX3560-builds
cd RMX3560-builds
python -I -B tools/verify_research.py --archives builds
```

检查会在内存中逐个读取 8 个 ZIP 中的 16 个文件，与对应构建目录里的 `SHA256SUMS` 比对。成功时末行显示 `Image and System.map: verified`。也可从[构建索引](https://github.com/AKA-liang/RMX3560-Linux/tree/builds-20261225/builds)只下载一组，并用[压缩包校验清单](https://github.com/AKA-liang/RMX3560-Linux/blob/builds-20261225/builds/SHA256SUMS)单独核对。

| 建议查看的构建 | 用途 |
| --- | --- |
| [vendor 5.10.168](rmx3560-linux-port/artifacts/vendor-5.10.168-f40cfg-20261224/) | 对照厂商源码与 F.40 配置的版本差异 |
| [mainline 6.18 QEMU](rmx3560-linux-port/artifacts/mainline-6.18.0-qemu-baseline-20261224/) | 虚拟硬件的基础启动对照 |
| [server](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-server-20261225/) | 查看 Debian 和容器服务的首次验证 |
| [thermal-server](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/) | 对照新增温度驱动后的两轮服务和故障测试 |

## 源码和构建依据

| 组成 | 内容 |
| --- | --- |
| [厂商参考树](rmx3560-linux-port/docs/SOURCE_BASELINE.md) | realme AndroidU，固定提交 [84cca309](https://github.com/realme-kernel-opensource/realme_gt-neo3-AndroidU-kernel-source/commit/84cca309d8e695cbe9eebc2bc9c0fcf5d851e57e) |
| [主线参考树](rmx3560-linux-port/docs/MAINLINE_BASELINE.md) | MT6895-Mainline Linux 6.18，固定提交 [3e9df2e4](https://github.com/MT6895-Mainline/linux/commit/3e9df2e462107fcd597f00fdbdc8d9b8f40f36b1) |
| [源码差异](docs/archive/source-deltas/verified.json) | 保留两份实际工作树差异、归档哈希与文件摘要。清理前在基线上回放了主线 7 个和厂商 4 个文件 |
| [内核配置](rmx3560-linux-port/configs/) | 分为基础板级、服务器和温控配置。每次构建采用的完整配置保存在对应产物目录 |
| [实验脚本](rmx3560-linux-port/arm64-lab/) | 记录 QEMU、Debian 构建、USB、容器与模拟采样的测试过程。外部工具、磁盘和依赖需要另外准备 |

复现编译前先核对源码版本和[历史构建日志](rmx3560-linux-port/docs/BUILD_JOURNAL.md)。历史补丁与最终源码差异有重合，不能全部顺序叠加。仓库没有打包外部内核源码树、MSYS2、QEMU、Debian 系统盘或完整 OTA。原环境的启动脚本依赖这些输入。

## 下一位研究者从哪里开始

| 手头的条件 | 可以做的第一件事 | 有用的交付物 |
| --- | --- | --- |
| 只有电脑和 Python | 跑[静态检查与反例](docs/REPRODUCE.md)，核对 `consys` 为何没有纳入 39 个温区 | 代码位置、输入差异、能复核的测试 |
| 有内核构建环境 | 对照[上游基线](rmx3560-linux-port/docs/MAINLINE_BASELINE.md)和构建配置，复查一个候选的内核符号 | 上游提交、工具链版本、配置与结果摘要 |
| 有同型号的可靠实测 | 对照[启动观察](docs/F40_BOOTLOADER_AUDIT.md)，区分手机画面、USB 枚举和引导程序日志 | 脱敏的时间顺序及能排除的假设 |

[路线图](ROADMAP.md)列出各项工作的完成条件。[贡献指南](CONTRIBUTING.md)提供可直接填写的 Issue 模板和隐私检查方法。

本项目为独立研究，与 realme 官方无隶属关系。实验快照日期为 2026 年 12 月 24 至 25 日。原始设备备份、个人标识和完整 OTA 未收录。上游源码与引用材料的来源见[厂商基线](rmx3560-linux-port/docs/SOURCE_BASELINE.md)和[主线基线](rmx3560-linux-port/docs/MAINLINE_BASELINE.md)，请按各文件的许可说明使用。
