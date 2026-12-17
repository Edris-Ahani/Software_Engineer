<div dir="rtl">

# فصل ۰۰۲: راه‌اندازی محیط و ابزارها

[نسخه انگلیسی](002_Environment_and_Tooling_Setup_English.md) | [فهرست دوره](../README_Persian.md) | [راهنمای اجرا](../RUNNING_Persian.md)

---

## ۱. اهداف یادگیری و پیش‌نیازها

در پایان این فصل، یک ایستگاه کاری محلی و تکرارپذیر برای مهندسی داده خواهید داشت که قادر به اجرای خطوط لوله پایتون، آزمایشگاه‌های SQL تحلیلی، کلاسترهای کانتینری Kafka/Redpanda، نودهای ClickHouse، پایگاه‌داده PostgreSQL و بارهای کاری محلی Kubernetes است.

به طور مشخص، ابزارهای زیر را نصب و راستی‌آزمایی خواهید کرد:

- **پایتون 3.10+** و محیط‌های مجازی ایزوله (`venv`).
- **Docker** و **Docker Compose v2** برای اجرای پشته چندسرویسی داده روی سیستم محلی.
- **ابزار خط فرمان Redpanda (`rpk`)** برای مدیریت تاپیک‌های سازگار با Kafka و بررسی رویدادها.
- **کلاینت‌های `clickhouse-client` و `psql`** برای کار با پایگاه‌داده‌های OLAP و OLTP.
- **ابزارهای Kubernetes (`kubectl` به همراه `kind` یا `minikube`)** برای تمرین‌های ارکستراسیون ابری.

**پیش‌نیازها:** دسترسی Administrator/sudo روی دستگاه محلی و حداقل ۸ گیگابایت رم (۱۶ گیگابایت برای اجرای همزمان Kafka، ClickHouse و Spark/Kubernetes توصیه می‌شود).

راهنماهای مرتبط در این مخزن:
- [راهنمای اجرای دوره](../RUNNING_Persian.md)
- [مثال‌های قابل اجرای پایتون](../examples/README_Persian.md)
- [آزمایشگاه‌های داکر و پشته محلی](../lab/README_Persian.md)

---

## ۲. توپولوژی ایستگاه کاری محلی مهندسی داده

```text
+-------------------------------------------------------------------+
| Host Machine (Windows 11 + WSL2 / Ubuntu Linux / macOS)           |
|                                                                   |
|  +---------------------------+   +-----------------------------+  |
|  | Python 3.10+ (.venv)      |   | Admin CLIs                  |  |
|  | - stdlib / pytest / mypy  |   | - rpk (Kafka/Redpanda)      |  |
|  | - SQLite / ETL examples   |   | - psql / clickhouse-client  |  |
|  +------------+--------------+   | - kubectl / kind / minikube |  |
|               |                  +--------------+--------------+  |
|               | localhost ports                 |                 |
|  +------------v---------------------------------v--------------+  |
|  | Docker Engine / Docker Desktop (Compose v2 Network)         |  |
|  |  [PostgreSQL:5432]  [Redpanda/Kafka:9092]  [ClickHouse:8123]|  |
|  |  [MinIO S3:9000]    [Airflow/Dagster]      [kind K8s node]  |  |
|  +-------------------------------------------------------------+  |
+-------------------------------------------------------------------+
```

---

## ۳. ماتریس ابزارها و نقش هر کدام

| ابزار | حداقل نسخه | نقش در این دوره | جایگزین پشتیبان |
| :--- | :--- | :--- | :--- |
| **Python** | 3.10+ (3.11/3.12 ایده‌آل) | خطوط لوله ETL، شبیه‌سازهای استریم، اعتبارسنجی کیفیت داده، تست‌ها | مدیریت نسخه با `uv` یا `pyenv` |
| **Docker & Compose** | Docker 24+, Compose v2 | راه‌اندازی محلی Kafka، PostgreSQL، ClickHouse، MinIO و Prometheus | Podman به همراه `podman-compose` |
| **rpk** | v23.x+ | مدیریت تاپیک‌های Kafka، گروه‌های مصرف‌کننده، تولید و مصرف پیام | اجرای `docker exec ... rpk` داخل کانتینر |
| **psql** | 15+ | اجرای SQL تحلیلی/عملیاتی و بررسی پلن‌های `EXPLAIN ANALYZE` | اجرای `docker exec -it postgres psql` |
| **clickhouse-client** | 24.x+ | اجرای DDL جداول MergeTree، نماهای ماتریالیزه‌شده و بنچمارک OLAP | اجرای `docker exec -it clickhouse clickhouse-client` |
| **kubectl + kind/minikube** | kubectl 1.29+ | استقرار CronJobها، StatefulSetها و Workerهای استریمینگ در K8s | `minikube` یا Kubernetes داخلی Docker Desktop |

---

## ۴. نصب گام‌به‌گام بر اساس سیستم‌عامل

### ۴.۱ ویندوز ۱۰ و ۱۱ (PowerShell / Command Prompt + WSL2)

> **نکته اتوماسیون در ویندوز:** هنگام اجرای دستورات بررسی در شل‌های خودکار یا اسکریپت‌های Command Prompt ویندوز، پیش از دستور از پیشوند `cmd /c` استفاده کنید (مثلاً `cmd /c python --version`) تا فرآیند فرزند بلافاصله پس از اتمام بسته شود و کد خروجی بدون قفل‌شدن برگردد.

```powershell
# 1. Install WSL2 (required for optimal Docker Desktop performance)
wsl --install

# 2. Install Python 3.12, Docker Desktop, PostgreSQL CLI, kubectl, and kind via winget
winget install -e --id Python.Python.3.12
winget install -e --id Docker.DockerDesktop
winget install -e --id PostgreSQL.PostgreSQL.16
winget install -e --id Kubernetes.kubectl
winget install -e --id Kubernetes.kind

# 3. Install Redpanda CLI (rpk) via Scoop or download binary from GitHub Releases
# Optional via WSL2 Ubuntu shell for native Linux rpk and clickhouse-client:
# wsl -e bash -c "curl -LO https://github.com/redpanda-data/redpanda/releases/latest/download/rpk-linux-amd64.zip"
```

### ۴.۲ لینوکس (Ubuntu 22.04 / 24.04 و Debian)

```bash
# 1. System packages, Python 3, venv, and PostgreSQL client
sudo apt-get update
sudo apt-get install -y python3 python3-venv python3-pip curl ca-certificates gnupg unzip postgresql-client

# 2. Docker Engine & Docker Compose plugin (official convenience repository setup)
curl -fsSL https://get.docker.com | sudo sh
sudo usermod -aG docker "$USER"

# 3. Redpanda CLI (rpk)
curl -LO https://github.com/redpanda-data/redpanda/releases/latest/download/rpk-linux-amd64.zip
unzip -o rpk-linux-amd64.zip -d /tmp/rpk
sudo mv /tmp/rpk/rpk /usr/local/bin/rpk
sudo chmod +x /usr/local/bin/rpk

# 4. ClickHouse client binary (single static binary)
curl https://clickhouse.com/ | sh
sudo mv clickhouse /usr/local/bin/clickhouse

# 5. kubectl and kind
curl -LO "https://dl.k8s.io/release/$(curl -L -s https://dl.k8s.io/release/stable.txt)/bin/linux/amd64/kubectl"
sudo install -o root -g root -m 0755 kubectl /usr/local/bin/kubectl
curl -Lo ./kind https://kind.sigs.k8s.io/dl/v0.24.0/kind-linux-amd64
sudo install -o root -g root -m 0755 kind /usr/local/bin/kind
```

### ۴.۳ مک‌او‌اس (Apple Silicon / Intel با Homebrew)

```bash
# 1. Install Homebrew if missing, then core CLIs
brew update
brew install python@3.12 libpq kubectl kind minikube
brew install redpanda-data/tap/redpanda
brew install --cask docker

# 2. ClickHouse client (native macOS binary)
curl https://clickhouse.com/ | sh
sudo mv clickhouse /usr/local/bin/clickhouse

# 3. Link psql from libpq onto PATH
echo 'export PATH="$(brew --prefix libpq)/bin:$PATH"' >> ~/.zshrc
source ~/.zshrc
```

---

## ۵. راه‌اندازی محیط مجازی پایتون

همواره وابستگی‌های پروژه را درون یک محیط مجازی اختصاصی ایزوله کنید تا بسته‌های سیستمی پایتون دست‌نخورده باقی بمانند.

```bash
# Linux / macOS
python3 -m venv .venv
source .venv/bin/activate
python -m pip install --upgrade pip
```

```powershell
# Windows PowerShell / CMD (using cmd /c for non-blocking execution)
cmd /c python -m venv .venv
.\.venv\Scripts\Activate.ps1
cmd /c .\.venv\Scripts\python.exe -m pip install --upgrade pip
```

---

## ۶. چک‌لیست راستی‌آزمایی و دستورات تست

دستورات متناسب با سیستم‌عامل خود را اجرا کنید تا از در دسترس بودن و سلامت تمام ابزارها مطمئن شوید:

```bash
# Linux / macOS verification
python3 --version
docker --version
docker compose version
rpk version
psql --version
clickhouse client --version
kubectl version --client
kind version
```

```powershell
# Windows verification using cmd /c
cmd /c python --version
cmd /c docker --version
cmd /c docker compose version
cmd /c psql --version
cmd /c kubectl version --client
cmd /c kind version
```

اگر نمی‌خواهید `rpk`، `psql` یا `clickhouse-client` را مستقیماً روی سیستم میزبان نصب کنید، می‌توانید آن‌ها را درون کانتینرهای تعریف‌شده در [../lab/README_Persian.md](../lab/README_Persian.md) اجرا کنید:

```bash
# Containerized CLI fallback examples
docker exec -it <redpanda_container> rpk cluster info
docker exec -it <postgres_container> psql -U postgres -c "SELECT version();"
docker exec -it <clickhouse_container> clickhouse-client -q "SELECT version()"
```

---

## ۷. دام‌ها و مشکلات رایج هنگام راه‌اندازی

۱. **خطای Permission Denied داکر در لینوکس:** پس از اجرای `usermod -aG docker "$USER"` باید یک‌بار از نشست کاربری خارج و دوباره وارد شوید (یا `newgrp docker` بزنید) تا عضویت گروه اعمال شود.
۲. **مصرف بیش‌ازحد رم توسط WSL2 در ویندوز:** Docker Desktop روی WSL2 به طور پیش‌فرض ممکن است ۵۰ تا ۸۰ درصد رم را مصرف کند. این مقدار را صراحتاً در فایل `%UserProfile%\.wslconfig` محدود کنید (`memory=8GB`, `processors=4`).
۳. **تداخل پورت‌ها (`5432`, `8123`, `9092`):** سرویس محلی PostgreSQL اغلب پورت `5432` را اشغال کرده است. سرویس میزبان را متوقف کنید یا پورت میزبان را در Compose تغییر دهید (مثلاً `5433:5432`).
۴. **مشکل کاراکتر پایان خط (`CRLF` در برابر `LF`) در ویندوز:** اسکریپت‌های شل که به کانتینر لینوکسی مانت می‌شوند در صورت داشتن CRLF با خطای `/bin/sh^M: bad interpreter` شکست می‌خورند. گیت را با `git config --global core.autocrlf input` پیکربندی کنید.
۵. **کندی شبیه‌سازی روی پردازنده‌های ARM64 (Apple Silicon):** از ایمیج‌های رسمی چندمعماری (`postgres:16`, `clickhouse/clickhouse-server:24.8`, `redpandadata/redpanda`) استفاده کنید و از شبیه‌سازی اجباری `linux/amd64` بپرهیزید.

---

## ۸. تمرین عملی: راستی‌آزمایی سرتاسری ایستگاه کاری

۱. محیط `.venv` را در ریشه مخزن بسازید و فعال کنید.
۲. مطمئن شوید Python، Docker، Docker Compose و حداقل یکی از ابزارهای Kubernetes (`kind` یا `minikube`) نسخه معتبر برمی‌گردانند.
۳. اولین اسکریپت مستقل پایتون را از [../examples/README_Persian.md](../examples/README_Persian.md) اجرا کنید تا از سلامت اجرای بدون وابستگی خارجی مطمئن شوید.
۴. فایل‌های [../RUNNING_Persian.md](../RUNNING_Persian.md) و [../lab/README_Persian.md](../lab/README_Persian.md) را بررسی کنید و مطمئن شوید سرویس Docker قادر به دریافت ایمیج و باز کردن پورت‌های محلی است.

**معیارهای پذیرش:**
- دستور `python --version` درون `.venv` فعال نسخه `3.10` یا بالاتر را نشان دهد.
- دستور `docker compose version` نسخه `v2.x` را برگرداند و `docker ps` بدون خطای دسترسی اجرا شود.
- امکان اجرای `psql`، `rpk` و `clickhouse-client` به صورت محلی یا از طریق `docker exec` فراهم باشد.

---

## ۹. مستندات رسمی و منابع

- [Python Official Downloads & venv Documentation](https://docs.python.org/3/library/venv.html)
- [Docker Engine & Compose v2 Installation](https://docs.docker.com/engine/install/)
- [Redpanda `rpk` CLI Reference](https://docs.redpanda.com/current/reference/rpk/)
- [ClickHouse Installation & Client Guide](https://clickhouse.com/docs/en/install)
- [PostgreSQL `psql` Reference](https://www.postgresql.org/docs/current/app-psql.html)
- [Kubernetes `kubectl` & `kind` Quick Start](https://kind.sigs.k8s.io/docs/user/quick-start/)

---

**مسیر مطالعه:** [قبلی: فصل ۰۰۱ — نقش مهندس ارشد داده و مبانی](../001_Role_and_Data_Engineering_Foundations/001_Role_and_Data_Engineering_Foundations_Persian.md) | [بعدی: فصل ۰۰۳ — پایتون برای مهندسی داده](../003_Python_for_Data_Engineering/003_Python_for_Data_Engineering_Persian.md)

</div>
