/*
 * W6b: Alerjen ekleme ve düzenleme (SDD §6.2 W6; SRS FR-2.10; KARARLAR §7.3, §7.4; BR-6, BR-17).
 *
 * Adres: /admin/alerjenler/duzenle/        -> yeni ek alerjen (POST)
 *        /admin/alerjenler/duzenle/?id=N   -> düzenleme (PUT)
 * Tek kayıt getiren uç nokta yok; kayıt GET /api/admin/allergens listesinden bulunur.
 *
 * Yönetmelik alerjeni (is_regulated): ad ve resmî ad kilitli, pasife alınamaz;
 * PUT'ta ad ve resmî ad aynen geri gönderilir, yalnızca eş anlamlılar değişir.
 * Eş anlamlılar etiket girişiyle eklenir/çıkarılır. Arama mantığı sunucudadır.
 * Yeni ek alerjen kaydedilince listeye ?eklendi=ID ile dönülür; BR-17 uyarısı orada çıkar.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const LIST_URL = "/admin/alerjenler/";
  // KARARLAR §7.4 alan sınırları (app/schemas/allergen.py)
  const NAME_MAX = 60;
  const OFFICIAL_MAX = 300;
  const ALIAS_MAX = 40;
  const ALIASES_MAX = 30;

  const MSG = {
    // Sunucu metinleri (app/services/allergens.py)
    regulated: "Yönetmelik alerjeninin adı ve resmî adı değiştirilemez, pasife alınamaz. Yalnızca eş anlamlıları düzenlenebilir.",
    nameExists: "Bu adla bir alerjen zaten var.",
    notFound: "Alerjen bulunamadı.",
    inUse: (count, names) => `Bu alerjen ${count} aktif malzemede kullanılıyor: ${names}. Önce malzemelerden çıkarın.`,
    // Sözlükte yok, bu ekran için önerildi (PR'da sorulacak)
    nameRequired: "Ad boş olamaz.",
    nameTooLong: `Ad en çok ${NAME_MAX} karakter olabilir.`,
    officialTooLong: `Resmî ad en çok ${OFFICIAL_MAX} karakter olabilir.`,
    aliasTooLong: `Eş anlamlı en çok ${ALIAS_MAX} karakter olabilir.`,
    aliasDuplicate: "Bu eş anlamlı zaten ekli.",
    aliasLimit: `En çok ${ALIASES_MAX} eş anlamlı eklenebilir.`,
    invalid: "Girilen bilgiler geçersiz.",
    loadFailed: "Alerjen bilgileri yüklenemedi. Sayfayı yenileyin.",
    saveFailed: "Kaydedilemedi. Tekrar deneyin.",
  };

  const els = {
    title: document.getElementById("form-title"),
    typeLine: document.getElementById("type-line"),
    error: document.getElementById("page-error"),
    form: document.getElementById("allergen-form"),
    regulatedNote: document.getElementById("regulated-note"),
    newNote: document.getElementById("new-note"),
    name: document.getElementById("name"),
    nameError: document.getElementById("name-error"),
    official: document.getElementById("official-name"),
    officialLabel: document.getElementById("official-label"),
    officialError: document.getElementById("official-error"),
    tagBox: document.getElementById("tag-input"),
    tagList: document.getElementById("tag-list"),
    aliasInput: document.getElementById("alias-input"),
    aliasError: document.getElementById("alias-error"),
    save: document.getElementById("save-btn"),
    toggle: document.getElementById("toggle-btn"),
    toggleHint: document.getElementById("toggle-hint"),
    blocked: document.getElementById("blocked-dialog"),
    blockedText: document.getElementById("blocked-text"),
    reopen: document.getElementById("reopen-dialog"),
    reopenName: document.getElementById("reopen-name"),
  };

  const editId = Number(new URLSearchParams(window.location.search).get("id")) || null;
  let allergen = null; // düzenlenen kayıt (yenide null)
  let aliases = [];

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

  // Yalnızca aynı etiketi iki kez eklememek için (asıl kontrol sunucuda, 422).
  function fold(text) {
    return text.toLocaleLowerCase("tr").replace(/\s+/g, " ").trim();
  }

  function goToList(param, id) {
    window.location.href = id ? `${LIST_URL}?${param}=${encodeURIComponent(id)}` : LIST_URL;
  }

  /* ---------------- Eş anlamlı etiketleri ---------------- */

  function renderTags(focusIndex) {
    const items = aliases.map((alias, i) => {
      const li = el("li", "tag");
      li.append(el("span", "tag-text", alias));
      const remove = el("button", "tag-remove", "×");
      remove.type = "button";
      remove.dataset.index = String(i);
      remove.setAttribute("aria-label", `${alias} eş anlamlısını çıkar`);
      li.append(remove);
      return li;
    });
    els.tagList.replaceChildren(...items);
    if (focusIndex !== undefined) {
      const buttons = els.tagList.querySelectorAll(".tag-remove");
      (buttons[Math.min(focusIndex, buttons.length - 1)] || els.aliasInput).focus();
    }
  }

  function addAlias() {
    const value = els.aliasInput.value.replace(/\s+/g, " ").trim();
    if (!value) {
      return;
    }
    if (value.length > ALIAS_MAX) {
      setFieldError(els.aliasError, MSG.aliasTooLong);
      return;
    }
    if (aliases.some((a) => fold(a) === fold(value))) {
      setFieldError(els.aliasError, MSG.aliasDuplicate);
      return;
    }
    if (aliases.length >= ALIASES_MAX) {
      setFieldError(els.aliasError, MSG.aliasLimit);
      return;
    }
    aliases.push(value);
    els.aliasInput.value = "";
    setFieldError(els.aliasError, "");
    renderTags();
    const last = els.tagList.lastElementChild;
    if (last) {
      last.classList.add("is-new");
    }
  }

  function removeAlias(index) {
    aliases.splice(index, 1);
    setFieldError(els.aliasError, "");
    renderTags(index);
  }

  /* ---------------- Kaydetme ---------------- */

  function readForm() {
    if (allergen && allergen.is_regulated) {
      // Kilitli alanlar sunucudaki değerle aynen gider (farklıysa 409 REGULATED).
      return { name: allergen.name, official_name: allergen.official_name, aliases: [...aliases] };
    }
    const official = els.official.value.trim();
    return {
      name: els.name.value.replace(/\s+/g, " ").trim(),
      official_name: official || null,
      aliases: [...aliases],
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
    if (body.official_name && body.official_name.length > OFFICIAL_MAX) {
      setFieldError(els.officialError, MSG.officialTooLong);
      ok = false;
    }
    return ok;
  }

  function clearErrors() {
    showPageError("");
    setFieldError(els.nameError, "");
    setFieldError(els.officialError, "");
    setFieldError(els.aliasError, "");
  }

  function show422(err) {
    let shown = false;
    err.fields.forEach((f) => {
      if (f.field === "name") {
        setFieldError(els.nameError, f.rule === "string_too_long" ? MSG.nameTooLong : MSG.nameRequired);
        shown = true;
      } else if (f.field === "official_name") {
        setFieldError(els.officialError, MSG.officialTooLong);
        shown = true;
      } else if (f.field.startsWith("aliases")) {
        const text = f.rule === "duplicate" ? MSG.aliasDuplicate
          : f.rule === "string_too_long" ? MSG.aliasTooLong
          : f.rule === "too_long" ? MSG.aliasLimit
          : MSG.invalid;
        setFieldError(els.aliasError, text);
        shown = true;
      }
    });
    if (!shown) {
      showPageError(MSG.invalid);
    }
  }

  async function submit(event) {
    event.preventDefault();
    clearErrors();
    // Yazılıp Enter'a basılmamış eş anlamlı kaybolmasın.
    addAlias();
    if (!els.aliasError.hidden) {
      els.aliasInput.focus();
      return;
    }
    const body = readForm();
    if (!validate(body)) {
      els.form.querySelector(".field-error:not([hidden])")?.closest(".field")?.querySelector("input, textarea")?.focus();
      return;
    }
    els.save.disabled = true;
    try {
      if (allergen) {
        const saved = await api.adminUpdateAllergen(allergen.id, body);
        goToList("kaydedildi", saved.id);
      } else {
        const saved = await api.adminCreateAllergen(body);
        goToList("eklendi", saved.id);
      }
    } catch (err) {
      els.save.disabled = false;
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 422) {
        show422(err);
      } else if (err.status === 409 && err.reason === "NAME_EXISTS") {
        const existing = err.details[0];
        if (existing && !existing.is_active) {
          askReopen(existing);
        } else {
          setFieldError(els.nameError, MSG.nameExists);
          els.name.focus();
        }
      } else if (err.status === 409 && err.reason === "REGULATED") {
        showPageError(MSG.regulated);
      } else if (err.status === 404) {
        showPageError(MSG.notFound);
      } else {
        showPageError(MSG.saveFailed);
      }
    }
  }

  async function toggleActive() {
    if (!allergen || allergen.is_regulated) {
      return;
    }
    showPageError("");
    els.toggle.disabled = true;
    try {
      const saved = allergen.is_active
        ? await api.adminDeactivateAllergen(allergen.id)
        : await api.adminActivateAllergen(allergen.id);
      goToList("kaydedildi", saved.id);
    } catch (err) {
      els.toggle.disabled = false;
      if (admin.handleAuthError(err)) {
        return;
      }
      if (err.status === 409 && err.reason === "IN_USE") {
        // BR-6: aktif malzemede kullanılan alerjen pasife alınamaz.
        const names = err.details.map((d) => d.name).join(", ");
        els.blockedText.textContent = MSG.inUse(err.details.length, names);
        els.blocked.showModal();
      } else if (err.status === 409 && err.reason === "REGULATED") {
        showPageError(MSG.regulated);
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
          await api.adminActivateAllergen(existing.id);
          goToList("kaydedildi", existing.id);
        } catch (err) {
          if (!admin.handleAuthError(err)) {
            showPageError(MSG.saveFailed);
          }
        }
      },
      { once: true }
    );
  }

  /* ---------------- Açılış ---------------- */

  function lock(input) {
    input.readOnly = true;
    input.classList.add("is-locked");
  }

  function fill() {
    if (allergen) {
      const regulated = allergen.is_regulated;
      els.title.textContent = `Alerjen düzenle · ${allergen.name}`;
      document.title = `${allergen.name} · Alerjen · SafeMenu Yönetim`;
      els.typeLine.textContent = regulated ? "🔒 Yönetmelik alerjeni" : "Ek alerjen";
      els.typeLine.className = regulated ? "type-line type-regulated" : "type-line type-extra";
      els.typeLine.hidden = false;
      els.name.value = allergen.name;
      els.official.value = allergen.official_name || "";
      aliases = [...allergen.aliases];
      els.toggle.hidden = false;
      if (regulated) {
        els.regulatedNote.hidden = false;
        lock(els.name);
        lock(els.official);
        els.officialLabel.textContent = "Resmî ad (salt okunur)";
        els.toggle.disabled = true;
        els.toggle.textContent = "Pasife al";
        els.toggle.setAttribute("aria-describedby", "toggle-hint");
        els.toggleHint.hidden = false;
      } else {
        els.toggle.textContent = allergen.is_active ? "Pasife al" : "Aktifleştir";
        els.toggle.classList.toggle("btn-danger-quiet", allergen.is_active);
        els.toggle.classList.toggle("btn-quiet", !allergen.is_active);
      }
    } else {
      els.newNote.hidden = false;
    }
    renderTags();
    els.form.hidden = false;
    (allergen && allergen.is_regulated ? els.aliasInput : els.name).focus();
  }

  async function load() {
    try {
      if (editId) {
        const list = await api.adminListAllergens();
        allergen = list.find((a) => a.id === editId) || null;
        if (!allergen) {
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

  els.aliasInput.addEventListener("keydown", (event) => {
    if (event.key === "Enter" || event.key === ",") {
      event.preventDefault();
      addAlias();
    } else if (event.key === "Backspace" && !els.aliasInput.value && aliases.length > 0) {
      removeAlias(aliases.length - 1);
      els.aliasInput.focus();
    }
  });
  els.aliasInput.addEventListener("input", () => setFieldError(els.aliasError, ""));
  els.tagList.addEventListener("click", (event) => {
    const button = event.target.closest(".tag-remove");
    if (button) {
      removeAlias(Number(button.dataset.index));
    }
  });
  els.tagBox.addEventListener("click", (event) => {
    if (event.target === els.tagBox || event.target === els.tagList) {
      els.aliasInput.focus();
    }
  });
  els.name.addEventListener("input", () => setFieldError(els.nameError, ""));
  els.official.addEventListener("input", () => setFieldError(els.officialError, ""));
  els.form.addEventListener("submit", submit);
  els.toggle.addEventListener("click", toggleActive);

  admin.start("alerjenler", load);
})();
