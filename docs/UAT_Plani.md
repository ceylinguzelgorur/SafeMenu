# SafeMenu UAT Planı (taslak)

**Hazırlayan:** Elif (test sorumlusu, UAT koordinasyonu) · **Sürüm:** v0.2 (Ceylin'in yorumları işlendi) · **Dayanak:** KARARLAR §12 (Kabul testi), §14 Sprint 4

## 1. Amaç

Gerçek kullanıcıların gerçek telefon ve tarayıcılarda SafeMenu'yü kullanabildiğini göstermek ve Sprint 4 Test Raporu'na kanıt toplamak. KARARLAR §12'deki kabul testi kapsamı: telefon matrisi, 2 sn performans (seed veri, yerel ağ, 20 istek, %95), regresyon, `pip-audit`.

## 2. Roller

| Kişi | Görev |
|---|---|
| Elif | Koordinasyon, senaryoların yürütülmesi, kayıt ve kanıt, Sprint 4 raporu |
| Ceylin | Demo bilgisayarı ve sunucu (Docker), performans ölçümü, arka uç hataları |
| Fatma | Ekran sorunları, katılımcılara arayüz yardımı (yönlendirme yapmadan) |
| Katılımcılar (en az 3 kişi) | Takım dışından (arkadaş, aile); her takım üyesi 1–2 kişi getirir. Hepsi müşteri rolünü, en az 1'i ayrıca personel rolünü dener |

## 3. Ortam

- Demo bilgisayarı: `docker compose up -d --wait --build` ve `docker compose exec api python -m app.seed demo`.
- **Her katılımcıdan önce demo verisi sıfırlanır.** P-2 ve P-3 veriyi değiştirdiği için (Sütlaç tükenir, yeni yemek eklenir) sonraki katılımcının beklenen sayıları tutmaz. Sıfırlama (yaklaşık 1 dakika):
  ```bash
  docker compose down -v
  docker compose up -d --wait --build
  docker compose exec api python -m app.seed demo
  ```
  **Uyarı:** `down -v` o bilgisayardaki **tüm SafeMenu verisini** (veritabanı birimi `db-data`) siler. Yalnızca demo bilgisayarında, UAT için çalıştırılır; geliştirme yapılan bilgisayarda çalıştırılmaz. `.env` dosyası silinmez.
- Ağ: bilgisayar ve telefonlar aynı Wi-Fi'de ya da hotspot'ta. Adres: `http://<bilgisayar IP>:8000/`.
- Personel testi için `.env`'de `ALLOWED_ORIGINS`'e `http://<bilgisayar IP>:8000` eklenir.
- QR kod: adres için bir QR üretilir (FR-1.1), masaya konan kart gibi.

## 4. Cihaz matrisi

Yalnızca fiilen denenenler rapora yazılır (KARARLAR §12).

| Cihaz / tarayıcı | Hedef |
|---|---|
| Android Chrome | En az 2 farklı telefon |
| iOS Safari | Varsa en az 1 telefon (yoksa "test edilmedi") |
| Masaüstü Chrome | 1280 px ve üstü |
| Masaüstü Edge veya Firefox | En az 1 |

## 5. Senaryolar

Katılımcıya görev verilir, nasıl yapacağı söylenmez. Her görev için: tamamlandı mı, yardım gerekti mi, kabaca süre, yorum.

**Gizlilik:** Katılımcının kendi alerjisi sorulmaz ve kaydedilmez (sağlık verisi). Her katılımcıya senaryodaki alerjen verilir. Katılımcılar K1, K2... olarak yazılır; ad ve iletişim bilgisi tutulmaz.

### Müşteri rolü

| ID | Görev | Beklenen (demo veri) | İlgili |
|---|---|---|---|
| U-1 | Masadaki QR'ı okutup menüyü açın | W1 açılır | FR-1.1 |
| U-2 | "Hiç alerjim yok" deyip menüye bakın | Alerjim YOK, rozetsiz tüm menü (19 yemek) | W1, W2 |
| U-3 | Yer fıstığı ve soya alerjiniz var, size uygun yemekleri bulun | Eser anahtarı varsayılan açık (eser gizli): 16 yemek, 15 Güvenli, 1 Tükendi | FR-1.8, Ek A.3 |
| U-4 | Laktoz intoleransınız var, alerjen listesinde bulun | Arama `laktoz` → Süt | FR-1.4 |
| U-5 | Listede olmayan bir şeye alerjiniz var (ör. kivi) | Tanımsız alerjen uyarısı | BR-11 |
| U-6 | (U-3'ün devamı) Eser miktar içerenleri de görmek istiyorsunuz | Eser anahtarı kapatılır: 18 yemek, 15 Güvenli, 2 Eser, 1 Tükendi | BR-9 |
| U-7 | Bir ana yemek seçin; tükenmiş olanı ayırt edin | Dana Biftek & Pilav gri ve "Tükendi" (demoda tek tükenmiş yemek) | W2, BR-8 |

### Personel rolü (telefondan)

| ID | Görev | Beklenen | İlgili |
|---|---|---|---|
| P-1 | Yönetim paneline giriş yapın | İlk ekran Yemekler | FR-2.1 |
| P-2 | Sütlaç bitti, menüde tükendi görünsün | Stok anahtarı; müşteri telefonunda Sütlaç gri | W4 |
| P-3 | Yeni bir yemek ekleyin, alerjenlerini kaydetmeden önce görün | Alerjen önizlemesi | W4, BR-2 (#40) |
| P-4 | Az önce Sütlaç'ta yaptığınız değişikliği geçmişte bulun | W8: Sütlaç için stok kaydı, sizin e-postanızla | W8, FR-2.14 |
| P-5 | Çıkış yapın | Giriş ekranı | FR-2.2 |

Çapraz kontrol: P-2'den sonra müşteri telefonunda menü yenilenince değişiklik görünür.

## 6. Performans (2 sn, %95)

KARARLAR §12: seed veri, yerel ağ, 20 istek, %95.

Yöntem: **API yanıt süresi** (NFR-P1). Aynı ağdaki ikinci bir bilgisayardan Postman koleksiyonundaki "Filtre: Yer fıstığı + Soya" isteği Collection Runner ile **20 tekrar** çalıştırılır; her yanıt süresi (ms) kaydedilir.
- Ölçüt: 20 ölçümün en az 19'u ≤ 2000 ms.
- Ölçüm sıfırlanmış demo verisiyle, UAT katılımcıları gelmeden önce yapılır.

## 7. Regresyon ve güvenlik

UAT günü main üzerinde:
- `python -m pytest -q` (tümü geçer)
- Postman koleksiyonu (`postman/`, 108 kontrol)
- CI yeşil (ruff, pip-audit, openapi.json, referans betik)

## 8. Başarı ölçütü ve kayıt

- Müşteri görevleri (U-1..U-7) en az 3 katılımcıda, personel görevleri (P-1..P-5) personel rolünü deneyen en az 1 katılımcıda yardımsız tamamlanır; tamamlanamayan görev bulgu olarak yazılır.
- Kritik hata yok (yanlış "Güvenli" rozeti, alerjenli yemeğin elenmemesi, veri kaybı).
- Performans ölçütü sağlanır.
- Kanıt: `docs/evidence/UAT-<görev>_<tarih>.png` (çerez/token görünmez), sonuç tablosu Sprint 4 Test Raporu'na girer.
- Bulgular PR ya da issue olarak açılır; düzeltilenler tekrar denenir.

## 9. Kararlar ve açık konu

| Konu | Karar |
|---|---|
| Performans ölçümü | API yanıt süresi, Postman, 20 istek (NFR-P1) |
| Katılımcılar | Her takım üyesi 1–2 kişi getirir |
| W8 (Geçmiş) | Zorunlu; personel senaryosunda P-4 |
| Tarih ve yer | **Açık:** Ceylin ayrıca yazacak |
