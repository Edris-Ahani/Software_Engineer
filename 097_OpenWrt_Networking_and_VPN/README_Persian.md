<div dir="rtl">

# آموزش جامع و یکپارچه OpenWrt، شبکه‌سازی لینوکس، فایروال `fw4`، VPN هم‌زمان و PBR

> 🌐 **نسخه انگلیسی این راهنما:** [README_English.md](README_English.md)

این مجموعه یک **دوره کامل، یکپارچه و کاملاً عملی** برای تسلط بر روترهای مبتنی بر **OpenWrt (نسخه‌های 24.10 با `opkg` و 25.12+ با `apk`، کرنل لینوکس و فایروال `fw4`/`nftables`)** است. هدف این مجموعه این است که به‌جای کپی کردن دستورات، دقیقاً درک کنید هر بسته (Packet) چگونه در روتر مسیریابی، فیلتر، NAT و تونل‌زنی می‌شود و بتوانید تمام سرویس‌های خانگی و حرفه‌ای را خودتان پیاده‌سازی و عیب‌یابی کنید.

---

## پیش‌نیازها

* یک روتر دارای **OpenWrt 23.05 / 24.10 / 25.12+** (مثال مرجع این دوره: `ASUS RT-AX53U` با OpenWrt 25.12.7 و `OpenVPN 2.7.10` پشت مودم فیبر نوری).
* دسترسی SSH (`ssh root@192.168.50.1`) یا دسترسی به پنل وب LuCI.
* آشنایی اولیه با خط فرمان (ترمینال) — تمام مفاهیم شبکه و دستورات لینوکس از صفر توضیح داده شده‌اند.

---

## نقشه راه و ترتیب مطالعه (۸ درس جامع)

| درس | موضوع | لینک مطالعه |
| :--- | :--- | :--- |
| **`001`** | مفاهیم پایه شبکه در لینوکس (IP/CIDR، Routing، NAT/Double NAT/Hairpin، Conntrack، `ip rule`، `fwmark`، `rp_filter`، MTU) | [درس ۰۰۱: مفاهیم پایه شبکه](001_Networking_Fundamentals/001_Networking_Fundamentals_Persian.md) |
| **`002`** | معماری داخلی OpenWrt (`UCI`، `netifd`، `DSA`، `procd`، `dnsmasq`، تفاوت Device و Interface، مدیریت پکیج `apk`/`opkg`، بکاپ) | [درس ۰۰۲: معماری OpenWrt و UCI](002_OpenWrt_Architecture_and_UCI/002_OpenWrt_Architecture_and_UCI_Persian.md) |
| **`003`** | فایروال `fw4` و `nftables` (زنجیره‌های `input/output/forward`، Zoneها، Traffic Rule در برابر Port Forward، Masquerade و بایند مستقیم `tun1`) | [درس ۰۰۳: فایروال fw4 و nftables](003_Firewall_fw4_and_nftables/003_Firewall_fw4_and_nftables_Persian.md) |
| **`004`** | اجرای هم‌زمان OpenVPN Client و Server (`ovpn-dco`، `tls-crypt-v2`، `dh none`، `multihome`، `mark 65536`، Easy-RSA، تغییر به TCP و مقایسه با WireGuard) | [درس ۰۰۴: VPN Client و Server هم‌زمان](004_Simultaneous_VPN_Client_and_Server/004_Simultaneous_VPN_Client_and_Server_Persian.md) |
| **`005`** | مسیریابی مبتنی بر سیاست (`pbr`)، جداول مسیریابی پویا، حل مشکل Source IP/Masquerade، تفکیک دستگاه/دامنه و Kill-Switch | [درس ۰۰۵: PBR و Kill-Switch](005_Policy_Based_Routing_and_KillSwitch/005_Policy_Based_Routing_and_KillSwitch_Persian.md) |
| **`006`** | تمام قابلیت‌های کاربردی دیگر OpenWrt (SQM/Cake ضدلگ، شبکه مهمان/IoT، Adblock و DNS امن DoH/DoT، سخت‌سازی SSH و BanIP، DDNS، Multi-WAN/USB، NAS و WoL) | [درس ۰۰۶: قابلیت‌های پیشرفته OpenWrt](006_Advanced_OpenWrt_Capabilities/006_Advanced_OpenWrt_Capabilities_Persian.md) |
| **`007`** | کتابچه عیب‌یابی ۵ لایه + تحلیل کیس واقعی روتر (۳ باگ واقعی پیداشده و حل‌شده) + تقلب‌نامه دستورات | [درس ۰۰۷: کتابچه عیب‌یابی و مطالعه موردی](007_Troubleshooting_Playbook_and_Case_Study/007_Troubleshooting_Playbook_and_Case_Study_Persian.md) |
| **`008`** | تمرین‌های عملی مرحله‌به‌مرحله همراه با پاسخ کامل و معیار تایید | [درس ۰۰۸: تمرین‌ها و پاسخ‌ها](008_Exercises_and_Solutions/008_Exercises_and_Solutions_Persian.md) |

---

## راهنماهای تکمیلی و فایل‌های عملیاتی

* **راهنمای نصب، اجرا و بکاپ‌گیری:** [RUNNING_Persian.md](RUNNING_Persian.md)
* **گزارش اعتبارسنجی و تست‌ها:** [VALIDATION_Persian.md](VALIDATION_Persian.md)

### فایل‌های کانفیگ آماده (`configs/`)
* [`configs/001_openvpn_server.conf`](configs/001_openvpn_server.conf) — کانفیگ پروداکشن OpenVPN 2.7+ Server (`ovpn-dco` + `tls-crypt-v2` + `multihome` + `mark 65536`)
* [`configs/002_openvpn_client.ovpn`](configs/002_openvpn_client.ovpn) — قالب استاندارد OpenVPN Client برای کل شبکه خانه (`tun0`)
* [`configs/003_openvpn_mobile_client.ovpn`](configs/003_openvpn_mobile_client.ovpn) — قالب فایل کلاینت برای گوشی و لپ‌تاپ
* [`configs/004_uci_network.example`](configs/004_uci_network.example) — ساختار استاندارد `/etc/config/network` (LAN، WAN، `vpnclient` و شبکه مهمان)
* [`configs/005_uci_firewall.example`](configs/005_uci_firewall.example) — ساختار استاندارد `/etc/config/firewall` (بایند مستقیم `tun1`، `Allow-OpenVPN`، شبکه مهمان و Kill-Switch)
* [`configs/006_uci_pbr.example`](configs/006_uci_pbr.example) — ساختار استاندارد `/etc/config/pbr` (`OVPN-Server-Out`، استثنای دستگاه‌ها و دامنه‌ها)
* [`configs/007_uci_sqm_qos.example`](configs/007_uci_sqm_qos.example) — کانفیگ ضد بافربلوت SQM (`cake` + `piece_of_cake.qos`)
* [`configs/008_uci_wireless_guest.example`](configs/008_uci_wireless_guest.example) — کانفیگ شبکه Wi-Fi مهمان/IoT ایزوله‌شده

### اسکریپت‌های اجرایی آماده روی OpenWrt (`scripts/`)
* [`scripts/001_diag_network.sh`](scripts/001_diag_network.sh) — اسکریپت عیب‌یابی فقط-خواندنی (Read-Only) برای کل وضعیت شبکه، Route، `fw4`، `pbr` و OpenVPN
* [`scripts/002_backup_openwrt.sh`](scripts/002_backup_openwrt.sh) — بکاپ‌گیری ایمن از کانفیگ‌های OpenWrt و Easy-RSA پیش از اعمال تغییرات
* [`scripts/003_setup_easyrsa_ovpn.sh`](scripts/003_setup_easyrsa_ovpn.sh) — ساخت خودکار PKI با Easy-RSA، کلید `tls-crypt-v2` و فایل یکپارچه `.ovpn` کلاینت
* [`scripts/004_setup_wireguard_server.sh`](scripts/004_setup_wireguard_server.sh) — راه‌اندازی کامل WireGuard Server با UCI و مارک `0x10000` سازگار با PBR
* [`scripts/005_check_killswitch_and_leak.sh`](scripts/005_check_killswitch_and_leak.sh) — بررسی مسیر خروج واقعی ترافیک، DNS و نبود نشت IP

---

## معماری یکپارچه مرجع

```mermaid
flowchart LR
    Phone["Remote Client (SIM Data)"] -->|"UDP 45324 -> Public IP"| Modem["ISP Fiber Modem (192.168.1.1)"]
    Modem -->|"Port Forward 45324 -> 1194"| WAN["OpenWrt WAN (192.168.1.2)"]
    subgraph OpenWrt["OpenWrt Router (192.168.50.1)"]
        WAN --> FW["fw4 / nftables"]
        FW --> OVPN_S["OpenVPN Server tun1 (10.8.0.1/24)"]
        LAN["Home LAN br-lan (192.168.50.0/24)"] --> FW
        OVPN_S -->|"Zone: lan -> wan"| OVPN_C["OpenVPN Client tun0 (10.10.11.32)"]
        FW -->|"mark 0x10000 -> table pbr_wan"| WAN
    end
    OVPN_C -->|"Encrypted Tunnel"| RemoteVPN["Remote VPN Server"]
    RemoteVPN --> Internet["Open Internet"]
```

---

## دستور سریع اعتبارسنجی محلی (روی سیستم شما)

برای بررسی صحت ساختاری مستندات دوزبانه، لینک‌ها، عدم وجود کاراکتر فارسی در فایل‌های کد و سلامت سینتکس کانفیگ‌ها:

```powershell
cmd /c "cd /d C:\Users\Edris\MyProjects\Software_Engineer\097_OpenWrt_Networking_and_VPN && pytest -v tests/test_openwrt_guide_validation.py"
```

---

## منابع رسمی مستندات

* [OpenWrt Official Documentation](https://openwrt.org/docs/start)
* [OpenWrt Firewall (`fw4` / UCI Firewall)](https://openwrt.org/docs/guide-user/firewall/firewall_configuration)
* [OpenWrt Policy-Based Routing (`pbr`) Documentation](https://docs.openwrt.melmac.ca/pbr/)
* [OpenVPN 2.6 / 2.7 Reference Manual](https://openvpn.net/community-resources/reference-manual-for-openvpn-2-6/)
* [OpenWrt SQM QoS Guide](https://openwrt.org/docs/guide-user/network/traffic-shaping/sqm)
* [OpenWrt WireGuard Guide](https://openwrt.org/docs/guide-user/services/vpn/wireguard/start)

</div>
