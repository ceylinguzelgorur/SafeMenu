/*
 * W7: Kategori yönetimi (SDD §6.2; KARARLAR §7, BR-6).
 *
 * Liste GET /api/admin/categories (pasifler dahil). Satır içi ekleme ve
 * düzenleme; pasife alma engeli (409 IN_USE) pencereyle, aynı adlı pasif
 * kayıt (409 NAME_EXISTS) "geri açılsın mı?" sorusuyla gösterilir.
 * Telefonda tablo kart görünümüne geçer (KARARLAR §8): her hücrede
 * data-label vardır.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const SORT_MIN = 0;
  const SORT_MAX = 9999; // KARARLAR §7 alan sınırları
  const NAME_MAX = 60;

  const MSG = {
    // SDD §6.3
    blocked: "Bu kategoride aktif yemekler var.",
    // Sözlükte yok, bu ekran için önerildi (PR'da sorulacak)
    nameRequired: "Ad boş olamaz.",
    nameTooLong: `Ad en çok ${NAME_MAX} karakter olabilir.`,
    sortRange: `Sıra ${SORT_MIN} ile ${SORT_MAX} arasında bir tam sayı olmalı.`,
    nameExists: "Bu adla bir kategori zaten var.",
    invalid: "Girilen bilgiler geçersiz.",
    loadFailed: "Kategoriler yüklenemedi. Sayfayı yenileyin.",
    saveFailed: "Kaydedilemedi. Tekrar deneyin.",
  };

  const els = {
    newBtn: document.getElementById("new-btn"),
    searchForm: document.getElementById("search-form"),
    search: document.getElementById("search-input"),
    error: document.getElementById("page-error"),
    rows: document.getElementById("category-rows"),
    empty: document.getElementById("empty-state"),
    blocked: document.getElementById("blocked-dialog"),
    reopen: document.getElementById("reopen-dialog"),
    reopenName: document.getElementById("reopen-name"),
  };

  let categories = []; // [admin kategori]
  let flashId = null;
  let flashTimer = null;
  let editingId = null; // düzenlenen satır; "new" = yeni satır
  // Düzenlenen satıra yazılanlar. Arama ya da başka bir nedenle tablo
  // yeniden çizilince değerler buradan geri konur (kaybolmasın).
  let draft = null;
  let focusOnRender = false; // yalnızca düzenleme açılırken ada odaklan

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

  function button(text, className, onClick) {
    const btn = el("button", `btn btn-small ${className}`, text);
    btn.type = "button";
    btn.addEventListener("click", onClick);
    return btn;
  }

  function showError(text) {
    els.error.textContent = text;
    els.error.hidden = !text;
  }

  // Yalnızca arama kutusu için (istemcide alerjen hesabı değildir).
  function fold(text) {
    return text.toLocaleLowerCase("tr").trim();
  }

  /* ---------------- Doğrulama ---------------- */

  function validate(name, sortText) {
    if (!name) {
      return MSG.nameRequired;
    }
    if (name.length > NAME_MAX) {
      return MSG.nameTooLong;
    }
    const sort = Number(sortText);
    if (sortText === "" || !Number.isInteger(sort) || sort < SORT_MIN || sort > SORT_MAX) {
      return MSG.sortRange;
    }
    return null;
  }

  // 422 fields -> Türkçe mesaj (KARARLAR §7: rule kapalı küme)
  function messageFor422(err) {
    const field = err.fields[0] || {};
    if (field.field === "name") {
      return field.rule === "string_too_long" ? MSG.nameTooLong : MSG.nameRequired;
    }
    if (field.field === "sort_order") {
      return MSG.sortRange;
    }
    return MSG.invalid;
  }

  /* ---------------- Çizim ---------------- */

  function statusPill(active) {
    return el("span", active ? "status-pill is-on" : "status-pill is-off", active ? "Aktif" : "Pasif");
  }

  // İlk yüklemede tablo boş görünmesin: gri, yanıp sönen yer tutucu satırlar.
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

  function viewRow(category) {
    const tr = el("tr", category.is_active ? "" : "is-inactive");
    if (category.id === flashId) {
      // Az önce kaydedilen satır kısa bir safran parıltısıyla gösterilir.
      tr.classList.add("is-flash");
    }
    const edit = button("Düzenle", "btn-quiet", () => startEdit(category.id));
    edit.setAttribute("aria-label", `${category.name} kategorisini düzenle`);
    tr.append(
      cell("Ad", category.name),
      cell("Sıra", category.sort_order, "num"),
      cell("Aktif yemek", category.active_meal_count, "num"),
      cell("Durum", statusPill(category.is_active)),
      cell(null, edit, "row-actions")
    );
    return tr;
  }

  function editRow(category) {
    const isNew = category === null;
    const tr = el("tr", "is-editing");

    const name = el("input");
    name.type = "text";
    name.maxLength = NAME_MAX;
    name.value = draft ? draft.name : (isNew ? "" : category.name);
    name.setAttribute("aria-label", "Kategori adı");

    const sort = el("input");
    sort.type = "number";
    sort.min = String(SORT_MIN);
    sort.max = String(SORT_MAX);
    sort.step = "1";
    sort.inputMode = "numeric";
    sort.value = draft ? draft.sort : (isNew ? String(nextSortOrder()) : String(category.sort_order));
    sort.setAttribute("aria-label", "Sıra");

    const rowError = el("p", "form-error");
    rowError.setAttribute("role", "alert");
    rowError.hidden = true;

    const save = button("Kaydet", "btn-primary", () => submitRow(category, name, sort, rowError, save));
    const cancel = button("İptal", "btn-quiet", cancelEdit);
    const actions = el("div", "row-buttons");
    actions.append(save, cancel);

    if (!isNew) {
      const toggle = category.is_active
        ? button("Pasife al", "btn-quiet", () => setActive(category, false, toggle))
        : button("Aktifleştir", "btn-quiet", () => setActive(category, true, toggle));
      actions.append(toggle);
    }

    const nameBox = el("div", "cell-stack");
    nameBox.append(name, rowError);

    tr.append(
      cell("Ad", nameBox),
      cell("Sıra", sort, "num"),
      cell("Aktif yemek", isNew ? 0 : category.active_meal_count, "num"),
      cell("Durum", statusPill(isNew || category.is_active)),
      cell(null, actions, "row-actions")
    );

    // Enter ile kaydet, Escape ile vazgeç.
    tr.addEventListener("keydown", (event) => {
      if (event.key === "Enter" && event.target instanceof HTMLInputElement) {
        event.preventDefault();
        save.click();
      } else if (event.key === "Escape") {
        cancelEdit();
      }
    });

    const keepDraft = () => {
      draft = { name: name.value, sort: sort.value };
    };
    name.addEventListener("input", keepDraft);
    sort.addEventListener("input", keepDraft);

    if (focusOnRender) {
      focusOnRender = false;
      window.requestAnimationFrame(() => name.focus());
    }
    return tr;
  }

  function render() {
    const q = fold(els.search.value);
    // Düzenlenen satır aramaya uymasa da görünür kalır.
    const visible = q
      ? categories.filter((c) => c.id === editingId || fold(c.name).includes(q))
      : categories;

    const rows = visible.map((c) => (c.id === editingId ? editRow(c) : viewRow(c)));
    if (editingId === "new") {
      rows.push(editRow(null));
    }
    els.rows.replaceChildren(...rows);
    els.empty.hidden = rows.length > 0;
    els.newBtn.disabled = editingId === "new";
  }

  function nextSortOrder() {
    const max = categories.reduce((m, c) => Math.max(m, c.sort_order), 0);
    return Math.min(max + 1, SORT_MAX);
  }

  /* ---------------- İşlemler ---------------- */

  function flash(id) {
    flashId = id;
    window.clearTimeout(flashTimer);
    flashTimer = window.setTimeout(() => {
      flashId = null;
    }, 1600);
  }

  async function load() {
    if (categories.length === 0) {
      els.rows.replaceChildren(...skeletonRows());
      els.empty.hidden = true;
    }
    try {
      categories = await api.adminListCategories();
      showError("");
    } catch (err) {
      if (admin.handleAuthError(err)) {
        return;
      }
      categories = [];
      showError(MSG.loadFailed);
    }
    render();
  }

  function startEdit(id) {
    editingId = id;
    draft = null;
    focusOnRender = true;
    showError("");
    render();
  }

  function cancelEdit() {
    editingId = null;
    draft = null;
    render();
  }

  function replaceCategory(updated) {
    const i = categories.findIndex((c) => c.id === updated.id);
    if (i === -1) {
      categories.push(updated);
    } else {
      categories[i] = updated;
    }
  }

  async function submitRow(category, nameInput, sortInput, rowError, saveBtn) {
    const name = nameInput.value.trim();
    const problem = validate(name, sortInput.value.trim());
    if (problem) {
      rowError.textContent = problem;
      rowError.hidden = false;
      return;
    }
    const sortOrder = Number(sortInput.value);

    saveBtn.disabled = true;
    saveBtn.classList.add("is-busy");
    try {
      const saved = category === null
        ? await api.adminCreateCategory(name, sortOrder)
        : await api.adminUpdateCategory(category.id, name, sortOrder);
      flash(saved && saved.id !== undefined ? saved.id : category && category.id);
      editingId = null;
      draft = null;
      await load(); // sıra değişmiş olabilir; listeyi sunucudan tazele
    } catch (err) {
      saveBtn.disabled = false;
      saveBtn.classList.remove("is-busy");
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 409 && err.reason === "NAME_EXISTS") {
        const existing = err.details[0];
        if (existing && existing.is_active === false) {
          askReopen(existing);
          return;
        }
        rowError.textContent = MSG.nameExists;
      } else if (err.status === 422) {
        rowError.textContent = messageFor422(err);
      } else {
        rowError.textContent = MSG.saveFailed;
      }
      rowError.hidden = false;
    }
  }

  async function setActive(category, active, btn) {
    btn.disabled = true;
    try {
      const updated = active
        ? await api.adminActivateCategory(category.id)
        : await api.adminDeactivateCategory(category.id);
      replaceCategory(updated);
      flash(updated.id);
      editingId = null;
      draft = null;
      render();
    } catch (err) {
      btn.disabled = false;
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 409 && err.reason === "IN_USE") {
        els.blocked.showModal();
      } else {
        showError(MSG.saveFailed);
      }
    }
  }

  // Aynı adlı pasif kayıt: "geri açılsın mı?" (KARARLAR §7, NAME_EXISTS)
  function askReopen(existing) {
    els.reopenName.textContent = existing.name;
    els.reopen.returnValue = "";
    els.reopen.showModal();
    els.reopen.addEventListener(
      "close",
      async () => {
        if (els.reopen.returnValue !== "yes") {
          return;
        }
        try {
          await api.adminActivateCategory(existing.id);
          flash(existing.id);
          editingId = null;
          draft = null;
          await load();
        } catch (err) {
          if (!admin.handleAuthError(err)) {
            showError(MSG.saveFailed);
          }
        }
      },
      { once: true }
    );
  }

  /* ---------------- Olaylar ---------------- */

  els.newBtn.addEventListener("click", () => startEdit("new"));
  els.search.addEventListener("input", render);
  els.searchForm.addEventListener("submit", (event) => event.preventDefault());

  admin.start("kategoriler", load);
})();
