#!/usr/bin/env bash
set -euo pipefail

ROOT="/home/lbd/.gemini/antigravity/scratch/sagit-ai-kernel"
SRC="$ROOT/kernel_src"
OUT="$ROOT/out"
CLANG_BIN="$ROOT/toolchain/clang-r416183b/bin"
BINUTILS_BIN="$ROOT/toolchain/binutils/usr/bin"
BINUTILS_LIB="$ROOT/toolchain/binutils/usr/lib/x86_64-linux-gnu"

export PATH="$CLANG_BIN:$BINUTILS_BIN:$PATH"
export LD_LIBRARY_PATH="$BINUTILS_LIB:${LD_LIBRARY_PATH:-}"
export ARCH=arm64
export SUBARCH=arm64

mkdir -p "$OUT"

MAKE_ARGS=(
  -C "$SRC"
  O="$OUT"
  ARCH=arm64
  CC=clang
  HOSTCC=clang
  HOSTCXX=clang++
  LD=ld.lld
  AR=llvm-ar
  NM=llvm-nm
  OBJCOPY=llvm-objcopy
  OBJDUMP=llvm-objdump
  STRIP=llvm-strip
  CLANG_TRIPLE=aarch64-linux-gnu-
  CROSS_COMPILE=aarch64-linux-gnu-
  CROSS_COMPILE_ARM32=arm-linux-gnueabi-
  LOCALVERSION="-aibridge"
)

if [ "${1:-}" = "defconfig" ] || [ ! -f "$OUT/.config" ]; then
  echo "=== [1] Generating sagit_defconfig ==="
  make "${MAKE_ARGS[@]}" sagit_defconfig
fi

echo "=== [2] Building Image.gz-dtb with $(nproc) threads ==="
time make -j"$(nproc)" "${MAKE_ARGS[@]}" Image.gz-dtb

ls -lh "$OUT/arch/arm64/boot/Image.gz-dtb"
