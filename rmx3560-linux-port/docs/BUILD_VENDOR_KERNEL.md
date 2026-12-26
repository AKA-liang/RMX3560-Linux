# Building the public Realme AndroidU kernel on Windows

**Result:** the build completed successfully on 2026-12-24 at 22:38 CST.
The raw Image has SHA-256 `0afce7e3a49fb608d690aa10562fe4c3886871a80cbaa846531b7c58329f025c`
and is stored with System.map in the [vendor build ZIP](https://github.com/AKA-liang/RMX3560-Linux/blob/builds-20261225/builds/vendor-5.10.168-f40cfg-20261224.zip). See the [build manifest](../artifacts/vendor-5.10.168-f40cfg-20261224/README.md) for configuration and hashes.
It is a build-validation artifact only, has not been booted on any device,
and must not be flashed to the locked RMX3560.

## Toolchain installed locally

MSYS2 at `C:\msys64` (per-user winget install). Packages:

`make bc bison flex dtc clang lld llvm openssl-devel gcc binutils diffutils findutils coreutils cpio perl` and `mingw-w64-ucrt-x86_64-lld`.

- GNU Make 4.4.1, DTC 1.8.1, MSYS Clang/LLVM 23.1.8, GNU GCC 16.2.0.
- Target triple passed by Kbuild: `aarch64-linux-gnu`; integrated assembler and LLD do the target work.
- Running under MSYS2 bash, not native PowerShell directly.

This is not the original Android Clang 12 toolchain. In particular the
original RMX3560 config was built with Android Clang r416183b; a build with
Clang 23 validates the tree and adaptation work but is not a reproducible
bit-for-bit factory kernel. A later milestone should use a pinned upstream
LTS/GKI-compatible toolchain and record its version/hash.

## Source layout

The extracted official kernel archive is `sources/realme-kernel-full`; the
official companion vendor archive is extracted to `sources/vendor`, because
the kernel's `vendor/oplus/...` relative symlinks expect it as a sibling.

Windows extraction loses all 143 symlinks. `tools/materialize_windows_symlinks.py`
materializes non-cyclic file/directory links as copies; 10 cyclic vendor
links are skipped (recorded by the script). One vendor-only path,
`vendor/oplus/kernel/dfr/soc/oplus/dfr/include`, is an unresolved broken
source symlink and is not used in the built Image so far.

## Build-only source adaptations

All are kept separate in `patches/`; they do not weaken authentication or
change boot-chain behavior.

1. Host `scripts/extract-cert.c`: compile with `-DRMX3560_NO_OPENSSL_ENGINE`
   to bypass the optional PKCS#11 code path that references removed OpenSSL
   4 ENGINE symbols. The F40 config has no system trusted keys and no module
   signing, so the non-PKCS#11 path is used.
2. `arch/arm64/Makefile`: select `-m aarch64linux` explicitly for this
   Windows multi-target LLD. Without it LLD stays in COFF mode and rejects
   GNU ELF options. `LD_COMPAT="ld.lld -m armelf_linux_eabi"` selects ARM ELF
   for the compat vDSO. No kernel logic changes.
3. `kernel/gen_kheaders.sh`: on MSYS/Cygwin use host GNU `cpio`/`tar` because
   the archive-bundled `tools/build/{cpio,tar}` are Linux x86-64 ELF binaries.
4. Windows case-insensitive filesystem merged 13 case-only filename pairs.
   Only two uppercase netfilter target modules are enabled in the F40 config:
   `xt_DSCP` and `xt_TCPMSS`. `tools/extract_case_collision_files.py` extracts
   their original bytes from the archive under `_upper` names and patches
   those two Makefile object names and includes. The lowercase match variants
   remain untouched. Unused uppercase variants stay disabled as in the
   original config.
5. Kbuild 5.10 does not understand MSYS auto `.exe` suffix on host tools.
   `tools/mirror_msys_host_exes.py` copies built `.exe` host tools to the
   no-extension paths that make prerequisites expect.
6. Clang 23 has new warnings that become errors on old kernel C. Initially
   observed classes were `default-const-init-var-unsafe`,
   `default-const-init-field-unsafe`, `uninitialized-const-pointer` and
   `strict-prototypes`. The build now passes explicit
   `-Wno-strict-prototypes`, plus the three earlier flags, for target C.
   `-Wno-error` alone was not sufficient because directory-level `-Werror`
   wins later in this vendor tree. True compiler errors still fail; disabled
   new warning classes are a compiler-version compatibility measure, not a
   claim that the underlying warnings are harmless.

## Reproduce

The full source archive, vendor archive and materialization state already
exist locally. From an MSYS2 bash:

```bash
cd /path/to/RMX3560-Linux
bash rmx3560-linux-port/scripts/build-vendor-kernel.sh
```

The script first runs noninteractive `olddefconfig` using the actual
`evidence/F40/kernel.config` snapshot, then `prepare`, mirrors host tools,
and builds `Image`. Keep the config normalization record:
52 F40 symbols were dropped and 17 added by the 5.10.168 Kconfig versus the
running 5.10.209 config (mostly compiler-capability symbols). This is a
source-version delta, not a claim of exact factory parity.

Two Windows-host facts matter for reproduction:

- `PYTHON_BIN` is the native Python 3.12 interpreter (set it to your local
  path if different). It is passed to Kbuild as `PYTHON=...`.
- Compilation is parallel, but the final vmlinux link must run with `-j1`:
  GNU make's -j8 jobserver fds are Unix-specific and `scripts/jobserver-exec`
  fails on Windows when opening `/proc/self/fd`. The script automatically
  retries the incremental final link with -j1 if the parallel invocation
  reaches that Windows-only helper failure.
