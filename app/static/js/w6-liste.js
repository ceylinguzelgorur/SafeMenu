/*
 * W6a: Alerjen listesi (SDD §6.2 W6; SRS FR-2.10; KARARLAR §7, §7.3).
 *
 * GET /api/admin/allergens pasifler dahil tüm alerjenleri id sırasıyla döner
 * (önce 14 yönetmelik alerjeni). Arama ve durum filtresi istemcide süzer.
 * Eş anlamlılardan ilk 3'ü çip olarak, kalanı "+n" ile gösterilir.
 * Yeni ek alerjen kaydından dönüşte (?eklendi=ID) BR-17 uyarısı çıkar.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const FORM_URL = "/admin/alerjenler/duzenle/";
  const ALIAS_PREVIEW = 3;

  const MSG = {
    loadFailed: "Alerjenler yüklenemedi. Sayfayı yenileyin.",
  };

  const els = {
    searchForm: document.getElementById("search-form"),
    search: document.getElementById("search-input"),
    status: document.querySelectorAll("input[name=status]"),
    error: document.getElementById("page-error"),
    rows: document.getElementById("allergen-rows"),
    empty: document.getElementById("empty-state"),
    br17: document.getElementById("br17-notice"),
    br17Name: document.getElementById("br17-name"),
  };

  let allergens = [];
  let loaded = false;

  const params = new URLSearchParams(window.location.search);
  const flashId = Number(params.get("kaydedildi") || params.get("eklendi")) || null;
  const addedId = Number(params.get("eklendi")) || null;
  if (flashId) {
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

  // Yalnızca arama kutusu için (sunucudaki normalizasyonun yerine geçmez).
  function fold(text) {
    return text.toLocaleLowerCase("tr").trim();
  }

  function statusPill(active) {
    return el("span", active ? "status-pill is-on" : "status-pill is-off", active ? "Aktif" : "Pasif");
  }

  function aliasChips(aliases) {
    const box = el("div", "alias-chips");
    aliases.slice(0, ALIAS_PREVIEW).forEach((a) => box.append(el("span", "alias-chip", a)));
    if (aliases.length > ALIAS_PREVIEW) {
      const more = el("span", "alias-chip alias-more", `+${aliases.length - ALIAS_PREVIEW}`);
      more.title = aliases.slice(ALIAS_PREVIEW).join(", ");
      box.append(more);
    }
    return box;
  }

  function typeTag(allergen) {
    return allergen.is_regulated
      ? el("span", "type-tag type-regulated", "🔒 Yönetmelik")
      : el("span", "type-tag type-extra", "Ek");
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

  function row(allergen) {
    const tr = el("tr", allergen.is_active ? "" : "is-inactive");
    if (allergen.id === flashId) {
      tr.classList.add("is-flash");
    }
    const edit = el("a", "btn btn-small btn-quiet", "Düzenle");
    edit.href = `${FORM_URL}?id=${encodeURIComponent(allergen.id)}`;
    edit.setAttribute("aria-label", `${allergen.name} alerjenini düzenle`);
    tr.append(
      cell("Ad", allergen.name, "cell-name"),
      cell("Eş anlamlılar", aliasChips(allergen.aliases)),
      cell("Tür", typeTag(allergen)),
      cell("Durum", statusPill(allergen.is_active)),
      cell(null, edit, "row-actions")
    );
    return tr;
  }

  function currentStatus() {
    const checked = [...els.status].find((r) => r.checked);
    return checked ? checked.value : "all";
  }

  function render() {
    if (!loaded) {
      return;
    }
    const q = fold(els.search.value);
    const status = currentStatus();
    const visible = allergens.filter((a) => {
      if (status === "active" && !a.is_active) {
        return false;
      }
      if (status === "inactive" && a.is_active) {
        return false;
      }
      return !q || [a.name, ...a.aliases].some((t) => fold(t).includes(q));
    });
    els.rows.replaceChildren(...visible.map(row));
    els.empty.hidden = visible.length > 0;
  }

  async function load() {
    els.rows.replaceChildren(...skeletonRows());
    try {
      allergens = await api.adminListAllergens();
      loaded = true;
      render();
      const added = addedId ? allergens.find((a) => a.id === addedId) : null;
      if (added) {
        // BR-17: yeni ek alerjen eklendi; mevcut malzemeler bu alerjen için "yok" sayılır.
        els.br17Name.textContent = added.name;
        els.br17.hidden = false;
      }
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
  els.status.forEach((r) => r.addEventListener("change", render));

  admin.start("alerjenler", load);
})();
