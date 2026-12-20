/*
 * W4b/c: Yemek ekleme ve düzenleme (SDD §6.2 W4b; SRS FR-2.4..FR-2.7;
 * KARARLAR §7.3, §7.4, §8; BR-2, BR-5, BR-7, BR-12).
 *
 * Adres: /admin/yemekler/duzenle/        -> yeni yemek (POST)
 *        /admin/yemekler/duzenle/?id=N   -> düzenleme (PUT)
 * Tek kayıt getiren uç nokta yok; yemek GET /api/admin/meals listesinden bulunur.
 *
 * Alerjen önizlemesi yalnızca gösterilir: malzeme seçimi her değiştiğinde
 * POST /api/admin/meals/preview-allergens çağrılır ve sunucunun döndüğü
 * contains / trace listeleri çizilir. Tarayıcı alerjen hesaplamaz, önizleme
 * hiçbir şey kaydetmez. Geç gelen eski önizleme yenisinin üstüne yazılmaz.
 *
 * Stok anahtarı (düzenlemede) PATCH /{id}/availability ile hemen kaydedilir,
 * çünkü PUT is_available'ı değiştirmez (KARARLAR §7.4).
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const LIST_URL = "/admin/yemekler/";
  const NAME_MAX = 100;
  const DESCRIPTION_MAX = 500;
  const PRICE_PATTERN = /^\d{1,8}(\.\d{1,2})?$/; // NUMERIC(10,2)
  const PREVIEW_DELAY_MS = 150;
  const OPTION_LIMIT = 30;

  const MSG = {
    // SDD §6.2 mesaj tablosu
    ingredientRequired: "En az bir malzeme seçin.",
    imageHttps: "Fotoğraf adresi https:// ile başlamalı.",
    // Ceylin'in listesi (KARARLAR §7.4)
    nameExists: "Bu adla bir yemek zaten var.",
    // Sözlükte yok, bu ekran için önerildi (PR'da sorulacak)
    nameRequired: "Ad boş olamaz.",
    nameTooLong: `Ad en çok ${NAME_MAX} karakter olabilir.`,
    categoryRequired: "Kategori seçin.",
    categoryUnknown: "Seçilen kategori artık yok. Sayfayı yenileyin.",
    priceRequired: "Fiyat girin.",
    priceInvalid: "Fiyatı sayı olarak girin, ör. 45 ya da 45,50.",
    priceNegative: "Fiyat 0 ya da daha büyük olmalı.",
    descriptionTooLong: `Açıklama en çok ${DESCRIPTION_MAX} karakter olabilir.`,
    imageTooLong: "Fotoğraf adresi en çok 500 karakter olabilir.",
    ingredientDuplicate: "Aynı malzeme iki kez seçilemez.",
    ingredientUnknown: "Seçilen malzemelerden biri artık yok. Sayfayı yenileyin.",
    inactiveDependency: "Pasif kayıt seçilemez. Önce şunları aktifleştirin ya da çıkarın:",
    blocked: "Yemeğin kategorisi ya da malzemelerinden biri pasif. Önce bunları aktifleştirin:",
    confirmDeactivate: (name) => `"${name}" menüden kalkar. Sonra yeniden aktifleştirebilirsiniz.`,
    noOptions: "Eşleşen malzeme yok.",
    previewEmpty: "Malzeme seçince alerjenler burada görünür.",
    previewNone: "Seçilen malzemelerde alerjen kaydı yok.",
    previewFailed: "Önizleme alınamadı. Malzeme seçimini değiştirince yeniden denenir.",
    invalid: "Girilen bilgiler geçersiz.",
    loadFailed: "Yemek bilgileri yüklenemedi. Sayfayı yenileyin.",
    notFound: "Yemek bulunamadı.",
    saveFailed: "Kaydedilemedi. Tekrar deneyin.",
    stockFailed: "Stok değiştirilemedi. Tekrar deneyin.",
    // Sprint 3 B3-8: kaydedilmemiş değişiklik "Pasife al" ile kayboluyordu.
    unsavedChanges: "Kaydedilmemiş değişiklikler var. Önce Kaydet'e basın ya da sayfayı yenileyip değişikliklerden vazgeçin.",
  };

  const ENTITY = { category: "Kategori", ingredient: "Malzeme", meal: "Yemek" };

  const $ = (id) => document.getElementById(id);
  const els = {
    title: $("form-title"),
    error: $("page-error"),
    form: $("meal-form"),
    name: $("name"),
    nameError: $("name-error"),
    category: $("category"),
    categoryError: $("category-error"),
    price: $("price"),
    priceError: $("price-error"),
    description: $("description"),
    descriptionCount: $("description-count"),
    descriptionError: $("description-error"),
    imageUrl: $("image-url"),
    imageError: $("image-error"),
    photo: $("photo-preview"),
    picker: $("ingredient-picker"),
    picked: $("picked-list"),
    search: $("ingredient-search"),
    options: $("ingredient-options"),
    ingredientError: $("ingredient-error"),
    previewBody: $("preview-body"),
    preview: $("allergen-preview"),
    state: $("meal-state"),
    stock: $("stock-switch"),
    stockTitle: $("stock-title"),
    statusPill: $("status-pill"),
    newNote: $("new-note"),
    save: $("save-btn"),
    toggle: $("toggle-btn"),
    confirm: $("confirm-dialog"),
    confirmText: $("confirm-text"),
    blocked: $("blocked-dialog"),
    blockedText: $("blocked-text"),
    blockedList: $("blocked-list"),
    reopen: $("reopen-dialog"),
    reopenName: $("reopen-name"),
  };

  const editId = Number(new URLSearchParams(window.location.search).get("id")) || null;
  let meal = null; // düzenlenen yemek (yenide null)
  let categories = [];
  let ingredients = []; // admin malzeme listesi
  let picked = []; // [{id, name, is_active}]
  let activeOption = -1;
  let previewSeq = 0;
  let previewTimer = null;

  /* ---------------- Yardımcılar ---------------- */

  function el(tag, className, text) {
    const node = document.createElement(tag);
    if (className) {
      node.className = className;
    }
    if (text !== undefined) {
      node.textContent = text;
    }
    return node;
  }

  function showPageError(text, items) {
    els.error.replaceChildren();
    if (text) {
      els.error.append(el("span", null, text));
      if (items && items.length) {
        const list = el("ul", "blocked-list");
        items.forEach((t) => list.append(el("li", null, t)));
        els.error.append(list);
      }
    }
    els.error.hidden = !text;
  }

  function setFieldError(node, text) {
    node.textContent = text || "";
    node.hidden = !text;
    const field = node.closest(".field, .ingredient-picker");
    if (field) {
      field.classList.toggle("has-error", Boolean(text));
    }
  }

  function goToList(id) {
    window.location.href = id ? `${LIST_URL}?kaydedildi=${encodeURIComponent(id)}` : LIST_URL;
  }

  function describeDetails(details) {
    return details.map((d) => `${ENTITY[d.entity_type] || "Kayıt"}: ${d.name}`);
  }

  // "45,50" ya da "45.50" -> "45.50" (metin: sunucu Decimal alır, kayan nokta
  // yuvarlaması olmaz); geçersizse null
  function parsePrice(text) {
    const value = text.trim().replace(/\s/g, "").replace(",", ".");
    return PRICE_PATTERN.test(value) ? Number(value).toFixed(2) : null;
  }

  function formatPrice(value) {
    return Number(value).toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2, useGrouping: false });
  }

  /* ---------------- Fotoğraf önizlemesi (BR-12) ---------------- */

  function renderPhoto() {
    const url = els.imageUrl.value.trim();
    const icon = el("span", "meal-photo-icon", "🍽️");
    icon.setAttribute("aria-hidden", "true");
    if (!url.startsWith("https://")) {
      els.photo.replaceChildren(icon);
      return;
    }
    const img = el("img");
    img.alt = "";
    img.decoding = "async";
    img.addEventListener("load", () => img.classList.add("is-loaded"));
    img.addEventListener("error", () => img.replaceWith(icon));
    img.src = url;
    els.photo.replaceChildren(img);
  }

  /* ---------------- Malzeme seçimi (aramalı çoklu seçim) ---------------- */

  function renderPicked() {
    const items = picked.map((ing, i) => {
      const li = el("li", ing.is_active ? "tag" : "tag is-inactive");
      li.append(el("span", "tag-text", ing.is_active ? ing.name : `${ing.name} (pasif)`));
      const remove = el("button", "tag-remove", "×");
      remove.type = "button";
      remove.dataset.index = String(i);
      remove.setAttribute("aria-label", `${ing.name} malzemesini çıkar`);
      li.append(remove);
      return li;
    });
    els.picked.replaceChildren(...items);
    els.picked.hidden = picked.length === 0;
  }

  function availableOptions() {
    const q = admin.searchKey(els.search.value);
    const chosen = new Set(picked.map((p) => p.id));
    return ingredients
      .filter((g) => g.is_active && !chosen.has(g.id) && (!q || admin.searchKey(g.name).includes(q)))
      .slice(0, OPTION_LIMIT);
  }

  function setActiveOption(index) {
    const nodes = els.options.querySelectorAll("[role=option]");
    activeOption = nodes.length ? Math.max(0, Math.min(index, nodes.length - 1)) : -1;
    nodes.forEach((node, i) => node.setAttribute("aria-selected", String(i === activeOption)));
    const current = nodes[activeOption];
    if (current) {
      els.search.setAttribute("aria-activedescendant", current.id);
      current.scrollIntoView({ block: "nearest" });
    } else {
      els.search.removeAttribute("aria-activedescendant");
    }
  }

  function openOptions() {
    const list = availableOptions();
    const nodes = list.map((g) => {
      const li = el("li", "picker-option", g.name);
      li.id = `ingredient-option-${g.id}`;
      li.setAttribute("role", "option");
      li.dataset.id = String(g.id);
      return li;
    });
    if (!nodes.length) {
      const li = el("li", "picker-empty", MSG.noOptions);
      li.setAttribute("aria-disabled", "true");
      nodes.push(li);
    }
    els.options.replaceChildren(...nodes);
    els.options.hidden = false;
    els.search.setAttribute("aria-expanded", "true");
    setActiveOption(list.length ? 0 : -1);
  }

  function closeOptions() {
    els.options.hidden = true;
    els.search.setAttribute("aria-expanded", "false");
    els.search.removeAttribute("aria-activedescendant");
    activeOption = -1;
  }

  function addIngredient(id) {
    const ing = ingredients.find((g) => g.id === id);
    if (!ing || picked.some((p) => p.id === id)) {
      return;
    }
    picked.push({ id: ing.id, name: ing.name, is_active: ing.is_active });
    els.search.value = "";
    setFieldError(els.ingredientError, "");
    renderPicked();
    els.picked.lastElementChild?.classList.add("is-new");
    openOptions();
    schedulePreview();
  }

  function removeIngredient(index) {
    picked.splice(index, 1);
    renderPicked();
    const buttons = els.picked.querySelectorAll(".tag-remove");
    (buttons[Math.min(index, buttons.length - 1)] || els.search).focus();
    schedulePreview();
  }

  /* ---------------- Alerjen önizlemesi (FR-2.5, BR-2) ---------------- */

  function chipGroup(title, items, className) {
    const group = el("div", "preview-group");
    group.append(el("h3", null, title));
    const list = el("ul", "preview-chips");
    items.forEach((a) => list.append(el("li", `a-chip ${className}`, a.name)));
    group.append(list);
    return group;
  }

  function renderPreview(result) {
    if (!picked.length) {
      els.previewBody.replaceChildren(el("p", "preview-empty", MSG.previewEmpty));
      return;
    }
    if (!result.contains.length && !result.trace.length) {
      els.previewBody.replaceChildren(el("p", "preview-empty", MSG.previewNone));
      return;
    }
    const parts = [];
    if (result.contains.length) {
      parts.push(chipGroup("İçerir", result.contains, "a-chip-contains"));
    }
    if (result.trace.length) {
      parts.push(chipGroup("Eser miktarda içerebilir", result.trace, "a-chip-trace"));
    }
    els.previewBody.replaceChildren(...parts);
  }

  async function loadPreview() {
    const seq = ++previewSeq;
    const ids = picked.map((p) => p.id);
    els.preview.classList.add("is-loading");
    try {
      const result = await api.adminPreviewMealAllergens(ids);
      if (seq !== previewSeq) {
        return;
      }
      renderPreview(result);
    } catch (err) {
      if (seq !== previewSeq || admin.handleAuthError(err)) {
        return;
      }
      els.previewBody.replaceChildren(el("p", "preview-empty is-error", MSG.previewFailed));
    } finally {
      if (seq === previewSeq) {
        els.preview.classList.remove("is-loading");
      }
    }
  }

  function schedulePreview() {
    window.clearTimeout(previewTimer);
    previewTimer = window.setTimeout(loadPreview, PREVIEW_DELAY_MS);
  }

  /* ---------------- Kaydetme ---------------- */

  function clearErrors() {
    showPageError("");
    [els.nameError, els.categoryError, els.priceError, els.descriptionError, els.imageError, els.ingredientError]
      .forEach((node) => setFieldError(node, ""));
  }

  function readForm() {
    const description = els.description.value.trim();
    const imageUrl = els.imageUrl.value.trim();
    return {
      name: els.name.value.replace(/\s+/g, " ").trim(),
      description: description || null,
      price: parsePrice(els.price.value),
      image_url: imageUrl || null,
      category_id: Number(els.category.value) || null,
      ingredient_ids: picked.map((p) => p.id),
    };
  }

  function validate(body) {
    let ok = true;
    const fail = (node, text) => {
      setFieldError(node, text);
      ok = false;
    };
    if (!body.name) {
      fail(els.nameError, MSG.nameRequired);
    } else if (body.name.length > NAME_MAX) {
      fail(els.nameError, MSG.nameTooLong);
    }
    if (!body.category_id) {
      fail(els.categoryError, MSG.categoryRequired);
    }
    if (!els.price.value.trim()) {
      fail(els.priceError, MSG.priceRequired);
    } else if (body.price === null) {
      fail(els.priceError, MSG.priceInvalid);
    }
    if (body.description && body.description.length > DESCRIPTION_MAX) {
      fail(els.descriptionError, MSG.descriptionTooLong);
    }
    if (body.image_url && !body.image_url.startsWith("https://")) {
      fail(els.imageError, MSG.imageHttps);
    }
    if (!body.ingredient_ids.length) {
      fail(els.ingredientError, MSG.ingredientRequired);
    }
    return ok;
  }

  function focusFirstError() {
    const field = els.form.querySelector(".has-error");
    const target = field && field.querySelector("input, select, textarea");
    if (target) {
      target.focus();
    } else if (!els.error.hidden) {
      els.error.scrollIntoView({ block: "center" });
    }
  }

  // 422 fields -> alan altı mesajları (KARARLAR §7.2: tanınmayan rule için genel mesaj)
  function show422(err) {
    let shown = false;
    err.fields.forEach(({ field, rule }) => {
      const base = field.split(/[[.]/)[0];
      shown = true;
      if (base === "name") {
        setFieldError(els.nameError, rule === "string_too_long" ? MSG.nameTooLong : MSG.nameRequired);
      } else if (base === "category_id") {
        setFieldError(els.categoryError, rule === "unknown_reference" ? MSG.categoryUnknown : MSG.categoryRequired);
      } else if (base === "price") {
        setFieldError(els.priceError,
          rule === "greater_than_equal" ? MSG.priceNegative : rule === "missing" ? MSG.priceRequired : MSG.priceInvalid);
      } else if (base === "description") {
        setFieldError(els.descriptionError, MSG.descriptionTooLong);
      } else if (base === "image_url") {
        setFieldError(els.imageError, rule === "string_too_long" ? MSG.imageTooLong : MSG.imageHttps);
      } else if (base === "ingredient_ids") {
        const text = rule === "duplicate" ? MSG.ingredientDuplicate
          : rule === "unknown_reference" ? MSG.ingredientUnknown
          : MSG.ingredientRequired; // BR-5, too_short
        setFieldError(els.ingredientError, text);
      } else {
        shown = false;
      }
    });
    if (!shown) {
      showPageError(MSG.invalid);
    }
  }

  // 409 INACTIVE_DEPENDENCY: pasif kategori ya da malzeme (BR-7)
  function showInactiveDependency(err) {
    const ids = new Set(err.details.filter((d) => d.entity_type === "ingredient").map((d) => d.id));
    picked.forEach((p) => {
      if (ids.has(p.id)) {
        p.is_active = false;
      }
    });
    renderPicked();
    if (err.details.some((d) => d.entity_type === "category")) {
      setFieldError(els.categoryError, "Bu kategori pasif.");
    }
    if (ids.size) {
      setFieldError(els.ingredientError, "Pasif malzemeleri çıkarın.");
    }
    showPageError(MSG.inactiveDependency, describeDetails(err.details));
  }

  async function submit(event) {
    event.preventDefault();
    closeOptions();
    clearErrors();
    const body = readForm();
    if (!validate(body)) {
      focusFirstError();
      return;
    }
    els.save.disabled = true;
    try {
      const saved = meal ? await api.adminUpdateMeal(meal.id, body) : await api.adminCreateMeal(body);
      goToList(saved.id);
    } catch (err) {
      els.save.disabled = false;
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 422) {
        show422(err);
        focusFirstError();
      } else if (err.status === 409 && err.reason === "NAME_EXISTS") {
        const existing = err.details[0];
        if (existing && !existing.is_active) {
          askReopen(existing);
        } else {
          setFieldError(els.nameError, MSG.nameExists);
          els.name.focus();
        }
      } else if (err.status === 409 && err.reason === "INACTIVE_DEPENDENCY") {
        showInactiveDependency(err);
        els.error.scrollIntoView({ block: "center" });
      } else if (err.status === 404) {
        showPageError(MSG.notFound);
      } else {
        showPageError(MSG.saveFailed);
      }
    }
  }

  /* ---------------- Pencereler ---------------- */

  function dialogAnswer(dialog) {
    return new Promise((resolve) => {
      dialog.returnValue = "";
      dialog.addEventListener("close", () => resolve(dialog.returnValue), { once: true });
      dialog.showModal();
    });
  }

  function showBlocked(err) {
    els.blockedText.textContent = MSG.blocked;
    els.blockedList.replaceChildren(...describeDetails(err.details).map((t) => el("li", null, t)));
    els.blocked.showModal();
  }

  async function askReopen(existing) {
    els.reopenName.textContent = existing.name;
    if ((await dialogAnswer(els.reopen)) !== "yes") {
      return;
    }
    try {
      const saved = await api.adminActivateMeal(existing.id);
      goToList(saved.id);
    } catch (err) {
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 409 && err.reason === "INACTIVE_DEPENDENCY") {
        showBlocked(err);
      } else {
        showPageError(MSG.saveFailed);
      }
    }
  }

  // Formun açıldığı andaki hâli; "Pasife al" / "Aktifleştir" sayfadan çıkar,
  // bu yüzden kaydedilmemiş değişiklik varken çalışmaz (B3-8).
  let savedSnapshot = null;

  function formSnapshot() {
    return JSON.stringify([
      els.name.value,
      els.category.value,
      els.price.value,
      els.description.value,
      els.imageUrl.value,
      picked.map((p) => p.id),
    ]);
  }

  async function toggleActive() {
    showPageError("");
    if (savedSnapshot !== null && formSnapshot() !== savedSnapshot) {
      showPageError(MSG.unsavedChanges);
      els.error.scrollIntoView({ block: "center", behavior: "smooth" });
      return;
    }
    if (meal.is_active) {
      els.confirmText.textContent = MSG.confirmDeactivate(meal.name);
      if ((await dialogAnswer(els.confirm)) !== "yes") {
        return;
      }
    }
    els.toggle.disabled = true;
    try {
      const saved = meal.is_active ? await api.adminDeactivateMeal(meal.id) : await api.adminActivateMeal(meal.id);
      goToList(saved.id);
    } catch (err) {
      els.toggle.disabled = false;
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 409 && err.reason === "INACTIVE_DEPENDENCY") {
        showBlocked(err);
      } else {
        showPageError(MSG.saveFailed);
      }
    }
  }

  async function changeStock() {
    const wanted = els.stock.checked;
    els.stock.disabled = true;
    showPageError("");
    try {
      const saved = await api.adminSetMealAvailability(meal.id, wanted);
      meal.is_available = saved.is_available;
    } catch (err) {
      if (admin.handleAuthError(err)) {
        return;
      }
      showPageError(MSG.stockFailed);
    }
    renderState();
    els.stock.disabled = false;
  }

  function renderState() {
    els.stock.checked = meal.is_available;
    els.stockTitle.textContent = meal.is_available ? "Stokta var" : "Tükendi";
    els.statusPill.textContent = meal.is_active ? "Aktif" : "Pasif";
    els.statusPill.className = meal.is_active ? "status-pill is-on" : "status-pill is-off";
  }

  /* ---------------- Açılış ---------------- */

  function fillCategories() {
    // Aktif kategoriler; düzenlenen yemeğin kategorisi pasifse o da (işaretli) görünür.
    const options = categories
      .filter((c) => c.is_active || (meal && meal.category.id === c.id))
      .map((c) => {
        const option = el("option", null, c.is_active ? c.name : `${c.name} (pasif)`);
        option.value = String(c.id);
        return option;
      });
    els.category.append(...options);
  }

  function updateCount() {
    const n = els.description.value.length;
    els.descriptionCount.textContent = `${n} / ${DESCRIPTION_MAX}`;
  }

  function fill() {
    fillCategories();
    if (meal) {
      els.title.textContent = "Yemeği düzenle";
      document.title = `${meal.name} · Yemek · SafeMenu Yönetim`;
      els.name.value = meal.name;
      els.category.value = String(meal.category.id);
      els.price.value = formatPrice(meal.price);
      els.description.value = meal.description || "";
      els.imageUrl.value = meal.image_url || "";
      const byId = new Map(ingredients.map((g) => [g.id, g]));
      picked = meal.ingredients.map((g) => ({ id: g.id, name: g.name, is_active: byId.get(g.id)?.is_active ?? true }));
      els.state.hidden = false;
      renderState();
      els.toggle.hidden = false;
      els.toggle.textContent = meal.is_active ? "Pasife al" : "Aktifleştir";
      els.toggle.classList.toggle("btn-danger-quiet", meal.is_active);
      els.toggle.classList.toggle("btn-quiet", !meal.is_active);
    } else {
      els.newNote.hidden = false;
    }
    updateCount();
    renderPhoto();
    renderPicked();
    els.form.hidden = false;
    savedSnapshot = formSnapshot();
    loadPreview();
    els.name.focus();
  }

  async function load() {
    try {
      const [mealList, categoryList, ingredientList] = await Promise.all([
        editId ? api.adminListMeals({ status: "all" }) : Promise.resolve([]),
        api.adminListCategories(),
        api.adminListIngredients(),
      ]);
      categories = categoryList;
      ingredients = ingredientList;
      if (editId) {
        meal = mealList.find((m) => m.id === editId) || null;
        if (!meal) {
          showPageError(MSG.notFound);
          return;
        }
      }
      fill();
    } catch (err) {
      if (!admin.handleAuthError(err)) {
        showPageError(MSG.loadFailed);
      }
    }
  }

  /* ---------------- Olaylar ---------------- */

  // Liste yalnızca tıklayınca ya da yazınca açılır; odağın gelmesi açmaz
  // (son çip silinince odak buraya döner, liste Kaydet'in üstünü kapatmasın).
  els.search.addEventListener("click", openOptions);
  els.search.addEventListener("input", openOptions);
  els.search.addEventListener("keydown", (event) => {
    if (event.key === "ArrowDown") {
      event.preventDefault();
      if (els.options.hidden) {
        openOptions();
      } else {
        setActiveOption(activeOption + 1);
      }
    } else if (event.key === "ArrowUp") {
      event.preventDefault();
      setActiveOption(activeOption - 1);
    } else if (event.key === "Enter") {
      event.preventDefault(); // formu göndermesin
      const node = els.options.querySelectorAll("[role=option]")[activeOption];
      if (!els.options.hidden && node) {
        addIngredient(Number(node.dataset.id));
      }
    } else if (event.key === "Escape") {
      closeOptions();
    } else if (event.key === "Backspace" && !els.search.value && picked.length) {
      removeIngredient(picked.length - 1);
      els.search.focus();
    }
  });
  // mousedown: arama kutusu odağı kaybetmeden seçim yapılsın
  els.options.addEventListener("mousedown", (event) => {
    const node = event.target.closest("[role=option]");
    if (node) {
      event.preventDefault();
      addIngredient(Number(node.dataset.id));
    }
  });
  els.picker.addEventListener("focusout", (event) => {
    if (!els.picker.contains(event.relatedTarget)) {
      closeOptions();
    }
  });
  els.picked.addEventListener("click", (event) => {
    const button = event.target.closest(".tag-remove");
    if (button) {
      removeIngredient(Number(button.dataset.index));
    }
  });

  els.imageUrl.addEventListener("change", renderPhoto);
  els.imageUrl.addEventListener("input", () => setFieldError(els.imageError, ""));
  els.description.addEventListener("input", () => {
    updateCount();
    setFieldError(els.descriptionError, "");
  });
  els.name.addEventListener("input", () => setFieldError(els.nameError, ""));
  els.price.addEventListener("input", () => setFieldError(els.priceError, ""));
  els.category.addEventListener("change", () => setFieldError(els.categoryError, ""));
  els.stock.addEventListener("change", changeStock);
  els.toggle.addEventListener("click", toggleActive);
  els.form.addEventListener("submit", submit);

  admin.start("yemekler", load);
})();
