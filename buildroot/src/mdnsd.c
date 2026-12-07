// SPDX-License-Identifier: GPL-2.0
/*
 * mdnsd - minimal multicast DNS responder: answers A queries for "<hostname>.local" with eth0's IPv4 address,
 * so the hub can be reached as e.g. f5l009.local. Hostname and address are read per query, so a rename or a new
 * DHCP lease applies at once. Announces itself at start and on SIGHUP.
 *   mdnsd [IFACE]   (default eth0; runs in the foreground, start it with start-stop-daemon -b)
 */
#include <arpa/inet.h>
#include <ctype.h>
#include <net/if.h>
#include <netinet/in.h>
#include <signal.h>
#include <stdio.h>
#include <string.h>
#include <sys/ioctl.h>
#include <sys/socket.h>
#include <unistd.h>

#define MDNS_PORT 5353
#define MDNS_GROUP "224.0.0.251"
#define TTL 120

static const char *ifname = "eth0";
static volatile sig_atomic_t announce = 1;

static void on_hup(int sig) { (void)sig; announce = 1; }

static int if_addr(int s, struct in_addr *a)
{
	struct ifreq ifr;

	memset(&ifr, 0, sizeof(ifr));
	strncpy(ifr.ifr_name, ifname, IFNAMSIZ - 1);
	ifr.ifr_addr.sa_family = AF_INET;
	if (ioctl(s, SIOCGIFADDR, &ifr) < 0)
		return -1;
	*a = ((struct sockaddr_in *)&ifr.ifr_addr)->sin_addr;
	return 0;
}

/* Read a (possibly compressed) DNS name at *off into dotted form. Returns 0, or -1 if malformed. */
static int read_name(const unsigned char *p, int len, int *off, char *out, int outlen)
{
	int o = *off, n = 0, jumped = 0, hops = 0;

	for (;;) {
		if (o >= len)
			return -1;
		int l = p[o];
		if ((l & 0xc0) == 0xc0) {
			if (o + 1 >= len || ++hops > 16)
				return -1;
			if (!jumped)
				*off = o + 2;
			jumped = 1;
			o = (l & 0x3f) << 8 | p[o + 1];
			continue;
		}
		if (l & 0xc0)
			return -1;
		o++;
		if (l == 0)
			break;
		if (o + l > len || n + l + 2 > outlen)
			return -1;
		if (n)
			out[n++] = '.';
		memcpy(out + n, p + o, l);
		n += l;
		o += l;
	}
	out[n] = 0;
	if (!jumped)
		*off = o;
	return 0;
}

/* Append "<host>.local" as DNS labels. */
static int put_name(unsigned char *p, const char *host)
{
	int n = 0, l = strlen(host);

	p[n++] = l;
	memcpy(p + n, host, l);
	n += l;
	p[n++] = 5;
	memcpy(p + n, "local", 5);
	n += 5;
	p[n++] = 0;
	return n;
}

/* Build a response with one A record. id/question are echoed for legacy (non-5353) queriers. */
static int build(unsigned char *b, const char *host, struct in_addr ip, int legacy, unsigned short id)
{
	int n = 0;

	memset(b, 0, 12);
	if (legacy) {
		b[0] = id >> 8;
		b[1] = id;
	}
	b[2] = 0x84;				/* response, authoritative */
	b[5] = legacy ? 1 : 0;			/* QDCOUNT */
	b[7] = 1;				/* ANCOUNT */
	n = 12;
	if (legacy) {
		n += put_name(b + n, host);
		b[n++] = 0; b[n++] = 1;		/* A */
		b[n++] = 0; b[n++] = 1;		/* IN */
	}
	n += put_name(b + n, host);
	b[n++] = 0; b[n++] = 1;			/* A */
	b[n++] = legacy ? 0x00 : 0x80; b[n++] = 1;	/* IN, cache-flush for multicast */
	b[n++] = 0; b[n++] = 0; b[n++] = TTL >> 8; b[n++] = TTL & 0xff;
	b[n++] = 0; b[n++] = 4;
	memcpy(b + n, &ip, 4);
	return n + 4;
}

int main(int argc, char **argv)
{
	struct sockaddr_in sa = { .sin_family = AF_INET, .sin_port = htons(MDNS_PORT) }, grp = sa, from;
	struct ip_mreq mr;
	unsigned char in[1500], out[512];
	char host[64], name[256];
	int s, one = 1, ttl = 255;

	if (argc > 1)
		ifname = argv[1];
	/* First thing: the DHCP hook may SIGHUP us while we still wait for an address. */
	struct sigaction act = { .sa_handler = on_hup };	/* no SA_RESTART: wake recvfrom to announce */
	sigaction(SIGHUP, &act, NULL);
	s = socket(AF_INET, SOCK_DGRAM, 0);
	setsockopt(s, SOL_SOCKET, SO_REUSEADDR, &one, sizeof(one));
	sa.sin_addr.s_addr = htonl(INADDR_ANY);
	if (bind(s, (struct sockaddr *)&sa, sizeof(sa)) < 0) {
		perror("mdnsd: bind");
		return 1;
	}
	inet_aton(MDNS_GROUP, &grp.sin_addr);
	mr.imr_multiaddr = grp.sin_addr;
	/* At boot DHCP may not be done yet: wait for the interface to get an address, then join the group. */
	while (if_addr(s, &mr.imr_interface) < 0 ||
	       setsockopt(s, IPPROTO_IP, IP_ADD_MEMBERSHIP, &mr, sizeof(mr)) < 0)
		sleep(2);
	setsockopt(s, IPPROTO_IP, IP_MULTICAST_TTL, &ttl, sizeof(ttl));

	for (;;) {
		struct in_addr ip;

		if (gethostname(host, sizeof(host)) < 0)
			strcpy(host, "f5l009");
		host[sizeof(host) - 1] = 0;
		if (announce && if_addr(s, &ip) == 0) {
			announce = 0;
			for (int i = 0; i < 2; i++) {
				int n = build(out, host, ip, 0, 0);
				sendto(s, out, n, 0, (struct sockaddr *)&grp, sizeof(grp));
				if (!i)
					sleep(1);
			}
		}

		socklen_t fl = sizeof(from);
		int len = recvfrom(s, in, sizeof(in), 0, (struct sockaddr *)&from, &fl);
		if (len < 12 || (in[2] & 0x80))		/* too short, or a response */
			continue;
		int qd = in[4] << 8 | in[5], off = 12, hit = 0, unicast = 0;
		for (int q = 0; q < qd; q++) {
			if (read_name(in, len, &off, name, sizeof(name)) < 0 || off + 4 > len)
				break;
			int type = in[off] << 8 | in[off + 1], cls = in[off + 2] << 8 | in[off + 3];
			off += 4;
			int hl = strlen(host);
			if ((type == 1 || type == 255) && (cls & 0x7fff) == 1 && !strncasecmp(name, host, hl) &&
			    !strcasecmp(name + hl, ".local")) {
				hit = 1;
				unicast |= cls & 0x8000;
			}
		}
		if (!hit || if_addr(s, &ip) < 0)
			continue;
		int legacy = ntohs(from.sin_port) != MDNS_PORT;
		int n = build(out, host, ip, legacy, in[0] << 8 | in[1]);
		if (legacy || unicast)
			sendto(s, out, n, 0, (struct sockaddr *)&from, sizeof(from));
		else
			sendto(s, out, n, 0, (struct sockaddr *)&grp, sizeof(grp));
	}
}
