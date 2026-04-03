#!/usr/bin/env bash
# Build WSL2 kernel from microsoft/WSL2-Linux-Kernel with CONFIG_CAN_GS_USB (CANable).
# Run inside WSL Ubuntu: bash build_wsl_kernel_gs_usb.sh
# Docs: ../docs/WSL_KERNEL_BUILD_GS_USB.md
set -euo pipefail

BRANCH="${WSL_KERNEL_BRANCH:-linux-msft-wsl-6.6.y}"
WORKDIR="${WSL_KERNEL_BUILD_DIR:-$HOME/wsl2-linux-kernel-src}"
JOBS="${JOBS:-$(nproc)}"
# 1 = disable heavy GPU DRM modules (smaller build, less RAM). Helps when link of amdgpu.o fails (OOM).
# Set WSL_KERNEL_STRIP_GPU=0 if you need those drivers in the guest kernel.
WSL_KERNEL_STRIP_GPU="${WSL_KERNEL_STRIP_GPU:-1}"

echo "=== WSL kernel build: CAN + CAN_GS_USB ==="
echo "Branch: $BRANCH"
echo "Build dir: $WORKDIR"
echo ""

echo "=== Installing dependencies ==="
sudo apt-get update -qq
sudo apt-get install -y build-essential flex bison libssl-dev libelf-dev dwarves bc python3 git

if [ ! -d "$WORKDIR/.git" ]; then
  echo "=== Cloning microsoft/WSL2-Linux-Kernel ==="
  git clone --depth 1 -b "$BRANCH" https://github.com/microsoft/WSL2-Linux-Kernel.git "$WORKDIR"
fi

cd "$WORKDIR"

if [ ! -f Microsoft/config-wsl ]; then
  echo "ERROR: Microsoft/config-wsl not found. Wrong branch or incomplete clone."
  exit 1
fi

echo "=== Config: Microsoft/config-wsl + CAN stack + gs_usb ==="
cp Microsoft/config-wsl .config
chmod +x scripts/config 2>/dev/null || true
./scripts/config --module CONFIG_CAN
./scripts/config --module CONFIG_CAN_RAW
./scripts/config --module CONFIG_CAN_DEV
./scripts/config --module CONFIG_CAN_GS_USB

if [ "$WSL_KERNEL_STRIP_GPU" = "1" ]; then
  echo "=== Stripping heavy GPU DRM modules (WSL_KERNEL_STRIP_GPU=1) ==="
  ./scripts/config --disable CONFIG_DRM_AMDGPU 2>/dev/null || true
  ./scripts/config --disable CONFIG_DRM_NOUVEAU 2>/dev/null || true
  ./scripts/config --disable CONFIG_DRM_RADEON 2>/dev/null || true
fi

make olddefconfig

echo "=== Building kernel (JOBS=$JOBS; set JOBS=2 if build dies with Error 2 near LD amdgpu) ==="
make -j"$JOBS"

KERNELRELEASE=$(make -s kernelrelease)
echo "=== kernelrelease: $KERNELRELEASE ==="

BZ="arch/x86/boot/bzImage"
if [ ! -f "$BZ" ]; then
  echo "ERROR: $BZ not found after build."
  exit 1
fi

echo "=== Installing kernel modules to /lib/modules/$KERNELRELEASE ==="
sudo make modules_install

WIN_USER=$(cmd.exe /c "echo %USERNAME%" 2>/dev/null | tr -d '\r\n' || true)
if [ -z "$WIN_USER" ]; then
  WIN_USER="${USER:-User}"
  echo "WARN: Could not read Windows username; using $WIN_USER for path hint."
fi

OUT="/mnt/c/Users/${WIN_USER}/wsl-kernel"
mkdir -p "$OUT"
cp -v "$BZ" "$OUT/bzImage"
echo ""
echo "=== Done ==="
echo "Kernel image: $OUT/bzImage"
echo "Modules installed under: /lib/modules/$KERNELRELEASE"
echo ""
echo "On Windows, create or edit: C:\\Users\\${WIN_USER}\\.wslconfig"
echo "Add:"
echo "-----"
echo "[wsl2]"
echo "kernel=C:\\\\Users\\\\${WIN_USER}\\\\wsl-kernel\\\\bzImage"
echo "-----"
echo ""
echo "Then in PowerShell (Windows): wsl --shutdown"
echo "Open WSL again, then: uname -r ; sudo modprobe gs_usb ; ip link show can0"
echo ""
