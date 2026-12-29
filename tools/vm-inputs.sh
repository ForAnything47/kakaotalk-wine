#!/bin/bash
# SPDX-License-Identifier: MIT
# Sourced by both VM hosts. Set the desktop, boot parameters and verified paths.
vm_inputs() {
    desktop=KDE
    case "$1" in
        fws)
            desktop=GNOME
            digest=1620295f6a00c27c3208f0c00b8ece4eab1ec69b9002152d97488bf26a426ddf
            boot_args='root=live:CDLABEL=Fedora-WS-Live-44 rd.live.image'
            kernel=boot/x86_64/loader/linux
            initrd=boot/x86_64/loader/initrd ;;
        ubu)
            desktop=GNOME
            digest=4da4a0c9035da8e68a59a838674f403f0a54472c78a83b4fb7f78d03588f85a7
            boot_args='boot=casper fsck.mode=skip noprompt noeject'
            kernel=casper/vmlinuz
            initrd=casper/initrd ;;
        fed)
            digest=c8295961d4c41adbf785a31a17c21a971d3b7415fda72dcad0c11c49577bf03a
            boot_args='root=live:CDLABEL=Fedora-KDE-Live-44 rd.live.image'
            kernel=boot/x86_64/loader/linux
            initrd=boot/x86_64/loader/initrd ;;
        kub)
            digest=ae59e59c54337bcd8f8e60825b4a3f58797121ae0e89855524ffc92b8075c1d6
            boot_args='boot=casper fsck.mode=skip noprompt noeject'
            kernel=casper/vmlinuz
            initrd=casper/initrd ;;
        *) exit 2 ;;
    esac
    iso=$(realpath -e "$2")
    lab=$(realpath -m "$3")
    if [[ ! -f "$iso" || $(sha256sum <"$iso") != "$digest  -" ]]; then
        echo "Unexpected live ISO for $1" >&2
        return 1
    fi
    [[ -f "$RUNNER_A" && -f "$RUNNER_B" && -f "$KAKAO_INSTALLER" && -f "$NOTICE_EXE" ]]
}

# Create the ignore rule before writing any guest files, also outside work/.
vm_new_lab() {
    mkdir -m700 -- "$1" || return 1
    printf '*\n' > "$1/.gitignore"
}

vm_payload() {
    local media=$1
    mkdir -p "$media"/{fonts,python,src/tools}
    cp --reflink=auto "$RUNNER_A" "$media/a.tar.gz"
    cp --reflink=auto "$RUNNER_B" "$media/b.tar.gz"
    cp --reflink=auto "$KAKAO_INSTALLER" "$media/setup.exe"
    cp "$NOTICE_EXE" "$media/notice.exe"
    cp -r "$repo"/{install.sh,updater} "$media/src/"
    cp "$repo"/tools/{lifecycle-session.sh,startup.py,window.py,notice.sh} "$media/src/tools/"
    if [[ ${KW_TEST_DAMAGED:-0} == 1 ]]; then touch "$media/test-damaged"; fi
    if [[ ${KW_WINE_TRACE:-0} == 1 ]]; then touch "$media/wine-trace"; fi
    if [[ -n ${VM_ASSETS:-} ]]; then
        cp -r "$VM_ASSETS/python/"{Xlib,six.py} "$media/python/"
        cp "$VM_ASSETS/fonts/"{NotoSansCJK-Regular.ttc,NotoColorEmoji.ttf,DejaVuSans.ttf} "$media/fonts/"
    else
        cp -r /usr/lib/python3.*/site-packages/{Xlib,six.py} "$media/python/"
        cp /usr/share/fonts/{noto-cjk/NotoSansCJK-Regular.ttc,noto/NotoColorEmoji.ttf,TTF/DejaVuSans.ttf} "$media/fonts/"
    fi
    (cd "$media"; sha256sum a.tar.gz b.tar.gz notice.exe setup.exe >SHA256SUMS)
}
