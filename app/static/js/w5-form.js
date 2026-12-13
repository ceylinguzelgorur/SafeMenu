/*
 * W5b: Malzeme ekleme / düzenleme formu (SDD §6.2 W5b; SRS FR-2.8, FR-2.9;
 * KARARLAR §7, BR-4, BR-6).
 *
 * Adres: /admin/malzemeler/duzenle/ (yeni) ya da ?id=N (düzenle).
 * Tek malzeme getiren uç olmadığı için kayıt listeden bulunur.
 * Her alerjen için Yok / İçerir / Eser miktar seçilir. Hiçbiri seçilmediyse
 * "alerjen içermez" onayı zorunludur; alerjen seçiliyken onay kutusu pasiftir
 * (BR-4: ikisi birden olamaz). Bu yalnızca formun tutarlılığıdır; malzemenin
 * ya da yemeğin güvenli olup olmadığı istemcide hesaplanmaz.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const LIST_URL = "/admin/malzemeler/";
  const NAME_MAX = 80; // KARARLAR §7 alan sınırları
  const LEVELS = [
    { value: "", label: "Yok" },
    { value: "contains", label: "İçerir" },
    { value: "trace", label: "Eser miktar" },
  ];

  const MSG = {
    // SDD §6.3
    br4: "Alerjen seçin ya da \"alerjen içermez\" kutusunu işaretleyin.",
    inUse: (count, names) => `Bu malzeme ${count} aktif yemekte kullanılıyor: ${names}. Önce yemeklerden çıkarın.`,
    // Sunucu metni (app/services/ingredients.py)
    nameExists: "Bu adla bir malzeme zaten var.",
    inactiveAllergen: "Pasif alerjen seçilemez; önce alerjeni aktifleştirin.",
    notFound: "Malzeme bulunamadı.",
    // Sözlükte yok, bu ekran için önerildi (PR'da sorulacak)
    nameRequired: "Ad boş olamaz.",
    nameTooLong: `Ad en çok ${NAME_MAX} karakter olabilir.`,
    duplicate: "Aynı alerjen iki kez seçilemez.",
    listChanged: "Alerjen listesi değişti. Sayfayı yenileyip tekrar deneyin.",
    invalid: "Girilen bilgiler geçersiz.",
    loadFailed: "Malzeme bilgileri yüklenemedi. Sayfayı yenileyin.",
    saveFailed: "Kaydedilemedi. Tekrar deneyin.",
    usage: (n) => `Bu malzeme ${n} aktif yemekte kullanılıyor.`,
    passiveNote: "Bu malzeme pasif; yemeklerde seçilemez.",
  };

  const els = {
    title: document.getElementById("form-title"),
    error: document.getElementById("page-error"),
    form: document.getElementById("ingredient-form"),
    name: document.getElementById("name"),
    nameError: document.getElementById("name-error"),
    matrix: document.getElementById("matrix"),
    matrixRows: document.getElementById("matrix-rows"),
    matrixError: document.getElementById("matrix-error"),
    none: document.getElementById("no-allergen"),
    usage: document.getElementById("usage-line"),
    save: document.getElementById("save-btn"),
    toggle: document.getElementById("toggle-btn"),
    blocked: document.getElementById("blocked-dialog"),
    blockedText: document.getElementById("blocked-text"),
    dependency: document.getElementById("dependency-dialog"),
    dependencyText: document.getElementById("dependency-text"),
    reopen: document.getElementById("reopen-dialog"),
    reopenName: document.getElementById("reopen-name"),
  };

  const editId = Number(new URLSearchParams(window.location.search).get("id")) || null;
  let ingredient = null; // düzenlenen kayıt (yenide null)
  let allergens = []; // [admin alerjen]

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

  function showPageError(text) {
    els.error.textContent = text;
    els.error.hidden = !text;
  }

  function setFieldError(node, text) {
    node.textContent = text || "";
    node.hidden = !text;
  }

  function goToList(id) {
    window.location.href = id ? `${LIST_URL}?kaydedildi=${encodeURIComponent(id)}` : LIST_URL;
  }

  /* ---------------- Alerjen matrisi ---------------- */

  function currentLevels() {
    // allergen_id -> "contains" | "trace" (Yok olanlar yok)
    const map = new Map();
    els.matrixRows.querySelectorAll("input[type=radio]:checked").forEach((radio) => {
      if (radio.value) {
        map.set(Number(radio.dataset.allergen), radio.value);
      }
    });
    return map;
  }

  function matrixRow(allergen, level) {
    const row = el("div", "matrix-row");
    row.setAttribute("role", "radiogroup");
    row.dataset.allergen = String(allergen.id);

    const nameBox = el("div", "matrix-name");
    const nameId = `a-name-${allergen.id}`;
    const name = el("span", "", allergen.name);
    name.id = nameId;
    nameBox.append(name);
    if (!allergen.is_active) {
      nameBox.append(el("span", "tag-passive", "pasif"));
    }
    row.setAttribute("aria-labelledby", nameId);

    const options = el("div", "segmented");
    LEVELS.forEach((opt) => {
      const label = el("label", "segment");
      const radio = el("input");
      radio.type = "radio";
      radio.name = `a-${allergen.id}`;
      radio.value = opt.value;
      radio.dataset.allergen = String(allergen.id);
      radio.checked = opt.value === level;
      // Pasif alerjen yeni seçilemez (409 INACTIVE_DEPENDENCY); mevcut seçim
      // ise "Yok"a çevrilebilsin diye açık kalır.
      if (!allergen.is_active && opt.value && opt.value !== level) {
        radio.disabled = true;
      }
      label.append(radio, el("span", "", opt.label));
      options.append(label);
    });

    row.append(nameBox, options);
    return row;
  }

  function renderMatrix(levels) {
    // Aktif alerjenler ve bu malzemede zaten seçili pasifler (id sırası).
    const shown = allergens.filter((a) => a.is_active || levels.has(a.id));
    els.matrixRows.replaceChildren(...shown.map((a) => matrixRow(a, levels.get(a.id) || "")));
    syncNoneBox();
  }

  // BR-4: alerjen seçiliyken onay kutusu pasif (SDD W5b).
  function syncNoneBox() {
    const anySelected = currentLevels().size > 0;
    if (anySelected) {
      els.none.checked = false;
    }
    els.none.disabled = anySelected;
    els.none.closest("label").classList.toggle("is-disabled", anySelected);
  }

  /* ---------------- Doğrulama ---------------- */

  function readForm() {
    const levels = currentLevels();
    return {
      name: els.name.value.trim(),
      no_allergen_declared: els.none.checked,
      allergens: [...levels].map(([id, risk]) => ({ allergen_id: id, risk_level: risk })),
    };
  }

  function validate(body) {
    let ok = true;
    if (!body.name) {
      setFieldError(els.nameError, MSG.nameRequired);
      ok = false;
    } else if (body.name.length > NAME_MAX) {
      setFieldError(els.nameError, MSG.nameTooLong);
      ok = false;
    }
    if (body.allergens.length === 0 && !body.no_allergen_declared) {
      showMatrixError(MSG.br4);
      ok = false;
    }
    return ok;
  }

  function showMatrixError(text) {
    setFieldError(els.matrixError, text);
    els.matrix.classList.toggle("has-error", Boolean(text));
  }

  function clearErrors() {
    setFieldError(els.nameError, "");
    showMatrixError("");
    showPageError("");
  }

  // 422 fields -> alan altında Türkçe mesaj (KARARLAR §7: rule kapalı küme)
  function show422(err) {
    let shown = false;
    err.fields.forEach((f) => {
      if (f.field === "name") {
        setFieldError(els.nameError, f.rule === "string_too_long" ? MSG.nameTooLong : MSG.nameRequired);
        shown = true;
      } else if (f.field === "allergens" && f.rule === "BR-4") {
        showMatrixError(MSG.br4);
        shown = true;
      } else if (f.field === "allergens" && f.rule === "duplicate") {
        showMatrixError(MSG.duplicate);
        shown = true;
      } else if (f.field === "allergens" && f.rule === "unknown_reference") {
        showMatrixError(MSG.listChanged);
        shown = true;
      }
    });
    if (!shown) {
      showPageError(MSG.invalid);
    }
  }

  function names(details) {
    return details.map((d) => d.name).join(", ");
  }

  function showDependency(err) {
    els.dependencyText.textContent = err.details.length > 0
      ? `${MSG.inactiveAllergen} (${names(err.details)})`
      : MSG.inactiveAllergen;
    els.dependency.showModal();
  }

  /* ---------------- Kaydet / pasife al ---------------- */

  async function submit(event) {
    event.preventDefault();
    clearErrors();
    const body = readForm();
    if (!validate(body)) {
      (els.nameError.hidden ? els.matrix : els.name).scrollIntoView({ block: "center" });
      return;
    }

    els.save.disabled = true;
    els.save.classList.add("is-busy");
    try {
      const saved = ingredient
        ? await api.adminUpdateIngredient(ingredient.id, body)
        : await api.adminCreateIngredient(body);
      goToList(saved && saved.id);
    } catch (err) {
      els.save.disabled = false;
      els.save.classList.remove("is-busy");
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 422) {
        show422(err);
      } else if (err.status === 409 && err.reason === "NAME_EXISTS") {
        const existing = err.details[0];
        if (existing && existing.is_active === false) {
          askReopen(existing);
        } else {
          setFieldError(els.nameError, MSG.nameExists);
        }
      } else if (err.status === 409 && err.reason === "INACTIVE_DEPENDENCY") {
        showDependency(err);
      } else if (err.status === 404) {
        showPageError(MSG.notFound);
      } else {
        showPageError(MSG.saveFailed);
      }
    }
  }

  async function toggleActive() {
    els.toggle.disabled = true;
    try {
      const updated = ingredient.is_active
        ? await api.adminDeactivateIngredient(ingredient.id)
        : await api.adminActivateIngredient(ingredient.id);
      goToList(updated.id);
    } catch (err) {
      els.toggle.disabled = false;
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 409 && err.reason === "IN_USE") {
        els.blockedText.textContent = MSG.inUse(err.details.length, names(err.details));
        els.blocked.showModal();
      } else if (err.status === 409 && err.reason === "INACTIVE_DEPENDENCY") {
        showDependency(err);
      } else {
        showPageError(MSG.saveFailed);
      }
    }
  }

  // Aynı adlı pasif kayıt: "Geri açılsın mı?" (KARARLAR §7, NAME_EXISTS)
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
          await api.adminActivateIngredient(existing.id);
          goToList(existing.id);
        } catch (err) {
          if (admin.handleAuthError(err)) {
            return;
          }
          if (err.status === 409 && err.reason === "INACTIVE_DEPENDENCY") {
            showDependency(err);
          } else {
            showPageError(MSG.saveFailed);
          }
        }
      },
      { once: true }
    );
  }

  /* ---------------- Açılış ---------------- */

  function fill() {
    const levels = new Map();
    if (ingredient) {
      els.title.textContent = "Malzemeyi düzenle";
      document.title = `${ingredient.name} · Malzeme · SafeMenu Yönetim`;
      els.name.value = ingredient.name;
      ingredient.allergens.forEach((a) => levels.set(a.allergen_id, a.risk_level));
      els.none.checked = ingredient.no_allergen_declared;
      els.usage.textContent = ingredient.is_active
        ? MSG.usage(ingredient.active_meal_count)
        : `${MSG.usage(ingredient.active_meal_count)} ${MSG.passiveNote}`;
      els.toggle.hidden = false;
      els.toggle.textContent = ingredient.is_active ? "Pasife al" : "Aktifleştir";
      els.toggle.classList.toggle("btn-danger-quiet", ingredient.is_active);
      els.toggle.classList.toggle("btn-quiet", !ingredient.is_active);
    } else {
      els.usage.textContent = MSG.usage(0);
    }
    renderMatrix(levels);
    els.form.hidden = false;
    els.name.focus();
  }

  async function load() {
    try {
      const [allergenList, ingredientList] = await Promise.all([
        api.adminListAllergens(),
        editId ? api.adminListIngredients() : Promise.resolve([]),
      ]);
      allergens = allergenList;
      if (editId) {
        ingredient = ingredientList.find((g) => g.id === editId) || null;
        if (!ingredient) {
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

  els.matrixRows.addEventListener("change", () => {
    syncNoneBox();
    showMatrixError("");
  });
  els.none.addEventListener("change", () => showMatrixError(""));
  els.name.addEventListener("input", () => setFieldError(els.nameError, ""));
  els.form.addEventListener("submit", submit);
  els.toggle.addEventListener("click", toggleActive);

  admin.start("malzemeler", load);
})();
