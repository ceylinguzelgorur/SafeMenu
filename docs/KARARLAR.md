# SafeMenu: Karar Özeti (KARARLAR.md)

**Sürüm:** v0.5 (§5 iş kuralları onaylandı, §7 API sözleşmesi donduruldu; §14 takım ve plan güncellendi, ekibe duyurulacak) · **Tarih:** 2026-12-01 · **Ders:** Yazılım Tasarım ve Mimarisi · **Takım:** Trix (Ceylin, Fatma, Elif)

Bu dosya projedeki **tüm kararların tek kaynağıdır**. SRS, SDD, `CLAUDE.md`, API ve test senaryoları buradan türetilir.
Bir karar değişecekse **önce bu dosya** güncellenir (değişiklik günlüğüne yazılır), sonra doküman ve kod.

**Çelişki çözüm sırası:** KARARLAR.md → SRS → SDD metni → wireframe çizimi → kod. Çizimler taslaktır, çelişirse metin geçerlidir.

---

## 1. Ürün ve kapsam

SafeMenu, restoran müşterisinin gıda alerjilerine göre **güvenli menüyü görmesini** sağlayan, QR kodla açılan bir web uygulamasıdır.
Müşteri alerjenlerini seçer, sistem seçilen alerjenleri içeren yemekleri eler, kalanlara "Güvenli" rozeti koyar. Alerjen bilgisi, admin'in girdiği **malzeme** verisinden otomatik türetilir.

| Kapsam içi | Kapsam dışı |
|---|---|
| Müşteri menüsü ve alerjen filtresi (W1, W2) | Sipariş, sepet, ödeme |
| Admin paneli: yemek, malzeme, alerjen, kategori yönetimi (W3-W7) | Mutfak ekranı (KDS), Şef, Garson, "Garson çağır" |
| Denetim kaydı (değişiklik geçmişi), ekranı isteğe bağlı (W8) | Çok kullanıcılı admin, rol yönetimi |
| Giriş güvenliği, veri bütünlüğü kuralları | Canlıya alma, otomatik yedekleme |
| Demo verisi, testler, dokümanlar | Çok dilli arayüz (yalnızca Türkçe, TL) |

- **Tek restoran.** QR kod yalnızca müşteriyi SafeMenu adresine yönlendirir, masa parametresi yoktur.
- **Hukuki çerçeve:** Türk Gıda Kodeksi Gıda Etiketleme ve Tüketicileri Bilgilendirme Yönetmeliği (26/1/2017, 29960 Mükerrer sayılı Resmî Gazete). Toplu tüketim yerlerinde 1/1/2020'den beri alerjen bilgisinin son tüketiciye sunulması zorunludur ve bildirim Ek-1'deki 14 alerjene dayanır. SafeMenu bu bilgilendirmeyi dijital ve filtrelenebilir hâle getiren bir araçtır; **yasal uygunluk garantisi vermez**.

## 2. Aktörler

| Aktör | Kimlik | Yapabildikleri |
|---|---|---|
| **Müşteri** | Kayıtsız, çerezsiz | Alerjen seçer/arar, menüyü filtreler, menüyü görüntüler |
| **Admin** | E-posta + şifre, tek hesap (seed ile gelir) | Yemek, malzeme, alerjen, kategori yönetir, stok günceller, değişiklik geçmişini görür |

## 3. Kimlik şemaları ve terim sözlüğü

**Kimlikler:** `FR-1.x` müşteri, `FR-2.x` admin, `BR-n` iş kuralı, `NFR-P/U/S/D/A/R/T/M/L/H` (performans, kullanılabilirlik, güvenlik, veri bütünlüğü, denetlenebilirlik, güvenilirlik, taşınabilirlik, bakım, yerelleştirme, gizlilik), `TC-FLT/AUTH/ADM/SEC/UI/AUD/SRC` test, `W1-W8` wireframe, `D1-D9` diyagram, `UC-n` kullanım senaryosu, `BS-n` bilinen sınırlama, `S01-S13` filtre senaryosu.

| Arayüz (Türkçe) | Kod | Not |
|---|---|---|
| İçerir | `contains` | Malzemede alerjen var |
| Eser miktar | `trace` | "Eser miktarda içerebilir" |
| Güvenli rozeti | `is_safe` | Yalnızca backend karar verir |
| Eser miktar switch'i ("çapraz bulaşma riskini gizle") | `hide_trace` | **Varsayılan açık** |
| Yönetmelik alerjeni | `is_regulated` | 14 adet, adı değişmez, pasife alınamaz |
| Ek alerjen | `is_regulated = false` | Admin ekler |
| Tükendi | `is_available = false` | Listelenir, gri, rozetsiz |
| Pasif | `is_active = false` | Soft delete, müşteriye görünmez |
| "Bu malzeme alerjen içermez" | `no_allergen_declared` | Açık onay |
| Denetim kaydı / Değişiklik geçmişi | `Audit_Logs` | |

## 4. Veri modeli (8 tablo)

Zaman damgaları `timestamptz` (UTC). Tüm yabancı anahtarlar `ON DELETE RESTRICT` (veri silinmez, pasife alınır). Ek alanlar her tabloda `created_at`, `updated_at` (Audit_Logs'ta yalnızca `created_at`).

| Tablo | Alanlar ve kısıtlar |
|---|---|
| **Admins** | `id` PK · `email` VARCHAR(254) UNIQUE (küçük harf) · `password_hash` bcrypt · `is_active` |
| **Categories** | `id` · `name` VARCHAR(60) · `normalized_name` UNIQUE · `sort_order` INT ≥ 0 · `is_active` |
| **Allergens** | `id` · `name` VARCHAR(60) · `normalized_name` UNIQUE · `official_name` VARCHAR(300) NULL · `aliases` TEXT[] · `is_regulated` · `is_active` |
| **Ingredients** | `id` · `name` VARCHAR(80) · `normalized_name` UNIQUE · `no_allergen_declared` BOOL (varsayılan false) · `is_active` |
| **Meals** | `id` · `name` VARCHAR(100) · `normalized_name` UNIQUE · `description` VARCHAR(500) NULL · `price` NUMERIC(10,2) CHECK ≥ 0 · `image_url` VARCHAR(500) NULL (yalnızca `https://`) · `category_id` FK · `is_available` (varsayılan true) · `is_active` (varsayılan true) |
| **Meal_Ingredients** | `meal_id` FK, `ingredient_id` FK · PK (`meal_id`, `ingredient_id`) |
| **Ingredient_Allergens** | `ingredient_id` FK, `allergen_id` FK, `risk_level` ENUM(`contains`, `trace`) NOT NULL · PK (`ingredient_id`, `allergen_id`), yani bir çiftte tek risk seviyesi |
| **Audit_Logs** | `id` · `admin_id` FK NULL · `source` ENUM(`admin`, `seed`, `cli`) · `action` ENUM(`create`, `update`, `deactivate`, `activate`, `availability`) · `entity_type` ENUM(`meal`, `ingredient`, `allergen`, `category`) · `entity_id` · `entity_name` · `before` JSONB NULL · `after` JSONB NULL · `affected_meal_ids` INT[] NULL · `created_at`. **Yalnızca ekleme**, güncelleme/silme uç noktası yoktur |

- **`Meal_Allergens` tablosu yoktur.** Yemeğin alerjenleri sorgu anında malzemelerinden türetilir (kopya saklanmaz, eskimiş veri riski yoktur).
- Normalize ad (`normalized_name`) pasif kayıtlar dahil benzersizdir. Aynı adlı pasif kayıt varsa 409 döner ve "pasif kayıt var, geri açılsın mı?" önerilir.
- **Yemek sırası:** kategori `sort_order`, sonra `id` (ekleme sırası). Ada göre sıralama kullanılmaz, çünkü Türkçe sıralama (collation) veritabanı imajında garanti değildir. Alerjen sırası: `id` (yönetmelik sırası, sonra ek alerjenler).
- Denetim kaydında malzeme alerjeni değişirse `affected_meal_ids` etkilenen aktif yemeklerin kimliklerini taşır (tek satır).

## 5. İş kuralları (onaylandı, 2026-12-01)

| Kod | Kural |
|---|---|
| **BR-1** | Bir yemek seçilen alerjeni ya **içerir** ya **içermez**; "eser" yalnızca switch kapalıyken gösterilen bilgi etiketidir. |
| **BR-2** | Yemeğin alerjenleri malzemelerinden türetilir. Aynı alerjen için içerir ve eser birlikte varsa **içerir** geçerlidir. |
| **BR-3** | **Fail-closed yayın:** Yemek müşteriye yalnızca şu durumda görünür: `is_active`, kategorisi aktif, en az 1 malzeme var, tüm malzemeler aktif ve alerjen bilgisi tamam (BR-4). Aksi hâlde hiç listelenmez. |
| **BR-4** | Malzemede ya en az bir alerjen satırı ya da `no_allergen_declared = true` olur; ikisi birden olamaz, ikisi de yoksa 422. |
| **BR-5** | Yemek en az 1 malzemeyle kaydedilir (422). Yemeğin son malzemesi çıkarılamaz. |
| **BR-6** | **Pasife alma engelleri (409):** aktif yemekte kullanılan malzeme · aktif malzemede kullanılan alerjen · aktif yemeği olan kategori. Yönetmelik alerjenleri pasife alınamaz ve adı değiştirilemez (eş anlamlıları düzenlenebilir). Yanıt etkilenen kayıtların listesini taşır. |
| **BR-7** | Yemek aktifleştirilirken kategorisi ve tüm malzemeleri aktif olmalıdır (409). |
| **BR-8** | **Rozet:** `is_safe = true` yalnızca filtre aktifken, yemek elenmediyse, seçilen alerjenler için eser kaydı yoksa ve yemek stoktaysa. Tükendi yemek listelenir, gri, rozetsiz. |
| **BR-9** | Eser etiketi ("Eser miktarda içerebilir: …") yalnızca **seçilen** alerjenleri gösterir ve yalnızca switch kapalıyken görünür. |
| **BR-10** | Filtre için en az 1 alerjen seçilmelidir (422). Filtresiz görüntüleme ayrı yoldur ("Alerjim YOK"). |
| **BR-11** | Aramada tanımlı olmayan terim: "Bu alerjen sistemde tanımlı değildir. Lütfen personele danışın." Terim **yalnızca tarayıcıda** "Kapsanmıyor" listesinde tutulur, menüde sarı uyarı olarak kalır. Terim arama isteğiyle (`POST /api/allergens/search`) sunucuya iletilir, ancak sunucuda **saklanmaz ve loglanmaz**. |
| **BR-12** | Fotoğraf adresi yalnızca `https://` ile başlar, boşsa varsayılan yemek ikonu. Fotoğraf yüklenemezse de ikon gösterilir. |
| **BR-13** | Alerjen, malzeme, yemek ve kategori üzerindeki her ekleme/güncelleme/pasife alma/stok değişikliği, değişiklikle **aynı işlemde** denetim kaydına yazılır. |
| **BR-14** | Müşterinin alerjen seçimi sunucuda saklanmaz ve loglanmaz. Seçim yalnızca tarayıcıda (`sessionStorage`) ve filtre isteğinin POST gövdesinde bulunur. |
| **BR-15** | Menü verisi "Menü: hh:mm itibarıyla" etiketiyle gösterilir, otomatik yenilenmez, "Yenile" düğmesi vardır. |
| **BR-16** | Arayüzde sorumluluk notu her zaman görünür: "Alerjen bilgileri işletme tarafından girilir. Ciddi alerjisi olanlar personelle de teyit etmelidir." |
| **BR-17** | **Ek alerjen uyarısı:** Admin yeni bir ek alerjen eklediğinde mevcut malzemelerin hiçbirinde o alerjen için kayıt olmaz ve sistem bunu "yok" sayar. Bu yüzden ekleme sırasında yönetici ekranında "Mevcut malzemeleri bu alerjen için gözden geçirin." uyarısı çıkar. Sistem otomatik "içerir" varsaymaz (BS-14). Test: TC-ADM-014. |

## 6. Filtre ve arama algoritması

**Karar tablosu** (seçilen alerjen için yemekteki kayıt):

| Yemekte kayıt | Switch açık | Switch kapalı |
|---|---|---|
| İçerir | Gizli | Gizli |
| Eser | Gizli | Listelenir, eser etiketi, rozet yok |
| Yok | Listelenir, rozet (stoktaysa) | Listelenir, rozet (stoktaysa) |

- **Uygulama:** Filtre veritabanı sorgusunda `NOT EXISTS` ile yapılır (`Meal_Ingredients` → `Ingredient_Allergens`), istemcide hesaplanmaz. Yemeğin görünürlük koşulları (BR-3) aynı sorguda uygulanır.
- **`is_safe`:** `POST /api/meals/filter` yanıtında boolean. `GET /api/meals` ("Alerjim YOK") yanıtında `null` (değerlendirilmedi, rozet çizilmez).
- **Normalizasyon (`normalize`):** `İ→i`, `I→ı`, küçük harf, `ı→i ş→s ğ→g ü→u ö→o ç→c â→a`, boşluklar tek boşluk. (Python'un `"İ".lower()` birleşik nokta ürettiği için dönüşüm elle yazılır.)
- **Arama:** Sorgu en az 2 karakter. Alerjen adı ve eş anlamlılarda **kelime başı eşleşmesi** (`" " + q in " " + terim`). Birden fazla alerjen eşleşebilir ("fıstık" → Yer fıstığı ve Sert kabuklu meyveler, kullanıcı seçer). Ünsüz yumuşaması olan kelimelerin iki biçimi seed'de ayrı yazılır.
- **Alerjen etiketi (W1):** `name` + parantez içinde ilk 4 eş anlamlı, ör. "Süt (laktoz, kazein, süt ürünleri, peynir)".
- **Bağımsız referans:** `scripts/reference_filter.py` aynı kuralları düz Python'la uygular. Testler uygulamanın sonucunu `tests/expected/*.json` ile karşılaştırır. **Uygulamadaki filtre kodu bu betikten kopyalanmaz.**

## 7. API sözleşmesi (donduruldu, 2026-12-01)

Üç takım üyesinin onayıyla 1 Aralık 2026'da donduruldu. Bundan sonra uç nokta veya alan değişikliği önce bu bölümde ve SDD §5'te yapılır, ekibe haber verilir, kod en son güncellenir.

**Hata biçimi (hepsi):** `{ "code": "...", "message": "..." }`, 409 için ek olarak `details` (etkilenen kayıtlar). 422 yanıtı ve loglar istek gövdesini **içermez**.

| HTTP | `code` | Anlamı |
|---|---|---|
| 401 | `UNAUTHENTICATED` | Oturum yok / süresi dolmuş |
| 403 | `FORBIDDEN_ORIGIN` | Yazma isteğinde `Origin` geçersiz |
| 404 | `NOT_FOUND` | Kayıt yok |
| 409 | `CONFLICT` | Çakışma (pasife alma engeli, pasif kayıt var vb.) |
| 422 | `VALIDATION_ERROR` | Doğrulama hatası |
| 429 | `TOO_MANY_REQUESTS` | Hız sınırı (giriş) |
| 500 | `INTERNAL_ERROR` | Beklenmeyen hata (ayrıntı sızdırılmaz) |

**Herkese açık** (çerezsiz, yalnızca müşteri alanları döner, `Cache-Control: no-store`):

| Uç nokta | İstek → Yanıt |
|---|---|
| `GET /api/allergens` | → `[{id, name, aliases[]}]` (aktif, `id` sırası) |
| `POST /api/allergens/search` | `{query}` → `{matches: [{id, name}]}`; boş dizi = tanımlı değil; `query` < 2 karakter → 422 |
| `GET /api/categories` | → `[{id, name, sort_order}]` (aktif) |
| `GET /api/meals` | → `{generated_at, meals[]}` ("Alerjim YOK", `is_safe = null`) |
| `POST /api/meals/filter` | `{allergen_ids[1..], hide_trace}` → `{generated_at, meals[]}` |
| `GET /health` | → `{ok: true}` |

**Yemek nesnesi:** `{id, name, description, price, image_url, category: {id, name}, ingredients: [ad], is_available, is_safe, trace_allergens: [{id, name}]}`.

**Giriş:** `POST /api/auth/login {email, password}` → çerez + `{email}` · `POST /api/auth/logout` · `GET /api/auth/me` → `{email}` (401 ise sayfa giriş ekranına yönlenir).

**Admin** (çerez zorunlu; POST/PUT/PATCH için `Origin` kontrolü; liste uç noktaları sayfalamasız tüm kayıtları döner):

| Kaynak | Uç noktalar |
|---|---|
| Yemek | `GET/POST /api/admin/meals` (`?q=&status=`) · `PUT /{id}` · `POST /{id}/deactivate` · `POST /{id}/activate` · `PATCH /{id}/availability` · `POST /api/admin/meals/preview-allergens {ingredient_ids[]}` → `{contains[], trace[]}` |
| Malzeme | `GET/POST /api/admin/ingredients` (liste: alerjenler + kullanıldığı yemek sayısı) · `PUT /{id}` · `POST /{id}/deactivate` · `/activate` |
| Alerjen | `GET/POST /api/admin/allergens` · `PUT /{id}` (yönetmelikte yalnızca `aliases`) · `deactivate`/`activate` (yönetmelikte yok) |
| Kategori | `GET/POST /api/admin/categories` · `PUT /{id}` · `deactivate`/`activate` |
| Denetim | `GET /api/admin/audit-logs?entity_type=&q=&from=&to=` (son 100 kayıt, `before`/`after` dahil) |

`openapi.json` repoda tutulur; CI'da koddan üretilenle karşılaştırılır. SDD §5 bu tabloyla ve `openapi.json` ile birebir aynı kalır.

## 8. Ekranlar

Çizimler taslaktır; ayrıntı ve çelişkide SDD'deki metin şartnamesi geçerlidir. Her şeklin altına "Örnek veriler gösterim amaçlıdır, demo veri Ek A'dadır" notu konur.

| No | Ekran | Dosya (repoda `docs/wireframes/`) | Öncelik |
|---|---|---|---|
| W1 | Müşteri: Karşılama / alerjen seçimi | `W1_karsilama.jpeg` (`w1_1`) | Zorunlu |
| W2 | Müşteri: Menü | `W2_menu.jpeg` (`w2_840ebc`) | Zorunlu |
| W3 | Admin: Giriş | `W3_giris.jpeg` (`w3`) | Zorunlu |
| W4 | Admin: Yemek listesi (a) ve formu (b, c) | `W4_yemek.jpeg` (`w4_1`) | Zorunlu |
| W5 | Admin: Malzeme listesi ve formu | `W5_malzeme.jpeg` (`w5_b112dd`) | Zorunlu |
| W6 | Admin: Alerjen yönetimi | `W6_alerjen.jpeg` (`w6_1`) | Zorunlu |
| W7 | Admin: Kategori yönetimi | `W7_kategori.jpeg` (`w7_1`) | Zorunlu |
| W8 | Admin: Değişiklik geçmişi | `W8_gecmis.jpeg` (`w8_8681b5`) | **İsteğe bağlı** (kayıt yazımı zorunlu) |

**Wireframe v2 (2026-11-21):** Çizimler `seed/demo.json` ve `reference.json`'dan üretilen veriyle, bu dosyadaki API ve iş kurallarına göre yeniden çizildi (`W1_karsilama_v2.png` … `W8_gecmis_v2.png`, `docs/wireframes/`). Başlıca farklar: W1 alerjen etiketi "ad + ilk 4 eş anlamlı" ve id sırası; W2 yalnızca demo yemekleri, Tükendi/boş sonuç ayrı durumlar; W3'e hız sınırı (429) durumu; W4 kategoriler demo'daki 3 kategori, Stok ve Durum ayrı; W5 matrisi 14 alerjen; W6 resmî ad alanı; W7 demo sayıları; W8 işlem türleri `action` enum'una uygun ve `affected_meal_ids`. Eski v1 dosyaları referans olarak kalır.

**Ekran kuralları (özet):** Menüde durum çubuğu her zaman görünür ("Filtre aktif: … · Eser miktar: gizli/gösteriliyor" ya da "Filtre yok, tüm menü gösteriliyor"). Boş sonuçta "Filtreyi değiştir" düğmesi. Menüde sepet, sipariş, arama ve garson çağırma yoktur. Admin kabuğu: Yemekler, Malzemeler, Kategoriler, Alerjenler, Geçmiş, Çıkış. "Şifremi unuttum" ve kayıt yoktur. Giriş hız sınırında (429) önerilen mesaj: "Çok fazla deneme. Lütfen biraz sonra tekrar deneyin." (SRS'e eklenecek). Yemek formunda malzeme seçimi aramalı çoklu seçimdir, alerjen önizlemesi salt okunurdur ve `preview-allergens` uç noktasından gelir (tarayıcı hesaplamaz).

## 9. Güvenlik ve yapılandırma

| Konu | Karar |
|---|---|
| Oturum | JWT (HS256), **HttpOnly** çerez, `SameSite=Strict`, `Secure` (yapılandırmayla), **sabit 4 saat**, yenileme yok, çıkışta çerez silinir |
| Şifre | bcrypt (`bcrypt` kütüphanesi doğrudan, `passlib` kullanılmaz); en az 12 karakter |
| CSRF | `SameSite=Strict` + yazma isteklerinde `Origin` kontrolü + yalnızca `application/json` |
| Giriş | Hız sınırı (`slowapi`, yalnızca giriş uç noktasında sıkı), artan gecikme, **hesap kilidi yok**, tek hata mesajı: "E-posta veya şifre hatalı." |
| Başlıklar | CSP (`default-src 'self'`; `img-src 'self' https: data:`; `script-src 'self'`; `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, API'de `Cache-Control: no-store` |
| İstemci kodu | Satır içi JS ve `onclick=` yok, `innerHTML` yok (`textContent`), CDN yok (font/CSS/JS yerelden), ham SQL yok (yalnızca ORM) |
| Veri sızıntısı | Pydantic yanıt şemaları yalnızca gereken alanları döner, pasif kayıtlar müşteriye hiç gitmez |
| Loglar | Şifre, token, çerez, istek gövdesi ve alerjen seçimi **asla** loglanmaz; başarısız girişler loglanır |
| Admin sayfaları | HTML sayfalar herkese açıktır (sır içermez), koruma API'dedir; sayfa `auth/me` 401 alırsa giriş sayfasına yönlenir |
| Docker | Veritabanı portu bilgisayara açılmaz (yalnızca iç ağ), `.env` repoda yoktur (`.env.example` vardır) |
| HTTPS | Demo HTTP üzerinde çalışır (BS-6). Canlıda HTTPS zorunludur, `COOKIE_SECURE=true` |

| Ortam değişkeni | Açıklama |
|---|---|
| `APP_ENV` | `development` / `production`; `production`'da demo seed reddedilir |
| `SECRET_KEY` | En az 32 bayt rastgele; boş/zayıfsa uygulama **açılmaz** |
| `DATABASE_URL` | `postgresql+psycopg://...` |
| `ADMIN_EMAIL`, `ADMIN_PASSWORD` | Seed admin hesabı; şifre ≥ 12 karakter, yoksa seed başlamaz |
| `COOKIE_SECURE` | Localde `false` (HTTP), canlıda `true` |
| `ALLOWED_ORIGINS` | Origin kontrolü için izinli adresler (telefonla yerel IP testinde IP eklenir) |
| `ENABLE_DOCS` | `/docs` (Swagger) yalnızca geliştirmede `true` |
| `SESSION_HOURS` | Varsayılan `4` |

## 10. Teknoloji ve sürümler

Mimari: **istemci-sunucu, katmanlı monolit.** Ön yüz (HTML/CSS/JS, yalnızca Fetch API) FastAPI tarafından aynı adresten sunulur (CORS yok, çerez güvenliği kolay, QR için tek adres). MVC'nin API tabanlı uyarlamasıdır: Model (SQLAlchemy), View (istemcide çalışan HTML/JS), Controller (FastAPI router'ları) ve ek olarak **servis katmanı** (filtre, normalizasyon, alerjen türetme, veri bütünlüğü kuralları). Uç noktalar **senkron** `def` yazılır (FastAPI thread havuzunda çalıştırır); veri hacmi küçüktür.

**Gerçekten kullanılan tasarım desenleri:** katmanlı mimari, bağımlılık enjeksiyonu (`Depends`), DTO/şema (Pydantic). Kullanılmayanlar (ayrı Repository katmanı, durum makinesi) sunumda anlatılmaz.

| Bileşen | Sürüm | Kaynak |
|---|---|---|
| Python | 3.14.3 | Ceylin'in makinesinde doğrulandı; tablo ayrıca 3.14.6'da temiz ortamda doğrulandı; ekip genelinde Docker ile eşitlenir |
| fastapi | 0.163.2 | Kurulum çıktısı |
| uvicorn | 0.54.0 | Kurulum çıktısı |
| sqlalchemy | **2.0.58** (2.1.x seçilmedi) | Kurulum çıktısı |
| alembic | 1.20.1 | Kurulum çıktısı |
| psycopg[binary] (v3) | 3.3.9 | Kurulum çıktısı |
| bcrypt | 5.0.0 | Kurulum çıktısı |
| PyJWT | 2.15.1 | Kurulum çıktısı |
| pydantic-settings | 2.16.3 | Kurulum çıktısı |
| pytest / httpx | 9.2.0 / 0.28.1 | Kurulum çıktısı |
| pydantic | 2.14.4 | PyPI (2026-11-21); Python 3.14.6'da kuruldu, `pip check` temiz |
| starlette | 1.10.0 | PyPI (2026-11-21), FastAPI ile gelir; Python 3.14.6'da kuruldu, `pip check` temiz |
| slowapi / ruff / pip-audit | 0.1.10 / 0.17.6 / 2.10.1 | PyPI (2026-11-21); Python 3.14.6'da kuruldu, `pip-audit` bilinen açık bulmadı |
| PostgreSQL | 16 (Docker `postgres:16`) | Karar |

`requirements.txt` sürümleri sabittir (`paket==sürüm`); SDD sürüm tablosu bu dosyayla **birebir aynı** olmalıdır. Not: fastapi 0.163.2 kendi bağımlılıkları arasında `opentelemetry-api` getirir, bu beklenen bir geçişli bağımlılıktır. Python 3.14 için eski paket sürümleri kurulamayabilir (hazır paket yoksa derleme hatası verir); örnek `requirements.txt` kopyalamayın, yukarıdaki sürümleri kullanın. 2026-11-21: tablodaki tüm sürümler temiz sanal ortamda Python 3.14.6 ile birlikte kuruldu; `pip check` hatasız, `pip-audit` temiz, FastAPI + slowapi (429) + bcrypt + PyJWT + SQLAlchemy duman testi geçti. Tek not: `fastapi.testclient`, httpx 0.28.1 ile bir kullanımdan kaldırma uyarısı basar (hata değildir).

## 11. Seed ve demo verisi

| Seed | Dosya | İçerik | Ne zaman |
|---|---|---|---|
| **Referans** (zorunlu) | `seed/reference.json` | 14 yönetmelik alerjeni + eş anlamlıları, admin hesabı (`admin@safemenu.tr`, şifre `ADMIN_PASSWORD`'den) | Her ortamda, kurulumda |
| **Demo** (isteğe bağlı) | `seed/demo.json` | 3 kategori, 31 malzeme, 19 yemek ("Dana Biftek & Pilav" tükendi) | Yalnızca geliştirme/demo; `APP_ENV=production` iken reddedilir |

- Seed **idempotent**tir (iki kez çalışınca veri çoğalmaz). Komutlar (taslak): `python -m app.seed reference`, `python -m app.seed demo`; admin şifresi için `python -m app.cli set-admin-password`.
- Sıra: veritabanı hazır → `alembic upgrade head` → referans seed → uygulama. Docker healthcheck vardır.
- **Ek A** (alerjen listesi, demo veri, beklenen sonuçlar) `scripts/reference_filter.py` ile seed dosyalarından üretilir, elle yazılmaz. `--check` CI'da çalışır.
- Testler **seed'den bağımsız** kendi küçük verisiyle çalışır (boş sonuç testi dahil, çünkü demo veriyle boş sonuç üretilemez).
- Seed'den gelen kayıtların denetim kaydı `source = seed` olur.

## 12. Test stratejisi

| Tür | Araç | Kapsam | Sprint |
|---|---|---|---|
| Birim | pytest | Normalizasyon, alerjen türetme, `contains`/`trace` önceliği, `evaluate` | 1-2 |
| API | pytest + TestClient, Postman | Uç noktalar, yetki, hata kodları (ayrı test veritabanı) | 2-3 |
| Filtre doğruluğu | pytest | `tests/expected/*.json` ile karşılaştırma (13 senaryo + 24 arama) | 2 |
| Güvenlik | pytest/Postman | Çerezsiz 401, SQLi/XSS metinleri, `javascript:` adresi, hız sınırı, `Origin` | 2-3 |
| Denetim | pytest | Her değişiklik tam 1 satır, geri alınan işlem iz bırakmaz | 2-3 |
| Entegrasyon / sistem | Elle + Postman | Frontend ↔ backend, admin veri girişi, sınır durumları | 3 |
| Kabul (UAT) | Gerçek telefonlar/tarayıcılar | Telefon matrisi, 2 sn performans (seed veri, yerel ağ, 20 istek, %95), regresyon, `pip-audit` | 4 |

- Her sprint sonunda **ayrı Test Raporu** yazılır (Sprint 1-4). Raporlar SDD'deki bu stratejiye atıf yapar.
- **Kimse kendi işini tek başına test etmez.** Ceylin'in işini Elif test eder. Elif'in işini Ceylin (kritik kurallar) veya Fatma (Postman ve ekranlar üzerinden) test eder. Fatma'nın işini Ceylin (güvenlik/XSS) ve Elif (işlevsel) test eder.
- Tarayıcı matrisinde yalnızca gerçekten denenenler yazılır; denenmeyen "test edilmedi" olarak raporlanır.
- Ekran görüntüsü kanıtı: UI ve kabul testlerinde zorunlu (`docs/evidence/TC-ID_tarih.png`, çerez/token görünmemeli).

## 13. Süreç ve kalite kontrolleri

- **Doküman önce, kod sonra:** bir kural/alan/uç nokta değişecekse önce bu dosya ve SDD güncellenir. SRS/SDD sonunda değişiklik günlüğü tutulur.
- **CI (GitHub Actions):** `ruff`, `pytest`, `pip-audit`, yasaklı kalıp taraması (`innerHTML`, `onclick=`, ham SQL kalıpları), `openapi.json` karşılaştırması, `python scripts/reference_filter.py --check`. `alembic check` ve sürüm tablosu karşılaştırması 4. haftada elle.
- **PR şablonu:** hangi FR/TC kapanıyor, sözleşmeye dokundu mu (dokunduysa SDD güncel mi), yeni paket var mı, test eklendi mi, arayüzse ekran görüntüsü, kural/tablo/uç nokta/akış değiştiyse ilgili diyagram (kaynak + PNG) güncel mi.
- **Diyagram bakımı:** düzenlenebilir tek kaynak repodaki `docs/diagrams/kaynak/` dosyalarıdır (`.mmd`, `.dot`); PNG bunlardan üretilir ve SRS/SDD'ye anlık görüntü olarak gömülür. Çizim metinle çelişirse metin geçerlidir. Kural/tablo/uç nokta/akış değişirse aynı PR'da metin, diyagram kaynağı ve PNG birlikte güncellenir, belgedeki görsel değiştirilir. Bağlı bölümler: D1 SRS §6.1; D2 SDD §3.1; D3 §4.2, 4.5, 5.2; D4 §5.3, 7.2; D5 §10.1; D6 §2.1-2.2; D7 §6.1-6.2. Hafta 4'te her diyagram bağlı bölümle ve kodla (`openapi.json`, modeller) tek tek karşılaştırılır.
- **Modül sahibi:** her modülün bir sahibi ve bir inceleyeni vardır. "Yapay zekâ yazdı" sunumda cevap sayılmaz; sahibi kodu açıklayabilmelidir.
- **Yapay zekâ kullanımı:** Üçünde Claude Pro; Claude Code (Claude Desktop "Code" sekmesi) ve sohbet. Repo kökündeki `CLAUDE.md` otomatik yüklenir. Her istem tek modül; yeni paket eklemek için Ceylin'in onayı gerekir; sözleşme dışı uç nokta/alan eklenmez; `ANTHROPIC_API_KEY` ortam değişkeni **tanımlanmaz** (API ücreti çıkar); `.env`, şifre ve gerçek veri hiçbir sohbete yapıştırılmaz. Kullanım limiti Claude ve Claude Code arasında ortaktır, istemler küçük tutulur.
- **Gizli bilgi:** `.env` commit edilmez.

## 14. Takım, plan ve öncelik

| Kişi | Sorumluluk |
|---|---|
| **Ceylin** (Scrum, çekirdek backend) | Modeller + migration, referans dilim (kategori CRUD + denetim yardımcısı), giriş ve güvenlik katmanı, filtre servisi, yemek CRUD ve kurallar, **D2 (ER), D3 (Sequence: filtreleme), D8 (Sınıf)**, kod incelemeleri, SDD/SRS onayı ve v2 |
| **Elif** (altyapı, yönetim dilimi, kalite) | Docker/CI, seed + normalizasyon + bağımsız referans betik, malzeme ve alerjen API, `preview-allergens`, `audit-logs` API, Postman, `openapi.json` testi, **D1 (Use-Case), D4 (Sequence: giriş), D5 (Deployment)**, test raporları ve UAT koordinasyonu (test sorumlusu) |
| **Fatma** (frontend) | Müşteri ekranları (W1, W2), admin kabuğu ve giriş (W3), admin sayfaları (W4-W7), W8 (kalırsa), **D6 (Katman), D7 (Activity), D9 (Durum makinesi)**, mobil uyum |

**Sıra kuralı (geçici kod yok):** Arka uç işi birleşmeden o ekranın bağlanması başlamaz. Fatma her sprintte önce API'si hazır olan ekrandan başlar; bekleyeceği boşluklarda diyagram ve mobil uyum işini yapar. Elif'in yönetim API'leri gerçek girişle yazılır (sahte `get_current_admin` yalnızca Hafta 1'deki kategori diliminde vardır ve giriş PR'ında tek satırla kalkar). Tüm `fetch` çağrıları tek dosyada (`api.js`) toplanır; sabit JSON (Hafta 1) bu dosyada gerçek uç noktayla değiştirilir, ekran kodu değişmez.

| Hafta | Hedef | Kontrol noktası |
|---|---|---|
| **0** | Dokümanlar, wireframe'ler (hazır, v2), API sözleşmesi dondu (1 Aralık 2026), D1-D7, repo kurulumu, üçlü çapraz okuma | Sözleşme donduruldu |
| **1** | Modeller/migration, Docker/CI, seed + normalizasyon, kategori referans dilimi, müşteri ekranları (sabit JSON ile) | 3 bilgisayarda aynı komutla aynı veri. **Sprint 1 Test Raporu** |
| **2** | Giriş/güvenlik (önce), filtre servisi, malzeme+alerjen API, referans betik; W7, admin kabuğu + W3, müşteri ekranları gerçek API'de; D3, D4, D9 | Filtre ve giriş çalışıyor, A.3 testleri geçiyor. **Sprint 2 Test Raporu** |
| **3** | Yemek CRUD ve kurallar (önce), `preview-allergens`, `audit-logs`, W5, W6, W4 (en son), `openapi.json` testi, Postman; D8 | Admin menüyü uçtan uca yönetiyor. **Sprint 3 Test Raporu** |
| **4** | UAT, W8 (kalırsa), mobil uyum, diyagramların kodla son karşılaştırması, SDD/SRS v2 | Her FR'nin kapanmış testi var. **Sprint 4 Test Raporu** |

Ayrıntılı iş listesi (branch, sahibi, inceleyen, test eden, sıra): `docs/SafeMenu_Sprint_Plani`.

**Kesme sırası (geride kalırsak):** 1) W8 ekranı (API ve kayıt yazımı kalır), 2) Postman koleksiyonu (testler pytest'te kalır). Kesilmeyenler: filtre, güvenlik, yönetim paneli, veri bütünlüğü kuralları, denetim kaydı yazımı, testler.

## 15. Doküman seti ve repo yapısı

**Teslim:** SRS ve SDD (Word ve `.md`, aynı içerikten), 4 Test Raporu (Word). **Repoda:** `CLAUDE.md`, `README.md`, `openapi.json`, Postman koleksiyonu.

```
CLAUDE.md  README.md  openapi.json  requirements.txt  docker-compose.yml  .env.example
app/        models/ schemas/ routers/ services/ core/ static/
alembic/    migration'lar
seed/       reference.json  demo.json
scripts/    reference_filter.py
tests/      expected/ ...
docs/       KARARLAR.md  SRS.md  SDD.md  ek_a1..a3  wireframes/  evidence/
.github/    workflows/  pull_request_template.md
```

## 16. Bilinen sınırlamalar (SDD'ye yazılacak)

| Kod | Sınırlama |
|---|---|
| BS-1 | Veri doğruluğu işletmenin girdiği bilgiye bağlıdır; sistem alerjen verisini doğrulamaz. |
| BS-2 | Mutfak ortamından çapraz bulaşma (ortak ekipman vb.) modellenmez; eser miktar yalnızca malzeme etiket bilgisinden gelir. |
| BS-3 | Menüde hiçbir malzemede kullanılmayan bir alerjen seçilirse tüm menü "Güvenli" görünür (S11). |
| BS-4 | Tek admin vardır; eşzamanlı düzenlemede son yazan kazanır. |
| BS-5 | JWT süresi dolmadan iptal edilemez (çıkışta çerez silinir). |
| BS-6 | Demo HTTP üzerinde çalışır; canlıda HTTPS zorunludur. |
| BS-7 | Harici fotoğraf barındıran site müşterinin IP adresini görebilir. |
| BS-8 | Veritabanı yöneticisi (superuser) denetim kaydını değiştirebilir; uygulama düzeyinde değiştirilemez. |
| BS-9 | Menü verisi sayfa yenilenene kadar eski kalabilir (BR-15). |
| BS-10 | Demo veriyle "boş sonuç" üretilemez; test verisiyle denenir. |
| BS-11 | Admin şifresi arayüzden değiştirilemez (komut satırı aracı). |
| BS-12 | Sayfalama yoktur (tek restoran ölçeği). |
| BS-13 | Wireframe'ler taslaktır; v2 sürümleri (2026-11-21) seed verisi ve API ile uyumlu hâle getirilmiştir, çelişkide metin geçerlidir. |
| BS-14 | Yeni ek alerjen eklendiğinde mevcut malzemeler o alerjen için "yok" sayılır ve yemekler "Güvenli" görünebilir; sistem yalnızca uyarı gösterir (BR-17), malzemeleri gözden geçirmek işletmenin sorumluluğundadır. |

## 17. Açık maddeler

| Kod | Madde | Sorumlu |
|---|---|---|
| AM-1 | Ceylin'in makinesinde `pip freeze` çıktısıyla sürüm tablosunu kesinleştirme, `smoke_test.py` çıktısı (tablo 3.14.6'da temiz ortamda doğrulandı) | Ceylin |
| AM-2 | 14 alerjenin 5-12. maddelerinin yönetmelik metnindeki ifadesi ve madde atfı (Resmî Gazete) | Ceylin |
| AM-3 | Teslim tarihi, öğretim üyesi unvanı | Ceylin |
| AM-4 | Hocanın yapay zekâ kullanımı biçim isteği (yoksa kısa varsayılan bölüm) | Ceylin |
| AM-5 | D1-D9 diyagramları: Ceylin D2, D3, D8; Elif D1, D4, D5; Fatma D6, D7, D9. D1-D7 25 Kasım 2026'da çizildi ve yerleştirildi; kalan: D9 (Hafta 2), D8 (Hafta 3) | Ceylin, Elif, Fatma |
| AM-6 | Sorumluluk metninin hukuki uygunluğu (hoca/ilgili kişi görüşü) | Ekip |
| AM-7 | Yemek sırası kararının (ekleme sırası) onayı | Ceylin |

## 18. Değişiklik günlüğü

| Tarih | Sürüm | Değişiklik |
|---|---|---|
| 2026-11-21 | v0.1 | İlk sürüm. Önceki sohbet kararlarından derlendi. Ek kararlar: yemek sırası "ada göre" yerine "ekleme sırası"; `GET /api/meals` yanıtında `is_safe = null`; `Allergens.official_name` eklendi; 14 alerjenin 1-4, 13, 14. maddeleri Bakanlık sayfasında doğrulandı. |
| 2026-11-21 | v0.2 | Çelişki sırasına KARARLAR eklendi. BR-17 ve BS-14 (ek alerjen uyarısı) eklendi; BS-13 güncellendi. D8 (sınıf) ve D9 (durum makinesi) eklendi, diyagram sorumluları ve haftalara dağılımı netleşti (D1-D9); `audit-logs` API Elif'e taşındı. NFR önekleri SRS ile birleştirildi. Wireframe v2 notu ve W3 429 mesajı eklendi. Sürüm tablosu Python 3.14.6'da doğrulandı. |
| 2026-11-25 | v0.3 | BR-11 düzeltildi: arama terimi isteğiyle sunucuya iletilir ama saklanmaz ve loglanmaz. D1-D7 diyagramları çizildi (`docs/diagrams/`). Diyagram bakımı kuralı ve PR şablonuna diyagram maddesi eklendi (§13). AM-5 güncellendi. |
| 2026-12-01 | v0.4 | Üç takım üyesi §5 (iş kuralları) ve §7 (API sözleşmesi) için onay verdi: §5 onaylandı, §7 donduruldu. §14 (takım ve plan) ve SRS §7.1 (sorumluluk) ekip görüşmesi için açık bırakıldı. |
| 2026-12-01 | v0.5 | §14 yeniden düzenlendi: yük dengelendi (`preview-allergens` Elif'e, W7 ve admin kabuğu Sprint 2'ye, D8 Sprint 3'e), "arka uç önce, ekran sonra" sıra kuralı eklendi, kesme sırasına Postman eklendi. §12 test eden kuralı Fatma'yı kapsayacak şekilde genişledi. SRS §7.1 buna göre güncellenecek. |
