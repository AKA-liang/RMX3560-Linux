#!/usr/bin/env bash
# Build the public Realme AndroidU 5.10.168 source with the actual RMX3560
# F40 config. Run from MSYS2 bash on Windows:
#   bash rmx3560-linux-port/scripts/build-vendor-kernel.sh
# This only produces an offline Image; it does not flash or boot anything.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/../.." && pwd)"
KDIR="${KDIR:-$WORKSPACE/sources/realme-kernel-full}"
JOBS="${JOBS:-8}"
PYTHON_BIN="${PYTHON_BIN:-python3}"

cd "$KDIR"
if [[ ! -f Makefile || ! -d vendor ]]; then
	echo "Missing complete source/vendor tree in $KDIR" >&2
	exit 2
fi
if [[ ! -f .config ]]; then
	echo "Missing .config; seed with the RMX3560 runtime config and olddefconfig first." >&2
	exit 2
fi

COMMON=(
	ARCH=arm64
	CROSS_COMPILE=aarch64-linux-gnu-
	LLVM=1
	LLVM_IAS=1
	HOSTCFLAGS=-DRMX3560_NO_OPENSSL_ENGINE
	KCFLAGS=-Wno-error\ -Wno-strict-prototypes\ -Wno-default-const-init-var-unsafe\ -Wno-default-const-init-field-unsafe\ -Wno-uninitialized-const-pointer
	LD_COMPAT=ld.lld\ -m\ armelf_linux_eabi
	PYTHON=$PYTHON_BIN
	KBUILD_BUILD_USER=rmx3560-port
	KBUILD_BUILD_HOST=offline
)

echo "== noninteractive config normalize =="
make -j"$JOBS" "${COMMON[@]}" olddefconfig
echo "== prepare host tools =="
make -j"$JOBS" "${COMMON[@]}" prepare
"$PYTHON_BIN" "$WORKSPACE/tools/mirror_msys_host_exes.py" "$KDIR"
echo "== build Image =="
if ! make -j"$JOBS" "${COMMON[@]}" Image; then
	# MSYS GNU make passes Unix jobserver fds to Python scripts. After the
	# compile succeeds, the Windows-host vmlinux link needs this serial retry.
	echo "== parallel run failed; retrying final link with -j1 =="
	make -j1 "${COMMON[@]}" Image
fi
sha256sum arch/arm64/boot/Image
