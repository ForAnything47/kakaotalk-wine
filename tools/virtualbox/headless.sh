#!/bin/bash
# SPDX-License-Identifier: MIT
set -euo pipefail
# A user systemd unit must use exactly the same private registry as VBoxManage.
cd "$1"
source ./environment
exec /usr/bin/VBoxHeadless --startvm "$2" --vrde off
