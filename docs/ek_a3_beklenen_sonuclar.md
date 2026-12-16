<!-- Bu dosya scripts/reference_filter.py ile seed/*.json dosyalarından üretilmiştir. Elle düzenlemeyin; seed dosyasını değiştirip betiği yeniden çalıştırın. -->

# Ek A.3: Beklenen filtre ve arama sonuçları

Bu sonuçlar `seed/demo.json` üzerinden, uygulama kodundan bağımsız `scripts/reference_filter.py` ile hesaplanmıştır. Otomatik testler (TC-FLT) uygulamanın sonucunu bu dosyadaki (`tests/expected/*.json`) sonuçlarla karşılaştırır; sunum demosu da bu senaryoları izler.

## Kurallar

- Seçilen alerjenlerden birini **içerir** olarak taşıyan yemek gizlenir.
- Switch **açıkken** seçilen alerjenlerden birini **eser** olarak taşıyan yemek de gizlenir.
- Switch **kapalıyken** eser kayıtlı yemek listelenir, "Eser miktarda içerebilir: …" etiketi alır ve rozet almaz. Etiket yalnızca **seçilen** alerjenleri gösterir.
- Aynı alerjen için hem içerir hem eser kaydı varsa **içerir** geçerlidir.
- "✓ Güvenli" rozeti yalnızca filtre aktifken, yemek elenmediyse, seçilen alerjenler için eser kaydı yoksa ve yemek stoktaysa verilir.
- Tükendi yemek listelenir (gri) ve rozet almaz.
- Sıralama: kategori sırası, sonra ekleme sırası (`id`).

## S01: Gluten + Süt, switch açık
- Seçim: Gluten, Süt
- Eser miktar switch'i: açık (gizle)
- İstek: `POST /api/meals/filter`
- Amaç: Çoklu seçim. Tükendi yemek listelenir ama rozet almaz.
- Beklenen: **8 yemek**, 7 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 3 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 4 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 5 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 6 | Limonata | İçecekler | ✓ Güvenli |
| 7 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 8 | Maden Suyu | İçecekler | ✓ Güvenli |

## S02: Soya, switch kapalı
- Seçim: Soya
- Eser miktar switch'i: kapalı (göster)
- İstek: `POST /api/meals/filter`
- Amaç: Yalnızca eser kaydı olan yemekler listelenir, rozet almaz, eser etiketi görünür.
- Beklenen: **18 yemek**, 15 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Fırın Somon | Ana yemekler | ✓ Güvenli |
| 3 | Karides Güveç | Ana yemekler | ✓ Güvenli |
| 4 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 5 | Penne Arabiata | Ana yemekler | ✓ Güvenli |
| 6 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 7 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 8 | Sütlaç | Tatlılar | ✓ Güvenli |
| 9 | Fıstıklı Baklava | Tatlılar | ✓ Güvenli |
| 10 | Çikolatalı Sufle | Tatlılar | Eser miktarda içerebilir: Soya |
| 11 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 12 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 13 | Ayran | İçecekler | ✓ Güvenli |
| 14 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 15 | Limonata | İçecekler | ✓ Güvenli |
| 16 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 17 | Sıcak Çikolata | İçecekler | Eser miktarda içerebilir: Soya |
| 18 | Maden Suyu | İçecekler | ✓ Güvenli |

## S03: Soya, switch açık
- Seçim: Soya
- Eser miktar switch'i: açık (gizle)
- İstek: `POST /api/meals/filter`
- Amaç: Eser kayıtlı yemekler de gizlenir.
- Beklenen: **16 yemek**, 15 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Fırın Somon | Ana yemekler | ✓ Güvenli |
| 3 | Karides Güveç | Ana yemekler | ✓ Güvenli |
| 4 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 5 | Penne Arabiata | Ana yemekler | ✓ Güvenli |
| 6 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 7 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 8 | Sütlaç | Tatlılar | ✓ Güvenli |
| 9 | Fıstıklı Baklava | Tatlılar | ✓ Güvenli |
| 10 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 11 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 12 | Ayran | İçecekler | ✓ Güvenli |
| 13 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 14 | Limonata | İçecekler | ✓ Güvenli |
| 15 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 16 | Maden Suyu | İçecekler | ✓ Güvenli |

## S04: Yumurta, switch kapalı
- Seçim: Yumurta
- Eser miktar switch'i: kapalı (göster)
- İstek: `POST /api/meals/filter`
- Amaç: Eser etiketi: Penne Arabiata.
- Beklenen: **18 yemek**, 16 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Fırın Somon | Ana yemekler | ✓ Güvenli |
| 3 | Karides Güveç | Ana yemekler | ✓ Güvenli |
| 4 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 5 | Penne Arabiata | Ana yemekler | Eser miktarda içerebilir: Yumurta |
| 6 | Satay Tavuk | Ana yemekler | ✓ Güvenli |
| 7 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 8 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 9 | Sütlaç | Tatlılar | ✓ Güvenli |
| 10 | Fıstıklı Baklava | Tatlılar | ✓ Güvenli |
| 11 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 12 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 13 | Ayran | İçecekler | ✓ Güvenli |
| 14 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 15 | Limonata | İçecekler | ✓ Güvenli |
| 16 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 17 | Sıcak Çikolata | İçecekler | ✓ Güvenli |
| 18 | Maden Suyu | İçecekler | ✓ Güvenli |

## S05: Yumurta, switch açık
- Seçim: Yumurta
- Eser miktar switch'i: açık (gizle)
- İstek: `POST /api/meals/filter`
- Amaç: Penne Arabiata gizlenir.
- Beklenen: **17 yemek**, 16 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Fırın Somon | Ana yemekler | ✓ Güvenli |
| 3 | Karides Güveç | Ana yemekler | ✓ Güvenli |
| 4 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 5 | Satay Tavuk | Ana yemekler | ✓ Güvenli |
| 6 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 7 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 8 | Sütlaç | Tatlılar | ✓ Güvenli |
| 9 | Fıstıklı Baklava | Tatlılar | ✓ Güvenli |
| 10 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 11 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 12 | Ayran | İçecekler | ✓ Güvenli |
| 13 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 14 | Limonata | İçecekler | ✓ Güvenli |
| 15 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 16 | Sıcak Çikolata | İçecekler | ✓ Güvenli |
| 17 | Maden Suyu | İçecekler | ✓ Güvenli |

## S06: Sert kabuklu meyveler, switch kapalı
- Seçim: Sert kabuklu meyveler
- Eser miktar switch'i: kapalı (göster)
- İstek: `POST /api/meals/filter`
- Amaç: Eser etiketi: Çikolatalı Sufle, Sıcak Çikolata. Baklava gizlenir (içerir).
- Beklenen: **18 yemek**, 15 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Fırın Somon | Ana yemekler | ✓ Güvenli |
| 3 | Karides Güveç | Ana yemekler | ✓ Güvenli |
| 4 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 5 | Penne Arabiata | Ana yemekler | ✓ Güvenli |
| 6 | Satay Tavuk | Ana yemekler | ✓ Güvenli |
| 7 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 8 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 9 | Sütlaç | Tatlılar | ✓ Güvenli |
| 10 | Çikolatalı Sufle | Tatlılar | Eser miktarda içerebilir: Sert kabuklu meyveler |
| 11 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 12 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 13 | Ayran | İçecekler | ✓ Güvenli |
| 14 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 15 | Limonata | İçecekler | ✓ Güvenli |
| 16 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 17 | Sıcak Çikolata | İçecekler | Eser miktarda içerebilir: Sert kabuklu meyveler |
| 18 | Maden Suyu | İçecekler | ✓ Güvenli |

## S07: Sert kabuklu meyveler, switch açık
- Seçim: Sert kabuklu meyveler
- Eser miktar switch'i: açık (gizle)
- İstek: `POST /api/meals/filter`
- Amaç: Eser etiketli yemekler de gizlenir.
- Beklenen: **16 yemek**, 15 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Fırın Somon | Ana yemekler | ✓ Güvenli |
| 3 | Karides Güveç | Ana yemekler | ✓ Güvenli |
| 4 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 5 | Penne Arabiata | Ana yemekler | ✓ Güvenli |
| 6 | Satay Tavuk | Ana yemekler | ✓ Güvenli |
| 7 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 8 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 9 | Sütlaç | Tatlılar | ✓ Güvenli |
| 10 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 11 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 12 | Ayran | İçecekler | ✓ Güvenli |
| 13 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 14 | Limonata | İçecekler | ✓ Güvenli |
| 15 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 16 | Maden Suyu | İçecekler | ✓ Güvenli |

## S08: Süt, switch kapalı
- Seçim: Süt
- Eser miktar switch'i: kapalı (göster)
- İstek: `POST /api/meals/filter`
- Amaç: İçerir, eser'e baskındır: Köfte Burger'da ekmek Süt için eser, kaşar ise içerir kaydı taşır; yemek gizlenir.
- Beklenen: **11 yemek**, 10 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Penne Arabiata | Ana yemekler | ✓ Güvenli |
| 3 | Satay Tavuk | Ana yemekler | ✓ Güvenli |
| 4 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 5 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 6 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 7 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 8 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 9 | Limonata | İçecekler | ✓ Güvenli |
| 10 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 11 | Maden Suyu | İçecekler | ✓ Güvenli |

## S09: Yer fıstığı, switch açık
- Seçim: Yer fıstığı
- Eser miktar switch'i: açık (gizle)
- İstek: `POST /api/meals/filter`
- Amaç: Yer fıstığı ve Antep fıstığı ayrı alerjenlerdir: Fıstıklı Baklava kalır.
- Beklenen: **18 yemek**, 17 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Fırın Somon | Ana yemekler | ✓ Güvenli |
| 3 | Karides Güveç | Ana yemekler | ✓ Güvenli |
| 4 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 5 | Penne Arabiata | Ana yemekler | ✓ Güvenli |
| 6 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 7 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 8 | Sütlaç | Tatlılar | ✓ Güvenli |
| 9 | Fıstıklı Baklava | Tatlılar | ✓ Güvenli |
| 10 | Çikolatalı Sufle | Tatlılar | ✓ Güvenli |
| 11 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 12 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 13 | Ayran | İçecekler | ✓ Güvenli |
| 14 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 15 | Limonata | İçecekler | ✓ Güvenli |
| 16 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 17 | Sıcak Çikolata | İçecekler | ✓ Güvenli |
| 18 | Maden Suyu | İçecekler | ✓ Güvenli |

## S10: Balık + Kabuklular + Yumuşakçalar, switch açık
- Seçim: Balık, Kabuklular, Yumuşakçalar
- Eser miktar switch'i: açık (gizle)
- İstek: `POST /api/meals/filter`
- Amaç: Deniz ürünleri.
- Beklenen: **16 yemek**, 15 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 3 | Penne Arabiata | Ana yemekler | ✓ Güvenli |
| 4 | Satay Tavuk | Ana yemekler | ✓ Güvenli |
| 5 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 6 | Sütlaç | Tatlılar | ✓ Güvenli |
| 7 | Fıstıklı Baklava | Tatlılar | ✓ Güvenli |
| 8 | Çikolatalı Sufle | Tatlılar | ✓ Güvenli |
| 9 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 10 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 11 | Ayran | İçecekler | ✓ Güvenli |
| 12 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 13 | Limonata | İçecekler | ✓ Güvenli |
| 14 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 15 | Sıcak Çikolata | İçecekler | ✓ Güvenli |
| 16 | Maden Suyu | İçecekler | ✓ Güvenli |

## S11: Kereviz, switch açık (menüde hiçbir malzemede kullanılmayan alerjen)
- Seçim: Kereviz
- Eser miktar switch'i: açık (gizle)
- İstek: `POST /api/meals/filter`
- Amaç: Tüm menü 'Güvenli' görünür. Bu davranış bilinen sınırlamadır (veri yoksa risk görünmez); sorumluluk notu bunu karşılar.
- Beklenen: **19 yemek**, 18 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Fırın Somon | Ana yemekler | ✓ Güvenli |
| 3 | Karides Güveç | Ana yemekler | ✓ Güvenli |
| 4 | Köfte Burger | Ana yemekler | ✓ Güvenli |
| 5 | Penne Arabiata | Ana yemekler | ✓ Güvenli |
| 6 | Satay Tavuk | Ana yemekler | ✓ Güvenli |
| 7 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 8 | Midye Tava | Ana yemekler | ✓ Güvenli |
| 9 | Sütlaç | Tatlılar | ✓ Güvenli |
| 10 | Fıstıklı Baklava | Tatlılar | ✓ Güvenli |
| 11 | Çikolatalı Sufle | Tatlılar | ✓ Güvenli |
| 12 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 13 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 14 | Ayran | İçecekler | ✓ Güvenli |
| 15 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 16 | Limonata | İçecekler | ✓ Güvenli |
| 17 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 18 | Sıcak Çikolata | İçecekler | ✓ Güvenli |
| 19 | Maden Suyu | İçecekler | ✓ Güvenli |

## S12: 11 alerjen birden, switch açık
- Seçim: Gluten, Süt, Yumurta, Yer fıstığı, Sert kabuklu meyveler, Soya, Balık, Kabuklular, Yumuşakçalar, Hardal, Susam
- Eser miktar switch'i: açık (gizle)
- İstek: `POST /api/meals/filter`
- Amaç: Yalnızca alerjensiz yemekler kalır.
- Beklenen: **8 yemek**, 7 tanesinde Güvenli rozeti

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | ✓ Güvenli |
| 2 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 3 | Mevsim Meyve Tabağı | Tatlılar | ✓ Güvenli |
| 4 | Limonlu Sorbe | Tatlılar | ✓ Güvenli |
| 5 | Taze Portakal Suyu | İçecekler | ✓ Güvenli |
| 6 | Limonata | İçecekler | ✓ Güvenli |
| 7 | Türk Kahvesi | İçecekler | ✓ Güvenli |
| 8 | Maden Suyu | İçecekler | ✓ Güvenli |

## S13: Alerjim YOK (filtre yok)

- İstek: `GET /api/meals`
- Amaç: GET /api/meals: tüm aktif yemekler, rozet ve eser etiketi yok (is_safe = null).
- Beklenen: **19 yemek**

| Sıra | Yemek | Kategori | Rozet / etiket |
|---|---|---|---|
| 1 | Izgara Tavuk Salata | Ana yemekler | Etiket yok |
| 2 | Fırın Somon | Ana yemekler | Etiket yok |
| 3 | Karides Güveç | Ana yemekler | Etiket yok |
| 4 | Köfte Burger | Ana yemekler | Etiket yok |
| 5 | Penne Arabiata | Ana yemekler | Etiket yok |
| 6 | Satay Tavuk | Ana yemekler | Etiket yok |
| 7 | Dana Biftek & Pilav | Ana yemekler | Tükendi (gri, rozetsiz) |
| 8 | Midye Tava | Ana yemekler | Etiket yok |
| 9 | Sütlaç | Tatlılar | Etiket yok |
| 10 | Fıstıklı Baklava | Tatlılar | Etiket yok |
| 11 | Çikolatalı Sufle | Tatlılar | Etiket yok |
| 12 | Mevsim Meyve Tabağı | Tatlılar | Etiket yok |
| 13 | Limonlu Sorbe | Tatlılar | Etiket yok |
| 14 | Ayran | İçecekler | Etiket yok |
| 15 | Taze Portakal Suyu | İçecekler | Etiket yok |
| 16 | Limonata | İçecekler | Etiket yok |
| 17 | Türk Kahvesi | İçecekler | Etiket yok |
| 18 | Sıcak Çikolata | İçecekler | Etiket yok |
| 19 | Maden Suyu | İçecekler | Etiket yok |

## Alerjen arama (`POST /api/allergens/search`)

Normalizasyon: küçük harf, İ/I/ı düzeltmesi, ş/ğ/ü/ö/ç/â eşitlemesi, kelime başı eşleşmesi, en az 2 karakter. Boş sonuç "Bu alerjen sistemde tanımlı değildir. Lütfen personele danışın." mesajını tetikler.

| ID | Sorgu | Beklenen alerjenler |
|---|---|---|
| T-SRC-01 | 'fistik' | Yer fıstığı, Sert kabuklu meyveler |
| T-SRC-02 | 'FISTIK' | Yer fıstığı, Sert kabuklu meyveler |
| T-SRC-03 | 'Fıstığı' | Yer fıstığı, Sert kabuklu meyveler |
| T-SRC-04 | 'antep fıstığı' | Sert kabuklu meyveler |
| T-SRC-05 | 'laktoz' | Süt |
| T-SRC-06 | 'LAKTOZ' | Süt |
| T-SRC-07 | 'fındık' | Sert kabuklu meyveler |
| T-SRC-08 | 'FINDIK' | Sert kabuklu meyveler |
| T-SRC-09 | 'ıstakoz' | Kabuklular |
| T-SRC-10 | 'ISTAKOZ' | Kabuklular |
| T-SRC-11 | 'İNEK' | Süt |
| T-SRC-12 | 'çölyak' | Gluten |
| T-SRC-13 | 'colyak' | Gluten |
| T-SRC-14 | 'somon' | Balık |
| T-SRC-15 | 'balık' | Balık |
| T-SRC-16 | 'gl' | Gluten |
| T-SRC-17 | 'yum' | Yumurta, Yumuşakçalar |
| T-SRC-18 | 'tahin' | Susam |
| T-SRC-19 | 'sülfit' | Sülfitler |
| T-SRC-20 | 'lupin' | Acı bakla |
| T-SRC-21 | '  fıstık  ' | Yer fıstığı, Sert kabuklu meyveler |
| T-SRC-22 | 'ejder meyvesi' | yok (tanımlı değil) |
| T-SRC-23 | 'kiwi' | yok (tanımlı değil) |
| T-SRC-24 | 'k' | geçersiz (çok kısa), 422 |
| T-SRC-25 | 'un' | Gluten |
| T-SRC-26 | 'ekmek' | Gluten |
| T-SRC-27 | 'kuruyemiş' | Yer fıstığı, Sert kabuklu meyveler |
| T-SRC-28 | 'deniz' | Kabuklular, Yumuşakçalar |
| T-SRC-29 | 'termiye' | Acı bakla |

## Notlar

1. **Boş sonuç bu demo veriyle üretilemez.** Alerjensiz yemekler (ör. Izgara Tavuk Salata) hangi alerjen seçilirse seçilsin kalır. "Seçimlerinize uygun yemek bulunamadı" durumu testte, tek yemekli ayrı bir test verisiyle denenir; sunumda ekran görüntüsü kullanılır.
2. **S11** menüde kullanılmayan bir alerjenin tüm menüyü "Güvenli" gösterdiğini belgeler. Bu, işletme verisine bağlı çalışan bir sistemin doğal sınırıdır ve sorumluluk notuyla karşılanır.
3. **S08** içerir/eser önceliğini sınar. **S01** çoklu seçimi ve Tükendi davranışını sınar.
