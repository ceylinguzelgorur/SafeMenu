/*
 * W2: Menü (SDD §6.2; KARARLAR BR-8, BR-9, BR-11, BR-12, BR-15, BR-16).
 *
 * Bu ekran hiçbir alerjen ya da rozet kararı vermez. Hangi yemeğin
 * listeleneceğine ve is_safe değerine sunucu karar verir; ekran yalnızca
 * gelen yanıtı çizer:
 *   is_safe === true          -> "✓ Güvenli" rozeti
 *   trace_allergens dolu      -> "Eser miktarda içerebilir: …" etiketi
 *   is_available === false    -> gri kart, "Tükendi", rozet yok
 *   is_safe === null          -> "Alerjim YOK" yolu, rozet çizilmez
 *
 * Güvenlik: metin her zaman textContent ile yazılır; satır içi JS ve style yok.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const state = window.SafeMenuState;

  // W1 sayfası. Sunucunun sayfa adresleri app/main.py'de belirlenir; değişirse
  // yalnızca burası ve HTML'deki bağlantılar güncellenir.
  const HOME_URL = "/";

  const MSG = {
    // SDD §6.3 mesaj sözlüğü
    noFilter: "Filtre yok, tüm menü gösteriliyor",
    // KARARLAR v0.11 §8 madde 2
    unmatched: (terms) => `Kapsanmıyor: ${terms}. Bu menü bu terimlere göre filtrelenmedi. Lütfen personele danışın.`,
    // KARARLAR v0.11 §8 madde 1 ve 5
    safe: "Güvenli",
    safeWithUnmatched: "Seçtiklerinize göre güvenli",
    emptyFiltered: "Seçimlerinize uygun yemek bulunamadı.",
    emptyCategory: "Bu kategoride şu an yemek yok.",
    emptyMenu: "Menüde şu an yemek yok.",
    menuTime: (hhmm) => `Menü: ${hhmm} itibarıyla`,
    // SDD §5.9: filtrede bilinmeyen ya da pasif alerjen kimliği (422 unknown_reference)
    allergensChanged: "Alerjen listesi güncellendi, lütfen yeniden seçin",
    // Sözlükte yok, bu ekran için önerildi (PR'da sorulacak)
    loadFailed: "Menü yüklenemedi. Bağlantınızı kontrol edip Yenile'ye basın.",
  };

  const ALL_TAB = "all";

  const els = {
    statusText: document.getElementById("filter-status-text"),
    changeLink: document.getElementById("filter-change"),
    unmatched: document.getElementById("unmatched-warning"),
    error: document.getElementById("menu-error"),
    errorText: document.getElementById("menu-error-text"),
    errorLink: document.getElementById("menu-error-link"),
    tabList: document.getElementById("tab-list"),
    meals: document.getElementById("meals"),
    mealList: document.getElementById("meal-list"),
    empty: document.getElementById("empty-state"),
    emptyText: document.getElementById("empty-text"),
    emptyChange: document.getElementById("empty-change"),
    detail: document.getElementById("meal-detail"),
    time: document.getElementById("menu-time"),
    refreshBtn: document.getElementById("refresh-btn"),
  };

  const selected = state.getSelected(); // null | [] | [id, ...]
  const hideTrace = state.getHideTrace();
  const filterActive = Array.isArray(selected) && selected.length > 0;
  // v0.11: listede terim varken yalnızca rozet METNİ değişir; rozeti yine
  // sunucudaki is_safe çizer, tarayıcı alerjen hesabı yapmaz.
  const hasUnmatched = state.getUnmatched().length > 0;

  let categories = []; // [{id, name, sort_order}]
  let meals = []; // son yanıtın meals dizisi
  let activeTab = ALL_TAB;

  /* ---------------- Biçimlendirme (yalnızca gösterim) ---------------- */

  // "250.00" -> "250 TL", "250.50" -> "250,50 TL" (SDD §6: sayı, boşluk, TL)
  function formatPrice(price) {
    const value = Number(price);
    if (!Number.isFinite(value)) {
      return "";
    }
    const text = Number.isInteger(value)
      ? String(value)
      : value.toLocaleString("tr-TR", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
    return `${text} TL`;
  }

  // generated_at (UTC) -> İstanbul saatiyle "hh:mm"
  function formatTime(isoString) {
    const date = new Date(isoString);
    if (Number.isNaN(date.getTime())) {
      return "";
    }
    return new Intl.DateTimeFormat("tr-TR", {
      hour: "2-digit",
      minute: "2-digit",
      timeZone: "Europe/Istanbul",
    }).format(date);
  }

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

  /* ---------------- Üst bölüm ---------------- */

  function renderStatus(allergenNames, allergenCount) {
    if (!filterActive) {
      els.statusText.textContent = MSG.noFilter;
      // KARARLAR v0.10 (D7): "Alerjim YOK" yolunda da W1'e dönüş bağlantısı var.
      els.changeLink.textContent = "Alerjen seç";
      els.changeLink.hidden = false;
      return;
    }
    const names = allergenCount > 0 && selected.length === allergenCount
      ? `${allergenCount} alerjenin tamamı`
      : allergenNames.join(", ");
    const trace = hideTrace ? "gizli" : "gösteriliyor";
    // Seçilen kimlikler artık listede yoksa (422 unknown_reference) ad
    // gösterilemez; boş "Filtre aktif: ·" yerine adsız yazılır.
    const label = names ? `Filtre aktif: ${names}` : "Filtre aktif";
    els.statusText.textContent = `${label} · Eser miktar: ${trace}`;
    els.changeLink.textContent = "Filtreyi değiştir";
    els.changeLink.hidden = false;
  }

  function renderUnmatched() {
    const terms = state.getUnmatched();
    els.unmatched.hidden = terms.length === 0;
    els.unmatched.textContent = terms.length ? `⚠ ${MSG.unmatched(terms.join(", "))}` : "";
  }

  function showError(text, withChangeLink) {
    els.errorText.textContent = text;
    els.errorLink.hidden = !withChangeLink;
    els.error.hidden = false;
  }

  /* ---------------- Sekmeler ---------------- */

  function renderTabs() {
    const tabs = [{ id: ALL_TAB, name: "Tümü" }, ...categories];
    const buttons = tabs.map((tab) => {
      const btn = el("button", "tab", tab.name);
      btn.type = "button";
      btn.setAttribute("role", "tab");
      btn.dataset.tab = String(tab.id);
      const isActive = String(tab.id) === String(activeTab);
      btn.setAttribute("aria-selected", String(isActive));
      btn.tabIndex = isActive ? 0 : -1;
      return btn;
    });
    els.tabList.replaceChildren(...buttons);
  }

  // Sekme değişimi istemcide yapılır (SDD §6.2); yeni istek atılmaz.
  els.tabList.addEventListener("click", (event) => {
    const btn = event.target instanceof Element ? event.target.closest(".tab") : null;
    if (!btn) {
      return;
    }
    activeTab = btn.dataset.tab === ALL_TAB ? ALL_TAB : Number(btn.dataset.tab);
    renderTabs();
    renderMeals();
  });

  // Ok tuşlarıyla sekmeler arasında gezinme (erişilebilirlik).
  els.tabList.addEventListener("keydown", (event) => {
    if (event.key !== "ArrowRight" && event.key !== "ArrowLeft") {
      return;
    }
    const tabs = Array.from(els.tabList.querySelectorAll(".tab"));
    const index = tabs.indexOf(document.activeElement);
    if (index === -1) {
      return;
    }
    const step = event.key === "ArrowRight" ? 1 : -1;
    const next = tabs[(index + step + tabs.length) % tabs.length];
    next.click();
    els.tabList.querySelector(`.tab[data-tab="${next.dataset.tab}"]`).focus();
  });

  /* ---------------- Yemek kartları ---------------- */

  function photoFor(meal) {
    const box = el("div", "meal-photo");
    const fallback = el("span", "meal-photo-icon", "🍽️");
    fallback.setAttribute("aria-hidden", "true");

    // BR-12: yalnızca https; boşsa ya da yüklenemezse varsayılan ikon.
    if (typeof meal.image_url === "string" && meal.image_url.startsWith("https://")) {
      const img = document.createElement("img");
      img.src = meal.image_url;
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.addEventListener("error", () => img.replaceWith(fallback));
      // Fotoğraf inince yumuşakça belirir (CSS: .meal-photo img.is-loaded).
      img.addEventListener("load", () => img.classList.add("is-loaded"));
      box.append(img);
    } else {
      box.append(fallback);
    }
    return box;
  }

  function badgeFor(meal) {
    if (meal.is_available === false) {
      return el("span", "badge badge-soldout", "Tükendi");
    }
    if (meal.is_safe === true) {
      const badge = el("span", "badge badge-safe");
      const icon = el("span", "", "✓");
      icon.setAttribute("aria-hidden", "true");
      badge.append(icon, document.createTextNode(` ${hasUnmatched ? MSG.safeWithUnmatched : MSG.safe}`));
      return badge;
    }
    if (Array.isArray(meal.trace_allergens) && meal.trace_allergens.length > 0) {
      const names = meal.trace_allergens.map((a) => a.name).join(", ");
      return el("span", "badge badge-trace", `Eser miktarda içerebilir: ${names}`);
    }
    return null; // is_safe null ("Alerjim YOK") ya da false: rozet çizilmez
  }

  function mealCard(meal) {
    const body = el("div", "meal-body");
    // Kartın tamamı ayrıntıyı açar; başlıktaki düğme klavye ve ekran okuyucu içindir.
    const title = el("h2", "meal-name");
    const open = el("button", "meal-open", meal.name);
    open.type = "button";
    open.dataset.mealId = String(meal.id);
    open.setAttribute("aria-haspopup", "dialog");
    title.append(open);
    body.append(title);

    // v0.11 §8 madde 6: açıklama doluysa ad ile "İçerik" arasında.
    if (typeof meal.description === "string" && meal.description.trim() !== "") {
      body.append(el("p", "meal-description", meal.description));
    }

    if (Array.isArray(meal.ingredients) && meal.ingredients.length > 0) {
      body.append(el("p", "meal-ingredients", `İçerik: ${meal.ingredients.join(", ")}`));
    }

    const footer = el("div", "meal-footer");
    footer.append(el("span", "meal-price", formatPrice(meal.price)));
    const badge = badgeFor(meal);
    if (badge) {
      footer.append(badge);
    }
    body.append(footer);

    const li = el("li", meal.is_available === false ? "meal is-soldout" : "meal");
    li.append(photoFor(meal), body);
    return li;
  }

  function renderMeals() {
    const visible = activeTab === ALL_TAB
      ? meals
      : meals.filter((m) => m.category && m.category.id === activeTab);

    els.mealList.replaceChildren(...visible.map(mealCard));
    els.empty.hidden = visible.length > 0;
    if (visible.length === 0) {
      // v0.11 §8 madde 5: mesaj yola göre değişir.
      if (filterActive) {
        els.emptyText.textContent = MSG.emptyFiltered;
        els.emptyChange.hidden = false;
      } else {
        els.emptyText.textContent = meals.length === 0 ? MSG.emptyMenu : MSG.emptyCategory;
        els.emptyChange.hidden = true;
      }
    }
    els.meals.setAttribute("aria-busy", "false");
  }

  // İlk yüklemede boş ekran yerine yer tutucu kartlar (süs, ekran okuyucudan gizli).
  function skeletonCards() {
    return [1, 2, 3].map(() => {
      const li = el("li", "meal is-skeleton");
      li.setAttribute("aria-hidden", "true");
      const body = el("div", "meal-body");
      body.append(el("span", "skeleton-bar"), el("span", "skeleton-bar is-short"));
      li.append(el("div", "meal-photo"), body);
      return li;
    });
  }

  /* ---------------- Yemek ayrıntısı ---------------- */
  // Yalnızca API'nin zaten verdiği alanlar gösterilir (ad, kategori, fiyat,
  // açıklama, malzemeler, rozet). Tarayıcı alerjen ya da güvenlik hesabı yapmaz.

  const detail = {
    photo: document.getElementById("detail-photo"),
    category: document.getElementById("detail-category"),
    name: document.getElementById("detail-name"),
    price: document.getElementById("detail-price"),
    badge: document.getElementById("detail-badge"),
    description: document.getElementById("detail-description"),
    ingredientsTitle: document.getElementById("detail-ingredients-title"),
    ingredients: document.getElementById("detail-ingredients"),
    note: document.getElementById("detail-note"),
  };

  let lastOpener = null;

  function openDetail(meal, opener) {
    if (!els.detail || typeof els.detail.showModal !== "function") {
      return;
    }
    lastOpener = opener;
    detail.photo.replaceChildren(photoFor(meal));
    detail.category.textContent = meal.category && meal.category.name ? meal.category.name : "";
    detail.category.hidden = detail.category.textContent === "";
    detail.name.textContent = meal.name;
    detail.price.textContent = formatPrice(meal.price);

    const badge = badgeFor(meal);
    detail.badge.replaceChildren(...(badge ? [badge] : []));
    detail.badge.hidden = !badge;

    const hasDescription = typeof meal.description === "string" && meal.description.trim() !== "";
    detail.description.textContent = hasDescription ? meal.description : "";
    detail.description.hidden = !hasDescription;

    const items = Array.isArray(meal.ingredients) ? meal.ingredients : [];
    detail.ingredients.replaceChildren(...items.map((name) => el("li", "", name)));
    detail.ingredients.hidden = items.length === 0;
    detail.ingredientsTitle.hidden = items.length === 0;

    // Kapsanmayan terim varsa ayrıntıda da aynı uyarı (v0.11 §8 madde 2).
    const terms = state.getUnmatched();
    detail.note.textContent = terms.length ? `⚠ ${MSG.unmatched(terms.join(", "))}` : "";
    detail.note.hidden = terms.length === 0;

    els.detail.showModal();
    els.detail.scrollTop = 0;
  }

  if (els.detail) {
    els.mealList.addEventListener("click", (event) => {
      const card = event.target instanceof Element ? event.target.closest(".meal:not(.is-skeleton)") : null;
      if (!card) {
        return;
      }
      const opener = card.querySelector(".meal-open");
      const meal = meals.find((m) => String(m.id) === opener.dataset.mealId);
      if (meal) {
        openDetail(meal, opener);
      }
    });

    // Arka plana dokununca kapanır.
    els.detail.addEventListener("click", (event) => {
      if (event.target === els.detail) {
        els.detail.close();
      }
    });

    // Kapanınca odak açan karta döner.
    els.detail.addEventListener("close", () => {
      if (lastOpener && document.contains(lastOpener)) {
        lastOpener.focus();
      }
    });
  }

  /* ---------------- Veri ---------------- */

  async function loadMenu() {
    els.error.hidden = true;
    els.refreshBtn.disabled = true;
    els.refreshBtn.classList.add("is-busy");
    els.meals.setAttribute("aria-busy", "true");
    if (meals.length === 0) {
      els.mealList.replaceChildren(...skeletonCards());
      els.empty.hidden = true;
    }

    try {
      const response = filterActive
        ? await api.filterMeals(selected, hideTrace)
        : await api.getMeals();
      meals = Array.isArray(response.meals) ? response.meals : [];
      els.time.textContent = MSG.menuTime(formatTime(response.generated_at));
      // Saat güncellendi: kısa bir vurgu.
      els.time.classList.remove("is-fresh");
      window.requestAnimationFrame(() => els.time.classList.add("is-fresh"));
      renderMeals();
    } catch (err) {
      meals = [];
      els.mealList.replaceChildren();
      els.empty.hidden = true;
      const changed = err.status === 422
        && err.fields.some((f) => f.rule === "unknown_reference");
      showError(changed ? MSG.allergensChanged : MSG.loadFailed, changed);
    } finally {
      els.refreshBtn.disabled = false;
      els.refreshBtn.classList.remove("is-busy");
    }
  }

  async function loadHeader() {
    // Durum çubuğundaki adlar ve sekmeler için. Biri gelmezse menü yine çizilir.
    const [allergenResult, categoryResult] = await Promise.allSettled([
      filterActive ? api.getAllergens() : Promise.resolve([]),
      api.getCategories(),
    ]);

    const allergens = allergenResult.status === "fulfilled" ? allergenResult.value : [];
    const byId = new Map(allergens.map((a) => [a.id, a.name]));
    const names = filterActive ? selected.map((id) => byId.get(id)).filter(Boolean) : [];
    renderStatus(names, allergens.length);

    categories = categoryResult.status === "fulfilled" ? categoryResult.value : [];
    renderTabs();
  }

  els.refreshBtn.addEventListener("click", loadMenu);

  /* ---------------- Açılış ---------------- */

  // Seçimsiz açılırsa W1'e dön (SDD §6.1). [] = "Alerjim YOK", null = hiç seçilmedi.
  if (selected === null) {
    window.location.replace(HOME_URL);
    return;
  }

  renderUnmatched();
  renderStatus([], 0);
  renderTabs();
  loadHeader();
  loadMenu();
})();
