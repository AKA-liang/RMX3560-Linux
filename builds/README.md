# RMX3560 离线构建文件

8 组压缩包，各含同一次构建的 ARM64 裸内核 `Image` 及对应符号表 `System.map`。请在电脑上复核，不要直接写入手机。构建版本和编译日期在文件名中，完整内核配置与校验摘要位于同名的 [artifacts 子目录](../rmx3560-linux-port/artifacts/)。

在本分支根目录运行 `python -I -B tools/verify_research.py --archives builds`，脚本将流式核验压缩包内部的 16 个文件，并检查设备树与服务实验记录。也可在本目录使用 `sha256sum -c SHA256SUMS` 核对 ZIP 文件本身。

| 压缩包 | 大小 | 对应实验 |
| --- | ---: | --- |
| [mainline-6.18.0-qemu-baseline-20261224.zip](mainline-6.18.0-qemu-baseline-20261224.zip) | 17.57 MiB | [基线启动](../rmx3560-linux-port/artifacts/mainline-6.18.0-qemu-baseline-20261224/README.md) |
| [mainline-6.18.0-rmx-devinfo-config-20261225.zip](mainline-6.18.0-rmx-devinfo-config-20261225.zip) | 17.73 MiB | [芯片信息与时钟配置](../rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-devinfo-config-20261225/README.md) |
| [mainline-6.18.0-rmx-headless-config-20261224.zip](mainline-6.18.0-rmx-headless-config-20261224.zip) | 17.63 MiB | [无显示器运行配置](../rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-headless-config-20261224/README.md) |
| [mainline-6.18.0-rmx-server-20261225.zip](mainline-6.18.0-rmx-server-20261225.zip) | 18.32 MiB | [Debian 服务器](../rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-server-20261225/README.md) |
| [mainline-6.18.0-rmx-thermal-config-20261225.zip](mainline-6.18.0-rmx-thermal-config-20261225.zip) | 17.73 MiB | [温度采样配置](../rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-config-20261225/README.md) |
| [mainline-6.18.0-rmx-thermal-server-20261225.zip](mainline-6.18.0-rmx-thermal-server-20261225.zip) | 18.33 MiB | [含温控驱动的服务器](../rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-thermal-server-20261225/README.md) |
| [mainline-6.18.0-rmx-usb-config-20261225.zip](mainline-6.18.0-rmx-usb-config-20261225.zip) | 17.71 MiB | [USB 网络候选](../rmx3560-linux-port/artifacts/mainline-6.18.0-rmx-usb-config-20261225/README.md) |
| [vendor-5.10.168-f40cfg-20261224.zip](vendor-5.10.168-f40cfg-20261224.zip) | 20.55 MiB | [厂商 5.10.168 对照](../rmx3560-linux-port/artifacts/vendor-5.10.168-f40cfg-20261224/README.md) |

[研究概览](../README.md) · [主分支](https://github.com/AKA-liang/RMX3560-Linux)
