<div dir="rtl">

# کانفیگ اصولی سرور پروداکشن اوبونتو، امن‌سازی سبک و نصب خودکار Coolify

[نسخه انگلیسی](README_English.md) · [انتخاب زبان](README.md) · [راهنمای اجرا و عملیات](RUNNING_Persian.md) · [گزارش اعتبارسنجی](VALIDATION_Persian.md)

این مجموعه مستقل و ماژولار یک **جعبه‌ابزار کاملاً خودکار، سبک و آماده محیط Production** برای پیکربندی سرورهای **Ubuntu 22.04 / 24.04 LTS**، نصب **Docker Engine** و **Coolify**، **تغییر بدون قطعی پورت SSH پس از نصب** و نمایش **گزارش رنگی و جامع وضعیت هر مرحله در ترمینال** (`PASS`، `WARN`، `SKIP`، `FAIL`) فراهم می‌کند.

---

## معماری و اصول طراحی

- **اجرای تمام‌اتوماتیک بدون کپی و پیست:** پوشه را فقط یک‌بار روی سرور می‌برید، متغیرها را در `config/server.env` تنظیم می‌کنید (یا مستقیماً با `--ssh-port` می‌دهید) و فقط یک دستور واحد می‌زنید: `sudo bash bootstrap.sh`.
- **ماژولار و Idempotent:** هر وظیفه در یک اسکریپت شماره‌گذاری‌شده مجزا (`scripts/001_*.sh` تا `scripts/012_*.sh`) قرار دارد؛ هم به‌صورت یکپارچه اجرا می‌شوند و هم می‌توانید هر مرحله را به‌تنهایی یا دوباره با ایمنی کامل اجرا کنید (`--only`، `--skip`، `--dry-run`).
- **امن‌سازی سبک و بدون سربار (~۳۰ تا ۵۰ مگابایت رم در مجموع):** فقط از لایه‌های بومی و استاندارد لینوکس استفاده شده (`unattended-upgrades`، `sysctl`، OpenSSH مبتنی بر کلید، `UFW`، `Fail2Ban` با backend سبک `systemd`، چرخش لاگ Docker و محدودیت `journald`). از ابزارهای سنگین مانند ClamAV، Wazuh، Suricata یا پروفایل‌های سخت‌گیرانه SELinux که رم را می‌بلعند یا کانتینرها را خراب می‌کنند عمداً پرهیز شده است.
- **سازگاری ۱۰۰٪ امن‌سازی SSH با Coolify:** کولایفای برای مدیریت سرور لوکال (`localhost`) با کلید SSH به کاربر `root` متصل می‌شود؛ بنابراین `PermitRootLogin no` باعث از کار افتادن Coolify می‌شود. این اسکریپت‌ها `PermitRootLogin prohibit-password` و `PubkeyAuthentication yes` را اعمال می‌کنند و **قفل ایمنی ضد قطع دسترسی** دارند (ورود با پسورد فقط وقتی غیرفعال می‌شود که کلید عمومی SSH معتبر روی سرور موجود باشد).
- **تغییر پورت SSH پس از نصب بدون قطع شدن ارتباط (`010_change_ssh_port.sh`):**
  - از طریق متغیر `NEW_SSH_PORT` کنترل می‌شود (در فایل `config/server.env` یا از خط فرمان مثل `sudo NEW_SSH_PORT=2244 bash bootstrap.sh`).
  - هر دو معماری **Ubuntu 22.04 (`ssh.service`) و Ubuntu 24.04 (`ssh.socket` همراه با خط اجباری خالی `ListenStream=`)** را پشتیبانی می‌کند.
  - از **الگوریتم مهاجرت دوفازی** استفاده می‌کند: در فاز A روی **هر دو** پورت قدیم و جدید گوش می‌دهد و پاسخ واقعی بنر `SSH-2.0-` را روی پورت جدید تست می‌کند؛ سپس در فاز B به پورت جدید سوییچ کرده و دوباره بنر را تایید می‌کند و در صورت بروز هر خطا، **به‌صورت خودکار Rollback** می‌کند.
  - در طول reload کردن `sshd`/`ssh.socket`، **ارتباط SSH فعلی شما هرگز قطع نمی‌شود**.

---

## ساختار پوشه و لیست ماژول‌های شماره‌گذاری‌شده

| فایل / ماژول | کاربرد و شرح دقیق | اجرا در `bootstrap.sh` |
| :--- | :--- | :---: |
| [config/server.env.example](config/server.env.example) | فایل قالب تنظیمات واحد (پورت‌های SSH، کاربر ادمین، Swap، منطقه زمانی، Fail2Ban، لاگ Docker، Coolify) | بارگذاری خودکار |
| [lib/common.sh](lib/common.sh) | کتابخانه مشترک شامل لاگ‌گیری، `DRY_RUN`، بکاپ‌گیری، بارگذاری کانفیگ، reload امن SSH در 22.04/24.04، تست بنر SSH و چاپ گزارش نهایی | استفاده توسط همه اسکریپت‌ها |
| [bootstrap.sh](bootstrap.sh) | ارکستریتور اصلی برای اجرای خودکار مراحل `001` تا `011` با `--dry-run`، `--only`، `--skip`، `--ssh-port` و جدول گزارش نهایی | نقطه ورود اصلی |
| [scripts/001_preflight_check.sh](scripts/001_preflight_check.sh) | بررسی دسترسی `root`، نسخه Ubuntu LTS، حداقل منابع CPU/RAM/دیسک، تداخل پورت و دسترسی اینترنت | مرحله 001 |
| [scripts/002_system_base.sh](scripts/002_system_base.sh) | آپدیت سیستم، نصب ابزارهای سبک (`curl`, `git`, `jq`, `htop`, `ncdu`, `tmux`, `ufw`, `fail2ban`)، همگام‌سازی ساعت NTP، Timezone و آپدیت خودکار **فقط پچ‌های امنیتی** بدون ریبوت ناگهانی | مرحله 002 |
| [scripts/003_swap_and_journald.sh](scripts/003_swap_and_journald.sh) | ساخت Idempotent فایل Swap با `vm.swappiness=10` (جلوگیری از کرش OOM حین بیلد) + محدودیت سایز لاگ `journald` به `200M` | مرحله 003 |
| [scripts/004_kernel_sysctl.sh](scripts/004_kernel_sysctl.sh) | امن‌سازی کرنل و شبکه بدون مصرف رم (SYN cookies، `rp_filter=2`، بستن redirects/source-routing، فعال‌سازی TCP BBR، افزایش `inotify` و `nofile`؛ حفظ `ip_forward=1` برای Docker) | مرحله 004 |
| [scripts/005_user_and_ssh_hardening.sh](scripts/005_user_and_ssh_hardening.sh) | ساخت کاربر ادمین `sudo`، نصب کلید SSH، اعمال `PermitRootLogin prohibit-password`، غیرفعال‌سازی ایمن پسورد فقط در صورت وجود کلید، اعتبارسنجی با `sshd -t` | مرحله 005 |
| [scripts/006_firewall_ufw.sh](scripts/006_firewall_ufw.sh) | بستن پیش‌فرض ورودی‌ها؛ باز کردن `CURRENT_SSH_PORT`، `NEW_SSH_PORT`، `80`، `443` و پورت‌های اولیه Coolify (`8000`، `6001`، `6002`) | مرحله 006 |
| [scripts/007_fail2ban_setup.sh](scripts/007_fail2ban_setup.sh) | راه‌اندازی سبک `fail2ban` فقط برای SSH با `backend = systemd` و `banaction = ufw` | مرحله 007 |
| [scripts/008_docker_setup.sh](scripts/008_docker_setup.sh) | نصب رسمی Docker Engine (`docker-ce`) + چرخش لاگ کانتینرها (`10m` x `3`) و `live-restore: true` در `/etc/docker/daemon.json` | مرحله 008 |
| [scripts/009_install_coolify.sh](scripts/009_install_coolify.sh) | نصب خودکار و Idempotent با اسکریپت رسمی Coolify (`cdn.coollabs.io/coolify/install.sh`) و بررسی سلامت کانتینر و پورت `8000` | مرحله 009 |
| [scripts/010_change_ssh_port.sh](scripts/010_change_ssh_port.sh) | تغییر پورت SSH پس از نصب بدون قطع ارتباط (`NEW_SSH_PORT`) با تست دوفازی بنر `SSH-2.0-`، پشتیبانی `ssh.socket` در Ubuntu 24.04، هماهنگی Fail2Ban و Rollback خودکار | مرحله 010 |
| [scripts/011_post_install_audit.sh](scripts/011_post_install_audit.sh) | بررسی جامع و خواندنی سلامت پس از نصب برای SSH، UFW، Fail2Ban، Docker، Swap، دیسک و Coolify | مرحله 011 |
| [scripts/012_lockdown_after_domain.sh](scripts/012_lockdown_after_domain.sh) | اسکریپت قفل‌گذاری دستی پس از اتصال دامنه HTTPS در Coolify: بستن پورت‌های مستقیم `8000`، `6001`، `6002` (و در صورت تمایل بستن پورت قدیم SSH `22`) | اجرای دستی پس از دامنه |

---

## شروع سریع (فقط یک دستور)

```bash
# 1. Copy the config template and customize NEW_SSH_PORT / ADMIN_SSH_PUBLIC_KEY
cp config/server.env.example config/server.env
nano config/server.env

# 2. Preview everything safely without making changes
bash bootstrap.sh --dry-run

# 3. Execute the full automated setup (or override SSH port directly via CLI)
sudo bash bootstrap.sh
# Or override NEW_SSH_PORT directly:
sudo NEW_SSH_PORT=2244 bash bootstrap.sh
```

> **گام حیاتی پس از تغییر پورت SSH:**
> ۱. پنجره ترمینال فعلی را **نبندید** و در یک ترمینال **جدید** اتصال را تست کنید: `ssh -p <NEW_SSH_PORT> <user>@<server-ip>`.
> ۲. وارد پنل Coolify (`http://<server-ip>:8000`) شوید -> بخش **Servers** -> انتخاب **localhost** -> تب **General** -> تغییر **SSH Port** به `<NEW_SSH_PORT>` -> ذخیره (**Save**) و زدن **Validate Server**.
> ۳. پس از اتصال دامنه HTTPS به Coolify، دستور `sudo bash scripts/012_lockdown_after_domain.sh --close-old-ssh` را اجرا کنید.

---

## منابع رسمی مستندات

- **مستندات رسمی نصب Coolify:** [https://coolify.io/docs/installation](https://coolify.io/docs/installation)
- **مستندات OpenSSH و فایروال Coolify:** [https://coolify.io/docs/knowledge-base/server/openssh](https://coolify.io/docs/knowledge-base/server/openssh)
- **مستندات رسمی نصب Docker روی اوبونتو:** [https://docs.docker.com/engine/install/ubuntu/](https://docs.docker.com/engine/install/ubuntu/)
- **مستندات فایروال و امنیت اوبونتو:** [https://ubuntu.com/server/docs/security-firewall](https://ubuntu.com/server/docs/security-firewall)

برای دستورالعمل دقیق انتقال فایل‌ها به سرور، اجرای مرحله‌ای، عیب‌یابی و بازگردانی (Rollback) به [RUNNING_Persian.md](RUNNING_Persian.md) و برای نتایج دقیق تست‌های انجام‌شده به [VALIDATION_Persian.md](VALIDATION_Persian.md) مراجعه کنید.

</div>
