/*
 * W1: Karşılama / alerjen seçimi (SDD §6.2, KARARLAR §6 ve §8).
 *
 * Bu ekran hiçbir alerjen ya da rozet hesabı yapmaz; yalnızca seçimi toplar,
 * sessionStorage'a yazar ve menüye (W2) geçer. Filtreyi sunucu uygular.
 *
 * Güvenlik: metin her zaman textContent ile yazılır (HTML olarak yorumlanmaz),
 * satır içi JS ya da style yok, olaylar addEventListener ile bağlanır.
 * (Yasaklı kalıp taraması yorumları da okur; yasak adlar burada yazılmaz.)
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const state = window.SafeMenuState;

  // W2 sayfası: app/static/menu/index.html, adres /menu/ (SDD §6.1).
  const MENU_URL = "/menu/";

  const MSG = {
    // SDD §6.3 mesaj sözlüğü
    unknownAllergen: "Bu alerjen sistemde tanımlı değildir. Lütfen personele danışın.",
    selectAtLeastOne: "En az bir alerjen seçin",
    // Sözlükte yok, bu ekran için önerildi (PR'da sorulacak)
    loadFailed: "Alerjen listesi yüklenemedi. Bağlantınızı kontrol edip tekrar deneyin.",
    searchFailed: "Arama yapılamadı. Lütfen tekrar deneyin.",
  };

  const els = {
    noAllergyBtn: document.getElementById("no-allergy-btn"),
    searchForm: document.getElementById("search-form"),
    searchInput: document.getElementById("search-input"),
    searchMessage: document.getElementById("search-message"),
    chips: document.getElementById("chips"),
    unmatchedChips: document.getElementById("unmatched-chips"),
    loadError: document.getElementById("load-error"),
    loadErrorText: document.getElementById("load-error-text"),
    retryBtn: document.getElementById("retry-btn"),
    allergenBox: document.getElementById("allergen-box"),
    allergenList: document.getElementById("allergen-list"),
    hideTrace: document.getElementById("hide-trace"),
    hideTraceHelp: document.getElementById("hide-trace-help"),
    filterBtn: document.getElementById("filter-btn"),
  };

  let allergens = []; // GET /api/allergens yanıtı
  let selected = new Set(); // seçili alerjen kimlikleri
  let visibleIds = null; // null = tüm liste; dizi = son aramanın sonuçları

  /* ---------------- Gösterim ---------------- */

  // Yalnızca görsel: yönetmelik alerjenlerinin simgeleri. Kimlikler yönetmelik
  // sırasıdır (KARARLAR §4), bu yüzden sabittir. Ek alerjenler (admin ekler)
  // genel simgeyi alır. Simge hiçbir karar vermez, sadece bulmayı kolaylaştırır.
  const ICONS = {
    1: "🌾", 2: "🦐", 3: "🥚", 4: "🐟", 5: "🥜", 6: "🫘", 7: "🥛",
    8: "🌰", 9: "🥬", 10: "🌭", 11: "🥯", 12: "🍷", 13: "🌼", 14: "🦑",
  };
  const DEFAULT_ICON = "🍽️";

  function iconFor(allergen) {
    const icon = document.createElement("span");
    icon.className = "allergen-icon";
    icon.setAttribute("aria-hidden", "true");
    icon.textContent = ICONS[allergen.id] || DEFAULT_ICON;
    // Düzenlemeye tabi 14 alerjenin fotoğrafı var (static/img/alerjen/<id>.webp);
    // CSS bu durumda emojiyi gizleyip fotoğrafı gösterir. Ek alerjende emoji kalır.
    if (ICONS[allergen.id]) {
      icon.classList.add("has-photo");
      icon.dataset.allergenId = String(allergen.id);
    }
    return icon;
  }

  // KARARLAR §6: ad + parantez içinde ilk 4 eş anlamlı. Metin aynı kalır;
  // ad ve eş anlamlılar ayrı span'lerde durur ki CSS ikisini farklı gösterebilsin.
  function labelFor(allergen) {
    const name = document.createElement("span");
    name.className = "allergen-name";
    name.textContent = allergen.name;

    const firstAliases = allergen.aliases.slice(0, 4);
    if (firstAliases.length === 0) {
      return [name];
    }
    const aliases = document.createElement("span");
    aliases.className = "allergen-aliases";
    aliases.textContent = ` (${firstAliases.join(", ")})`;
    return [name, aliases];
  }

  function renderList() {
    const items = visibleIds === null
      ? allergens
      : allergens.filter((a) => visibleIds.includes(a.id));

    const rows = items.map((allergen) => {
      const input = document.createElement("input");
      input.type = "checkbox";
      input.id = `allergen-${allergen.id}`;
      input.value = String(allergen.id);
      input.checked = selected.has(allergen.id);

      const text = document.createElement("span");
      text.className = "allergen-text";
      text.append(...labelFor(allergen));

      const label = document.createElement("label");
      label.htmlFor = input.id;
      label.append(input, iconFor(allergen), text);

      const li = document.createElement("li");
      li.append(label);
      return li;
    });

    els.allergenList.replaceChildren(...rows);
    els.allergenBox.hidden = items.length === 0;
  }

  let shownChipIds = new Set();

  function renderChips() {
    // Seçim sırasına değil id sırasına göre (liste sırasıyla aynı).
    const chosen = allergens.filter((a) => selected.has(a.id));

    const chips = chosen.map((allergen) => {
      const btn = document.createElement("button");
      btn.type = "button";
      // Yalnızca yeni eklenen çip "pop" ile gelir; diğerleri yerinde kalır.
      btn.className = shownChipIds.has(allergen.id) ? "chip" : "chip is-new";
      btn.dataset.id = String(allergen.id);
      btn.setAttribute("aria-label", `${allergen.name} seçimini kaldır`);

      const name = document.createElement("span");
      name.textContent = allergen.name;
      const cross = document.createElement("span");
      cross.textContent = "✕";
      cross.setAttribute("aria-hidden", "true");
      btn.append(name, cross);

      const li = document.createElement("li");
      li.append(btn);
      return li;
    });

    els.chips.replaceChildren(...chips);
    els.chips.hidden = chips.length === 0;
    shownChipIds = new Set(chosen.map((a) => a.id));
  }

  // KARARLAR v0.11 §8 madde 3: bulunamayan terimler seçili alerjenlerden farklı
  // görünen "Kapsanmıyor: çilek ✕" etiketleridir ve ✕ ile silinir.
  function renderUnmatchedChips() {
    const terms = state.getUnmatched();
    const chips = terms.map((term) => {
      const btn = document.createElement("button");
      btn.type = "button";
      btn.className = "chip chip-unmatched";
      btn.dataset.term = term;
      btn.setAttribute("aria-label", `${term} terimini sil`);
      const text = document.createElement("span");
      text.textContent = `Kapsanmıyor: ${term}`;
      const cross = document.createElement("span");
      cross.textContent = "✕";
      cross.setAttribute("aria-hidden", "true");
      btn.append(text, cross);
      const li = document.createElement("li");
      li.append(btn);
      return li;
    });
    els.unmatchedChips.replaceChildren(...chips);
    els.unmatchedChips.hidden = chips.length === 0;
  }

  let lastCount = null;

  function renderFilterButton() {
    const count = selected.size;
    // Sayı değişince düğme kısa bir "nabız" atar (süs).
    if (lastCount !== null && count !== lastCount && count > 0) {
      els.filterBtn.classList.remove("is-bump");
      window.requestAnimationFrame(() => els.filterBtn.classList.add("is-bump"));
    }
    lastCount = count;
    els.filterBtn.disabled = count === 0;
    els.filterBtn.textContent = count === 0 ? MSG.selectAtLeastOne : `Menüyü Filtrele (${count})`;
  }

  function renderHideTraceHelp() {
    // Açıklama yalnızca anahtar açıkken doğrudur, kapalıyken gizlenir.
    els.hideTraceHelp.hidden = !els.hideTrace.checked;
  }

  function showSearchMessage(text) {
    els.searchMessage.textContent = text;
    els.searchMessage.hidden = false;
  }

  function hideSearchMessage() {
    els.searchMessage.hidden = true;
    els.searchMessage.textContent = "";
  }

  function renderAll() {
    renderList();
    renderChips();
    renderUnmatchedChips();
    renderFilterButton();
  }

  /* ---------------- Olaylar ---------------- */

  function setChecked(id, on) {
    if (on) {
      selected.add(id);
    } else {
      selected.delete(id);
    }
    renderChips();
    renderFilterButton();
  }

  // Tek dinleyici tüm onay kutularını yönetir (olay yetkilendirme).
  els.allergenList.addEventListener("change", (event) => {
    const input = event.target;
    if (input instanceof HTMLInputElement && input.type === "checkbox") {
      setChecked(Number(input.value), input.checked);
    }
  });

  els.chips.addEventListener("click", (event) => {
    const chip = event.target instanceof Element ? event.target.closest(".chip") : null;
    if (!chip) {
      return;
    }
    const id = Number(chip.dataset.id);
    setChecked(id, false);
    const box = document.getElementById(`allergen-${id}`);
    if (box) {
      box.checked = false;
    }
  });

  els.unmatchedChips.addEventListener("click", (event) => {
    const chip = event.target instanceof Element ? event.target.closest(".chip-unmatched") : null;
    if (!chip) {
      return;
    }
    state.removeUnmatched(chip.dataset.term);
    renderUnmatchedChips();
  });

  let liveTimer = 0;
  let liveSeq = 0;

  // Ara'ya basılınca ya da kutu boşalınca bekleyen veya yoldaki canlı arama
  // durur; geç gelen sonucu "tanımlı değil" mesajını silmesin.
  function stopLiveSearch() {
    window.clearTimeout(liveTimer);
    liveSeq += 1;
  }

  els.searchForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    stopLiveSearch();
    const query = els.searchInput.value.trim();
    hideSearchMessage();

    // 2 karakterden kısa sorgu sunucuya gönderilmez (sunucu 422 döner).
    if (query.length < 2) {
      visibleIds = null;
      renderList();
      return;
    }

    try {
      const result = await api.searchAllergens(query);
      visibleIds = result.matches.map((m) => m.id);
      if (visibleIds.length === 0) {
        // BR-11: terim yalnızca tarayıcıda tutulur, menüde "Kapsanmıyor" olur.
        showSearchMessage(MSG.unknownAllergen);
        state.addUnmatched(query);
        renderUnmatchedChips();
      }
    } catch (err) {
      visibleIds = null;
      showSearchMessage(MSG.searchFailed);
    }
    renderList();
  });

  // Yazarken arama: liste anında daralır (aynı uç nokta, eş anlamlılar dahil).
  // Terim burada asla "Kapsanmıyor" listesine yazılmaz; bu yalnızca Ara ile
  // (submit) olur, yarım yazılmış kelime kaydedilmesin diye.
  els.searchInput.addEventListener("input", () => {
    window.clearTimeout(liveTimer);
    const query = els.searchInput.value.trim();
    if (query === "") {
      stopLiveSearch();
      visibleIds = null;
      hideSearchMessage();
      renderList();
      return;
    }
    if (query.length < 2) {
      return;
    }
    liveTimer = window.setTimeout(async () => {
      const seq = ++liveSeq;
      try {
        const result = await api.searchAllergens(query);
        if (seq !== liveSeq) {
          return; // daha yeni bir arama var
        }
        visibleIds = result.matches.map((m) => m.id);
        hideSearchMessage();
        renderList();
      } catch (err) {
        // Sessiz: Ara düğmesi hatayı gösterir.
      }
    }, 300);
  });

  els.hideTrace.addEventListener("change", renderHideTraceHelp);

  // Seçim yalnızca bu iki düğmede yazılır. Böylece müşteri bütün kutuları
  // boşaltıp menüye elle giderse "Alerjim YOK" (filtresiz menü) sayılmaz.
  els.noAllergyBtn.addEventListener("click", () => {
    state.setSelected([]);
    window.location.href = MENU_URL;
  });

  els.filterBtn.addEventListener("click", () => {
    if (selected.size === 0) {
      return;
    }
    state.setSelected([...selected].sort((a, b) => a - b));
    state.setHideTrace(els.hideTrace.checked);
    window.location.href = MENU_URL;
  });

  els.retryBtn.addEventListener("click", load);

  /* ---------------- Açılış ---------------- */

  els.filterBtn.addEventListener("animationend", () => els.filterBtn.classList.remove("is-bump"));

  async function load() {
    els.loadError.hidden = true;
    try {
      allergens = await api.getAllergens();
    } catch (err) {
      allergens = [];
      els.loadErrorText.textContent = MSG.loadFailed;
      els.loadError.hidden = false;
    }

    // "Filtreyi değiştir" ile W2'den dönülünce önceki seçim geri gelir.
    // Artık listede olmayan (pasife alınmış) kimlikler atılır.
    const known = new Set(allergens.map((a) => a.id));
    selected = new Set((state.getSelected() || []).filter((id) => known.has(id)));

    renderAll();
  }

  els.hideTrace.checked = state.getHideTrace();
  renderHideTraceHelp();
  renderFilterButton();
  load();
})();
