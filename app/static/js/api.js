/*
 * SafeMenu API katmanı. Sunucuyla konuşan TEK dosya (CLAUDE.md, KARARLAR §8):
 * tüm fetch çağrıları buradadır, ekran kodu fetch kullanmaz.
 *
 * Tek istek yardımcısı (request) ve tek hata yardımcısı (apiError) vardır;
 * müşteri, giriş ve yönetim çağrılarının hepsi bunları kullanır.
 *
 * Sözleşme: SDD §5.9 ve KARARLAR §7. Başarılı yanıt JSON olarak döner.
 * Başarısız yanıtta fonksiyon bir Error fırlatır:
 *   err.status  HTTP durum kodu (ağ hatasında 0)
 *   err.code    KARARLAR §7 hata kodu (VALIDATION_ERROR, UNAUTHENTICATED ...)
 *   err.fields  422'de [{field, rule}], yoksa []
 *   err.reason, err.details  409'da, yoksa null ve []
 */
(function () {
  "use strict";

  function apiError(status, data) {
    const body = data && typeof data === "object" ? data : {};
    const err = new Error(body.message || `HTTP ${status}`);
    err.status = status;
    err.code = body.code || (status === 0 ? "NETWORK_ERROR" : `HTTP_${status}`);
    err.fields = Array.isArray(body.fields) ? body.fields : [];
    err.reason = body.reason || null;
    err.details = Array.isArray(body.details) ? body.details : [];
    return err;
  }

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
      throw apiError(0, null);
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
      throw apiError(response.status, data);
    }
    return data;
  }

  /* ---- Herkese açık uç noktalar (çerezsiz) ---- */

  // [{id, name, aliases[]}], id sırası
  function getAllergens() {
    return request("GET", "/api/allergens");
  }

  // {matches: [{id, name}]}; boş dizi = tanımlı değil. 2-60 karakter, yoksa 422.
  function searchAllergens(query) {
    return request("POST", "/api/allergens/search", { query: String(query).trim() });
  }

  // [{id, name, sort_order}], sort_order sırası
  function getCategories() {
    return request("GET", "/api/categories");
  }

  // "Alerjim YOK": {generated_at, meals[]}, is_safe = null
  function getMeals() {
    return request("GET", "/api/meals");
  }

  // {generated_at, meals[]}; bilinmeyen/pasif alerjen kimliğinde 422 unknown_reference
  function filterMeals(allergenIds, hideTrace) {
    return request("POST", "/api/meals/filter", {
      allergen_ids: allergenIds,
      hide_trace: Boolean(hideTrace),
    });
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

  /* ---- Yönetim: yemekler (KARARLAR §7, §7.3, §7.4: /api/admin/meals) ---- */

  // {q, status} -> [admin yemeği]; q adda alt metin arar (sunucuda normalize),
  // status = all | active | inactive. Kategori sort_order, sonra id sırası.
  function adminListMeals({ q = "", status = "all" } = {}) {
    const query = new URLSearchParams({ q, status });
    return request("GET", `/api/admin/meals?${query}`);
  }

  // body: {name, description?, price, image_url?, category_id, ingredient_ids[]}
  // 201; 422 (BR-5, unknown_reference, alanlar), 409 NAME_EXISTS ya da INACTIVE_DEPENDENCY
  function adminCreateMeal(body) {
    return request("POST", "/api/admin/meals", body);
  }

  // Oluşturmayla aynı gövde; is_available bu yoldan değişmez. 404 de olabilir.
  function adminUpdateMeal(id, body) {
    return request("PUT", `/api/admin/meals/${encodeURIComponent(id)}`, body);
  }

  function adminDeactivateMeal(id) {
    return request("POST", `/api/admin/meals/${encodeURIComponent(id)}/deactivate`);
  }

  // 409 INACTIVE_DEPENDENCY: kategori ya da malzeme pasif (BR-7), details pasif kayıtlar
  function adminActivateMeal(id) {
    return request("POST", `/api/admin/meals/${encodeURIComponent(id)}/activate`);
  }

  // {is_available} -> 200 admin yemeği
  function adminSetMealAvailability(id, isAvailable) {
    return request("PATCH", `/api/admin/meals/${encodeURIComponent(id)}/availability`, {
      is_available: isAvailable,
    });
  }

  // {ingredient_ids} -> {contains: [{id, name}], trace: [{id, name}]}. Hiçbir şey
  // kaydetmez; alerjenler sunucuda türetilir (BR-2), tarayıcı hesaplamaz.
  function adminPreviewMealAllergens(ingredientIds) {
    return request("POST", "/api/admin/meals/preview-allergens", {
      ingredient_ids: ingredientIds,
    });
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
    request, // yönetim ekranlarının kendi uç noktaları için
    getAllergens,
    searchAllergens,
    getCategories,
    getMeals,
    filterMeals,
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
    adminListMeals,
    adminCreateMeal,
    adminUpdateMeal,
    adminDeactivateMeal,
    adminActivateMeal,
    adminSetMealAvailability,
    adminPreviewMealAllergens,
    adminListCategories,
    adminCreateCategory,
    adminUpdateCategory,
    adminDeactivateCategory,
    adminActivateCategory,
  };
})();
