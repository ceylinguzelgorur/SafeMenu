# SafeMenu: Claude Code kuralları (taslak)

Proje: QR menü web uygulaması (alerjen filtreli). FastAPI + SQLAlchemy 2.0 + PostgreSQL 16, vanilla JS.
Kaynak sırası (çelişkide üstteki geçerli): docs/KARARLAR.md → SRS → SDD metni → diyagram/wireframe → kod.

## Çalışma kuralı
- Tek oturum = tek iş = tek branch. Sadece görevin modülüne dokun.
- Ortak dosyaları (app/main.py, models, requirements.txt, .env.example) değiştirmeden önce sor.
- Sözleşme dışı uç nokta veya alan ekleme. Yeni paket ekleme (Ceylin onayı gerekir).
- Kural/tablo/uç nokta/akış değişirse ilgili diyagramı (docs/diagrams/kaynak) da güncelle.

## Yasaklar
- Satır içi JS, innerHTML, ham SQL
- İstemcide alerjen veya rozet hesabı (is_safe yalnızca sunucuda hesaplanır)
- Müşterinin alerji seçimini veya arama terimini loglamak/saklamak
- Sipariş, KDS, garson özellikleri (kapsam dışı)
- .env, şifre, gerçek veri okumak veya yazdırmak
