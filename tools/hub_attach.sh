#!/bin/sh
# Attach every USB device exported by an F5L009 running our Linux firmware (standard USB/IP, TCP 3240).
# usage: sudo tools/hub_attach.sh [hub-ip]        (detach: sudo usbip detach -p <port>, see `usbip port`)
set -e
HUB=${1:-10.42.0.174}
PATH=$PATH:/usr/sbin:/sbin
modprobe vhci-hcd
busids=$(usbip list -p -r "$HUB" 2>/dev/null | sed -n 's/^ *\([0-9][0-9.-]*\): .*/\1/p')
[ -n "$busids" ] || { echo "no exported devices on $HUB"; exit 1; }
for b in $busids; do
	echo "attaching $HUB:$b"
	usbip attach -r "$HUB" -b "$b" || echo "  failed (already attached?)"
done
usbip port
