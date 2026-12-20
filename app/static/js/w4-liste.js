/*
 * W4a: Yemek listesi (SDD §6.2 W4a; SRS FR-2.3, FR-2.6, FR-2.7; KARARLAR §7.4, §8).
 *
 * Arama ve durum süzgeci sunucuda: GET /api/admin/meals?q=&status=
 * (q sunucuda normalize edilir). Yazarken istek kısa bir beklemeyle gider;
 * geç gelen eski yanıt yenisinin üstüne yazılmaz.
 * Stok anahtarı PATCH /{id}/availability ile hemen kaydedilir; hata olursa
 * anahtar eski konumuna döner. Pasife alma ve aktifleştirme yalnızca formda
 * (W4b, wireframe notu); listede durum yalnızca etiket olarak görünür.
 * Telefonda tablo kart görünümüne geçer; Stok anahtarı her kartta görünür.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const FORM_URL = "/admin/yemekler/duzenle/";
  const SEARCH_DELAY_MS = 250;

  const MSG = {
    loadFailed: "Yemekler yüklenemedi. Sayfayı yenileyin.",
    stockFailed: "Stok değiştirilemedi. Tekrar deneyin.",
    stockOn: (name) => `${name}: stokta var.`,
    stockOff: (name) => `${name}: tükendi.`,
  };

  const els = {
    searchForm: document.getElementById("search-form"),
    search: document.getElementById("search-input"),
    status: document.querySelectorAll("input[name=status]"),
    error: document.getElementById("page-error"),
    live: document.getElementById("live"),
    rows: document.getElementById("meal-rows"),
    empty: document.getElementById("empty-state"),
  };

  const price = new Intl.NumberFormat("tr-TR", { style: "currency", currency: "TRY" });

  let requestSeq = 0;
  let searchTimer = null;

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

  function showError(text) {
    els.error.textContent = text || "";
    els.error.hidden = !text;
  }

  function announce(text) {
    els.live.textContent = text;
  }

  function statusPill(active) {
    return el("span", active ? "status-pill is-on" : "status-pill is-off", active ? "Aktif" : "Pasif");
  }

  function skeletonRows() {
    return [1, 2, 3, 4].map(() => {
      const tr = el("tr", "is-skeleton");
      tr.setAttribute("aria-hidden", "true");
      for (let i = 0; i < 6; i += 1) {
        const td = el("td");
        td.append(el("span", "skeleton-bar"));
        tr.append(td);
      }
      return tr;
    });
  }

  function currentStatus() {
    const checked = [...els.status].find((r) => r.checked);
    return checked ? checked.value : "all";
  }

  /* ---------------- Stok anahtarı ---------------- */

  function stockToggle(meal) {
    const label = el("label", "stock-toggle");
    const input = el("input", "switch");
    input.type = "checkbox";
    input.setAttribute("role", "switch");
    input.checked = meal.is_available;
    input.setAttribute("aria-label", `${meal.name} stok durumu`);
    const text = el("span", "stock-text", meal.is_available ? "Stokta" : "Tükendi");
    label.append(input, text);

    input.addEventListener("change", async () => {
      const wanted = input.checked;
      input.disabled = true;
      label.classList.add("is-busy");
      text.textContent = wanted ? "Stokta" : "Tükendi";
      showError("");
      try {
        const saved = await api.adminSetMealAvailability(meal.id, wanted);
        meal.is_available = saved.is_available;
        announce(saved.is_available ? MSG.stockOn(meal.name) : MSG.stockOff(meal.name));
      } catch (err) {
        if (admin.handleAuthError(err)) {
          return;
        }
        showError(MSG.stockFailed);
      }
      // Sunucunun son söylediği değer gösterilir (hata olursa eski değer).
      input.checked = meal.is_available;
      text.textContent = meal.is_available ? "Stokta" : "Tükendi";
      label.closest("tr")?.classList.toggle("is-soldout", !meal.is_available);
      input.disabled = false;
      label.classList.remove("is-busy");
    });
    return label;
  }

  /* ---------------- Çizim ---------------- */

  function row(meal) {
    const classes = [];
    if (!meal.is_active) {
      classes.push("is-inactive");
    }
    if (!meal.is_available) {
      classes.push("is-soldout");
    }
    if (meal.id === flashId) {
      classes.push("is-flash");
    }
    const tr = el("tr", classes.join(" "));

    const edit = el("a", "btn btn-small btn-quiet", "Düzenle");
    edit.href = `${FORM_URL}?id=${encodeURIComponent(meal.id)}`;
    edit.setAttribute("aria-label", `${meal.name} yemeğini düzenle`);

    // Ad hücresi: küçük fotoğraf (yalnızca https; yoksa ya da yüklenemezse
    // tabak simgesi, BR-12) ve yemeğin adı.
    const nameCell = cell("Ad", undefined, "cell-name");
    const thumb = el("span", "meal-thumb");
    thumb.setAttribute("aria-hidden", "true");
    if (typeof meal.image_url === "string" && meal.image_url.startsWith("https://")) {
      const img = el("img");
      img.alt = "";
      img.loading = "lazy";
      img.decoding = "async";
      img.addEventListener("error", () => img.remove(), { once: true });
      img.src = meal.image_url;
      thumb.append(img);
    }
    nameCell.append(thumb, el("span", "meal-thumb-name", meal.name));

    tr.append(
      nameCell,
      cell("Kategori", meal.category.name),
      cell("Fiyat", price.format(Number(meal.price)), "num"),
      cell("Stok", stockToggle(meal), "cell-stock"),
      cell("Durum", statusPill(meal.is_active)),
      cell(null, edit, "row-actions")
    );
    return tr;
  }

  async function load() {
    const seq = ++requestSeq;
    const q = els.search.value.trim();
    if (!els.rows.children.length) {
      els.rows.replaceChildren(...skeletonRows());
    }
    els.rows.setAttribute("aria-busy", "true");
    try {
      const meals = await api.adminListMeals({ q, status: currentStatus() });
      if (seq !== requestSeq) {
        return; // daha yeni bir arama yola çıktı
      }
      showError("");
      els.rows.replaceChildren(...meals.map(row));
      els.empty.hidden = meals.length > 0;
      const flashed = els.rows.querySelector(".is-flash");
      if (flashed) {
        flashed.scrollIntoView({ block: "center" });
      }
    } catch (err) {
      if (seq !== requestSeq || admin.handleAuthError(err)) {
        return;
      }
      els.rows.replaceChildren();
      showError(MSG.loadFailed);
    } finally {
      if (seq === requestSeq) {
        els.rows.removeAttribute("aria-busy");
      }
    }
  }

  els.search.addEventListener("input", () => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(load, SEARCH_DELAY_MS);
  });
  els.searchForm.addEventListener("submit", (event) => {
    event.preventDefault();
    window.clearTimeout(searchTimer);
    load();
  });
  els.status.forEach((r) => r.addEventListener("change", load));

  admin.start("yemekler", load);
})();
