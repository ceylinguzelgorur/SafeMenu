# docs/diagrams

SafeMenu diyagramları D1-D9 (SRS §6, SDD §2-§10). PNG'ler belgelere gömülür, `kaynak/` düzenlenebilir kaynaktır.

| No | Diyagram | PNG | Kaynak | Belgedeki yer |
|----|----------|-----|--------|---------------|
| D1 | Use-Case | D1_usecase.png | D1_usecase.dot (+ actor.png) | SRS §6 |
| D2 | ER | D2_er.png | D2_er.mmd | SDD §3 |
| D3 | Sequence: filtreleme | D3_sequence_filtreleme.png | D3_sequence_filtreleme.mmd | SDD §4.5 |
| D4 | Sequence: admin girişi | D4_sequence_giris.png | D4_sequence_giris.mmd | SDD §7.2 |
| D5 | Deployment | D5_deployment.png | D5_deployment.dot | SDD §10.1 |
| D6 | Katman / bileşen | D6_katman.png | D6_katman.dot | SDD §2.2 |
| D7 | Activity: müşteri akışı | D7_activity_musteri.png | D7_activity_musteri.mmd | SDD §6.1 |
| D8 | Sınıf: modeller, servisler, hatalar | D8_sinif.png | D8_sinif.mmd | SDD §2.2 |
| D9 | Durum: yemek yayın durumu | D9_durum_yemek.png | D9_durum_yemek.mmd | - |

## Bakım kuralı (çelişkiyi önlemek için)
1. Düzenlenebilir tek kaynak `kaynak/` klasörüdür. PNG'ye elle dokunulmaz; kaynak değişir, PNG yeniden üretilir.
2. Kural, tablo, uç nokta ya da akış değişirse aynı PR'da şu sırayla güncellenir: KARARLAR, SRS/SDD metni, diyagram kaynağı, PNG, belgedeki görsel.
3. Çizim metinle çelişirse metin geçerlidir (KARARLAR, SRS, SDD metni, diyagram, kod).
4. PR şablonundaki "ilgili diyagram güncel mi" maddesi işaretlenmeden birleştirilmez.
5. Hafta 4'te her diyagram bağlı bölümle ve kodla (`openapi.json`, modeller) tek tek karşılaştırılır.

| Diyagram | Bağlı olduğu bölümler |
|----------|-----------------------|
| D1 | SRS §6.1 (UC-1..UC-5), FR-1.x, FR-2.x |
| D2 | SDD §3.1 veri sözlüğü, §3.3 |
| D3 | SDD §4.2, §4.5, §5.2, BR-8, BR-11 |
| D4 | SDD §5.3, §7.2, §7.4 |
| D5 | SDD §10.1, §7.5 |
| D6 | SDD §2.1, §2.2 |
| D7 | SDD §6.1, §6.2 (W1, W2) |
| D8 | SDD §2.2, §2.6, §3.1; `app/models`, `app/services`, `app/core/errors.py`. Yeni servis modülü ya da model alanı eklenince güncellenir. |
| D9 | BR-8; `meals.is_active`, `meals.is_available` |

## Yeniden üretme
Mermaid CLI sürümü **12.2.0** olmalıdır (`npm i -g @mermaid-js/mermaid-cli@12.2.0`, `mmdc --version` ile doğrulayın). 11.x `--size` seçeneğini tanımaz; D8 üst üste binen yazıyla çıkar.

- `.dot`: `dot -Tpng -Gdpi=170 D1_usecase.dot -o D1_usecase.png` (Graphviz; D1 için `actor.png` aynı klasörde olmalı)
- `.mmd`: `mmdc -i D2_er.mmd -o D2_er.png -c mermaid_config.json -s 2 -b white` (Mermaid CLI)
- D8: `mmdc -i D8_sinif.mmd -o ../D8_sinif.png -c mermaid_config.json -s 2 --size 2600 -b white` (`--size` olmadan sınıf diyagramı 800 px'e sığdırılır, yazı okunmaz)

## Değiştirme kuralı
Diyagram ile SDD/SRS metni çelişirse çelişki sırası geçerlidir (KARARLAR, SRS, SDD metni, çizim). Kural ya da alan değişirse önce metin, sonra ilgili diyagram güncellenir; kaynak dosya ile PNG birlikte commit edilir.
