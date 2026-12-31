# Lesson 001: Linux Networking Fundamentals & Routing

> 🌐 **Persian edition:** [001_Networking_Fundamentals_Persian.md](001_Networking_Fundamentals_Persian.md) | 🏠 **Main Index:** [README_English.md](../README_English.md)

To configure OpenWrt confidently without trial-and-error, you need a solid mental model of how the Linux kernel interprets addresses, selects routes, tracks connections, and applies NAT. Roughly 90% of real-world VPN and firewall bugs trace directly back to these core primitives.

---

## 1. IP Addresses, Subnets & CIDR Notation

Every host has an IPv4 address (e.g., `192.168.50.10`) and a **Subnet Mask / Prefix** separating the network portion from the host portion.

* `192.168.50.0/24` equals netmask `255.255.255.0` (first three octets identify the network; `.1` through `.254` identify hosts).
* **Golden Rule of Subnet Design:** Keep every logical network in a non-overlapping subnet to avoid routing conflicts:
  * Upstream link between ISP modem and OpenWrt WAN: `192.168.1.0/24`
  * Home LAN (`br-lan` on OpenWrt): `192.168.50.0/24`
  * OpenVPN Server client pool (`tun1`): `10.8.0.0/24`
  * OpenVPN Client tunnel (`tun0`): `10.10.11.0/24`

### Public IP vs Private IP vs CGNAT
* `10.0.0.0/8`, `172.16.0.0/12`, and `192.168.0.0/16` are private RFC 1918 ranges (not routable on the public internet).
* `100.64.0.0/10` is **CGNAT** (Carrier-Grade NAT). If your ISP modem receives a CGNAT WAN address, **inbound Port Forwarding will not work**; hosting a home VPN requires a Public IP (ideally Static).

> [!TIP]
> **How to check if you are behind CGNAT:**
> Log in to your ISP modem's admin panel and inspect its **WAN IP**. If it falls between `100.64.x.x` and `100.127.x.x` (or differs from the public IP reported by sites like `whatismyip.com` or `curl https://api.ipify.org`), your connection is behind CGNAT and you will need to request a **Public Static IP** from your ISP for Port Forwarding to work.

---

## 2. Routing Tables & Longest Prefix Match

Whenever the router forwards or originates a packet, it consults the **Routing Table** and selects the **most specific matching prefix (Longest Prefix Match)**:

```sh
# View the main routing table on OpenWrt
ip route show
```

Example live output with simultaneous VPN Client and VPN Server active:

```text
0.0.0.0/1 via 10.10.11.1 dev tun0
default via 192.168.1.1 dev wan proto static src 192.168.1.2
5.160.23.110 via 192.168.1.1 dev wan
10.8.0.0/24 dev tun1 proto kernel scope link src 10.8.0.1
128.0.0.0/1 via 10.10.11.1 dev tun0
192.168.1.0/24 dev wan proto kernel scope link src 192.168.1.2
192.168.50.0/24 dev br-lan proto kernel scope link src 192.168.50.1
```

### Why Does OpenVPN Add `0.0.0.0/1` and `128.0.0.0/1`?
* The `default` route is `0.0.0.0/0` (prefix length `/0`).
* With `redirect-gateway def1`, OpenVPN avoids deleting your original `default` route and instead adds two `/1` halves covering the entire IPv4 space (`0.0.0.0/1` and `128.0.0.0/1`).
* Because `/1` beats `/0`, internet traffic enters `tun0`, while:
  * The VPN server endpoint (`5.160.23.110/32`) still routes via `wan` (preventing tunnel recursion).
  * Directly attached `/24` subnets (`192.168.50.0/24`, `192.168.1.0/24`, `10.8.0.0/24`) stay on their local interfaces.

> [!IMPORTANT]
> If `10.8.0.0/24 dev tun1` is missing from the routing table (for example, if `netifd` flushes `10.8.0.1/24` off `tun1`), return traffic to `10.8.0.2` falls into `0.0.0.0/1` (`tun0`), completely breaking the VPN server tunnel!

---

## 3. NAT Explained: SNAT/Masquerade, DNAT, Double NAT & Hairpin NAT

1. **SNAT / Masquerade (Egress):** When a LAN laptop (`192.168.50.25`) accesses the internet, the router rewrites the source IP during `postrouting` to the egress interface IP (`192.168.1.2` on `wan` or `10.10.11.32` on `tun0`) and stores the mapping in **Conntrack**.
2. **DNAT / Port Forwarding (Ingress):** When a phone on cellular data hits `78.38.59.121:45324`, the ISP modem rewrites the destination during `prerouting` to `192.168.1.2:1194` and forwards it to OpenWrt.
3. **Double NAT:** Placing OpenWrt behind a NATing ISP modem creates two NAT hops. External access requires Port Forwarding on the ISP modem to `192.168.1.2` plus an inbound firewall accept rule on OpenWrt.
4. **Hairpin NAT (NAT Loopback):** Reaching your own public IP from inside your own network. Many ISP ONTs either drop hairpin traffic or SNAT it to `192.168.1.1`. Always test external VPN reachability over **cellular data (SIM)**.

---

## 4. Conntrack (Connection Tracking)

The Linux kernel maintains a state table of active 4-tuples `(Source IP, Source Port, Dest IP, Dest Port)`:

```sh
# Inspect active tracked connections matching port 1194
cat /proc/net/nf_conntrack | grep "port=1194"
```

* If an inbound UDP packet hits `192.168.1.2:1194` but the server replies with the wrong source IP (`10.10.11.32:1194`), Conntrack fails to match the existing entry. `masquerade` then sees `192.168.1.2:1194` is already occupied and **rewrites the source port to a random port**, causing the ISP modem to drop the reply.

---

## 5. Policy Routing (`ip rule`) & Packet Marks (`fwmark`)

Linux supports multiple independent routing tables (such as `pbr_wan` and `pbr_vpnclient`). The `ip rule` table selects which routing table applies (lower priority number runs first):

```sh
# Inspect kernel policy routing rules
ip rule show
```

```text
0:      from all lookup local
29998:  from all lookup main suppress_prefixlength 1
29999:  from all fwmark 0x20000/0xff0000 lookup pbr_vpnclient
30000:  from all fwmark 0x10000/0xff0000 lookup pbr_wan
32766:  from all lookup main
32767:  from all lookup default
```

* **`fwmark`:** A 32-bit in-kernel metadata tag (never transmitted on the wire). Hex `0x00010000` equals decimal `65536`.
* **`suppress_prefixlength 1`:** Evaluates `main` at priority `29998` while ignoring `/0` and `/1` routes, ensuring local `/24` and `/32` routes take precedence over PBR marks.

---

## 6. `rp_filter`, UDP vs TCP & MTU/MSS Clamping

* **`rp_filter` (Reverse Path Filtering):** On multi-interface VPN routers, strict mode (`1`) silently drops asymmetric inbound packets. OpenWrt should keep `rp_filter` at `0` (disabled) or `2` (loose):
  ```sh
  sysctl net.ipv4.conf.all.rp_filter net.ipv4.conf.default.rp_filter net.ipv4.conf.wan.rp_filter
  ```
* **UDP vs TCP for VPN:** UDP delivers the lowest latency and avoids TCP-over-TCP congestion collapse. However, if a mobile carrier blocks or throttles high-port UDP, TCP (e.g., port `443` or `8443`) is a reliable fallback.
* **MTU & MSS Clamping:** VPN encryption adds header overhead. Setting `option mtu_fix '1'` on the `wan` zone automatically clamps TCP MSS so web pages never stall over tunnels.

---

**Next Lesson:** [Lesson 002: OpenWrt Architecture & UCI](../002_OpenWrt_Architecture_and_UCI/002_OpenWrt_Architecture_and_UCI_English.md)
