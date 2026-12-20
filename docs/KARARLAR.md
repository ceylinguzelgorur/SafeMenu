# SafeMenu: Karar Özeti (KARARLAR.md)

**Sürüm:** v0.12 (§8: görünüm kararı Fatma'nın, demo fotoğrafları dahil; v0.11: §5 BR-11 ve §8: "Kapsanmıyor" teriminin silinmesi, rozet metni, boş kategori mesajı, kartta açıklama; görünüm serbest; §9 ön yüz önbelleği; W8 zorunlu; v0.10: §8 müşteri ekranları bilgisayarda tam genişlik, "Alerjim YOK" menüsünden alerjen seçimine dönüş; v0.9: §7.4 denetim kaydı hatalı tarih `rule` adı; v0.8: §7.1 isteğe bağlı boş metin `null`; v0.7: §8 ekran genişlikleri; v0.6: §7 API sözleşmesine ayrıntı kuralları, §7.1-7.5; §4 fiziksel adlar, §8 wireframe v2, §9 port, §14 Hafta 1 değişiklikleri) · **Tarih:** 2026-12-20 · **Ders:** Yazılım Tasarım ve Mimarisi · **Takım:** Trix (Ceylin, Fatma, Elif)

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
| Denetim kaydı (değişiklik geçmişi) ve ekranı (W8) | Çok kullanıcılı admin, rol yönetimi |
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

- **Fiziksel adlar:** Veritabanındaki tablo adları küçük harf ve alt çizgilidir (`meal_ingredients`, `audit_logs`); bu belgedeki `Meal_Ingredients` yazımı kavramsaldır. Belirtilmemiş uzunluklar: `password_hash` VARCHAR(255), `entity_name` VARCHAR(100), her `normalized_name` kendi `name` alanıyla aynı uzunlukta. `aliases` `NULL` olamaz, varsayılanı boş dizi (`{}`); boş dizi geçerlidir. E-postanın küçük harf olması ve `image_url`'in `https://` ile başlaması veritabanı `CHECK`'i değil, şema ve servis kuralıdır; veritabanı `CHECK`'leri yalnızca `price ≥ 0` ve `sort_order ≥ 0`.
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
| **BR-11** | Aramada tanımlı olmayan terim: "Bu alerjen sistemde tanımlı değildir. Lütfen personele danışın." Terim **yalnızca tarayıcıda** "Kapsanmıyor" listesinde tutulur, menüde sarı uyarı olarak kalır. Terim arama isteğiyle (`POST /api/allergens/search`) sunucuya iletilir, ancak sunucuda **saklanmaz ve loglanmaz**. **(v0.11)** Müşteri terimi W1'de silebilir; "Alerjim YOK" listeyi silmez, uyarı filtresiz menüde de kalır. Listede terim varken menüdeki rozetin metni değişir (§8). |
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

**Hata biçimi (hepsi):** `{ "code": "...", "message": "..." }`, 409 için ek olarak `reason` ve `details` (etkilenen kayıtlar), 422 için ek olarak `fields` (§7.2). 422 yanıtı ve loglar istek gövdesini **içermez**.

| HTTP | `code` | Anlamı |
|---|---|---|
| 401 | `UNAUTHENTICATED` | Oturum yok / süresi dolmuş |
| 403 | `FORBIDDEN_ORIGIN` | Yazma isteğinde `Origin` geçersiz |
| 404 | `NOT_FOUND` | Kayıt ya da adres yok |
| 405 | `METHOD_NOT_ALLOWED` | Yanlış HTTP yöntemi |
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

### 7.1. Ortak kurallar (ayrıntı, 2 Aralık 2026)

Bu bölüm dondurulmuş sözleşmeyi yeni uç nokta eklemeden netleştirir. Gösterim: `alan?` = değer `null` olabilir.

| Konu | Kural |
|---|---|
| Biçim | İstek ve yanıt `application/json`, UTF-8, alan adları `snake_case`. Şemada olmayan alan gönderilirse 422 (`extra_forbidden`). Metinler kırpılır (baş ve son boşluk atılır). İsteğe bağlı metin alanları (`description`, `image_url`, `official_name`) kırpıldıktan sonra boş kalırsa `null` sayılır: `null` saklanır, yanıtta ve denetim kaydında `null` görünür. Zorunlu alanlarda (adlar) boş metin 422'dir (`string_too_short`). |
| Türler | Kimlikler tamsayı. `price` yanıtta her zaman iki ondalıklı **metin** (`"250.00"`); istekte metin ya da sayı kabul edilir, en çok 2 ondalık, 0 ile 99999999.99 arası. Zaman damgası ISO 8601 UTC (`2026-11-21T14:40:00Z`). |
| Başarı kodları | `GET`, `PUT`, `PATCH`, `activate`, `deactivate`, arama, filtre, `preview-allergens`, `login` → **200**. Yeni kayıt oluşturan `POST` → **201** ve oluşan nesne. `logout` → **204** (gövde yok). |
| Değiştiren uç noktalar | `PUT`, `PATCH`, `activate`, `deactivate` güncel nesneyi döner. Değişiklik yoksa (aynı değerler, zaten aktif/pasif) 200 döner ve denetim kaydı **yazılmaz**. `activate` ve `deactivate` gövdesiz çağrılır. |
| Listeler | Sayfalamasız düz dizi (BS-12). Admin listeleri pasif kayıtları da içerir. Sıra: yemek ve kategori `sort_order` (yemekte kategorinin), sonra `id`; diğerleri `id`. |
| Alan sınırları | Ad: kategori ve alerjen 60, malzeme 80, yemek 100 karakter. `description` ≤ 500. `image_url` ≤ 500 ve `https://` ile başlar (boş metin `null` sayılır, Biçim satırı). `official_name` ≤ 300. `aliases` en çok 30 öğe, öğe ≤ 40 karakter, normalize edilince tekrar yok. `sort_order` 0 ile 9999 arası. Filtrede `allergen_ids` 1 ile 50 öğe; tekrar eden kimlikler sessizce tekilleştirilir, sonra sayı denetlenir (boşsa `too_short`, 50'yi aşarsa `too_long`). |
| Origin | `/api/auth/*` (giriş ve çıkış dahil; giriş çerez okumasa da çerez oluşturduğu için login CSRF'e karşı) ve `/api/admin/*` uç noktalarında `POST`, `PUT`, `PATCH` için `Origin` başlığı zorunludur ve `ALLOWED_ORIGINS` içinde olmalıdır; yoksa ya da geçersizse 403 `FORBIDDEN_ORIGIN`. Çerez kullanmayan herkese açık `POST`'lar (arama, filtre) bu kontrolden muaftır. Postman'de `Origin` başlığı elle eklenir. |
| Başlıklar | Tüm `/api/*` yanıtları `Cache-Control: no-store` taşır. 429 yanıtı `Retry-After` (saniye) taşır. |
| Eşzamanlılık | Son yazan kazanır (BS-4). Sürüm numarası ya da ETag yoktur. |
| Bilinmeyen adres | Olmayan adres 404 `NOT_FOUND`, yanlış yöntem 405 `METHOD_NOT_ALLOWED`; ikisi de hata biçimindedir. |

### 7.2. Hata ayrıntıları

**409 yanıtı** `code = CONFLICT` taşır; nedeni `reason` söyler ve `details` her zaman bir dizidir. `details` öğeleri aynı biçimdedir: `{entity_type, id, name, is_active}`.

| `reason` | Ne zaman | `details` |
|---|---|---|
| `NAME_EXISTS` | Aynı normalize adlı kayıt var (pasif dahil) | Var olan kayıt. `is_active = false` ise arayüz "Pasif kayıt var, geri açılsın mı?" sorar; evetse `activate` çağrılır |
| `IN_USE` | Pasife alma engeli (BR-6) | Engelleyen aktif kayıtlar (yemekler, malzemeler) |
| `INACTIVE_DEPENDENCY` | Aktifleştirme engeli (BR-7) | Aktifleşmeyi engelleyen pasif kayıtlar |
| `REGULATED` | Yönetmelik alerjeni pasife alınamaz, adı ve resmî adı değiştirilemez | `[]` |

```json
409 Conflict
{ "code": "CONFLICT", "reason": "IN_USE",
  "message": "Bu malzeme 1 aktif yemekte kullanılıyor.",
  "details": [ { "entity_type": "meal", "id": 2, "name": "Fırın Somon", "is_active": true } ] }
```

**422 yanıtı** istekte gönderilen değeri **asla** geri yansıtmaz. FastAPI'nin varsayılan 422 yanıtı (`detail`, `input`) kapatılır; özel yakalayıcı (`RequestValidationError`) yalnızca hatanın alanını ve türünü okur.

```json
422 Unprocessable Entity
{ "code": "VALIDATION_ERROR", "message": "Girilen bilgiler geçersiz.",
  "fields": [ { "field": "price", "rule": "greater_than_equal" } ] }
```

`field` alanın adıdır (iç içe alanlar `allergens[0].allergen_id` biçiminde). `rule` değeri kapalı bir kümeden gelir: (1) şema doğrulamasında Pydantic'in kendi hata türü adı olduğu gibi kullanılır (`missing`, `string_too_long`, `greater_than_equal`, `too_long`, `extra_forbidden` gibi); (2) servis katmanındaki iş kuralı ihlallerinde kural kodudur (`BR-4`, `BR-5`). Kural koduyla anlatılamayan üç servis hatası ayrı kodla gelir: `unknown_reference` (kayıt yok), `duplicate` (yalnızca admin gövdelerinde, örneğin bir malzemede aynı alerjenin farklı risk seviyesiyle iki kez gönderilmesi; filtrede tekrar eden `allergen_ids` hata değil, sessizce tekilleştirilir), `invalid_range`. **Liste kapalıdır:** `rule` yalnızca Pydantic hata türü adlarını, `BR-4`, `BR-5` kodlarını ve bu üç adı alabilir. Başka ad uydurulmaz; yeni bir değer gerekirse önce bu dokümana yazılır. Arayüz `rule` değerini Türkçe mesaja çevirir; tanımadığı değerde alan adıyla genel mesaj gösterir.

### 7.3. Nesneler

| Nesne | Alanlar |
|---|---|
| Müşteri yemeği | Değişmedi (§7, Herkese açık ve Giriş tabloları). |
| Admin yemeği | `{id, name, description?, price, image_url?, category: {id, name}, ingredients: [{id, name}], is_available, is_active}` |
| Admin malzeme | `{id, name, no_allergen_declared, is_active, allergens: [{allergen_id, name, risk_level}], active_meal_count}` (`allergens` `allergen_id` sırasında; `active_meal_count` malzemenin kullanıldığı aktif yemek sayısı) |
| Admin alerjen | `{id, name, official_name?, aliases[], is_regulated, is_active}` |
| Admin kategori | `{id, name, sort_order, is_active, active_meal_count}` (`active_meal_count` aktif yemek sayısı) |
| Denetim kaydı | `{id, created_at, source, admin_email?, action, entity_type, entity_id, entity_name, before?, after?, affected_meal_ids?}` (`admin_email` seed ve CLI kayıtlarında `null`) |

**Denetim `before` / `after` içeriği** varlığın saklanan alanlarıdır; `create` için `before = null`. Şifre, token ve hesaplanmış alan yoktur.

| `entity_type` | Anlık görüntü alanları |
|---|---|
| `meal` | `name, description, price, image_url, category_id, ingredient_ids, is_available, is_active` |
| `ingredient` | `name, no_allergen_declared, is_active, allergens: [{allergen_id, risk_level}]` |
| `allergen` | `name, official_name, aliases, is_active` |
| `category` | `name, sort_order, is_active` |

`action` eşlemesi: `POST` oluşturma → `create`, `PUT` → `update`, `deactivate`, `activate`, `PATCH availability` → `availability`.

### 7.4. Uç nokta ayrıntıları

**Herkese açık** (çerezsiz):

| Uç nokta | İstek | Başarı | Hatalar |
|---|---|---|---|
| `GET /api/allergens` | - | 200 `[{id, name, aliases[]}]`, `id` sırası | - |
| `POST /api/allergens/search` | `{query}` kırpılmış 2 ile 60 karakter | 200 `{matches: [{id, name}]}`, `id` sırası | 422 |
| `GET /api/categories` | - | 200 `[{id, name, sort_order}]` | - |
| `GET /api/meals` | - | 200 `{generated_at, meals[]}`. Tükendi yemekler dahil, `is_safe = null`, `trace_allergens = []` | - |
| `POST /api/meals/filter` | `{allergen_ids, hide_trace}`, ikisi de zorunlu | 200 `{generated_at, meals[]}`. `is_safe` mantıksal değerdir: stokta ve eser yoksa `true`, tükendi yemekte `false` (BR-8). `trace_allergens` yalnızca seçilen alerjenleri taşır (BR-9) | 422. Bilinmeyen ya da pasif alerjen kimliği `allergen_ids` için `unknown_reference` döner; sessizce yok sayılmaz, çünkü kullanıcı filtrelendiğini sanır. Arayüz "Alerjen listesi güncellendi, lütfen yeniden seçin" der |
| `GET /health` | - | 200 `{ok: true}` | Veritabanına ulaşılamazsa 503 `{ok: false}` (hata biçimi dışı) |

**Giriş:**

| Uç nokta | İstek | Başarı | Hatalar |
|---|---|---|---|
| `POST /api/auth/login` | `{email, password}`, ikisi de dolu metin | 200 `{email}` ve çerez `safemenu_session` (`HttpOnly`, `SameSite=Strict`, `Path=/`, `Max-Age=14400`) | 401 `UNAUTHENTICATED` "E-posta veya şifre hatalı." (biçimsiz e-posta dahil her kimlik bilgisi sorunu), 422 (alan eksik ya da boş), 429, 403 |
| `POST /api/auth/logout` | - | 204, çerez silinir (oturum yoksa da 204) | 403 |
| `GET /api/auth/me` | - | 200 `{email}` | 401 |

**Yönetim: yemek** (`/api/admin/meals`):

| Uç nokta | İstek | Başarı | Hatalar |
|---|---|---|---|
| `GET /api/admin/meals?q=&status=` | `q` adda alt metin arar (normalize edilir, boş = hepsi). `status` = `all` (varsayılan), `active` ya da `inactive` | 200 `[admin yemeği]` | 401, 422 |
| `POST /api/admin/meals` | `{name, description?, price, image_url?, category_id, ingredient_ids}` (`ingredient_ids` en az 1 öğe, tekrarsız) | 201 admin yemeği (`is_available = true`, `is_active = true`) | 401, 403, 422, 409 `NAME_EXISTS` |
| `PUT /api/admin/meals/{id}` | Oluşturmayla aynı gövde (`is_available` bu yoldan değişmez) | 200 | 401, 403, 404, 422, 409 `NAME_EXISTS` |
| `POST /api/admin/meals/{id}/deactivate` | - | 200 | 401, 403, 404 |
| `POST /api/admin/meals/{id}/activate` | - | 200 | 401, 403, 404, 409 `INACTIVE_DEPENDENCY` (kategori ya da malzeme pasif, BR-7) |
| `PATCH /api/admin/meals/{id}/availability` | `{is_available}` | 200 admin yemeği | 401, 403, 404, 422 |
| `POST /api/admin/meals/preview-allergens` | `{ingredient_ids}` (boş dizi olabilir) | 200 `{contains: [{id, name}], trace: [{id, name}]}`, alerjen `id` sırası; aynı alerjen ikisinde de varsa yalnızca `contains` (BR-2) | 401, 403, 422 (`unknown_reference`) |

Yemek kaydederken kategori ya da malzeme yoksa 422 `unknown_reference`. Yemek aktifse ya da yeni oluşturuluyorsa kategori ve malzemeler **aktif** olmalıdır; pasif olan varsa 409 `INACTIVE_DEPENDENCY` (`details` pasif kayıtlar). Pasif yemekte yalnızca var olmaları aranır. `ingredient_ids` boşsa 422 `BR-5`.

**Yönetim: malzeme** (`/api/admin/ingredients`):

| Uç nokta | İstek | Başarı | Hatalar |
|---|---|---|---|
| `GET` | - | 200 `[admin malzeme]` | 401 |
| `POST` | `{name, no_allergen_declared, allergens: [{allergen_id, risk_level}]}`; `risk_level` = `contains` ya da `trace` | 201 admin malzeme | 401, 403, 422, 409 `NAME_EXISTS` |
| `PUT /{id}` | Aynı gövde | 200 | 401, 403, 404, 422, 409 `NAME_EXISTS` |
| `POST /{id}/deactivate` | - | 200 | 401, 403, 404, 409 `IN_USE` (aktif yemekler) |
| `POST /{id}/activate` | - | 200 | 401, 403, 404, 409 `INACTIVE_DEPENDENCY` (pasif alerjenler) |

422 nedenleri (BR-4): alerjen listesi boş ve `no_allergen_declared = false` → `allergens` için `BR-4`; ikisi de dolu → `BR-4`; aynı alerjen iki kez → `duplicate`; var olmayan alerjen → 422 `unknown_reference`; pasif alerjen → 409 `INACTIVE_DEPENDENCY` (`details` pasif alerjenler). Alerjen satırları değişirse denetim kaydının `affected_meal_ids` alanı etkilenen aktif yemekleri taşır.

**Yönetim: alerjen** (`/api/admin/allergens`):

| Uç nokta | İstek | Başarı | Hatalar |
|---|---|---|---|
| `GET` | - | 200 `[admin alerjen]` | 401 |
| `POST` | `{name, official_name?, aliases}` | 201 (`is_regulated = false`) | 401, 403, 422, 409 `NAME_EXISTS` |
| `PUT /{id}` | `{name, official_name?, aliases}`. Yönetmelik alerjeninde yalnızca `aliases` değişebilir | 200 | 401, 403, 404, 422, 409 `NAME_EXISTS`, 409 `REGULATED` (ad ya da resmî ad farklı gönderildi) |
| `POST /{id}/deactivate` | - | 200 | 401, 403, 404, 409 `IN_USE` (aktif malzemeler), 409 `REGULATED` |
| `POST /{id}/activate` | - | 200 (yönetmelik alerjeni her zaman aktiftir, işlem etkisizdir) | 401, 403, 404 |

**Yönetim: kategori** (`/api/admin/categories`):

| Uç nokta | İstek | Başarı | Hatalar |
|---|---|---|---|
| `GET` | - | 200 `[admin kategori]` | 401 |
| `POST` | `{name, sort_order}` | 201 admin kategori | 401, 403, 422, 409 `NAME_EXISTS` |
| `PUT /{id}` | `{name, sort_order}` | 200 | 401, 403, 404, 422, 409 `NAME_EXISTS` |
| `POST /{id}/deactivate` | - | 200 | 401, 403, 404, 409 `IN_USE` (aktif yemekler) |
| `POST /{id}/activate` | - | 200 | 401, 403, 404 |

**Yönetim: denetim:**

| Uç nokta | İstek | Başarı | Hatalar |
|---|---|---|---|
| `GET /api/admin/audit-logs?entity_type=&q=&from=&to=` | Hepsi isteğe bağlı. `entity_type` = `meal`, `ingredient`, `allergen` ya da `category`. `q` varlık adında alt metin arar (normalize). `from` ve `to` `YYYY-MM-DD`, Europe/Istanbul takvim günü, uçlar dahil. Gün sınırı Postgres'te hesaplanır (`AT TIME ZONE 'Europe/Istanbul'`, SQLAlchemy `func.timezone`); Python `zoneinfo` ve `tzdata` kullanılmaz (Windows'ta ek paket ister) | 200 `[denetim kaydı]`, yeniden eskiye, en çok 100 kayıt | 401, 422 (hatalı tarihte Pydantic'in tarih hata adı, `date_` ile başlar, ör. `date_from_datetime_parsing`; `from` > `to` için `invalid_range`) |

### 7.5. `openapi.json`

`openapi.json` elle yazılmaz, FastAPI koddan üretir. Pydantic şemalarına (`app/schemas`) örnek değerler konur: Fatma'nın sabit JSON'u ve Postman bu örneklerden alınır. Her uç noktanın tanımında `responses=` ile 401, 403, 404, 409 ve 422 yazılır; böylece belge hata yanıtlarını da içerir. Kategori dilimi ilk birleştiğinde `openapi.json` ilk kez commit edilir; CI testi (Sprint 3) bu dosyayı koddan üretilenle karşılaştırır.

## 8. Ekranlar

Çizimler taslaktır; ayrıntı ve çelişkide SDD'deki metin şartnamesi geçerlidir. Her şeklin altına "Örnek veriler gösterim amaçlıdır, demo veri Ek A'dadır" notu konur.

| No | Ekran | Dosya (repoda `docs/wireframes/`) | Öncelik |
|---|---|---|---|
| W1 | Müşteri: Karşılama / alerjen seçimi | `W1_karsilama_v2.png` | Zorunlu |
| W2 | Müşteri: Menü | `W2_menu_v2.png` | Zorunlu |
| W3 | Admin: Giriş | `W3_giris_v2.png` | Zorunlu |
| W4 | Admin: Yemek listesi (a) ve formu (b, c) | `W4_yemek_v2.png` | Zorunlu |
| W5 | Admin: Malzeme listesi ve formu | `W5_malzeme_v2.png` | Zorunlu |
| W6 | Admin: Alerjen yönetimi | `W6_alerjen_v2.png` | Zorunlu |
| W7 | Admin: Kategori yönetimi | `W7_kategori_v2.png` | Zorunlu |
| W8 | Admin: Değişiklik geçmişi | `W8_gecmis_v2.png` | Zorunlu (v0.11) |

**Wireframe v2 (2026-11-21):** Çizimler `seed/demo.json` ve `reference.json`'dan üretilen veriyle, bu dosyadaki API ve iş kurallarına göre yeniden çizildi (`W1_karsilama_v2.png` … `W8_gecmis_v2.png`, `docs/wireframes/`). Başlıca farklar: W1 alerjen etiketi "ad + ilk 4 eş anlamlı" ve id sırası; W2 yalnızca demo yemekleri, Tükendi/boş sonuç ayrı durumlar; W3'e hız sınırı (429) durumu; W4 kategoriler demo'daki 3 kategori, Stok ve Durum ayrı; W5 matrisi 14 alerjen; W6 resmî ad alanı; W7 demo sayıları; W8 işlem türleri `action` enum'una uygun ve `affected_meal_ids`. Repoda yalnızca v2 dosyaları vardır.

**Ekran kuralları (özet):** Menüde durum çubuğu her zaman görünür ("Filtre aktif: … · Eser miktar: gizli/gösteriliyor" ya da "Filtre yok, tüm menü gösteriliyor"). Boş sonuçta "Filtreyi değiştir" düğmesi. Durum çubuğunda W1'e dönen bağlantı her iki yolda da görünür: filtreli menüde "Filtreyi değiştir", "Alerjim YOK" menüsünde "Alerjen seç" (v0.10). Menüde sepet, sipariş, arama ve garson çağırma yoktur. Admin kabuğu: Yemekler, Malzemeler, Kategoriler, Alerjenler, Geçmiş, Çıkış. "Şifremi unuttum" ve kayıt yoktur. Giriş hız sınırında (429) önerilen mesaj: "Çok fazla deneme. Lütfen biraz sonra tekrar deneyin." (SRS'e eklenecek). Yemek formunda malzeme seçimi aramalı çoklu seçimdir, alerjen önizlemesi salt okunurdur ve `preview-allergens` uç noktasından gelir (tarayıcı hesaplamaz).

**Menü ve "Kapsanmıyor" kuralları (v0.11):**

1. **Rozet metni:** "Kapsanmıyor" listesinde en az bir terim varken rozet "✓ Güvenli" yerine **"✓ Seçtiklerinize göre güvenli"** yazar. Yalnızca metin değişir: rozetin çizilip çizilmeyeceğine yine sunucudaki `is_safe` karar verir (BR-8), tarayıcı alerjen hesabı yapmaz ve terim filtre isteğine eklenmez.
2. **Uyarı metni (W2):** "Kapsanmıyor: çilek, kivi. Bu menü bu terimlere göre filtrelenmedi. Lütfen personele danışın."
3. **Terimi silme (W1):** Bulunamayan terimler W1'de, seçilen alerjen etiketlerinden farklı görünen "Kapsanmıyor: çilek ✕" gibi etiketler olarak listelenir ve ✕ ile silinir. "Filtreyi değiştir" ile dönünce de görünürler. Son terim silinince menüdeki uyarı kalkar, rozet metni "✓ Güvenli"ye döner.
4. **"Alerjim YOK":** Bu düğme yalnızca alerjen seçimini temizler, "Kapsanmıyor" listesini **silmez**. Listede terim varsa 2. maddedeki uyarı filtresiz menüde de görünür; rozet yine çizilmez. Böylece yalnızca tanımsız bir terimi olan müşteri (ör. sadece "kivi"; seçili alerjen olmadığı için filtreleyemez) tüm menüyü uyarısız görmez. Uyarıyı istemeyen müşteri "Alerjen seç" ile W1'e dönüp terimi ✕ ile siler.
5. **Boş kategori:** Seçili sekmede yemek yoksa mesaj yola göre değişir. Filtreli menüde: "Seçimlerinize uygun yemek bulunamadı." ve "Filtreyi değiştir" düğmesi. "Alerjim YOK" menüsünde: "Bu kategoride şu an yemek yok." ve düğme yok. "Tümü" sekmesi de boşsa: "Menüde şu an yemek yok."
6. **Yemek açıklaması:** Yemeğin `description` alanı doluysa kartta ad ile "İçerik: …" arasında gösterilir; `null` ise satır çizilmez. Alan API yanıtında zaten vardır (§7).

**Ekran genişlikleri (v0.7):** Her ekran üç genişlikte düzgün görünür ve kullanılabilir: **375 px** (telefon), **768 px** (tablet), **1280 px** (masaüstü). Düzen tek ortak CSS dosyasındaki (`app/static/css/style.css`) genişlik kurallarıyla (media query) sağlanır; ekrana özel ayrı sayfa ya da ayrı "masaüstü sürümü" yapılmaz.

| Ekranlar | Öncelik | Telefonda (375 px) | Masaüstünde (1280 px) |
|---|---|---|---|
| Müşteri (W1, W2) | Telefon öncelikli | İki sütunlu alerjen kartları, alt düğme çubuğu sabit | Sayfa bilgisayar ekranının tamamını kullanır, yanlarda boş bant kalmaz (v0.10) |
| Admin (W3-W8) | Masaüstü öncelikli | Kullanılabilir: tablolar kart görünümüne geçer ya da yatay kayar, formlar tek sütun, menü daralır; yatay taşma (tüm sayfanın yana kayması) yoktur. **W4 yemek listesi telefonda karttır, yatay kaymaz:** Stok switch'i her kartta görünür ve tek dokunuşla değişir (personel bir yemeği bilgisayara geçmeden telefondan Tükendi yapar) | Tablo ve form tam genişlikte |

**Görünüm kararı Fatma'nındır (v0.12):** Renk, yazı tipi, fotoğraf ve ikon seçimi, hareketler, sütun sayısı, kart biçimi ve yerleşim dahil arayüz tasarımına Fatma karar verir; ayrıca onay ya da bu dosyada değişiklik gerekmez. Demo yemeklerinin fotoğraf seçimi de (`seed/demo.json` içindeki `image_url`) buna dahildir. Wireframe'ler ve bu tablodaki sütun/yerleşim ifadeleri örnektir. Bağlayıcı olanlar: müşteri metinleri, rozet ve durum kuralları, üç genişlikte yatay taşma olmaması, W4'te telefonda tek dokunuşla stok, dokunma hedefi ve erişilebilirlik (NFR-U1..U3).

Dokunma hedefleri en az 48 px'tir (`--tap`). Her ekran PR'ı üç genişliğin ekran görüntüsünü içerir; işlevsel test (Elif) üç genişlikte yapılır. Sprint 4'teki "mobil uyum" işi bu kurala göre yapılmış ekranların son kontrolüdür.

**Ön yüz verisi (API'den gidilir):** API'si henüz hazır olmayan ekran, SDD §5'teki örnek yanıtları **birebir** kopyalayarak çalışır; örnek veri yalnızca `api.js`'te durur ve uydurulmaz. Uç nokta birleşince `api.js`'teki örnek gerçek `fetch` çağrısıyla değiştirilir, ekran kodu değişmez.

## 9. Güvenlik ve yapılandırma

| Konu | Karar |
|---|---|
| Oturum | JWT (HS256), **HttpOnly** çerez, `SameSite=Strict`, `Secure` (yapılandırmayla), **sabit 4 saat**, yenileme yok, çıkışta çerez silinir |
| Şifre | bcrypt (`bcrypt` kütüphanesi doğrudan, `passlib` kullanılmaz); en az 12 karakter |
| CSRF | `SameSite=Strict` + `/api/auth/*` (giriş, çıkış dahil) ve `/api/admin/*` yazma isteklerinde `Origin` kontrolü (§7.1) + yalnızca `application/json` |
| Giriş | Hız sınırı (`slowapi`, yalnızca giriş uç noktasında sıkı), artan gecikme, **hesap kilidi yok**, tek hata mesajı: "E-posta veya şifre hatalı." |
| Başlıklar | CSP (`default-src 'self'`; `img-src 'self' https: data:`; `script-src 'self'`; `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: no-referrer`, API'de `Cache-Control: no-store`, ön yüz dosyalarında (HTML/CSS/JS) `Cache-Control: no-cache` (v0.11: tarayıcı dosyayı saklar ama her açılışta sunucuya sorar, değişmediyse 304 alır) |
| İstemci kodu | Satır içi JS ve `onclick=` yok, `innerHTML` yok (`textContent`), CDN yok (font/CSS/JS yerelden), ham SQL yok (yalnızca ORM) |
| Veri sızıntısı | Pydantic yanıt şemaları yalnızca gereken alanları döner, pasif kayıtlar müşteriye hiç gitmez |
| Loglar | Şifre, token, çerez, istek gövdesi ve alerjen seçimi **asla** loglanmaz; başarısız girişler loglanır |
| Admin sayfaları | HTML sayfalar herkese açıktır (sır içermez), koruma API'dedir; sayfa `auth/me` 401 alırsa giriş sayfasına yönlenir |
| Docker | Veritabanı portu yalnızca `127.0.0.1:5432`'ye açılır: geliştiricinin kendi bilgisayarındaki kod (`.venv`, migration, seed) bağlanır, aynı ağdaki (Wi-Fi) cihazlar bağlanamaz. `.env` repoda yoktur (`.env.example` vardır) |
| HTTPS | Demo HTTP üzerinde çalışır (BS-6). Canlıda HTTPS zorunludur, `COOKIE_SECURE=true` |

| Ortam değişkeni | Açıklama |
|---|---|
| `APP_ENV` | `development` / `production`; `production`'da demo seed reddedilir |
| `SECRET_KEY` | En az 32 bayt rastgele; boş/zayıfsa uygulama **açılmaz** |
| `POSTGRES_USER`, `POSTGRES_PASSWORD`, `POSTGRES_DB` | Docker Compose veritabanını bu değerlerle oluşturur |
| `DATABASE_URL` | `postgresql+psycopg://...@127.0.0.1:5432/safemenu` (kod bilgisayarda çalışır; kullanıcı ve şifre yukarıdakiyle aynı) |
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
| Filtre doğruluğu | pytest | `tests/expected/*.json` ile karşılaştırma (13 senaryo + 29 arama) | 2 |
| Güvenlik | pytest/Postman | Çerezsiz 401, SQLi/XSS metinleri, `javascript:` adresi, hız sınırı, `Origin` | 2-3 |
| Denetim | pytest | Her değişiklik tam 1 satır, geri alınan işlem iz bırakmaz | 2-3 |
| Entegrasyon / sistem | Elle + Postman | Frontend ↔ backend, admin veri girişi, sınır durumları | 3 |
| Kabul (UAT) | Gerçek telefonlar/tarayıcılar | Telefon matrisi, 2 sn performans (seed veri, yerel ağ, 20 istek, %95), regresyon, `pip-audit` | 4 |

- Her sprint sonunda **ayrı Test Raporu** yazılır (Sprint 1-4). Raporlar SDD'deki bu stratejiye atıf yapar.
- **Kimse kendi işini tek başına test etmez.** Ceylin'in işini Elif test eder. Elif'in işini Ceylin (kritik kurallar) veya Fatma (Postman ve ekranlar üzerinden) test eder. Fatma'nın işini Ceylin (güvenlik/XSS) ve Elif (işlevsel) test eder.
- Tarayıcı matrisinde yalnızca gerçekten denenenler yazılır; denenmeyen "test edilmedi" olarak raporlanır.
- Ekran görüntüsü kanıtı: UI ve kabul testlerinde zorunlu (`docs/evidence/TC-ID_tarih.png`, çerez/token görünmemeli). UI testleri 375, 768 ve 1280 px genişlikte yapılır (§8, ekran genişlikleri).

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
| **Ceylin** (Scrum, çekirdek backend) | Modeller + migration, Docker Compose + `requirements.txt` (v0.6'da Elif'ten devralındı), referans dilim (kategori CRUD + denetim yardımcısı), giriş ve güvenlik katmanı, filtre servisi, yemek CRUD ve kurallar, **D2 (ER), D3 (Sequence: filtreleme), D8 (Sınıf)**, kod incelemeleri, SDD/SRS onayı ve v2 |
| **Elif** (altyapı, yönetim dilimi, kalite) | CI, seed + normalizasyon + bağımsız referans betik, malzeme ve alerjen API, `preview-allergens`, `audit-logs` API, Postman, `openapi.json` testi, **D1 (Use-Case), D4 (Sequence: giriş), D5 (Deployment)**, test raporları ve UAT koordinasyonu (test sorumlusu) |
| **Fatma** (frontend) | Müşteri ekranları (W1, W2), admin kabuğu ve giriş (W3), admin sayfaları (W4-W8), **D6 (Katman), D7 (Activity), D9 (Durum makinesi)**, mobil uyum |

**Sıra kuralı (geçici kod yok):** Arka uç işi birleşmeden o ekranın bağlanması başlamaz. Fatma her sprintte önce API'si hazır olan ekrandan başlar; bekleyeceği boşluklarda diyagram ve mobil uyum işini yapar. Elif'in yönetim API'leri gerçek girişle yazılır (sahte `get_current_admin` yalnızca Hafta 1'deki kategori diliminde vardır ve giriş PR'ında tek satırla kalkar). Tüm `fetch` çağrıları tek dosyada (`api.js`) toplanır; Hafta 1'deki örnek veri (SDD §5'ten birebir kopya) bu dosyada gerçek uç noktayla değiştirilir, ekran kodu değişmez.

**Hafta 1 değişikliği (v0.6):** Docker Compose ve `requirements.txt` Ceylin'e geçti (sıra: `feat/db-models` → `chore/docker-compose` → `feat/alembic-initial` → `feat/category-crud`). Compose şimdilik yalnızca `db` servisini içerir, `api` servisi `app/main.py` ile birlikte eklenir. Elif'in `chore/ci-workflow` işi Ceylin'in `requirements.txt`'ini bekler; Docker PR'ını Elif inceler ve kendi bilgisayarında dener. `app/db.py` ortak dosyadır (`CLAUDE.md`, `GIT_IS_AKISI.md`).

| Hafta | Hedef | Kontrol noktası |
|---|---|---|
| **0** | Dokümanlar, wireframe'ler (hazır, v2), API sözleşmesi dondu (1 Aralık 2026), D1-D7, repo kurulumu, üçlü çapraz okuma | Sözleşme donduruldu |
| **1** | Modeller/migration, Docker (yalnızca `db` servisi)/CI, seed + normalizasyon, kategori referans dilimi, müşteri ekranları (SDD §5 örnek yanıtlarıyla, §8) | 3 bilgisayarda aynı komutla aynı veri. **Sprint 1 Test Raporu** |
| **2** | Giriş/güvenlik (önce), filtre servisi, malzeme+alerjen API, referans betik; W7, admin kabuğu + W3, müşteri ekranları gerçek API'de; D3, D4, D9 | Filtre ve giriş çalışıyor, A.3 testleri geçiyor. **Sprint 2 Test Raporu** |
| **3** | Yemek CRUD ve kurallar (önce), `preview-allergens`, `audit-logs`, W5, W6, W4 (en son), `openapi.json` testi, Postman; D8 | Admin menüyü uçtan uca yönetiyor. **Sprint 3 Test Raporu** |
| **4** | UAT, W8, mobil uyum, diyagramların kodla son karşılaştırması, SDD/SRS v2 | Her FR'nin kapanmış testi var. **Sprint 4 Test Raporu** |

Ayrıntılı iş listesi (branch, sahibi, inceleyen, test eden, sıra): `docs/SafeMenu_Sprint_Plani`.

**Kesme sırası (geride kalırsak):** Postman koleksiyonu (testler pytest'te kalır). Kesilmeyenler: filtre, güvenlik, yönetim paneli (v0.11'den beri W8 dahil), veri bütünlüğü kuralları, denetim kaydı yazımı, testler.

## 15. Doküman seti ve repo yapısı

**Teslim:** SRS ve SDD (Word ve `.md`, aynı içerikten), 4 Test Raporu (Word). **Repoda:** `CLAUDE.md`, `README.md`, `openapi.json`, Postman koleksiyonu.

```
CLAUDE.md  README.md  openapi.json  requirements.txt  docker-compose.yml  .env.example
app/        db.py  models/ schemas/ routers/ services/ core/ static/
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
| AM-3 | ~~Teslim tarihi, öğretim üyesi unvanı~~ **Yapıldı (2026-12-20):** teslim 21 Aralık 2026; Doç. Dr. Bihter Daş, Arş. Gör. Hüseyin Alperen Dağdögen (SRS v2.0, SDD v2.0 başlığı) | Ceylin |
| AM-4 | Hocanın yapay zekâ kullanımı biçim isteği (yoksa kısa varsayılan bölüm) | Ceylin |
| AM-5 | D1-D9 diyagramları: Ceylin D2, D3, D8; Elif D1, D4, D5; Fatma D6, D7, D9. D1-D7 25 Kasım 2026'da çizildi ve yerleştirildi; kalan: D9 (Hafta 2), D8 (Hafta 3) | Ceylin, Elif, Fatma |
| AM-6 | Sorumluluk metninin hukuki uygunluğu (hoca/ilgili kişi görüşü) | Ekip |
| AM-7 | Yemek sırası kararının (ekleme sırası) onayı | Ceylin |
| AM-8 | ~~SDD §5.6-5.10'u bu dosyanın §7.1-7.5'iyle birebir aynı yapmak; SDD §3.1 ve §10.1'e §4 fiziksel adlar ve §9 port notunu işlemek (Word)~~ **Yapıldı (2026-12-20):** SRS v2.0, SDD v2.0. | Ceylin |
| AM-9 | D5 (Deployment) diyagramında "port bilgisayara açılmaz" ifadesini "yalnızca 127.0.0.1'e açılır" yapmak (kaynak + PNG) | Elif |
| AM-10 | ~~SRS kullanılabilirlik gereksinimlerine (NFR-U) ve SDD §6'ya §8 ekran genişliklerini işlemek~~ **Yapıldı (v0.7):** SDD §6 giriş ve W4; SRS kullanıcı özellikleri (admin), ekran cümlesi, NFR-U1 (üç genişlik, W4 telefonda tek dokunuşla stok), NFR-U2 dokunma hedefi 48 px | Ceylin |
| AM-11 | ~~SDD §6 ve SRS menü ekranı metnine v0.10'u işlemek (Word): "Alerjim YOK" yolunda "Alerjen seç" bağlantısı (Şekil D7 altındaki "bağlantısı yoktur" cümlesi dahil), müşteri ekranlarının bilgisayarda tam genişliği, yeni D7 görseli~~ **Yapıldı (2026-12-20):** SRS v2.0, SDD v2.0. | Ceylin |
| AM-12 | ~~SRS (FR-1.5 "kalıcı görünür" ifadesi, menü kartı) ve SDD §6.2-6.3 (W1, W2, mesaj sözlüğü) metnine v0.11'i işlemek; W8'in (FR-2.15, SRS §7.1) "isteğe bağlı" ve "kalırsa" ifadelerini kaldırmak (Word)~~ **Yapıldı (2026-12-20):** SRS v2.0, SDD v2.0. SDD W4b durum alanı da uygulamaya göre düzeltildi (durum etiketi, Pasife al / Aktifleştir). | Ceylin |

## 18. Değişiklik günlüğü

| Tarih | Sürüm | Değişiklik |
|---|---|---|
| 2026-11-21 | v0.1 | İlk sürüm. Önceki sohbet kararlarından derlendi. Ek kararlar: yemek sırası "ada göre" yerine "ekleme sırası"; `GET /api/meals` yanıtında `is_safe = null`; `Allergens.official_name` eklendi; 14 alerjenin 1-4, 13, 14. maddeleri Bakanlık sayfasında doğrulandı. |
| 2026-11-21 | v0.2 | Çelişki sırasına KARARLAR eklendi. BR-17 ve BS-14 (ek alerjen uyarısı) eklendi; BS-13 güncellendi. D8 (sınıf) ve D9 (durum makinesi) eklendi, diyagram sorumluları ve haftalara dağılımı netleşti (D1-D9); `audit-logs` API Elif'e taşındı. NFR önekleri SRS ile birleştirildi. Wireframe v2 notu ve W3 429 mesajı eklendi. Sürüm tablosu Python 3.14.6'da doğrulandı. |
| 2026-11-25 | v0.3 | BR-11 düzeltildi: arama terimi isteğiyle sunucuya iletilir ama saklanmaz ve loglanmaz. D1-D7 diyagramları çizildi (`docs/diagrams/`). Diyagram bakımı kuralı ve PR şablonuna diyagram maddesi eklendi (§13). AM-5 güncellendi. |
| 2026-12-01 | v0.4 | Üç takım üyesi §5 (iş kuralları) ve §7 (API sözleşmesi) için onay verdi: §5 onaylandı, §7 donduruldu. §14 (takım ve plan) ve SRS §7.1 (sorumluluk) ekip görüşmesi için açık bırakıldı. |
| 2026-12-01 | v0.5 | §14 yeniden düzenlendi: yük dengelendi (`preview-allergens` Elif'e, W7 ve admin kabuğu Sprint 2'ye, D8 Sprint 3'e), "arka uç önce, ekran sonra" sıra kuralı eklendi, kesme sırasına Postman eklendi. §12 test eden kuralı Fatma'yı kapsayacak şekilde genişledi. SRS §7.1 buna göre güncellenecek. |
| 2026-12-02 | v0.6 | §7'ye ayrıntı kuralları eklendi (§7.1-7.5): başarı kodları, istek ve yanıt nesneleri, 409 `reason` ve `details` biçimi, 422 `fields` biçimi ve özel yakalayıcı, admin gövdeleri, denetim `before`/`after` içeriği, `openapi.json` üretimi. Yeni alanlar: 409 `reason`, 422 `fields`, `details[].entity_type` ve `is_active`, admin nesnelerinde `active_meal_count`. Yeni kod: 405 `METHOD_NOT_ALLOWED`. Alan sahipleri ekibe bildirilecek. Ayrıca: `rule` değerleri Pydantic hata türü adları ve iş kuralı kodları (`BR-4`, `BR-5`); oluşturma ve güncellemede pasif bağımlılık 409 `INACTIVE_DEPENDENCY`; Origin kontrolü giriş ve çıkışı da kapsar; filtrede `allergen_ids` tekilleştirilir (en çok 50); denetim tarih sınırı Postgres'te hesaplanır; `rule` listesi kapalı (Pydantic türleri, `BR-4`, `BR-5`, `unknown_reference`, `duplicate`, `invalid_range`), `duplicate` yalnızca admin gövdelerinde. §4 fiziksel tablo adları ve uzunluklar. §8 wireframe dosya adları v2'ye çevrildi, ön yüz verisi kuralı eklendi. §9 port yalnızca 127.0.0.1, `POSTGRES_*` değişkenleri. §14 Docker Ceylin'e geçti, Compose yalnızca `db`. AM-8, AM-9 eklendi. |
| 2026-12-10 | v0.7 | §8'e ekran genişlikleri kuralı eklendi: her ekran 375 / 768 / 1280 px'te düzgün ve kullanılabilir; müşteri ekranları telefon öncelikli (masaüstünde genişler), admin ekranları masaüstü öncelikli ama telefonda kullanılabilir; tek ortak CSS, ayrı masaüstü sürümü yok. Neden: W1 masaüstünde 480 px dar sütun kalıyordu ve admin ekranlarının telefonda kullanımı tanımlı değildi. §12 UI testleri üç genişlikte. Sprint 4 "mobil uyum" son kontrole dönüştü. W4 telefonda kart görünümü, Stok switch'i tek dokunuşla (personel telefondan Tükendi yapar). SDD §6 giriş cümlesi ve W4 satırı, SRS ekran cümlesi, NFR-U1 ve NFR-U2 (dokunma hedefi 44 → 48 px) buna göre güncellendi; AM-10 kapandı. API, veri modeli ve iş kuralları değişmedi. |
| 2026-12-12 | v0.8 | §7.1 Biçim: isteğe bağlı metin alanları (`description`, `image_url`, `official_name`) kırpıldıktan sonra boşsa `null` sayılır; önceden yalnızca `image_url` için yazılıydı (Elif'in #18 ve #33 bulguları). Alan sınırlarına `official_name` ≤ 300 eklendi (§4'teki uzunluk). Kod buna uyduruldu; sözleşmede alan ya da kod değişmedi. SDD §5 yansıması AM-8 ile. |
| 2026-12-13 | v0.9 | §7.4 `GET /api/admin/audit-logs`: hatalı tarih için yazılan `invalid_format`, §7.2'deki kapalı `rule` listesinde yoktu. Liste genişletilmedi; Pydantic'in kendi tarih hata adı kullanılır (`date_` ile başlar). Elif'in #42 bulgusu. Kod ve sözleşme alanı değişmedi. SDD §5 yansıması AM-8 ile. |
| 2026-12-15 | v0.10 | §8 müşteri ekranları (W1, W2), iki değişiklik. (1) Bilgisayarda ~960 px sınırı kalktı: sayfa ekranın tamamını kullanır, lacivert yalnızca üst bantta, alerjen kartları 5-6 sütun. Telefon düzeni değişmedi. (2) "Alerjim YOK" ile açılan menüde de W1'e dönen bağlantı vardır ("Alerjen seç"); önceden yalnızca filtreli menüde vardı. D7 güncellendi. Neden: demoda bilgisayarda yanlarda boş bant kalıyordu ve yanlışlıkla "Alerjim YOK" diyen müşteri alerjen seçimine dönemiyordu. Wireframe çizimleri (W1, W2) değişmedi, metin geçerlidir. Yalnızca ön yüz; API değişmedi. SDD §6 ve SRS yansıması AM-11 ile. |
| 2026-12-15 | v0.11 | Çalışan uygulama incelemesinde bulunan dört eksik. BR-11 ve §8: (1) "Kapsanmıyor" terimi varken rozet "✓ Seçtiklerinize göre güvenli" yazar; önceden "çilek" aranıp bulunamadığında çilek içerebilecek yemekte "✓ Güvenli" yazıyordu. (2) Terim W1'de silinebilir; "Alerjim YOK" listeyi silmez, uyarı filtresiz menüde de kalır (Elif'in #54 bulgusu); önceden yanlış yazılan terim sekme kapanana kadar menüde kalıyordu. (3) Filtresiz menüde boş kategori mesajı ayrıldı. (4) Yemek açıklaması menü kartında gösterilir. D7 güncellendi. Ayrıca W8 (değişiklik geçmişi ekranı) isteğe bağlı olmaktan çıktı: Sprint 4'te zorunlu, kesme sırasından kaldırıldı (§1, §8, §14); API'si hazır. §8: görünüm (renk, sütun sayısı, yerleşim) tasarıma bırakıldı; v0.10'daki "lacivert yalnızca üst bantta" ve "5-6 sütun" ifadeleri kural olmaktan çıktı, sayfanın bilgisayar ekranını doldurması kaldı. §9: ön yüz dosyaları `Cache-Control: no-cache` taşır; güncellemeden sonra tarayıcı eski ekranı gösteriyordu (Sprint 3 raporu B3-5). API ve `is_safe` hesabı değişmedi. SRS/SDD yansıması AM-12 ile. |
| 2026-12-20 | v0.12 | §8: arayüz tasarımında karar yetkisi açıkça Fatma'ya verildi; görünüm değişikliği için ayrı onay ya da KARARLAR değişikliği gerekmez. Demo yemeklerine fotoğraf eklenmesi (`seed/demo.json`, yalnızca `image_url`) buna dahildir. Müşteri metinleri, rozet ve durum kuralları, erişilebilirlik, API ve veri modeli değişmedi. |
