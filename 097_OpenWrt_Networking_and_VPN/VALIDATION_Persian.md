<div dir="rtl">

# گزارش اعتبارسنجی و تست‌ها (`097_OpenWrt_Networking_and_VPN`)

> 🌐 **نسخه انگلیسی:** [VALIDATION_English.md](VALIDATION_English.md) | 🏠 **فهرست اصلی:** [README_Persian.md](README_Persian.md)

این گزارش به‌صورت شفاف تفکیک می‌کند که **کدام بررسی‌ها به‌صورت واقعی اجرا و تایید شده‌اند** و **کدام موارد برای اجرای دستی روی سخت‌افزار روتر OpenWrt هستند**.

---

## ۱. بررسی‌های اجراشده روی سیستم محلی (Workstation — Automated `pytest`)

دستور اجراشده:

```powershell
cmd /c "cd /d C:\Users\Edris\MyProjects\Software_Engineer\097_OpenWrt_Networking_and_VPN && pytest -v tests/test_openwrt_guide_validation.py"
```

موارد تاییدشده توسط مجموعه تست خودکار:
* **تطابق کامل دوزبانه:** تمام فایل‌های `_Persian.md` دارای نسخه کامل و هم‌شماره `_English.md` هستند (`README`، `RUNNING`، `VALIDATION` و درس‌های `001` تا `008`).
* **استاندارد RTL:** تمامی فایل‌های مارک‌داون حاوی متن فارسی با `<div dir="rtl">` شروع و با `</div>` بسته شده‌اند.
* **انگلیسی خالص برای کد و کانفیگ‌ها:** هیچ کاراکتر فارسی/عربی در فایل‌های `_English.md`، فایل‌های `configs/`، اسکریپت‌های `scripts/`، تست‌های `tests/` و بلوک‌های کد داخل تمام فایل‌های `.md` وجود ندارد.
* **اعتبار لینک‌ها:** تمام لینک‌های نسبی بین فایل‌های مارک‌داون به فایل‌های واقعی موجود اشاره می‌کنند.
* **سازگاری اسکریپت‌های OpenWrt/BusyBox:** تمام ۵ اسکریپت داخل `scripts/` دارای خط اول `#!/bin/sh` و پایان خط یونیکسی (`LF`) بدون `CRLF` هستند تا روی OpenWrt بدون خطای `^M` اجرا شوند.
* **وجود تنظیمات حیاتی تولید:** وجود `multihome`، `mark 65536`، `tls-crypt-v2`، `dh none`، `verb 3` در `001_openvpn_server.conf`، وجود `list device 'tun1'` در `005_uci_firewall.example` و `OVPN-Server-Out` در `006_uci_pbr.example`.

---

## ۲. بررسی‌های تاییدشده روی روتر واقعی (`ASUS RT-AX53U` — OpenWrt 25.12.7)

معماری مرجع این دوره (اجرای هم‌زمان `mkclient` روی `tun0` و `myserver` با `ovpn-dco` روی `tun1` به همراه `fw4` و `pbr 1.2.4-r4`) به‌صورت زنده روی سخت‌افزار واقعی تست و تایید شده است:
* `tun1` پس از حذف `network.vpnserver` و افزودن `list device 'tun1'` در زون `lan`، آدرس `10.8.0.1/24` و مسیر `10.8.0.0/24` را پس از ری‌لود فایروال و PBR پایدار حفظ کرد.
* ترکیب `multihome` و `mark 65536` در `myserver.conf` با ماژول کرنل `ovpn-dco` بدون خطا اجرا شد و اتصال گوشی از اینترنت سیم‌کارت برقرار گردید.

---

## ۳. مواردی که به‌صورت خودکار روی روتر اجرا نشده‌اند (اختیاری برای اجرای کاربر)

موارد اختیاری زیر به عنوان الگوهای آماده و استاندارد ارائه شده‌اند و تنها در صورت نیاز کاربر روی روتر نصب/اجرا می‌شوند:
* نصب و پیکربندی SQM QoS (`configs/007_uci_sqm_qos.example`)
* راه‌اندازی شبکه مهمان/IoT (`configs/008_uci_wireless_guest.example`)
* راه‌اندازی سرور جایگزین WireGuard (`scripts/004_setup_wireguard_server.sh`)
* تولید کلیدهای جدید PKI با اسکریپت `scripts/003_setup_easyrsa_ovpn.sh` (در محیط تست، PKI قبلی روتر بدون تغییر حفظ شد).

</div>
