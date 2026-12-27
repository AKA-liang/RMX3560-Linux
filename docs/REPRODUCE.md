# 从空目录复核 RMX3560 的板级实验

[首页](../README.md) · [研究路线图](../ROADMAP.md) · [原始实验环境](../rmx3560-linux-port/arm64-lab/README.md)

以下命令在仓库根目录运行，适用于 Windows PowerShell 和常见 Unix shell。Windows 也可把 `python` 换成 `py -3`。下载完成后，前四项只需 Python 3.10 及以上版本的标准库，无需手机、管理员权限或运行中的虚拟机。

## 1. 在新副本验证

~~~sh
git clone --single-branch --branch main https://github.com/AKA-liang/RMX3560-Linux.git
cd RMX3560-Linux
python -I -B tools/verify_research.py
~~~

这条命令只读，可以在没有 `out` 目录的副本运行。它会检查设备树摘要、重新计算板级清单、生成并比较温度配置、核对无线节点和热区映射，然后检查构建记录、源码差异以及保存的服务回执。最后输出 `Image and System.map: skipped` 表示没有要求核验内核二进制文件。

## 2. 重算主板清单

~~~sh
python -I -B rmx3560-linux-port/arm64-lab/board.py
~~~

默认读取[公开输入](../evidence/F40/board/inputs.json)和与历史摘要一致的合并树，重新解析节点、逐级检查启用状态、匹配 I²C 设备地址，按 `modules.dep` 计算模块依赖并对照 `modules.load`。全部字段与[参考结果](../evidence/F40/lab-results/board.json)一致才通过。

预计输出 `1771 nodes, 5 I2C matches, 40 thermal zones, 28 module references`。单独运行会在 `rmx3560-linux-port/arm64-lab/out/` 生成 `board.json` 和 `rmx3560-f40-merged.dtb`，加 `--check` 可避免写入。

| 输入 | 来源及用途 |
| --- | --- |
| [基础树](../evidence/F40/mt6895-base.dtb)和[叠加层 1](../evidence/F40/21641-index1.dtbo) | F.40 的静态设备描述。索引和 SHA-256 收录在输入清单 |
| [合并树](../evidence/F40/board/merged.dtb) | 由上述两项经 libfdt 生成，459,287 字节。与原实验的 SHA-256 一致。没有引导程序动态填写的完整内存布局 |
| [模块依赖](../evidence/F40/board/modules.dep)和[加载顺序](../evidence/F40/board/modules.load) | 仅模块名称与依赖，起点为 USB、UFS 和充电相关的 5 个模块 |
| [无线观察](../evidence/F40/board/connectivity.json) | 仅机型与版本、驱动绑定、属性名和两个字段是否可读。没有内存地址实测值或网络身份信息 |

**可选的独立合并。** 有可信的 libfdt 动态库时，另行运行以下命令，把示例路径换成实际库文件。Windows 可用 [MSYS2 DTC 1.8.1-2](https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-dtc) 的 `libfdt-1.dll`，Linux 可指定系统的 `libfdt.so.1`。库文件需与 Python 架构匹配。

~~~sh
python -I -B rmx3560-linux-port/arm64-lab/board.py --check --libfdt "/path/to/libfdt.so.1"
~~~

此模式重新应用叠加层并将结果与合并树逐字节比较。默认模式不调用外部库。若不同版本的库输出有差异，请保留版本和错误，不要直接覆盖基线。

## 3. 核对温度与无线硬件

~~~sh
python -E -s -B rmx3560-linux-port/arm64-lab/thermal_board.py
python -E -s -B rmx3560-linux-port/arm64-lab/verify_thermal.py
python -E -s -B rmx3560-linux-port/arm64-lab/verify_connectivity.py
~~~

- 第一条从原厂合并树重新生成温度描述并与候选文件比较。默认不写源码。
- 第二条比较实际设备树中的传感器引用、校准区间和通道。预期匹配 26 路 LVTS 和 13 个辅助温区。`Remaining: consys` 是已知缺口。校准区间匹配并不证明真实校准值正确。
- 第三条核对 24 组寄存器范围、供电、GPIO 和两个 Wi-Fi 中断。两个无线节点仍须禁用，缺少运行时保留区依据，未测试联网。

## 4. 确认错误接线能被发现

~~~sh
python -E -s -B rmx3560-linux-port/arm64-lab/test_thermal.py BoardTests.test_compiled_tree BoardTests.test_reject_miswiring
~~~

预期为 `Ran 2 tests` 和 `OK`。第二项在内存中逐个更改 8 处字段，包括温度查表、校准范围、传感器选择和临界温度。每次都必须被检查器拒绝。源文件不变，也不会访问手机。这项实验验证检查器识别错误的能力，不会触发实际温控保护。

有 GCC 的环境还可以运行 `python -E -s -B rmx3560-linux-port/arm64-lab/test_thermal.py BoardTests.test_calculation`。这会在本机编译温度换算单元测试，读取 166 对温阻表数据。此项不属于标准库检查。

## 5. 核验构建包和内核符号

在另一个空目录执行。预计额外下载约 146 MiB。

~~~sh
git clone --single-branch --branch builds-20261225 https://github.com/AKA-liang/RMX3560-Linux.git RMX3560-builds
cd RMX3560-builds
python -I -B tools/verify_research.py --archives builds
~~~

核验 8 个 ZIP 内的 16 个文件，并对 `devinfo-config` 和 `thermal-server` 两组检查内嵌内核配置、LVTS、PMIC、UFS、USB 等符号。预期末行 `Image and System.map: verified`。主分支也可以使用 `--archives ../RMX3560-builds/builds` 指向另一个副本的压缩包。无需解压到源码目录。

## 结果边界与常见问题

- 下载的 ZIP 解压后若找不到 `tools`，请进入包含根 README 的子目录。只复制 `arm64-lab` 会缺少同级设备树、配置和公开输入。
- 遇到哈希不一致，先确认文件来自同一个提交，且编辑器没有修改换行符。记录失败文件和分支，不要重写校验值来消除错误。
- Debian、SSH、Nginx、容器、模拟温度及超时隔离的原有回执可以核对。这里没有分发 Debian 磁盘、QEMU 或原始安装输入，运行本页命令不会重演这些开机实验，也不能证明手机已运行 Linux。
