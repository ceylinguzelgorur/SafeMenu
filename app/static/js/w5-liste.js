/*
 * W5a: Malzeme listesi (SDD §6.2 W5a; SRS FR-2.8; KARARLAR §7, §7.3).
 *
 * GET /api/admin/ingredients pasifler dahil tüm kayıtları döner (sayfalama
 * yok); arama istemcide süzer. Alerjen çipleri yalnızca sunucunun döndüğü
 * malzeme-alerjen satırlarını gösterir ("İçerir" koyu, "Eser" açık);
 * istemcide alerjen ya da rozet hesabı yapılmaz.
 * Telefonda tablo kart görünümüne geçer (KARARLAR §8): her hücrede data-label.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const FORM_URL = "/admin/malzemeler/duzenle/";

  const MSG = {
    loadFailed: "Malzemeler yüklenemedi. Sayfayı yenileyin.",
  };

  const els = {
    searchForm: document.getElementById("search-form"),
    search: document.getElementById("search-input"),
    error: document.getElementById("page-error"),
    rows: document.getElementById("ingredient-rows"),
    empty: document.getElementById("empty-state"),
  };

  let ingredients = [];
  let loaded = false;

  // Formdan dönüşte (?kaydedildi=ID) o satır kısa bir parıltıyla gösterilir.
  const params = new URLSearchParams(window.location.search);
  const flashId = Number(params.get("kaydedildi")) || null;
  if (params.has("kaydedildi")) {
    window.history.replaceState(null, "", window.location.pathname);
  }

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

  function cell(label, content, className) {
    const td = el("td", className);
    if (label) {
      td.dataset.label = label;
    }
    if (content instanceof Node) {
      td.append(content);
    } else if (content !== undefined) {
      td.textContent = String(content);
    }
    return td;
  }

  // Yalnızca arama kutusu için (alerjen hesabı değildir).
  function fold(text) {
    return text.toLocaleLowerCase("tr").trim();
  }

  function statusPill(active) {
    return el("span", active ? "status-pill is-on" : "status-pill is-off", active ? "Aktif" : "Pasif");
  }

  // Sunucunun döndüğü satırlardan çipler: "İçerir: Süt, Gluten", "Eser: Soya".
  function allergenChips(ingredient) {
    const box = el("div", "allergen-chips");
    const contains = ingredient.allergens.filter((a) => a.risk_level === "contains").map((a) => a.name);
    const trace = ingredient.allergens.filter((a) => a.risk_level === "trace").map((a) => a.name);
    if (contains.length > 0) {
      box.append(el("span", "a-chip a-chip-contains", `İçerir: ${contains.join(", ")}`));
    }
    if (trace.length > 0) {
      box.append(el("span", "a-chip a-chip-trace", `Eser: ${trace.join(", ")}`));
    }
    if (ingredient.allergens.length === 0) {
      box.append(
        ingredient.no_allergen_declared
          ? el("span", "a-chip a-chip-none", "Alerjen içermez")
          // BR-4 ihlali (eski/eksik veri): menüde gösterilmez (BR-3), burada uyarı
          : el("span", "a-chip a-chip-missing", "⚠ Bilgi eksik")
      );
    }
    return box;
  }

  function skeletonRows() {
    return [1, 2, 3].map(() => {
      const tr = el("tr", "is-skeleton");
      tr.setAttribute("aria-hidden", "true");
      for (let i = 0; i < 5; i += 1) {
        const td = el("td");
        td.append(el("span", "skeleton-bar"));
        tr.append(td);
      }
      return tr;
    });
  }

  /* ---------------- Çizim ---------------- */

  function row(ingredient) {
    const tr = el("tr", ingredient.is_active ? "" : "is-inactive");
    if (ingredient.id === flashId) {
      tr.classList.add("is-flash");
    }
    const edit = el("a", "btn btn-small btn-quiet", "Düzenle");
    edit.href = `${FORM_URL}?id=${encodeURIComponent(ingredient.id)}`;
    edit.setAttribute("aria-label", `${ingredient.name} malzemesini düzenle`);

    tr.append(
      cell("Ad", ingredient.name, "cell-name"),
      cell("Alerjenler", allergenChips(ingredient)),
      cell("Aktif yemek", ingredient.active_meal_count, "num"),
      cell("Durum", statusPill(ingredient.is_active)),
      cell(null, edit, "row-actions")
    );
    return tr;
  }

  function render() {
    if (!loaded) {
      return;
    }
    const q = fold(els.search.value);
    const visible = q ? ingredients.filter((g) => fold(g.name).includes(q)) : ingredients;
    els.rows.replaceChildren(...visible.map(row));
    els.empty.hidden = visible.length > 0;
  }

  async function load() {
    els.rows.replaceChildren(...skeletonRows());
    try {
      ingredients = await api.adminListIngredients();
      loaded = true;
      render();
      const flashed = els.rows.querySelector(".is-flash");
      if (flashed) {
        flashed.scrollIntoView({ block: "center" });
      }
    } catch (err) {
      if (admin.handleAuthError(err)) {
        return;
      }
      els.rows.replaceChildren();
      els.error.textContent = MSG.loadFailed;
      els.error.hidden = false;
    }
  }

  els.search.addEventListener("input", render);
  els.searchForm.addEventListener("submit", (event) => event.preventDefault());

  admin.start("malzemeler", load);
})();
