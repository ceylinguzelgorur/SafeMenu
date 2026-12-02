# Git iş akışı (Takım Trix)

1. main her zaman çalışır durumda kalır. Doğrudan main'e push yok, her şey PR ile girer.
2. Her iş main'den yeni bir branch'te başlar: `feat/...`, `fix/...`, `docs/...`
3. Branch kısa ömürlüdür (en fazla 1-2 gün). Küçük PR, bir inceleyen, birleşince branch silinir.
4. Başlamadan önce: `git checkout main && git pull` sonra `git checkout -b feat/isim`
5. Ortak dosyalar (app/main.py, app/db.py, app/models, requirements.txt, .env.example) ayrı, küçük bir PR ile değişir; ekibe haber verilir.
6. Çakışma olursa: `git checkout main && git pull`, sonra `git checkout feat/isim && git merge main`
