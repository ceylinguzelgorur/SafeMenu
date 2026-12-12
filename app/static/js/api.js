/*
 * SafeMenu API katmanı. Sunucuyla konuşan tek dosya (CLAUDE.md, KARARLAR §8).
 *
 * Müşteri fonksiyonları (getAllergens, searchAllergens) şimdilik aşağıdaki
 * ÖRNEK VERİYİ döndürür; gerçek API'ye feat/customer-ui-real-api dalında geçer.
 * Giriş fonksiyonları (login, logout, me) gerçek sunucuya gider. Sprint 2'de her fonksiyonun gövdesi gerçek fetch
 * çağrısıyla değişecek; adlar, parametreler ve dönen biçim aynı kalacağı için
 * ekran kodu (w1.js) değişmez.
 *
 * Hata durumunda fonksiyonlar { status, code, message } biçiminde bir hata
 * fırlatır (KARARLAR §7 hata biçimi).
 */
(function () {
  "use strict";

  /* ------------------------------------------------------------------ *
   * ÖRNEK VERİ (geçici, Sprint 2'de silinecek)
   *
   * Veri uydurulmadı; her satırın kaynağı:
   *  - id 1-6: W1_karsilama_v2.png (a). Çizim reference.json'dan üretildi;
   *    (a)'daki istek allergen_ids:[5,6] ile Yer fıstığı=5, Soya=6.
   *  - id 7 Süt: KARARLAR §6 etiket örneği; SDD §5.2'deki [1, 7] isteği.
   *  - id 8 Sert kabuklu meyveler: W1 (b). Kimlik, yönetmelik sırasından
   *    (KARARLAR §4: alerjen sırası = yönetmelik sırası) çıkarıldı.
   *  - Eş anlamlılar çizimde görünen ilk 4 tanedir; gerçek listede daha
   *    fazlası olabilir.
   * EKSİK: Yönetmelikteki diğer 6 alerjenin (id 9-14) adı ve eş anlamlıları
   * hiçbir belgede örnek olarak yok. seed/reference.json main'e girince
   * buraya eklenir ya da doğrudan gerçek API'ye geçilir.
   * ------------------------------------------------------------------ */
  const SAMPLE_ALLERGENS = [
    { id: 1, name: "Gluten", aliases: ["buğday", "çavdar", "arpa", "yulaf"] },
    { id: 2, name: "Kabuklular", aliases: ["karides", "yengeç", "ıstakoz", "kerevit"] },
    { id: 3, name: "Yumurta", aliases: ["yumurta akı", "yumurta sarısı", "yumurta ürünleri"] },
    { id: 4, name: "Balık", aliases: ["balığı", "somon", "ton balığı", "hamsi"] },
    { id: 5, name: "Yer fıstığı", aliases: ["fıstık", "fıstığı", "yerfıstığı", "fıstık ezmesi"] },
    { id: 6, name: "Soya", aliases: ["soya fasulyesi", "soya ürünleri", "soya sosu", "tofu"] },
    { id: 7, name: "Süt", aliases: ["laktoz", "kazein", "süt ürünleri", "peynir"] },
    { id: 8, name: "Sert kabuklu meyveler", aliases: ["fındık", "fındığı", "ceviz", "badem"] },
  ];

  // Belgelenmiş arama örnekleri (W1 b ve c). Normalize edilmiş sorgu -> id'ler.
  // "fıstık" iki alerjen döndürür (KARARLAR §6); örnek listede Sert kabuklu
  // meyvelerin bu eşleşmeyi sağlayan eş anlamlısı görünmediği için elle yazıldı.
  const SAMPLE_SEARCH_RESULTS = {
    fistik: [5, 8],
  };

  const SAMPLE_DELAY_MS = 150; // Gerçek ağ gecikmesini taklit eder.

  /* ---- Yalnızca örnek arama için: sunucudaki kuralın kaba taklidi ---- */

  // KARARLAR §6 normalizasyonu. Gerçek uygulama sunucudadır (Elif); bu kopya
  // Sprint 2'de örnek veriyle birlikte silinir.
  function normalize(text) {
    return text
      .replace(/İ/g, "i")
      .replace(/I/g, "ı")
      .toLowerCase()
      .replace(/ı/g, "i")
      .replace(/ş/g, "s")
      .replace(/ğ/g, "g")
      .replace(/ü/g, "u")
      .replace(/ö/g, "o")
      .replace(/ç/g, "c")
      .replace(/â/g, "a")
      .replace(/\s+/g, " ")
      .trim();
  }

  function sampleSearch(query) {
    const q = normalize(query);
    if (SAMPLE_SEARCH_RESULTS[q]) {
      return SAMPLE_SEARCH_RESULTS[q];
    }
    // Kelime başı eşleşmesi: " " + q, " " + terim içinde geçiyor mu?
    return SAMPLE_ALLERGENS.filter((a) =>
      [a.name, ...a.aliases].some((term) => (" " + normalize(term)).includes(" " + q))
    ).map((a) => a.id);
  }

  /* ---- Yardımcılar ---- */

  // Ekran, döndürülen nesneyi değiştirse bile örnek veri bozulmasın diye kopya.
  function answer(value) {
    const copy = JSON.parse(JSON.stringify(value));
    return new Promise((resolve) => {
      window.setTimeout(() => resolve(copy), SAMPLE_DELAY_MS);
    });
  }

  function apiError(status, code, message) {
    const err = new Error(message);
    err.status = status;
    err.code = code;
    return err;
  }

  /* ---- Uç noktalar ---- */

  // GET /api/allergens -> [{id, name, aliases[]}], id sırası
  function getAllergens() {
    return answer(SAMPLE_ALLERGENS);
  }

  // POST /api/allergens/search {query} -> {matches: [{id, name}]}, id sırası
  // Boş dizi = tanımlı değil. Kırpılmış sorgu 2-60 karakter değilse 422.
  function searchAllergens(query) {
    const trimmed = String(query).trim();
    if (trimmed.length < 2 || trimmed.length > 60) {
      return Promise.reject(apiError(422, "VALIDATION_ERROR", "Girilen bilgiler geçersiz."));
    }
    const ids = sampleSearch(trimmed);
    const matches = SAMPLE_ALLERGENS
      .filter((a) => ids.includes(a.id))
      .map((a) => ({ id: a.id, name: a.name }));
    return answer({ matches });
  }

  /* ---- Gerçek sunucu çağrıları ---- */

  // Ortak istek yardımcısı. Çerez aynı adresten otomatik gider (HttpOnly,
  // JavaScript okuyamaz). Hata: {status, code, message, fields, reason, details}.
  async function request(method, path, body) {
    const options = { method, credentials: "same-origin", headers: {} };
    if (body !== undefined) {
      options.headers["Content-Type"] = "application/json";
      options.body = JSON.stringify(body);
    }

    let response;
    try {
      response = await fetch(path, options);
    } catch (networkError) {
      throw httpError(0, null);
    }
    if (response.status === 204) {
      return null;
    }
    let data = null;
    try {
      data = await response.json();
    } catch (parseError) {
      data = null;
    }
    if (!response.ok) {
      throw httpError(response.status, data);
    }
    return data;
  }

  function httpError(status, data) {
    const body = data && typeof data === "object" ? data : {};
    const err = new Error(body.message || `HTTP ${status}`);
    err.status = status;
    err.code = body.code || (status === 0 ? "NETWORK_ERROR" : `HTTP_${status}`);
    err.fields = Array.isArray(body.fields) ? body.fields : [];
    err.reason = body.reason || null;
    err.details = Array.isArray(body.details) ? body.details : [];
    return err;
  }

  /* ---- Giriş (KARARLAR §7: /api/auth/*) ---- */

  // 200 {email} + çerez; 401 tek mesaj, 429 hız sınırı, 422 alan boş
  function login(email, password) {
    return request("POST", "/api/auth/login", { email, password });
  }

  // 204; oturum yoksa da 204
  function logout() {
    return request("POST", "/api/auth/logout");
  }

  // 200 {email}; oturum yoksa ya da süresi dolduysa 401
  function me() {
    return request("GET", "/api/auth/me");
  }

  /* ---- Yönetim: kategori (KARARLAR §7: /api/admin/categories) ---- */
  // Yazma isteklerinde tarayıcı Origin başlığını kendisi ekler (403 FORBIDDEN_ORIGIN).

  // [admin kategori] pasifler dahil, sort_order sonra id sırası
  function adminListCategories() {
    return request("GET", "/api/admin/categories?status=all");
  }

  // {name, sort_order} -> 201 admin kategori; 409 NAME_EXISTS
  function adminCreateCategory(name, sortOrder) {
    return request("POST", "/api/admin/categories", { name, sort_order: sortOrder });
  }

  // {name, sort_order} -> 200; 404, 409 NAME_EXISTS
  function adminUpdateCategory(id, name, sortOrder) {
    return request("PUT", `/api/admin/categories/${encodeURIComponent(id)}`, {
      name,
      sort_order: sortOrder,
    });
  }

  // 200; 409 IN_USE (aktif yemeği olan kategori, BR-6)
  function adminDeactivateCategory(id) {
    return request("POST", `/api/admin/categories/${encodeURIComponent(id)}/deactivate`);
  }

  function adminActivateCategory(id) {
    return request("POST", `/api/admin/categories/${encodeURIComponent(id)}/activate`);
  }

  /* ---- Yönetim: malzemeler (KARARLAR §7, §7.3, §7.4) ---- */

  // [admin malzeme] pasifler dahil, id sırası. Tek malzeme getiren uç yok;
  // form da bu listeden bulur (sözleşme dışı uç eklenmez).
  function adminListIngredients() {
    return request("GET", "/api/admin/ingredients");
  }

  // body: {name, no_allergen_declared, allergens: [{allergen_id, risk_level}]}
  // 201 admin malzeme; 422 (BR-4, unknown_reference, duplicate), 409 (NAME_EXISTS, INACTIVE_DEPENDENCY)
  function adminCreateIngredient(body) {
    return request("POST", "/api/admin/ingredients", body);
  }

  function adminUpdateIngredient(id, body) {
    return request("PUT", `/api/admin/ingredients/${encodeURIComponent(id)}`, body);
  }

  // 409 IN_USE (details: aktif yemekler, BR-6)
  function adminDeactivateIngredient(id) {
    return request("POST", `/api/admin/ingredients/${encodeURIComponent(id)}/deactivate`);
  }

  // 409 INACTIVE_DEPENDENCY (details: pasif alerjenler)
  function adminActivateIngredient(id) {
    return request("POST", `/api/admin/ingredients/${encodeURIComponent(id)}/activate`);
  }

  /* ---- Yönetim: alerjenler ---- */

  // [admin alerjen] pasifler dahil (malzeme formu ve W6)
  function adminListAllergens() {
    return request("GET", "/api/admin/allergens");
  }

  // body: {name, official_name, aliases[]}. Yeni alerjen her zaman ek alerjendir.
  // 201; 422 (ad, aliases), 409 NAME_EXISTS
  function adminCreateAllergen(body) {
    return request("POST", "/api/admin/allergens", body);
  }

  // Yönetmelik alerjeninde ad ve resmî ad aynen geri gönderilir; farklıysa 409 REGULATED.
  function adminUpdateAllergen(id, body) {
    return request("PUT", `/api/admin/allergens/${encodeURIComponent(id)}`, body);
  }

  // 409 REGULATED (yönetmelik) ya da IN_USE (details: aktif malzemeler, BR-6)
  function adminDeactivateAllergen(id) {
    return request("POST", `/api/admin/allergens/${encodeURIComponent(id)}/deactivate`);
  }

  function adminActivateAllergen(id) {
    return request("POST", `/api/admin/allergens/${encodeURIComponent(id)}/activate`);
  }

  window.SafeMenuApi = {
    request,
    getAllergens,
    searchAllergens,
    login,
    logout,
    me,
    adminListIngredients,
    adminCreateIngredient,
    adminUpdateIngredient,
    adminDeactivateIngredient,
    adminActivateIngredient,
    adminListAllergens,
    adminCreateAllergen,
    adminUpdateAllergen,
    adminDeactivateAllergen,
    adminActivateAllergen,
    adminListCategories,
    adminCreateCategory,
    adminUpdateCategory,
    adminDeactivateCategory,
    adminActivateCategory,
  };
})();
