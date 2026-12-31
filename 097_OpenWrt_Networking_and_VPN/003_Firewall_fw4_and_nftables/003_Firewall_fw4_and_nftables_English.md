# Lesson 003: Firewall `fw4` & `nftables` on OpenWrt

> 🌐 **Persian edition:** [003_Firewall_fw4_and_nftables_Persian.md](003_Firewall_fw4_and_nftables_Persian.md) | 🏠 **Main Index:** [README_English.md](../README_English.md)

Modern OpenWrt releases (22.03 through 25.12+) use **`firewall4` (`fw4`)**, which compiles the declarative `/etc/config/firewall` UCI file into native kernel **`nftables`** rulesets.

---

## 1. The Three Core Traffic Chains (`input`, `output`, `forward`)

Always classify traffic relative to the **router itself**:

```mermaid
flowchart TD
    In["Incoming Packet"] --> Check{"Is destination the Router itself?"}
    Check -->|"Yes (OpenVPN Server 1194, SSH, LuCI)"| Input["INPUT Chain"]
    Check -->|"No (LAN/Phone -> Internet)"| Forward["FORWARD Chain"]
    Router["Process on Router (OpenVPN Reply, DNS)"] --> Output["OUTPUT Chain"]
```

* **`INPUT`:** Packets destined for a daemon running on the router (e.g., OpenVPN Server on `1194/UDP`, SSH on `22`, LuCI on `80/443`).
* **`OUTPUT`:** Packets originated by a process on the router (e.g., OpenVPN Server replies, OpenVPN Client connecting upstream).
* **`FORWARD`:** Packets passing through the router between hosts (e.g., LAN `br-lan` or `tun1` clients reaching `tun0`/`wan`).

---

## 2. Firewall Zones in OpenWrt

Zones group interfaces sharing the same trust boundary:

| Zone | Typical Members | `input` | `output` | `forward` | `masq` | Purpose |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`lan`** | `lan` (`br-lan`) + device `tun1` | `ACCEPT` | `ACCEPT` | `ACCEPT` | `0` | Trusted home network and remote VPN server clients |
| **`wan`** | `wan`, `wan6`, `vpnclient` (`tun0`) | `REJECT` | `ACCEPT` | `DROP` | `1` | Untrusted external links and egress VPN client tunnel |
| **`guest`** | `guest` | `REJECT` | `ACCEPT` | `DROP` | `0` | Isolated Guest Wi-Fi / IoT devices |

* **`option masq '1'`:** Enables NAT masquerading on `wan` and `tun0` egress (mandatory for LAN and `tun1` internet access).
* **`option mtu_fix '1'`:** Enables TCP MSS clamping so web sessions do not hang over PPPoE or VPN tunnels.

---

## 3. Best Practice for OpenVPN Server (`tun1`) in `fw4`

Instead of creating an extra `network.vpnserver` (`proto='none'`) interface (which risks `netifd` flushing `10.8.0.1/24` off `tun1`), bind `tun1` directly as a device inside the `lan` zone in `/etc/config/firewall`:

```uci
config zone
	option name 'lan'
	list network 'lan'
	list device 'tun1'
	option input 'ACCEPT'
	option output 'ACCEPT'
	option forward 'ACCEPT'
```

`fw4` automatically generates `iifname { "tun1", "br-lan" } jump forward_lan`, while `netifd` never touches `tun1`'s IPv4 address or route. See the complete reference in [`configs/005_uci_firewall.example`](../configs/005_uci_firewall.example).

---

## 4. Traffic Rules vs Port Forwards (`redirect`)

### A) Traffic Rule (Target: Router Itself -> `INPUT`)
To allow external OpenVPN Server connections on UDP `1194`:
* `src`: `wan`
* `dest`: **omitted** (`Device (input)` in LuCI)
* `src_port`: **leave empty!** (client uses a random ephemeral source port)
* `dest_port`: `1194`
* `proto`: `udp`
* `target`: `ACCEPT`

```uci
config rule
	option name 'Allow-OpenVPN'
	option src 'wan'
	option proto 'udp'
	option dest_port '1194'
	option target 'ACCEPT'
```

### B) Port Forward / Redirect (Target: Internal LAN Host -> `DNAT`)
To forward external port `8443/TCP` to an internal host (`192.168.50.50:8080`):

```uci
config redirect
	option name 'Forward-HomeApp'
	option src 'wan'
	option proto 'tcp'
	option src_dport '8443'
	option dest 'lan'
	option dest_ip '192.168.50.50'
	option dest_port '8080'
	option target 'DNAT'
```

---

## 5. Inspecting Live `nftables` Rules & Packet Counters

```sh
# Inspect incoming WAN rules and exact packet/byte counters
nft list chain inet fw4 input_wan

# Verify tun1 and br-lan are both handled by forward_lan
nft list chain inet fw4 forward

# Verify masquerade is applied to wan and tun0
nft list chain inet fw4 srcnat
nft list chain inet fw4 srcnat_wan

# Search for a specific port across the entire live ruleset
nft list ruleset | grep -C 3 1194
```

* Watching the counter next to `udp dport 1194` increment confirms packets are genuinely traversing the upstream modem and hitting OpenWrt.

---

**Next Lesson:** [Lesson 004: Simultaneous OpenVPN Client & Server + WireGuard](../004_Simultaneous_VPN_Client_and_Server/004_Simultaneous_VPN_Client_and_Server_English.md)
