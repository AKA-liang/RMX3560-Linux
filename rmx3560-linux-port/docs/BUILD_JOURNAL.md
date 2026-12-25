# Build journal — 2026-12-24

This journal records actual commands and outcomes so the next session can
continue from evidence rather than re-deriving gaps.

- DTC round-trip: actual base DTB 307960 bytes and DTBO 178134 bytes
  decompiled with DTC 1.8.1, recompiled; both SHA-256 exactly matched
  original bytes. `make verify` passed all six checks.
- Installed MSYS2 20261216 via winget (per user), then packages listed in
  [BUILD_VENDOR_KERNEL.md](BUILD_VENDOR_KERNEL.md).
- Downloaded full official kernel archive (229,274,439 bytes) with curl from
  codeload after git blob fetches had timed out. Extracted then supplied the
  official vendor archive (35,399,878 bytes). Vendor extracted to
  `sources/vendor`, sibling of kernel tree.
- First Kconfig run failed on missing `kernel/oplus_cpu/sched/Kconfig`
  (lost symlink). After vendor materialization `olddefconfig` exit 0.
- Build iterations encountered and resolved: OpenSSL4 ENGINE link failure,
  wrong default clang target (missing CROSS_COMPILE), missing `LLVM_IAS=1`,
  LLD default COFF emulation on Windows, new Clang warning families,
  Windows `.exe` host-tool suffix, ASN.1 host-tool generation, and
  case-insensitive netfilter collisions.
- Build attempts are logged in `sources/build-image-attempt*.log`; these are
  raw logs, not committed to the project repo.

## Pending at checkpoint

`kernel/kheaders_data.tar.xz` failed with exit126 because the bundled
`tools/build/cpio` and `tools/build/tar` are Linux ELF host binaries.
Installed MSYS cpio/perl and patched `kernel/gen_kheaders.sh` to use native
host tools only on MSYS; build attempt13 resumed and was running.

Attempt13 progressed beyond kheaders and netfilter collision fixes into UFS
driver compilation. UFSHPB code then triggered two more Clang-23-only
`-Werror,-Wstrict-prototypes` failures. Attempt14 found that `KCFLAGS=-Wno-error`
alone did not override a later directory-level `-Werror`. Attempt15 added
explicit `-Wno-strict-prototypes` (plus the three earlier warning suppressions)
and compiled through the remaining subsystems to the final link stage.

### Final outcome — build succeeded

- The full vendor-configured ARM64 compile completed. Attempt16 reached
  `scripts/link-vmlinux.sh`, which needed `python` in the MSYS PATH; passed
  `PYTHON` pointing at installed Python 3.12.10.
- Parallel -j8 failed in `scripts/jobserver-exec` because Windows Python
  has no `/proc/self/fd` and no `os.O_NONBLOCK`. Objects were retained;
  attempt17 completed the final link with `make -j1`, job exit code 0.
- Produced and archived: `Image` 48,205,788 bytes SHA-256
  `0afce7e3a49fb608d690aa10562fe4c3886871a80cbaa846531b7c58329f025c`;
  `System.map` 8,105,324 bytes SHA-256
  `bde79aa00961d2aa4cec59dea15b2b0a59eaad041d5f9cccb14dd9c71f221d55`.
- `file Image`: Linux kernel ARM64 boot executable Image, little-endian,
  4K pages; bytes 56-59 = `ARMd`. `vmlinux` is ELF64 LSB AArch64, entry
  `0xffffffc008000000`, Build ID `88aebdbc35fd1665b20f5899b3f8373f05b4209f`.
- Embedded banner: `Linux version 5.10.168 (rmx3560-port@offline)` with
  MSYS Clang 23.1.8/LLD 23.1.8; `make kernelrelease` = `5.10.168`.
- This closes the “real build success” milestone for the public vendor
  source. It does not establish device boot or hardware functionality.

No phone operation took place in any build attempt. The phone remains
locked/green in its stock Android state.
