# Lesson 005: Policy-Based Routing (`pbr`) & VPN Kill-Switch

> 🌐 **Persian edition:** [005_Policy_Based_Routing_and_KillSwitch_Persian.md](005_Policy_Based_Routing_and_KillSwitch_Persian.md) | 🏠 **Main Index:** [README_English.md](../README_English.md)

When an OpenVPN Client is active on OpenWrt, all internet traffic defaults to `tun0`. The **`pbr` (Policy-Based Routing)** service lets you selectively route individual devices, subnets, ports, or domains through either direct `wan` or `vpnclient` (`tun0`).

---

## 1. How `pbr` Works Under the Hood (`fw4 nft` Mode)

`pbr` orchestrates two kernel mechanisms:
1. **Per-gateway routing tables:**
   * `pbr_wan`: `default via 192.168.1.1 dev wan`
   * `pbr_vpnclient`: `default via 10.10.11.1 dev tun0`
2. **`nftables` marking rules (`/usr/share/nftables.d/ruleset-post/30-pbr.nft`) + `ip rule`:**
   * `0x00010000` (`65536`) -> `table pbr_wan`
   * `0x00020000` (`131072`) -> `table pbr_vpnclient`

```mermaid
flowchart LR
    Pkt["Packet"] --> Chain{"Which Chain?"}
    Chain -->|"From LAN device (PC/TV/Phone)"| Pre["pbr_prerouting"]
    Chain -->|"From Router daemon (OpenVPN Server)"| Out["pbr_output"]
    Pre -->|"Matches WAN rule -> mark 0x10000"| WanTbl["ip rule -> table pbr_wan -> WAN"]
    Pre -->|"Default / VPN rule"| VpnTbl["table main / pbr_vpnclient -> tun0"]
    Out -->|"udp sport 1194 or socket mark 65536"| WanTbl
```

---

## 2. Why `OVPN-Server-Out` Alone Was Insufficient & Why `mark 65536` Fixes It

For locally generated packets (`output`), the Linux kernel follows a strict sequence:
1. Before `mangle_output` (`pbr_output`) executes, Linux performs an initial route lookup in `main` to select the packet's **Source IP**.
2. Without `mark 65536` and `multihome`, an unbound UDP socket replying to a public SIM IP hits `0.0.0.0/1 dev tun0` and picks `10.10.11.32` as its Source IP!
3. Even after `pbr_output` reroutes the packet out `wan`, Conntrack does not recognize the tuple and `masquerade` rewrites source port `1194` to a random port, causing the ISP modem to drop the reply.
4. **Complete Fix:** Setting `mark 65536` + `multihome` in `server.conf` alongside `OVPN-Server-Out` in PBR ensures both userspace control packets and kernel `ovpn-dco` data packets leave via `wan` with `192.168.1.2:1194` on the very first lookup.

---

## 3. Common Split-Tunneling Recipes

See the complete template in [`configs/006_uci_pbr.example`](../configs/006_uci_pbr.example):

### A) Route a Single Device (Smart TV / Console) Directly via WAN
1. Assign a **Static Lease** (e.g., `192.168.50.30`) in **Network -> DHCP and DNS -> Static Leases**.
2. Add a `prerouting` policy in PBR:

```sh
uci add pbr policy
uci set pbr.@policy[-1].name='SmartTV-Direct-WAN'
uci set pbr.@policy[-1].chain='prerouting'
uci set pbr.@policy[-1].src_addr='192.168.50.30'
uci set pbr.@policy[-1].interface='wan'
uci set pbr.@policy[-1].enabled='1'
uci commit pbr
/etc/init.d/pbr restart
```

### B) Route an Entire Subnet (e.g., Guest Wi-Fi `192.168.60.0/24`) via WAN
Set `src_addr='192.168.60.0/24'` and `interface='wan'`.

### C) Route Banking or Domestic Domains via WAN (Domain-Based Routing)
Domain policies require **`dnsmasq-full`** (built with `nftset` support). The default minimal `dnsmasq` package triggers the warning `Resolver set (dnsmasq.nftset) is not supported`.

> [!CAUTION]
> When replacing `dnsmasq` with `dnsmasq-full`, download or swap atomically (or keep a temporary nameserver) so you do not lose DNS resolution mid-install.

---

## 4. Implementing a VPN Kill-Switch

If `mkclient` (`tun0`) drops, traffic naturally falls back to `default via 192.168.1.1 dev wan`. To prevent IP leaks:

### Option 1: Global LAN Kill-Switch
1. Move `vpnclient` out of the `wan` zone into a dedicated `vpn` zone (`masq='1'`, `mtu_fix='1'`).
2. Remove `lan -> wan` forwarding and keep only `lan -> vpn`.
3. LAN devices can now **only** exit through `tun0`, while the router itself (`output`) can still reconnect `mkclient` and serve `myserver` over `wan`.

### Option 2: Per-Device Kill-Switch
If some devices still need direct WAN access via PBR, keep `lan -> wan` and add a targeted `REJECT` rule blocking a specific sensitive host (e.g., `192.168.50.50`) from exiting physical `wan` (see [`configs/005_uci_firewall.example`](../configs/005_uci_firewall.example)). Verify egress behavior using [`scripts/005_check_killswitch_and_leak.sh`](../scripts/005_check_killswitch_and_leak.sh).

---

**Next Lesson:** [Lesson 006: Advanced OpenWrt Router Capabilities](../006_Advanced_OpenWrt_Capabilities/006_Advanced_OpenWrt_Capabilities_English.md)
