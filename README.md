# SafeMenu

Alerjen filtreli QR menü. Müşteri masadaki QR kodu okutur, alerjenlerini seçer ve yalnızca kendisine uygun yemekleri görür. İşletme, yemekleri ve malzemelerin alerjen bilgisini yönetim panelinden girer.

> Alerjen bilgisi işletmenin girdiği veriye dayanır. Ciddi alerjisi olanlar personele danışmalıdır.

## Özellikler

**Müşteri** (üyelik ve uygulama gerekmez)
- 14 yönetmelik alerjeni ve işletmenin eklediği alerjenler arasından seçim, eş anlamlılarla arama ("un" → Gluten)
- Listede bulunmayan terim için "Kapsanmıyor" uyarısı
- Eser miktar içeren yemekleri gizleme veya etiketle gösterme
- Seçime göre "Güvenli" rozeti; kararı her zaman sunucu verir
- Alerji seçimi sunucuda saklanmaz ve loglanmaz, yalnızca açık sekmede tutulur

**Yönetim paneli**
- Yemek, malzeme, kategori ve alerjen yönetimi, tek dokunuşla stok durumu
- Yemeğin alerjenleri elle girilmez, malzemelerinden hesaplanır
- Değişiklik geçmişi: kim, ne zaman, neyi değiştirdi (önceki ve sonraki değerlerle)

## Kurulum

Gerekenler: [Git](https://git-scm.com) ve [Docker Desktop](https://www.docker.com/products/docker-desktop/) (açık ve çalışır durumda).

**1. Projeyi indirin**

```bash
git clone https://github.com/ceylinguzelgorur/SafeMenu.git
cd SafeMenu
```

**2. Ayar dosyasını oluşturun**

```bash
cp .env.example .env
```

`.env` dosyasını açıp şu değerleri doldurun:

| Ayar | Değer |
|---|---|
| `SECRET_KEY` | En az 32 karakterlik rastgele değer (aşağıdaki komut üretir) |
| `POSTGRES_PASSWORD` | Kendi belirlediğiniz şifre; `@ : / #` karakterlerini kullanmayın |
| `DATABASE_URL` | İçindeki `BURAYA_YEREL_BIR_SIFRE` yerine aynı veritabanı şifresi |
| `ADMIN_PASSWORD` | Yönetim paneli şifresi, en az 12 karakter |

```bash
docker run --rm python:3.14.3-slim python -c "import secrets; print(secrets.token_urlsafe(48))"
```

`.env` GitHub'a yüklenmez.

**3. Uygulamayı başlatın ve demo verisini yükleyin**

```bash
docker compose up -d --wait --build
docker compose exec api python -m app.seed demo
```

Tablolar, 14 yönetmelik alerjeni ve yönetici hesabı ilk açılışta kendiliğinden oluşur. Demo verisi 3 kategori, 31 malzeme ve 19 yemek ekler; tekrar çalıştırmak kayıtları çoğaltmaz.

**4. Açın**

| Adres | Ne var |
|---|---|
| http://localhost:8000 | Müşteri ekranı |
| http://localhost:8000/admin/ | Yönetim paneli (`.env`'deki `ADMIN_EMAIL` ve `ADMIN_PASSWORD`) |
| http://localhost:8000/docs | API belgesi (`ENABLE_DOCS=true` iken) |

Demo yemek fotoğrafları internetten yüklenir; bağlantı yoksa yerlerine tabak çizimi görünür.

### Telefondan açma

Telefon ve bilgisayar aynı Wi-Fi ağında olmalıdır.

1. Bilgisayarın IP adresini bulun (Windows: `ipconfig`, örnek: `192.168.1.20`).
2. Telefonda `http://192.168.1.20:8000` adresini açın. QR kod da bu adresi göstermelidir.
3. Yönetim paneline telefondan girilecekse adresi `.env`'deki `ALLOWED_ORIGINS` satırına virgülle ekleyin ve `docker compose up -d --wait` komutunu yeniden çalıştırın.

### Günlük kullanım

| İş | Komut |
|---|---|
| Durdurma (veriler kalır) | `docker compose down` |
| Yeniden başlatma | `docker compose up -d --wait` |
| Yeni sürüme geçme | `git pull`, ardından `docker compose up -d --wait --build` |
| Günlükleri görme | `docker compose logs api` |

`docker compose down -v` veritabanını **geri dönüşsüz** siler.

### Sık karşılaşılan sorunlar

| Belirti | Çözüm |
|---|---|
| Yönetim panelinde `403 FORBIDDEN_ORIGIN` | Tarayıcıdaki adres `ALLOWED_ORIGINS` içinde olmalı. `127.0.0.1` yerine `localhost` kullanın. |
| Girişte `429` | Dakikada 5 deneme sınırı vardır, bir dakika bekleyin. |
| Yönetici şifresi `.env`'de değişti ama giriş olmuyor | Hesap ilk açılışta oluşur; sonradan değişen `ADMIN_PASSWORD` var olan hesabı etkilemez. |
| Veritabanı şifresi değişince `api` açılmıyor | Şifre veritabanı ilk oluşurken belirlenir, eski `POSTGRES_PASSWORD` değerine dönün. |
| 8000 veya 5432 portu dolu | Portu kullanan diğer uygulamayı kapatın. |

## Geliştirme

Python 3.14 gerekir. Veritabanı Docker'da, uygulama sanal ortamda çalışır. 8000 portu için önce `docker compose stop api` ile konteynerdeki uygulamayı durdurun.

```bash
python -m venv .venv
.venv\Scripts\activate            # macOS/Linux: source .venv/bin/activate
pip install -r requirements.txt
docker compose up -d --wait db
alembic upgrade head
python -m app.seed reference
python -m app.seed demo
uvicorn app.main:app --reload
```

### Testler

```bash
pytest
ruff check .
ruff format --check .
python scripts/export_openapi.py --check
```

- Testler ayrı bir veritabanında (`<POSTGRES_DB>_test`) çalışır, uygulamanın verisine dokunmaz.
- `.env`'deki `ALLOWED_ORIGINS` içinde `http://localhost:8000` bulunmalıdır, yoksa yazma testleri 403 ile kalır.
- Filtre sonuçları, uygulama kodundan bağımsız yazılmış [referans betiğin](scripts/reference_filter.py) ürettiği beklenen sonuçlarla karşılaştırılır.
- Uçtan uca API testleri: [Postman koleksiyonu](postman/README.md).
- Aynı denetimler ve `pip-audit` her PR'da GitHub Actions ile çalışır.

## Yapı

FastAPI, SQLAlchemy 2.0, PostgreSQL 16, Alembic; ön yüzde derleme adımı olmayan HTML, CSS ve JavaScript.

```
app/
  routers/    uç noktalar
  schemas/    istek ve yanıt şemaları
  services/   iş kuralları (filtre, alerjen türetme, denetim kaydı)
  models/     veritabanı tabloları
  core/       ayarlar, güvenlik, hata biçimi
  static/     müşteri ve yönetim ekranları
alembic/      veritabanı geçişleri
seed/         yönetmelik alerjenleri ve demo verisi
tests/        otomatik testler ve beklenen sonuçlar
scripts/      başlatma, openapi.json üretimi, referans betik
postman/      API koleksiyonu
docs/         belgeler ve diyagramlar
```

![Katman diyagramı](docs/diagrams/D6_katman.png)

## Belgeler

| Belge | İçerik |
|---|---|
| [KARARLAR.md](docs/KARARLAR.md) | Geçerli kararlar, API sözleşmesi, iş kuralları; çelişkide bu belge esastır |
| [SRS](docs/SRS_v2.0.docx) · [SDD](docs/SDD_v2.0.docx) | Gereksinimler ve tasarım |
| [Diyagramlar](docs/diagrams/README.md) | D1-D9 ve kaynak dosyaları |
| [openapi.json](openapi.json) | API tanımı (koddan üretilir) |
| Test raporları | [Sprint 1](docs/Sprint1_Test_Raporu.docx) · [Sprint 2](docs/Sprint2_Test_Raporu.docx) · [Sprint 3](docs/Sprint3_Test_Raporu.docx) |
| [Git iş akışı](docs/GIT_IS_AKISI.md) | Dal ve PR kuralları |

## Bilinen sınırlar

- Mutfaktaki çapraz bulaşma modellenmez; eser miktar yalnızca malzeme bilgisinden gelir.
- Tek restoran ve tek yönetici hesabı vardır. Sipariş ve ödeme kapsam dışıdır.
- Yerel kurulum HTTP üzerinden çalışır; canlı ortamda HTTPS ve `COOKIE_SECURE=true` gerekir.

Tam liste: [KARARLAR.md](docs/KARARLAR.md) §16.

## Takım Trix

Ceylin Güzelgörür · Elif Rümeysa Demir · Fatma Elarid

Görsel kaynakları: [KAYNAKLAR.txt](app/static/img/KAYNAKLAR.txt) (Unsplash Lisansı).
