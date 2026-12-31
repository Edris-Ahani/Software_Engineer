<div dir="rtl">

# درس ۰۰۷: کتابچه عیب‌یابی ۵ لایه و مطالعه موردی واقعی

> 🌐 **نسخه انگلیسی:** [007_Troubleshooting_Playbook_and_Case_Study_English.md](007_Troubleshooting_Playbook_and_Case_Study_English.md) | 🏠 **فهرست اصلی:** [README_Persian.md](../README_Persian.md)

در عیب‌یابی شبکه، حدس زدن وقت‌گیرترین کار است. با دنبال کردن مسیر بسته (Packet) در ۵ لایه متوالی، ظرف کمتر از ۳ دقیقه دقیقاً می‌فهمید مشکل کجاست. (برای جمع‌آوری خودکار تمام این اطلاعات می‌توانید [`scripts/001_diag_network.sh`](../scripts/001_diag_network.sh) را اجرا کنید.)

---

## ۱. چک‌لیست عیب‌یابی ۵ لایه

### لایه ۱: آیا سرویس اجرا شده و روی پورت درست گوش می‌دهد؟
```sh
ps w | grep openvpn
netstat -ulnp | grep 1194
```
* اگر سوکت باز نبود، سرویس با خطا متوقف شده است؛ بلافاصله `logread -e openvpn` را بررسی کنید.

### لایه ۲: آیا `tun0` و `tun1` آدرس IPv4 و Route معتبر دارند؟
```sh
ip -4 addr show tun0
ip -4 addr show tun1
ip route show
```
* باید `10.8.0.1/24` روی `tun1` و مسیر `10.8.0.0/24 dev tun1` در خروجی وجود داشته باشد.
* برای `tun0` نیز باید IP کلاینت و مسیرهای `0.0.0.0/1` و `128.0.0.0/1` موجود باشند.

### لایه ۳: آیا پکت اصلاً به فایروال روتر می‌رسد؟
```sh
nft list chain inet fw4 input_wan | grep 1194
```
* هنگام تلاش گوشی روی سیم‌کارت، شمارنده `packets` باید افزایش یابد. اگر روی `0` ماند، مشکل بیرون از OpenWrt است (مودم اصلی، IP عمومی یا مسدودیت UDP سیم‌کارت).

### لایه ۴: آیا سرور OpenVPN پکت را می‌بیند و پاسخ را با Source IP درست از `wan` می‌فرستد؟
```sh
logread -f -e openvpn
ip rule show
ip route show table pbr_wan
tcpdump -n -i wan udp port 1194
```
* در `tcpdump` برای هر بسته ورودی (`SIM_IP.xxxx > 192.168.1.2.1194`) باید پاسخ دقیقاً با مبدا `192.168.1.2.1194 > SIM_IP.xxxx` خارج شود.

### لایه ۵: وصل شد ولی اینترنت ندارد! (Forward، NAT و DNS)
```sh
nft list chain inet fw4 forward
nft list chain inet fw4 srcnat
sysctl net.ipv4.ip_forward net.ipv4.conf.all.rp_filter net.ipv4.conf.wan.rp_filter
```
* از روی گوشی به ترتیب پینگ بگیرید: ۱) `10.8.0.1` (سلامت تونل)، ۲) `1.1.1.1` (سلامت Forwarding و Masquerade)، ۳) `google.com` (سلامت DNS).

---

## ۲. مطالعه موردی واقعی: ۳ باگ هم‌زمان روی روتر OpenWrt 25.12 + OpenVPN 2.7

این کیس واقعی دقیقاً همان مشکلی بود که روی `ASUS RT-AX53U` با OpenVPN Client و Server هم‌زمان رخ داد و عیب‌یابی سیستماتیک آن را حل کرد:

| شماره | نشانه ظاهری | علت ریشه‌ای اثبات‌شده | راه‌حل قطعی |
| :--- | :--- | :--- | :--- |
| **۱** | پس از اتصال گوشی، هیچ ترافیکی عبور نمی‌کرد و بعد از ۲۶ ثانیه قطع می‌شد | وجود `network.vpnserver` با `proto='none'` باعث شد `netifd` آدرس `10.8.0.1/24` را از روی `tun1` پاک کند و مسیر `10.8.0.0/24` حذف شود (`Address not available`). | حذف `network.vpnserver` و افزودن مستقیم `list device 'tun1'` به زون `lan` در `/etc/config/firewall`. |
| **۲** | از شبکه مودم (`192.168.1.1`) وصل می‌شد ولی از اینترنت سیم‌کارت هرگز پاسخ نمی‌آمد | نبود `multihome` و `mark 65536` باعث شد برای IP عمومی سیم‌کارت، کرنل Source IP پاسخ را قبل از PBR برابر `10.10.11.32` (`tun0`) بگذارد و `masquerade` پورت `1194` را عوض کند! | افزودن `multihome` و `mark 65536` (`0x00010000` = `pbr_wan`) به `myserver.conf` تا Userspace و Kernel `ovpn-dco` مستقیماً از `wan` خارج شوند. |
| **۳** | در لاگ `openvpn(myserver)` هیچ خطایی ثبت نمی‌شد | نبود خط `verb` در `myserver.conf` سطح لاگ را روی پیش‌فرض `verb 1` گذاشته بود و تلاش‌های ناموفق Handshake پنهان می‌ماندند. | افزودن `verb 3` و `explicit-exit-notify 1` به `myserver.conf`. |

---

## ۳. تقلب‌نامه دستورات ضروری OpenWrt

```sh
# Interfaces & Routing
ip -4 addr                              # Show all IPv4 addresses
ip route show                           # Show main routing table
ip rule show                            # Show policy routing rules
ip route get 1.1.1.1                    # Check exact route for a destination

# Firewall (fw4 / nftables)
nft list chain inet fw4 input_wan       # Show WAN input rules + counters
nft list chain inet fw4 forward         # Show forwarding rules
nft list chain inet fw4 srcnat          # Show masquerade rules
/etc/init.d/firewall reload             # Reload firewall safely

# Services & Logs
logread -f                              # Stream live system logs
logread -e openvpn | tail -n 50         # Recent OpenVPN logs
logread -e pbr | tail -n 30             # Recent PBR logs
/etc/init.d/openvpn restart myserver    # Restart only myserver
/etc/init.d/pbr status                  # Check PBR status
```

---

**درس بعدی:** [درس ۰۰۸: تمرین‌های عملی و پاسخ کامل](../008_Exercises_and_Solutions/008_Exercises_and_Solutions_Persian.md)

</div>
