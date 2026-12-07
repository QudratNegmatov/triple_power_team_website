# Saytni o'z serverga joylash (Ubuntu)

Bu yo'riqnoma saytni Render'dan o'z serverimizga ko'chirish uchun. Postgres
bazasi (`tpt_db`, foydalanuvchi `tpt_user`), firewall va kunlik backup
serverda allaqachon sozlangan.

Kerakli fayllar shu papkada:

| Fayl | Nima uchun |
|---|---|
| `env.example` | Sozlamalar namunasi → `/srv/tpt/.env` |
| `tpt.service` | Saytni (gunicorn) fon xizmati sifatida ishga tushiradi |
| `nginx-tpt.conf` | Nginx: domen, HTTPS, static va media fayllar |
| `deploy.sh` | Yangi kodni serverga yangilash uchun bitta buyruq |

Quyidagi buyruqlar `root` sifatida yoziladi. Domen: **tpt-service.com**.

**Muhim tartib:** baza allaqachon shu serverda, shuning uchun ma'lumot ko'chirish
kerak emas — Render ham, yangi server ham bitta bazadan o'qiydi. Avval serverni
to'liq ishga tushiring (1–9-qadamlar), saytni `https://tpt-service.com` da
tekshiring, keyingina Render'ni o'chiring (10-qadam).

## 0. Domen

Domen provayderi (Cloudflare) panelida → DNS → ikkita **A record** qo'shing:

| Name | Value |
|---|---|
| `@` | serverning IP manzili |
| `www` | serverning IP manzili |

Cloudflare'da **Proxy status = DNS only (kulrang bulut)** qiling. To'q sariq
bulut (proxied) yoqilsa, sayt tashrifchilarning haqiqiy IP manzilini emas,
Cloudflare IP'sini ko'radi va statistika/himoya noto'g'ri ishlaydi.

Tekshirish (server IP'si chiqishi kerak; ba'zan 1 soatgacha kutish kerak bo'ladi):

```
getent hosts tpt-service.com
getent hosts www.tpt-service.com
```

Email (Zoho Mail) uchun MX, SPF (TXT), DKIM (TXT) yozuvlarini Zoho qanday
bersa, shunday qo'shing — ular saytga ta'sir qilmaydi. Ularni "DNS only"
qoldiring.

## 1. Kerakli dasturlar

```
apt update
apt install -y git nginx python3-venv python3-dev certbot python3-certbot-nginx
```

## 2. Sayt uchun alohida foydalanuvchi va kod

```
adduser --system --group --home /srv/tpt tpt
sudo -u tpt git clone https://github.com/QudratNegmatov/triple_power_team_website.git /srv/tpt/app
```

Repo **private** bo'lsa, GitHub parol so'raydi. Unda server uchun "deploy key" kerak:

```
sudo -u tpt mkdir -p -m 700 /srv/tpt/.ssh
sudo -u tpt ssh-keygen -t ed25519 -N "" -f /srv/tpt/.ssh/id_ed25519
cat /srv/tpt/.ssh/id_ed25519.pub
```

Chiqqan qatorni GitHub → repo → Settings → Deploy keys → **Add deploy key**
ga qo'ying (Allow write access — **belgilamang**). Keyin:

```
sudo -u tpt git clone git@github.com:QudratNegmatov/triple_power_team_website.git /srv/tpt/app
```

Server `main` branch'ida ishlaydi (kerakli kod hammasi shu yerda):

```
cd /srv/tpt/app && sudo -u tpt git checkout main
```

Nginx (`www-data`) static fayllarni o'qiy olishi va sayt kesh/ GeoIP papkasiga
yoza olishi uchun:

```
chmod 711 /srv/tpt
sudo -u tpt mkdir -p /srv/tpt/app/var/cache /srv/tpt/app/var/geoip /srv/tpt/app/media
```

## 3. Python muhiti

```
sudo -u tpt python3 -m venv /srv/tpt/venv
sudo -u tpt /srv/tpt/venv/bin/pip install -r /srv/tpt/app/requirements.txt
```

## 4. Sozlamalar (.env)

```
cp /srv/tpt/app/deploy/env.example /srv/tpt/.env
chown tpt:tpt /srv/tpt/.env && chmod 600 /srv/tpt/.env
nano /srv/tpt/.env
```

To'ldiring:

- `DJANGO_SECRET_KEY` — yangi kalit yarating:
  `python3 -c "import secrets; print(secrets.token_urlsafe(50))"`
- `DJANGO_ALLOWED_HOSTS` va `DJANGO_CSRF_TRUSTED_ORIGINS` — bo'sh qoldiring,
  `tpt-service.com` allaqachon `SITE_DOMAINS` orqali ruxsat etilgan.
- `DATABASE_URL` — `PASSWORD` o'rniga `tpt_user` paroli. Baza shu serverda,
  shuning uchun `localhost` va `sslmode` kerak emas.
- `CLOUDINARY_*` — **majburiy**: hozirgi barcha rasmlar Cloudinary'da. Render →
  Environment bo'limidagi uchta qiymatni aynan ko'chiring, aks holda saytdagi
  rasmlar ochilmaydi.
- `DJANGO_ADMIN_URL` — Render'dagi bilan bir xil qo'ying (yoki yangisini).
- `CANONICAL_HOST=tpt-service.com` — `www.` va boshqa manzillar asosiy
  domenga 301 bilan yo'naltiriladi.

## 5. Baza va static fayllar

```
cd /srv/tpt/app
sudo -u tpt bash -c 'set -a; . /srv/tpt/.env; set +a
  /srv/tpt/venv/bin/python manage.py migrate --noinput
  /srv/tpt/venv/bin/python manage.py collectstatic --noinput'
```

Admin foydalanuvchi bazada yo'q bo'lsa (Render orqali yaratilgan bo'lsa — bor):

```
sudo -u tpt bash -c 'set -a; . /srv/tpt/.env; set +a
  /srv/tpt/venv/bin/python manage.py createsuperuser'
```

## 6. Saytni xizmat sifatida ishga tushirish

```
cp /srv/tpt/app/deploy/tpt.service /etc/systemd/system/tpt.service
systemctl daemon-reload
systemctl enable --now tpt
systemctl status tpt --no-pager
```

`active (running)` ko'rinishi kerak. Xato bo'lsa: `journalctl -u tpt -n 50 --no-pager`
(sayt xatolari ham shu yerga yoziladi).

## 7. Nginx

```
cp /srv/tpt/app/deploy/nginx-tpt.conf /etc/nginx/sites-available/tpt
ln -s /etc/nginx/sites-available/tpt /etc/nginx/sites-enabled/tpt
rm -f /etc/nginx/sites-enabled/default
nginx -t && systemctl reload nginx
```

## 8. Firewall

```
ufw allow 'Nginx Full'
```

Bazaga tashqaridan kirishni yopish — 10-qadamda, Render o'chirilganda.

## 9. HTTPS (bepul, Let's Encrypt)

```
certbot --nginx -d tpt-service.com -d www.tpt-service.com --redirect
```

Email so'raydi va shartlarga rozilik so'raydi. Sertifikat avtomatik
yangilanib turadi (`certbot renew --dry-run` bilan tekshirsa bo'ladi).
Shundan keyin sayt `https://tpt-service.com` da ochiladi.

Tekshirish:

```
curl -sI https://tpt-service.com | head -1          # HTTP/2 200
curl -sI https://www.tpt-service.com | grep -i location   # -> https://tpt-service.com/
curl -sI http://tpt-service.com | grep -i location        # -> https://...
```

Admin panelga kirib, 2FA va rasm yuklashni sinab ko'ring.

## 10. Render'ni o'chirish (sayt yangi serverda ishlagandan keyin)

1. Render → Environment → `CANONICAL_HOST=tpt-service.com` qo'shing. Endi
   eski `onrender.com` manzilga kirganlar (va Google) yangi domenga 301 bilan
   o'tadi.
2. Google Search Console'ga `tpt-service.com` ni qo'shing va
   `https://tpt-service.com/sitemap.xml` ni yuboring.
3. 2–4 hafta o'tib (Google yangi domenni indekslagach) Render xizmatini
   o'chiring va bazaga tashqaridan kirishni yoping:

```
ufw delete allow from 74.220.48.0/24 to any port 5432 proto tcp
ufw status
```

4. Hammasi HTTPS bo'lgach (email subdomenlari ham), `.env` ga
   `DJANGO_HSTS_SUBDOMAINS=True` qo'shib `systemctl restart tpt` qiling.

## Keyinchalik: kodni yangilash

GitHub'ga yangi kod push qilingandan keyin serverda bitta buyruq:

```
bash /srv/tpt/app/deploy/deploy.sh
```

U kodni tortadi, paketlarni o'rnatadi, migratsiyalarni ishlatadi, static
fayllarni yig'adi va saytni qayta ishga tushiradi.

## Backup

- Baza: har kuni 03:30 da `/var/backups/tpt/` ga (allaqachon sozlangan).
- Rasmlar Cloudinary'da (ularning o'z zaxirasi bor). Agar keyin serverga
  o'tkazilsa, `/srv/tpt/app/media/` papkasini ham vaqti-vaqti
  bilan boshqa joyga nusxalab turing.
