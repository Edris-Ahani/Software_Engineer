<div dir="rtl">

# راهنمای نصب، اجرا و اعتبارسنجی عملی روی روتر OpenWrt

> 🌐 **نسخه انگلیسی:** [RUNNING_English.md](RUNNING_English.md) | 🏠 **فهرست اصلی:** [README_Persian.md](README_Persian.md)

این فایل دقیقاً توضیح می‌دهد چگونه پکیج‌های مورد نیاز را روی OpenWrt نصب کنید، اسکریپت‌های پوشه `scripts/` را بدون ریسک روی روتر اجرا کنید و خروجی مورد انتظار هر کدام چیست.

---

## ۱. نصب پکیج‌های مورد نیاز روی OpenWrt

بسته به نسخه OpenWrt خود یکی از دستورات زیر را پس از ورود با SSH (`ssh root@192.168.50.1`) اجرا کنید:

### روی OpenWrt 25.12+ (مدیر بسته `apk`)
```sh
apk update
# Core packages for simultaneous OpenVPN (with DCO) and PBR
apk add openvpn-openssl kmod-ovpn-dco-v2 openvpn-easy-rsa luci-app-openvpn pbr luci-app-pbr

# Optional diagnostic and advanced capability packages
apk add tcpdump luci-app-sqm https-dns-proxy luci-app-https-dns-proxy
```

### روی OpenWrt 24.10 و قبل‌تر (مدیر بسته `opkg`)
```sh
opkg update
# Core packages for simultaneous OpenVPN and PBR
opkg install openvpn-openssl openvpn-easy-rsa luci-app-openvpn pbr luci-app-pbr

# Optional diagnostic and advanced capability packages
opkg install tcpdump luci-app-sqm https-dns-proxy luci-app-https-dns-proxy
```

> [!WARNING]
> **محدودیت مهم فضای فلش:** پیش از نصب پکیج‌های اختیاری، حتماً با دستور `df -h /overlay` فضای خالی حافظه فلش روتر را بررسی کنید. همچنین هرگز روی OpenWrt دستور آپگرید دسته‌جمعی همه پکیج‌ها را اجرا نکنید.

---

## ۲. راهنمای اجرای اسکریپت‌ها (`scripts/`)

تمامی اسکریپت‌ها با پوسته **BusyBox `ash` / POSIX `sh`** سازگار هستند و بدون نیاز به `bash` روی OpenWrt اجرا می‌شوند.

### روش ایمن انتقال یا اجرای از راه دور از ویندوز (بدون کپی دائمی روی فلش)
برای اجرای فقط-خواندنی اسکریپت عیب‌یابی مستقیم از کامپیوتر ویندوزی:

```powershell
cmd /c "ssh root@192.168.50.1 sh < C:\Users\Edris\MyProjects\Software_Engineer\097_OpenWrt_Networking_and_VPN\scripts\001_diag_network.sh"
```

### جدول کامل اسکریپت‌ها، ورودی، خروجی مورد انتظار و محدودیت‌ها

| اسکریپت | هدف | نحوه اجرا روی روتر | خروجی مورد انتظار | محدودیت / نکته ایمنی |
| :--- | :--- | :--- | :--- | :--- |
| `001_diag_network.sh` | گزارش کامل و فقط-خواندنی وضعیت شبکه، `tun0`/`tun1`، `nft`، `pbr` و OpenVPN | `sh /tmp/001_diag_network.sh` | نمایش آدرس IPv4 روی `tun0` و `tun1`، جدول‌های `pbr_wan`/`pbr_vpnclient`، شمارنده `Allow-OpenVPN` و لاگ‌ها بدون افشای کلید خصوصی | هیچ تغییری روی روتر نمی‌دهد (۱۰۰٪ امن). |
| `002_backup_openwrt.sh` | بکاپ‌گیری کامل از UCI و تنظیمات OpenVPN/Easy-RSA | `sh /tmp/002_backup_openwrt.sh` | ایجاد آرشیو فشرده با تاریخ در `/tmp/openwrt-backup-YYYYMMDD-HHMMSS.tar.gz` | فایل داخل `/tmp` در رم ذخیره می‌شود؛ حتماً با `scp` به PC منتقل کنید تا با ریبوت پاک نشود. |
| `003_setup_easyrsa_ovpn.sh` | ساخت PKI، گواهی سرور/کلاینت، `tls-crypt-v2` و فایل یکپارچه `.ovpn` | `PUBLIC_HOST=78.38.59.121 PUBLIC_PORT=45324 CLIENT_NAME=phone sh /tmp/003_setup_easyrsa_ovpn.sh` | تولید گواهی‌ها در `/etc/easy-rsa/pki/` و ساخت فایل آماده `/tmp/phone.ovpn` | روی روترهای ضعیف چند ثانیه زمان می‌برد؛ از کلیدهای سریع EC (`ec`) استفاده می‌کند و نیازی به `dh2048` ندارد. |
| `004_setup_wireguard_server.sh` | راه‌اندازی کامل سرور WireGuard روی `wg0` با `fwmark 0x10000` | `sh /tmp/004_setup_wireguard_server.sh` | ایجاد اینترفیس `wg0` (`10.9.0.1/24`)، قانون فایروال و چاپ کانفیگ کلاینت موبایل | نیازمند نصب `wireguard-tools`؛ پورت `51820/UDP` باید روی مودم اصلی فوروارد شود. |
| `005_check_killswitch_and_leak.sh` | بررسی مسیر واقعی خروج اینترنت، IP عمومی و تست عدم نشت DNS/IP | `sh /tmp/005_check_killswitch_and_leak.sh` | نمایش مسیر کرنل برای `1.1.1.1` (`dev tun0`)، وضعیت `rp_filter` و IP خروجی عمومی | برای بررسی IP عمومی نیازمند نصب `curl` یا `wget` با دسترسی اینترنت است. |

---

## ۳. بازگردانی اضطراری (Rollback) در صورت خطا

اگر پس از تغییر دستی تنظیمات، مشکلی پیش آمد:

```sh
# Restore a backup created by 002_backup_openwrt.sh
sysupgrade -r /tmp/openwrt-backup-YYYYMMDD-HHMMSS.tar.gz
reboot
```

و اگر دسترسی شبکه به طور کامل از بین رفت، از حالت **OpenWrt Failsafe Mode** استفاده کنید (هنگام روشن شدن روتر، به محض چشمک زدن سریع LED، دکمه Reset را فشار دهید تا روی `192.168.1.1` بدون تنظیمات خراب بالا بیاید).

---

## ۴. اجرای تست‌های اعتبارسنجی خودکار روی کامپیوتر

برای اطمینان از سلامت همه فایل‌ها، لینک‌ها و سینتکس اسکریپت‌ها در این پوشه:

```powershell
cmd /c "cd /d C:\Users\Edris\MyProjects\Software_Engineer\097_OpenWrt_Networking_and_VPN && pytest -v tests/test_openwrt_guide_validation.py"
```

</div>
