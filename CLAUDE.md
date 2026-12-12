# SafeMenu: Claude Code kuralları (taslak)

Proje: QR menü web uygulaması (alerjen filtreli). FastAPI + SQLAlchemy 2.0 + PostgreSQL 16, vanilla JS.
Kaynak sırası (çelişkide üstteki geçerli): docs/KARARLAR.md → SRS → SDD metni → diyagram/wireframe → kod.

## Çalışma kuralı
- Tek oturum = tek iş = tek branch. Sadece görevin modülüne dokun.
- Ortak dosyaları (app/main.py, app/db.py, app/models, requirements.txt, .env.example) değiştirmeden önce sor.
- Sözleşme dışı uç nokta veya alan ekleme. Yeni paket ekleme (Ceylin onayı gerekir).
- API sözleşmesi: KARARLAR §7 (v0.6: §7.1-7.5) ve SDD §5 (§5.6-5.10). Şemalar, uç noktalar, hata kodları ve ön yüzdeki örnek veriler bu belgeye birebir uyar; openapi.json elle yazılmaz, koddan üretilir.
- Hata biçimi `{code, message}`; 409'da `reason` + `details`, 422'de `fields:[{field, rule}]` (gönderilen değer yanıta ve loga girmez). `rule` listesi kapalıdır: Pydantic hata türleri, BR kodları (`BR-4`, `BR-5`), `unknown_reference`, `duplicate`, `invalid_range`. Yeni bir ad önce KARARLAR'a yazılır.
- `duplicate` yalnızca istek gövdesindeki tekrarlar içindir (admin gövdeleri); filtredeki tekrar eden `allergen_ids` hata değil, sessizce tekilleştirilir (en çok 50). `duplicate` ve `invalid_range` Pydantic validator'ında `PydanticCustomError` ile üretilir; veritabanı gerektiren `unknown_reference` serviste kalır.
- Pasif bağımlılık: kayıt yoksa 422 `unknown_reference`, kayıt var ama pasifse 409 `INACTIVE_DEPENDENCY` (oluşturma, güncelleme ve aktifleştirmede).
- Origin kontrolü `/api/auth/*` (giriş ve çıkış dahil) ve `/api/admin/*` yazma isteklerinde zorunludur; herkese açık arama ve filtre POST'ları muaftır.
- Denetim kaydı tarih filtresi (`from`/`to`) Europe/Istanbul gününe göre Postgres'te hesaplanır (`func.timezone`); Python `zoneinfo` ve `tzdata` kullanılmaz.
- Tablo adları küçük harf ve alt çizgilidir (`meal_ingredients`, `audit_logs`). E-postanın küçük harf olması ve `https://` kuralı veritabanı CHECK'i değil, şema ve servis kuralıdır.
- Veritabanı portu yalnızca `127.0.0.1`'e açılır (Compose ve `DATABASE_URL`). Compose'da `db` ve `api` servisleri vardır; `api` 8000 portunu açar (D5), db'ye iç ağdan bağlanır.
- Tüm `fetch` çağrıları `api.js` içindedir; API'si hazır olmayan ekran SDD §5'teki örnek yanıtları birebir kullanır, veri uydurulmaz.
- Kural/tablo/uç nokta/akış değişirse ilgili diyagramı (docs/diagrams/kaynak) da güncelle.

## Yasaklar
- Satır içi JS, innerHTML, ham SQL
- İstemcide alerjen veya rozet hesabı (is_safe yalnızca sunucuda hesaplanır)
- Müşterinin alerji seçimini veya arama terimini loglamak/saklamak
- Sipariş, KDS, garson özellikleri (kapsam dışı)
- .env, şifre, gerçek veri okumak veya yazdırmak
