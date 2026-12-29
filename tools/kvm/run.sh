#!/bin/bash
# SPDX-License-Identifier: MIT
# One disposable live VM per fresh directory. No disks or host shares.
set -euo pipefail
umask 077
fail() { echo "$*" >&2; exit 1; }
if (( $# < 3 || $# > 4 )); then
    echo 'usage: bash tools/kvm/run.sh kub|fed|ubu|fws ISO NEW_DIR [live|baseline|virgl|userbus]' >&2
    exit 2
fi
target=$1
mode=${4:-live}
case "$target:$mode" in
    kub:live|ubu:live|fws:live|fed:live|fed:baseline|fed:virgl|fed:userbus) ;;
    *) fail 'Unsupported distribution or mode' ;;
esac
(( EUID != 0 )) || fail 'Use an unprivileged account'
repo=$(cd "$(dirname "$0")/../.." && pwd)
tools=$repo/tools/kvm
source "$repo/tools/vm-inputs.sh"
vm_inputs "$@"
if cmp -s "$RUNNER_A" "$RUNNER_B"; then fail "Choose two different runner builds"; fi
[[ "$iso$lab" != *,* ]] || fail 'QEMU paths cannot contain commas'
[[ -r /dev/kvm && -w /dev/kvm ]] || fail 'KVM unavailable'
[[ $(awk '/MemAvailable:/{print $2}' /proc/meminfo) -gt 14500000 ]] || fail 'Need 14,500,000 KiB free for the VM'
qemu=(qemu-system-x86_64)
firmware=()
if [[ -n ${KVM_LAB:-} ]]; then
    root=$(realpath -e "$KVM_LAB")
    (cd "$root"; sha256sum --quiet -c config/runtime.sha256)
    qemu=(env QEMU_MODULE_DIR="$root/runtime/usr/lib/qemu" LD_LIBRARY_PATH="$root/runtime/usr/lib"
          "$root/runtime/usr/bin/qemu-system-x86_64")
    firmware=(-L "$root/firmware" -bios bios-256k.bin)
    XORRISO=$root/runtime/iso-tools/bin/xorriso
    XORRISO_LIB=$root/runtime/iso-tools/lib
    VM_ASSETS=$root/inputs
fi
gfx=(-device virtio-vga -display none)
if [[ $mode == live || $mode == virgl ]]; then
    node=${KVM_RENDER_NODE:-/dev/dri/renderD128}
    [[ $node =~ ^/dev/dri/renderD[0-9]+$ && -c $node && -w $node ]] || fail 'No writable render node'
    gfx=(-device virtio-vga-gl -display "egl-headless,rendernode=$node")
fi
vm_new_lab "$lab"
echo "KVM $target $mode in $lab"
mkdir "$lab"/{home,tmp,xdg}
media=$lab/media
vm_payload "$media"
cp "$tools"/{guest.sh,diagnostic.sh,session.sh,renderer.py} "$media/"
chmod +x "$media/session.sh"
echo "$target" >"$media/target"
echo "$mode" >"$media/mode"
cp "$media/SHA256SUMS" "$lab/"
echo "$digest" >"$lab/iso.sha256"
bsdtar -xOf "$iso" "$kernel" >"$lab/linux"
bsdtar -xOf "$iso" "$initrd" >"$lab/initrd"
LD_LIBRARY_PATH="${XORRISO_LIB:-}" "${XORRISO:-xorriso}" -as mkisofs -quiet -r -J -V KWKVM -o "$lab/qa.iso" "$media"
# A shell stub in the ISO system area starts the guest-only script via systemd.run.
dd of="$lab/qa.iso" conv=notrunc status=none <<'STUB'
#!/bin/bash
exec >/dev/ttyS0 2>&1
set -eu
mkdir /data
mount -t iso9660 -o ro,exec /dev/sr0 /data
exec bash /data/guest.sh
STUB
args=(-no-user-config -nodefaults -accel kvm -machine q35 -cpu host -smp 4 -m 11264 -nic none -no-reboot
      "${firmware[@]}" -monitor none -serial "file:$lab/guest.log"
      -kernel "$lab/linux" -initrd "$lab/initrd"
      -append "$boot_args"' console=tty0 console=ttyS0,115200n8 quiet systemd.mask=serial-getty@ttyS0.service loglevel=4 plymouth.enable=0 systemd.show_status=error systemd.run="/bin/bash /dev/sr0" systemd.run_success_action=poweroff systemd.run_failure_action=poweroff'
      -drive "file=$lab/qa.iso,if=none,id=data,format=raw,readonly=on,media=cdrom" -device ide-cd,bus=ide.0,drive=data
      -drive "file=$iso,if=none,id=live,format=raw,readonly=on,media=cdrom" -device ide-cd,bus=ide.1,drive=live
      "${gfx[@]}")
printf '%s\0' "${args[@]}" >"$lab/args.bin"
env -i PATH=/usr/bin LANG=C.UTF-8 HOME="$lab/home" TMPDIR="$lab/tmp" XDG_RUNTIME_DIR="$lab/xdg" \
    XDG_CACHE_HOME="$lab/home/.cache" timeout -k 12s 760s "${qemu[@]}" "${args[@]}" >"$lab/qemu.log" 2>&1 \
    || { tail -14 "$lab/qemu.log"; exit 1; }
python3 -I "$tools/check.py" "$lab" >"$lab/measurements.json"
cat "$lab/measurements.json"
echo PASS >"$lab/verdict"
