<div dir="rtl">

# درس ۰۰۳: فایروال `fw4` و `nftables` در OpenWrt

> 🌐 **نسخه انگلیسی:** [003_Firewall_fw4_and_nftables_English.md](003_Firewall_fw4_and_nftables_English.md) | 🏠 **فهرست اصلی:** [README_Persian.md](../README_Persian.md)

در نسخه‌های مدرن OpenWrt (از 22.03 به بعد، از جمله 24.10 و 25.12)، موتور **`firewall4` (`fw4`)** فایل خوانای `/etc/config/firewall` را به قوانین سریع و ساختاریافته **`nftables`** در کرنل کامپایل می‌کند.

---

## ۱. سه زنجیره اصلی ترافیک (`input`, `output`, `forward`)

برای جلوگیری از اشتباه در نوشتن قوانین، همیشه جهت بسته را نسبت به **خود روتر** بسنجید:

```mermaid
flowchart TD
    In["Incoming Packet"] --> Check{"Is destination the Router itself?"}
    Check -->|"Yes (OpenVPN Server 1194, SSH, LuCI)"| Input["INPUT Chain"]
    Check -->|"No (LAN/Phone -> Internet)"| Forward["FORWARD Chain"]
    Router["Process on Router (OpenVPN Reply, DNS)"] --> Output["OUTPUT Chain"]
```

* **`INPUT`:** مقصد بسته، سرویسی است که روی خود روتر گوش می‌دهد (مثل OpenVPN Server روی `1194/UDP` یا SSH روی `22`).
* **`OUTPUT`:** بسته توسط یک پردازش داخل خود روتر تولید شده است (مثل پاسخ سرور OpenVPN یا اتصال کلاینت VPN به سرور خارج).
* **`FORWARD`:** بسته از یک دستگاه می‌آید و قرار است به دستگاه دیگری عبور کند (مثل لپ‌تاپ در `br-lan` یا گوشی در `tun1` به سمت `tun0` یا `wan`).

---

## ۲. ساختار Zoneها در OpenWrt

زون‌ها اینترفیس‌های هم‌سطح از نظر امنیتی را یکجا مدیریت می‌کنند:

| Zone | اعضای استاندارد | `input` | `output` | `forward` | `masq` | کاربرد |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| **`lan`** | `lan` (`br-lan`) + دستگاه `tun1` | `ACCEPT` | `ACCEPT` | `ACCEPT` | `0` | شبکه مورد اعتماد خانه و کلاینت‌های وصل‌شده به VPN Server |
| **`wan`** | `wan`, `wan6`, `vpnclient` (`tun0`) | `REJECT` | `ACCEPT` | `DROP` | `1` | اینترنت و تونل خروجی VPN Client |
| **`guest`** | `guest` | `REJECT` | `ACCEPT` | `DROP` | `0` | شبکه مهمان و IoT (ایزوله از شبکه خانه) |

* **`option masq '1'`:** فعال‌سازی Masquerade روی خروجی `wan` و `tun0` (الزامی برای دسترسی دستگاه‌های LAN و `tun1` به اینترنت).
* **`option mtu_fix '1'`:** فعال‌سازی MSS Clamping برای جلوگیری از گیر کردن سایت‌ها روی تونل VPN و PPPoE.

---

## ۳. استاندارد طلایی برای OpenVPN Server (`tun1`) در `fw4`

به جای تعریف یک اینترفیس اضافی `network.vpnserver` با `proto='none'` (که باعث پاک شدن `10.8.0.1/24` توسط `netifd` می‌شود)، دستگاه `tun1` را مستقیماً در `/etc/config/firewall` به زون `lan` متصل کنید:

```uci
config zone
	option name 'lan'
	list network 'lan'
	list device 'tun1'
	option input 'ACCEPT'
	option output 'ACCEPT'
	option forward 'ACCEPT'
```

با این روش، `fw4` در زنجیره `forward` قانون `iifname { "tun1", "br-lan" } jump forward_lan` را می‌سازد و `netifd` هرگز IPv4 یا Routeهای `tun1` را دستکاری نمی‌کند. نمونه کامل در [`configs/005_uci_firewall.example`](../configs/005_uci_firewall.example) موجود است.

---

## ۴. تفاوت Traffic Rule و Port Forward (`redirect`)

### الف) Traffic Rule (مقصد: خود روتر -> `INPUT`)
برای باز کردن پورت `1194/UDP` برای OpenVPN Server روی خود روتر:
* `src`: `wan`
* `dest`: **خالی** (`Device (input)` در LuCI)
* `src_port`: **حتماً خالی!** (پورت مبدا گوشی تصادفی است)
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

### ب) Port Forward / Redirect (مقصد: یک دستگاه داخل LAN -> `DNAT`)
برای هدایت ترافیک بیرونی به یک سرور یا دوربین داخلی (مثلاً `192.168.50.50:8080`):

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

## ۵. بررسی قوانین زنده و شمارنده بسته‌ها در `nftables`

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

* افزایش شمارنده کنار `udp dport 1194` اثبات می‌کند بسته‌ها واقعاً از مودم عبور کرده و به OpenWrt رسیده‌اند.

---

**درس بعدی:** [درس ۰۰۴: راه‌اندازی هم‌زمان OpenVPN Client و Server + WireGuard](../004_Simultaneous_VPN_Client_and_Server/004_Simultaneous_VPN_Client_and_Server_Persian.md)

</div>
