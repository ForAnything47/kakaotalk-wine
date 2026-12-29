#!/bin/bash
# SPDX-License-Identifier: MIT
# Host-side VirtualBox 7.2 test. No network, shared folder, guest disk or saved state.
set -euo pipefail
umask 077
[[ $EUID != 0 ]]
repo=$(cd "$(dirname "$0")/../.." && pwd)
tools=$repo/tools/virtualbox
source "$repo/tools/vm-inputs.sh"
vm_inputs "$@"
syslinux=${SYSLINUX_BIOS:-/usr/lib/syslinux/bios}
mkiso() {
    LD_LIBRARY_PATH="${XORRISO_LIB:-}" "${XORRISO:-xorriso}" -as mkisofs -quiet "$@"
}
vm_new_lab "$lab"
echo "VirtualBox test in $lab"
mkdir -p "$lab"/{home,tmp,conf,vms,boot,media}
media=$lab/media
vm_payload "$media"
if [[ $desktop == GNOME ]]; then
    cp "$tools"/{gnome.sh,login1.py} "$media/"
fi
mkiso -r -J -V KWQA -o "$lab/payload.iso" "$media"
cd "$lab"
bsdtar -xOf "$iso" "$kernel" >boot/linux
bsdtar -xOf "$iso" "$initrd" >boot/initrd
cp "$syslinux"/{isolinux.bin,ldlinux.c32} boot/
cp "$tools/guest.sh" boot/guest
cat >boot/isolinux.cfg <<END
SERIAL 0 115200
DEFAULT lab
PROMPT 0
TIMEOUT 5
LABEL lab
  KERNEL linux
  APPEND initrd=initrd $boot_args console=tty0 console=ttyS0,115200n8 quiet loglevel=4 plymouth.enable=0 systemd.show_status=error systemd.run="/bin/bash /dev/sr0" systemd.run_success_action=poweroff systemd.run_failure_action=poweroff
END
mkiso -J -R -V KWBOOT -o boot.iso -b isolinux.bin -c boot.cat -no-emul-boot -boot-load-size 4 -boot-info-table boot
cat >boot.stub <<'STUB'
#!/bin/bash
exec >/dev/ttyS0 2>&1
echo KW-GUEST-START
mkdir -p /run/kw
mount -t iso9660 -o ro /dev/sr0 /run/kw || exit 1
exec /bin/bash /run/kw/guest
STUB
dd if=boot.stub of=boot.iso conv=notrunc status=none
cat >environment <<'ENV'
export HOME="$PWD/home" VBOX_USER_HOME="$PWD/conf" TMPDIR="$PWD/tmp"
export VBOX_IPC_SOCKETID="kakaolab-$(id -u)-$(stat -c%i "$PWD/conf")"
unset DISPLAY XAUTHORITY WAYLAND_DISPLAY DBUS_SESSION_BUS_ADDRESS
ENV
box() (source ./environment; exec /usr/bin/VBoxManage "$@")
name=KakaoLab-$1-$(stat -c%i "$lab")
box createvm --name "$name" --ostype Linux_64 --basefolder "$lab/vms" --register
box modifyvm "$name" --nic1 none --memory 11264 --cpus 4 --vram 96 --graphicscontroller vmsvga \
    --ioapic on --audio-enabled off --vrde off --boot1 dvd --boot2 none --boot3 none --boot4 none \
    --uart1 0x3f8 4 --uartmode1 file "$lab/guest.serial" --clipboard-mode disabled --drag-and-drop disabled
box storagectl "$name" --name SATA --add sata --portcount 4 --bootable on
files=("$lab/boot.iso" "$iso" "$lab/payload.iso")
for i in 0 1 2; do
    box storageattach "$name" --storagectl SATA --port "$i" --device 0 --type dvddrive --medium "${files[i]}"
done
box showvminfo "$name" --machinereadable | grep -E '^(VMState=|nic1=|clipboard=|draganddrop=|uartmode1=)'
host_rc=0
systemd-run --user --wait --pipe --collect --unit="$name" --property=RuntimeMaxSec=720s \
    "$tools/headless.sh" "$lab" "$name" || host_rc=$?
tr -d '\r' <guest.serial | awk '/^KW-LOGIN1 / {print > "diagnostics.log"}
    /^KW-DIAG / {print > "diagnostics.log"; next}
    /^(KW-|PASS |glibc |kwin |GNOME Shell |Wine |FAILED |오류)/' >result.log
cat result.log
box showvminfo "$name" --machinereadable | grep -x 'VMState="poweroff"'
[[ $host_rc == 0 ]]
grep -qx 'KW-PASS' result.log
grep -qx 'PASS lifecycle' result.log
if [[ -f "$media/test-damaged" ]]; then
    grep -qx 'PASS damaged archive and fresh reinstall' result.log
fi
[[ $(grep -c '^PASS KakaoTalk window ' result.log) == 3 ]]
if [[ $desktop == GNOME ]]; then
    grep -q '^KW-LOGIN1 event=ready .* ping=ok ' result.log
    grep -q '^PASS GNOME Shell and Mutter' result.log
    [[ $(grep -c '^PASS GNOME profile' result.log) == 3 ]]
fi
