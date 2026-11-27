# Minimal Linux netifaces implementation for OpenPLi Components/Network.py
# Covers: AF_INET, AF_LINK, interfaces(), ifaddresses(iface), gateways()

import fcntl
import os
import socket
import struct

AF_INET = socket.AF_INET
AF_INET6 = socket.AF_INET6
AF_LINK = 17

_SIOCGIFADDR = 0x8915
_SIOCGIFBRDADDR = 0x8919
_SIOCGIFNETMASK = 0x891B


def _ioctl_ipv4(iface, req):
	s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
	try:
		ifreq = struct.pack("256s", iface.encode("utf-8")[:15])
		res = fcntl.ioctl(s.fileno(), req, ifreq)
		return socket.inet_ntoa(res[20:24])
	except OSError:
		return None
	finally:
		s.close()


def interfaces():
	try:
		return sorted(os.listdir("/sys/class/net"))
	except OSError:
		return []


def ifaddresses(iface):
	if not os.path.isdir("/sys/class/net/" + iface):
		raise ValueError("You must specify a valid interface name.")
	result = {}
	mac_path = "/sys/class/net/%s/address" % iface
	try:
		with open(mac_path, "r") as f:
			mac = f.read().strip()
		if mac:
			result[AF_LINK] = [{"addr": mac}]
	except OSError:
		pass

	ip = _ioctl_ipv4(iface, _SIOCGIFADDR)
	if ip:
		entry = {"addr": ip}
		mask = _ioctl_ipv4(iface, _SIOCGIFNETMASK)
		if mask:
			entry["netmask"] = mask
		bcast = _ioctl_ipv4(iface, _SIOCGIFBRDADDR)
		if bcast:
			entry["broadcast"] = bcast
		result[AF_INET] = [entry]
	return result


def gateways():
	result = {"default": {}}
	inet_list = []
	try:
		with open("/proc/net/route", "r") as f:
			lines = f.readlines()[1:]
		for line in lines:
			parts = line.strip().split()
			if len(parts) < 8:
				continue
			iface, dest, gw, flags = parts[0], parts[1], parts[2], int(parts[3], 16)
			if dest == "00000000" and (flags & 0x2):
				gw_ip = socket.inet_ntoa(struct.pack("<L", int(gw, 16)))
				inet_list.append((gw_ip, iface, True))
				if AF_INET not in result["default"]:
					result["default"][AF_INET] = (gw_ip, iface)
	except OSError:
		pass
	if inet_list:
		result[AF_INET] = inet_list
	return result
