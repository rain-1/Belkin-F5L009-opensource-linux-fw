// SPDX-License-Identifier: GPL-2.0
/*
 * hubpower BUS PORT on|off|status - switch a USB hub port's power with the standard hub class request
 * (Set/ClearPortFeature PORT_POWER) through usbfs, or print its status (GetPortStatus) as
 * "power=0|1 connected=0|1 overcurrent=0|1 status=0xSSSS change=0xCCCC". Works on root hubs whose controller supports
 * per-port power control (EHCI HCSPARAMS.PPC), e.g. the F5L009's NEC uPD720101.
 */
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>
#include <sys/ioctl.h>
#include <unistd.h>
#include <linux/usbdevice_fs.h>

int main(int argc, char **argv)
{
	char path[64];
	int bus, port, on, fd;

	if (argc != 4 || (strcmp(argv[3], "on") && strcmp(argv[3], "off") && strcmp(argv[3], "status"))) {
		fprintf(stderr, "usage: %s BUS PORT on|off|status\n", argv[0]);
		return 2;
	}
	bus = atoi(argv[1]);
	port = atoi(argv[2]);
	on = !strcmp(argv[3], "on");
	snprintf(path, sizeof(path), "/dev/bus/usb/%03d/001", bus);	/* device 1 = root hub */
	fd = open(path, O_RDWR);
	if (fd < 0) {
		perror(path);
		return 1;
	}
	if (!strcmp(argv[3], "status")) {
		unsigned char st[4];
		struct usbdevfs_ctrltransfer gs = {
			.bRequestType = 0xa3,	/* device-to-host, class, other (port) */
			.bRequest = 0,		/* GET_STATUS */
			.wValue = 0,
			.wIndex = port,
			.wLength = 4,
			.timeout = 1000,
			.data = st,
		};
		if (ioctl(fd, USBDEVFS_CONTROL, &gs) < 4) {
			perror("GET_STATUS");
			return 1;
		}
		unsigned int status = st[0] | st[1] << 8, change = st[2] | st[3] << 8;
		printf("power=%d connected=%d overcurrent=%d status=0x%04x change=0x%04x\n",
		       !!(status & 0x100), status & 1, !!(status & 8), status, change);
		close(fd);
		return 0;
	}
	struct usbdevfs_ctrltransfer ct = {
		.bRequestType = 0x23,		/* host-to-device, class, other (port) */
		.bRequest = on ? 3 : 1,		/* SET_FEATURE : CLEAR_FEATURE */
		.wValue = 8,			/* USB_PORT_FEAT_POWER */
		.wIndex = port,
		.wLength = 0,
		.timeout = 1000,
	};
	if (ioctl(fd, USBDEVFS_CONTROL, &ct) < 0) {
		perror("USBDEVFS_CONTROL");
		return 1;
	}
	close(fd);
	return 0;
}
