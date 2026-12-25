#!/usr/bin/env bash
# Compile the RMX3560 alpha board scaffold against the pinned MT6895 6.18 tree.
# This is an offline DTB-only build. It does not build a bootable kernel package.
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
WORKSPACE="$(cd "$SCRIPT_DIR/../.." && pwd)"
SRC="${SRC:-$WORKSPACE/sources/mt6895-mainline-6.18}"
OB="${OB:-$WORKSPACE/sources/mt6895-mainline-build}"
CANONICAL="$WORKSPACE/rmx3560-linux-port/dts/mainline/mt6895-oplus-rmx3560.dts"
SOURCE_DTS="$SRC/arch/arm64/boot/dts/mediatek/mt6895-oplus-rmx3560.dts"
OUTDIR="$OB/manual"
DTC_BIN="$OB/scripts/dtc/dtc.exe"

test -f "$CANONICAL"
test -f "$SRC/arch/arm64/boot/dts/mediatek/mt6895.dtsi"
test -x "$DTC_BIN" || test -f "$DTC_BIN"
mkdir -p "$OUTDIR"
cp "$CANONICAL" "$SOURCE_DTS"
cp "${CANONICAL%.dts}-thermal.dtsi" "${SOURCE_DTS%.dts}-thermal.dtsi"

cd "$SRC"
gcc -E -nostdinc -I scripts/dtc/include-prefixes -undef -D__DTS__ \
	-x assembler-with-cpp -o "$OUTDIR/rmx3560.pre.dts" "$SOURCE_DTS" \
	2>"$OUTDIR/rmx3560.cpp.log"
"$DTC_BIN" -I dts -O dtb -o "$OUTDIR/rmx3560.dtb" -b 0 \
	-i arch/arm64/boot/dts/mediatek -i scripts/dtc/include-prefixes \
	-Wno-unit_address_vs_reg -Wno-unique_unit_address \
	-Wno-avoid_unnecessary_addr_size -Wno-alias_paths \
	-Wno-graph_child_address -Wno-interrupt_map -Wno-simple_bus_reg \
	"$OUTDIR/rmx3560.pre.dts" 2>"$OUTDIR/rmx3560.dtc.log"
sha256sum "$OUTDIR/rmx3560.dtb"
