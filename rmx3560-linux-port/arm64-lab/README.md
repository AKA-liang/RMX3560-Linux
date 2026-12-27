# RMX3560 F.40 的 ARM64 启动实验

## 新副本可以直接做什么

先看[独立复现实验](../../docs/REPRODUCE.md)。在仓库根目录执行 `python -I -B tools/verify_research.py` 就能重算板级清单、检查温区映射和禁用的无线节点。下文保留原 Windows 实验环境的登录、磁盘和运行记录。运行虚拟机还需自行准备外部工具、原始输入及磁盘。

## 原实验环境中的 Debian 登录方式

在已准备好 QEMU、专用磁盘及依赖的原 Windows 实验环境中，双击 [Start-Debian.cmd](Start-Debian.cmd)。约一分钟后进入 `lab@rmx-virt`，窗口显示当次可用的网页地址。输入 `exit` 即可正常关机并保留自己的文件。等窗口退出再启动下一次。直接关闭窗口可能导致虚拟磁盘未正常卸载。

当时使用的是电脑上由 QEMU 运行的 ARM64 Debian 13.8，使用项目编译的 Linux 6.18.0。它不连接手机。已在交互终端用普通账户实测以下命令。

```sh
uname -rm
cat /etc/debian_version
systemctl is-active ssh nginx docker
curl -fsS http://127.0.0.1/health.json
```

SSH 与 Nginx 仅绑定 Windows 的 127.0.0.1 随机端口，虚拟机使用受限网络。登录使用本机单独生成的 SSH 身份，校验固定的虚拟机主机公钥。禁止密码、root 登录和 SSH 转发。lab 不属于 docker 组。容器验收由临时测试磁盘内的独立服务执行。

原实验环境的私有文件位于项目的 `tools/arm64-lab/debian13`，在移植仓库外。原始安装盘 `server.ext4` 和安装回执 `server-install.json` 独立保存。交互使用 `interactive/work.ext4`，自动测试另建临时副本。两个保留的磁盘各 3 GiB，都包含虚拟机主机身份，请留在本机。登录凭据在当前 Windows 用户的本地应用数据目录中。不要把磁盘、登录凭据或手机原始备份提交到仓库。

## 完整验证

在本目录的 PowerShell 7 运行 `.\Verify-Server.ps1`。需要本机已准备好的固件资料、编译产物、虚拟机、独立磁盘、实验模块及 MSYS2。脚本不会操作手机，也没有联网下载步骤。

- 校验 F.40 原始镜像、重启记录、39 个已描述的温区、无线节点停用状态和编译后的内核。运行真实 C 换算代码，并检查人为改错通道、供电相关校准位置和表数据时能否报错。
- 依次运行旧内核对照、新内核板载温度、模拟双 PMIC 和 VIN5 采样超时四种场景。仅在 QEMU 虚拟内存中放入构造的采样和校准值。无线、真实电池、充电安全以及外设总线均未做真机验证。
- 用同一临时 ext4 副本启动两次 Debian。第一轮只向副本安装测试服务，第二轮直接由磁盘启动。两轮都有 SSH 登录、Nginx 页面、Docker 容器和正常关机检查。第二轮还检查第一轮写入的数据。
- 容器由已校验的本地 BusyBox 导入，禁止拉取，使用非特权账户、只读根、零附加能力和桥接网络。实查 overlay2、cgroup v2、0.5 CPU、64 MiB 和 32 进程上限。
- 模拟 USB 采用 Linux dummy_hcd 和独立网络命名空间。ECM、NCM 都比较 HTTP 正文及本机 SSH 主机公钥。完整 SSH 登录经 virtio 转发。未验证 Windows 实体 USB 枚举、MTU3、供电或机身插口。

[最新产物和运行回执](../artifacts/mainline-6.18.0-rmx-thermal-server-20261225/README.md)与测试产生的 `out` 目录分开保存。若只运行 Debian 两次启动验收，可用 `python.exe -E -s -B debian_server.py --usb`。不带参数时只省略模拟 USB 项目。

### 安装材料与重建范围

已从 [Debian 官方仓库](https://deb.debian.org/debian/)取得 trixie ARM64 安装器与 163 个包。用 [Debian 归档签名密钥](https://ftp-master.debian.org/keys.html)验证 InRelease，再按清单核对索引、安装器和软件包的 SHA-256。运行 `python.exe -E -s -B debian_mirror.py` 会重新验证现有缓存并生成本机安装包集合。只有显式添加 `--download` 才会下载缺项。

在已有本项目依赖和已校验安装器的环境中，`debian_bootstrap.py` 使用 QEMU 的两块虚拟磁盘安装最小 Debian，第二块是只读安装源。安装器不使用互联网。已有原始安装盘时会拒绝重装。安装器摘要与当前索引必须对应，软件仓库变更后需要成套复核。测试结果不会代替可发布的发行版镜像。

## 早期无盘实验

无盘组使用 F.40 原厂内核、从官方源码编译的 5.10.168 内核或 6.18 系列内核，加载自建的内存文件系统。自写的 /init 作为 PID 1 启动。Debian 6.12.117 内核用于 virtio 对照。该组只使用静态 BusyBox。

### 复跑无盘组

当前电脑已备齐 Python 3.12、系统 tar 和项目内的独立工具目录。在本目录的 PowerShell 7 中运行以下命令。

```powershell
.\run.ps1
```

`run.ps1` 只运行无盘虚拟机，不透传 USB。测试仅监听 Windows 的 127.0.0.1 临时端口。网络测试结束后虚拟机自动关机，结果写入 out 目录。输出仅供电脑上测试，不可刷入手机。

### 校准依赖和独立服务测试

以下两条可在新副本的本目录运行。第一条生成板级清单，第二条对照温区。有构建包时会额外核验内核配置与符号。

```powershell
python.exe -I -B board.py
python.exe -E -s -B verify_thermal.py
```

以下命令仅适用于已完整准备的原实验环境。需要 QEMU、原始启动输入、mke2fs.exe 和同目录的 mke2fs.conf。

```powershell
python.exe -E -s -B test_server.py
```

虚拟机使用临时目录内新建的 32 MiB ext4 文件和 virtio 网卡。首次从启动包读取主板清单写入磁盘。第二次启动包移除了清单，QEMU 只读连接同一磁盘，Linux 只读挂载并禁用日志回放。两次都由 Windows 从回环端口访问 `/health.json` 和 `/board.json`，校验内容、磁盘摘要和关机结果。脚本结束会清理临时磁盘，保留 `out/server.json`、两套启动包、串口日志与单次测试结果。

两次启动还会在 cgroup v2 创建空测试组、写入并读回进程上限，创建独立的 PID、挂载和网络命名空间，检查子进程的 PID 和网卡可见性。未启动 Docker。虚拟硬件使用 QEMU 自带设备树，HTTP 提供的是预先生成的静态主板资料。

### 无盘回归

| 测试 | 内核与设备 | 判定依据 |
|---|---|---|
| f40-local | 原厂 5.10.209，无网卡 | ARM64、PID 1、虚拟机内回环 HTTP、正常关机 |
| f40-usb | 同一原厂内核，QEMU 模拟 xHCI 与 USB 网卡 | 另由 Windows 获取 health.json，并逐字节比较 board.json |
| built-local | 本项目自构建的 5.10.168，无网卡 | ARM64、PID 1、虚拟机内回环 HTTP、正常关机；验证编译产物确实能启动 |
| built-usb | 同一自构建内核，QEMU 模拟 xHCI 与 USB 网卡 | 另由 Windows 获取 kernel=5.10.168 的 health.json 并逐字节比较 board.json |
| mainline-local | 本项目自构建的 MT6895 主线 6.18.0 通用内核，无网卡 | ARM64、PID 1、虚拟机内回环 HTTP、正常关机；再次验证主线 Image 能启动用户态 |
| rmx-mainline-local | 加入 RMX 外设配置片段后的主线 6.18.0 内核，无网卡 | 同样核对哈希并验证 PID 1、回环 HTTP、正常关机；仍不是 RMX 硬件 probe |
| rmx-usb-mainline-local | 再加入 MT6368 VUSB 与 USB gadget 网络配置的主线 6.18.0 内核，无网卡 | 核对新哈希并验证同一组启动检查；QEMU 不测试 RMX DTS 的 USB 节点 |
| debian-virtio | Debian 6.12.117 ARM64 与 virtio 网卡 | 以相同用户空间和 HTTP 检查对照 |

每个测试产生同名的 .log 串口记录与 .json 判定结果。f40-usb 与 built-usb 都报告过 USB 控制请求失败，详见结果的 stderr；两个内核随后均通过 cdc_ether 注册 usb0，两项 HTTP 请求均成功。此处虚拟机是 USB 主机，不能据此认定真机作为 USB 外设连接电脑也会工作。built 测试还会核对 Image 的 SHA-256 等于归档值 `0afce7e3…f025c`，内嵌启动字符串来自 `rmx3560-port@offline`。

2026-12-24 的本轮复跑全部通过：built-local 与 built-usb 的 `passed=true`，实际终端启动标识为 `LAB_INIT pid=1 arch=aarch64 kernel=5.10.168`；host_http 返回的 kernel 字段也是 `5.10.168`。报告快照存于 `../artifacts/vendor-5.10.168-f40cfg-20261224/QEMU_VALIDATION.json`。这证明本项目构建的内核在 **QEMU 虚拟硬件**可以启动到 Linux 用户态；它没有加载 21641 平台驱动，也没有在手机上启动。

mainline-local 使用 [mainline 6.18.0 通用内核产物](../artifacts/mainline-6.18.0-qemu-baseline-20261224/README.md)：启动前重新核对 Image 哈希及 `Linux version 6.18.0 (rmx3560-port@offline)`，实际输出 `LAB_INIT pid=1 arch=aarch64 kernel=6.18.0`，guest_http、shutdown、no_panic 全部通过。串口同时可见 fork 的 XAGA-CONSYS 驱动在 QEMU 上初始化超时，但没有阻止 PID 1 启动；它证明的是主线 Image 的虚拟硬件启动链，而非 RMX3560 平台驱动。

rmx-mainline-local 使用 [加入 RMX headless 配置片段后编译的 Image](../artifacts/mainline-6.18.0-rmx-headless-config-20261224/README.md)，再次核对新哈希 `46776f7c…b8f54` 并完成同样四项检查。

rmx-usb-mainline-local 使用 [加入 USB 候选配置后的 Image](../artifacts/mainline-6.18.0-rmx-usb-config-20261225/README.md)，核对新哈希 `bfa21557…ed6b` 后四项检查全部通过。它仍使用 QEMU 的虚拟设备树，不能据此认定 RMX DTS 中已启用的 USB2 节点会在手机硬件上工作。

## 主板验证范围

board.py 按实测项目号、DTB 和 DTBO 索引检查来源哈希，默认读取已校验的合并树，另可通过 `--libfdt` 重做合并，检查合并数据结构和设备节点。合并文件有 1,771 个节点、40 个热区，5 个 I²C 节点名称和地址与既有记录一致。板卡标识和驱动清单作为静态文件经 HTTP 提供。

主板合并结果与 QEMU 使用的虚拟设备树分开。QEMU 实际运行 linux,dummy-virt，无法模拟这台手机的 MT6895 外设。没有把主板信息作为成功启动真机的证据。

从 USB、UFS 和充电相关的 5 个模块出发，按原厂 modules.dep 递归找到含自身在内共 28 个模块。26 个直接列于 modules.load，另两个 rpmb.ko 和 test-kit.ko 已在原厂 vendor_boot 内查到。此结果只说明文件存在。没有在虚拟硬件上加载手机充电、存储或温控模块。

## 输入及可复核材料

- 原实验工作区的 `../../tools/arm64-lab` 目录曾包含 [MSYS2 QEMU 11.2.0](https://packages.msys2.org/packages/mingw-w64-ucrt-x86_64-qemu)、libfdt 和依赖，packages.json 保存使用的包名和 SHA-256。工具仅解包到该目录。
- inputs/boot.img 是本地 F.40 原厂 OTA 的提取件。build.py 核对哈希和内核版本，再解压原始内核，不改写原件。
- inputs/busy9.deb 来自 [Debian trixie ARM64 busybox-static](https://packages.debian.org/trixie/arm64/busybox-static/download)，版本 1.37.0-6+b9。
- inputs/debian-linux-alt 和 debian-initrd-alt.gz 为 Debian trixie ARM64 netboot 的 linux 和 initrd.gz。只提取虚拟网络所需的四个模块，未执行安装程序。build.py 固定输入哈希。
- 原始输入、工具和 out 目录未随仓库分发。代码目录单独复制到其他电脑时仍需准备相应文件。

下一项实机验收需要能正常加载自定义启动系统的设备。先验证串口或 USB 外设通信、只读存储枚举、温控和供电，再考虑持久服务。
