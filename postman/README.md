# Postman koleksiyonu

SafeMenu API'sinin uçtan uca koleksiyonu (KARARLAR §7, §12). 55 istek, 108 kontrol.

| Dosya | İçerik |
|---|---|
| `SafeMenu.postman_collection.json` | İstekler ve testler (8 klasör) |
| `SafeMenu.local.postman_environment.json` | `baseUrl`, `origin`, `adminEmail`, boş `adminPassword` |

## Hazırlık

1. Sunucu demo verisiyle çalışıyor olmalı:
   ```bash
   docker compose up -d --wait --build
   docker compose exec api python -m app.seed demo
   ```
2. Postman'de **Import** ile iki dosyayı da içe aktarın, sağ üstten **SafeMenu yerel** ortamını seçin.
3. Ortamda `adminPassword` satırının **Current value** sütununa kendi `.env` dosyanızdaki `ADMIN_PASSWORD` değerini yazın. **Initial value boş kalsın**; şifre dosyaya ve repoya girmez. `adminEmail` farklıysa onu da düzeltin.

## Çalıştırma

Koleksiyona sağ tıklayın → **Run collection** → **Run SafeMenu API**. İstekler sırayla çalışmalıdır: sonraki klasörler öncekilerin oluşturduğu kayıtları (`catId`, `algId`, `ingId`, `mealId`) kullanır.

Komut satırından (Node.js gerekir):
```bash
npx newman run postman/SafeMenu.postman_collection.json -e postman/SafeMenu.local.postman_environment.json --env-var adminPassword=<şifre>
```

## Klasörler

| # | Klasör | Ne denenir |
|---|---|---|
| 1 | Herkese açık | Sağlık, alerjen listesi ve arama, kategoriler, menü, filtre (Yer fıstığı + Soya: 18 yemek, 15 güvenli, 2 eser, 1 tükendi), 422 |
| 2 | Giriş | Çerezsiz 401, Origin'siz 403, yanlış şifre 401, giriş, me |
| 3 | Kategoriler | 403, ekleme, 409 NAME_EXISTS, 422 (sıra 10000), güncelleme, 409 IN_USE, 404 |
| 4 | Alerjenler | 409 REGULATED (ad ve pasife alma), ek alerjen (boş resmî ad null), 422 duplicate |
| 5 | Malzemeler | 422 BR-4, 422 unknown_reference, 422 `allergens[0].risk_level`, ekleme, 409 IN_USE |
| 6 | Yemekler | preview-allergens (#40, BR-2), ekleme (fiyat "99.90", boş açıklama null), 422 BR-5, 422 http adresi, stok, 409 INACTIVE_DEPENDENCY |
| 7 | Denetim kaydı | audit-logs (#42): yemek kayıtları sırası, admin e-postası, normalize arama, 422 invalid_range, hatalı tarih |
| 8 | Temizlik ve çıkış | Oluşturulan kayıtlar pasife alınır, çıkış, 401 |

## Dikkat

- **Giriş hız sınırı:** 1 dakikada 5 giriş denemesi (NFR-S4). Koleksiyon her çalışmada 3 deneme yapar; art arda çalıştırırsanız arada 1 dakika bekleyin, yoksa 429 gelir.
- **Sayılar demo veri içindir.** Filtre ve "Tereyağı" testleri `python -m app.seed demo` verisini bekler.
- **Kayıtlar silinmez.** Her çalıştırma "PM … <etiket>" adlı kayıtlar oluşturur ve sonda pasife alır; denetim kaydı yalnızca eklemelidir (BR-13). Temiz bir veritabanı için `docker compose down -v` (tüm yerel veri silinir).
- Yönetim yazma isteklerinde `Origin` başlığı `{{origin}}` değişkeninden gelir. Telefondan ya da başka adresten deniyorsanız `baseUrl` ve `origin`'i birlikte değiştirin; adres `.env`'deki `ALLOWED_ORIGINS` içinde olmalıdır.
