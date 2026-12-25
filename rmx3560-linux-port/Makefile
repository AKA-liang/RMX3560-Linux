DTC ?= dtc
OUT := dts/build

.PHONY: all verify clean

all: $(OUT)/mt6895-base.roundtrip.dtb $(OUT)/21641-index1.roundtrip.dtbo

$(OUT):
	mkdir -p $(OUT)

$(OUT)/mt6895-base.roundtrip.dtb: dts/extracted/mt6895-base.actual.dts | $(OUT)
	$(DTC) -I dts -O dtb -o $@ $< 2>$(OUT)/base-compile.stderr.txt

$(OUT)/21641-index1.roundtrip.dtbo: dts/extracted/21641-index1.actual.dts | $(OUT)
	$(DTC) -I dts -O dtb -o $@ $< 2>$(OUT)/dtbo-compile.stderr.txt

verify: all
	sha256sum -c dts/SHA256SUMS

clean:
	rm -rf $(OUT)
