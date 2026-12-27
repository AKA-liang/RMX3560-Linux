# 研究路线图

[首页](README.md) · [实测时间线](docs/PROJECT_STATE.md) · [复现实验](docs/REPRODUCE.md) · [贡献指南](CONTRIBUTING.md)

**近期目标是把离线可验证的板级候选推进到真机最小启动。** 真机尚缺可验证的启动权限和恢复能力。内核编译和虚拟机实验可以并行推进。

## 今天就能接手

### 1. 解释第 40 个温区

[设备树](rmx3560-linux-port/dts/extracted/rmx3560-f40.merged.actual.dts)有 40 个温区。运行[温区对照](docs/REPRODUCE.md)可以看到，26 个 LVTS 通道和 13 个辅助温区已经匹配，剩下的是无线子系统的 `consys`。

- 从原厂 `thermal-sensors` 引用追到传感器提供者，对照[候选板级文件](rmx3560-linux-port/dts/mainline/mt6895-oplus-rmx3560.dts)和[连线检查](rmx3560-linux-port/arm64-lab/verify_connectivity.py)。列出缺失的运行时内存与校准证据。
- 交付一份引用关系表和能拒绝错误引用的测试。没有实机资源依据时保持节点禁用。只增加温区数量不能证明传感器可用。

### 2. 复核构建与回归测试

从 [8 组构建](https://github.com/AKA-liang/RMX3560-Linux/tree/builds-20261225/builds)中选择一组。锁定[主线](rmx3560-linux-port/docs/MAINLINE_BASELINE.md)或[厂商](rmx3560-linux-port/docs/SOURCE_BASELINE.md)的提交，核对工具链、最终源码差异和对应 `kernel.config`。厂商公开树是 5.10.168，实机为 5.10.209。

交付构建环境、输入摘要、可重复的命令和差异说明。先对照驱动符号和设备树。二进制摘要不同要记录原因，不能把一次编译成功记作真机启动。

### 3. 补齐服务实验的重建材料

[两轮 Debian 回执](rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/DEBIAN_VALIDATION.json)可供核验。[虚拟机实验](rmx3560-linux-port/arm64-lab/README.md)的系统盘和外部工具没有分发。可先整理从公开软件源创建新实验盘的输入清单，记录版本、来源、校验值和可重复的构建步骤。每次实验生成独立登录材料，不要分发私钥。

完成条件是另一台电脑能从公开输入启动两次，第二次读到第一次写入的标记，并验证 SSH、HTTP、容器与正常关机。结果归入 QEMU 一栏。

## 真机研究的前置条件

| 阶段 | 当前证据 | 什么结果才算完成 |
| --- | --- | --- |
| 启动与恢复 | [F.40 记录](docs/F40_BOOTLOADER_AUDIT.md)中 Fastbootd 可查询，引导程序接口未建立，资格未知 | 同型号、同固件上有可核验的受支持启动路径和回到原厂系统的验证记录 |
| 最小启动 | 板级候选可编译，静态内存描述不完整 | 从启动日志确认实际内核版本、板号、可用内存与保留区，记录可重复的控制台输出和正常重启 |
| 存储和网络 | UFS 三组供电、USB 外设模式有静态依据，无线节点处于禁用状态 | 实机记录 UFS 只读识别、USB 枚举和网络连接，各项单独验收 |
| 供电与热保护 | 温度通路有静态对照及模拟故障实验 | 记录实际传感器校准、充电策略、异常保护和负载下的温度变化。在此之前不安排无人值守负载 |
| 日常服务器 | QEMU 中服务与持久化通过 | 在手机上复测服务、网络恢复、重启持久化和持续负载，注明时长、供电条件及失败记录 |

## 已经试过的方法

- [深度测试、OEM 开关、Fastbootd 和引导级 Fastboot](docs/F40_BOOTLOADER_AUDIT.md)各有独立观察结果。没有新的机型、固件或运行证据时，重复切换开关无法回答资格问题。
- 读到 GPT 可帮助确认存储布局。现存小分区备份不能证明能恢复系统。
- 同平台参考板的 GPIO90、91 和 119 与本板用途不同。[板级说明](rmx3560-linux-port/dts/mainline/README.md)记录了接线冲突。其他机型的启动结果不能作为本机验收。
