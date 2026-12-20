/*
 * SafeMenu istemci durumu (SDD §6.1, BR-14).
 *
 * Müşterinin seçimi YALNIZCA bu sekmenin sessionStorage'ında tutulur.
 * Sekme kapanınca kendiliğinden silinir; sunucuya yalnızca filtre isteğinin
 * gövdesinde gider, orada da saklanmaz.
 *
 * sm_selected_allergens üç anlam taşır:
 *   yok (null) -> müşteri henüz W1'de seçim yapmadı; W2 bu durumda W1'e döner
 *   []         -> "Alerjim YOK": filtresiz menü (GET /api/meals)
 *   [1, 7]     -> bu alerjenlerle filtre (POST /api/meals/filter)
 */
(function () {
  "use strict";

  const KEYS = {
    selected: "sm_selected_allergens",
    hideTrace: "sm_hide_trace",
    unmatched: "sm_unmatched_terms",
  };
  const MAX_UNMATCHED_TERMS = 10;

  // Gizli sekme ya da kapalı depolama gibi durumlarda sessionStorage hata
  // fırlatabilir; ekran çökmesin diye her erişim try/catch içindedir.
  function read(key, fallback) {
    try {
      const raw = window.sessionStorage.getItem(key);
      return raw === null ? fallback : JSON.parse(raw);
    } catch (err) {
      return fallback;
    }
  }

  function write(key, value) {
    try {
      window.sessionStorage.setItem(key, JSON.stringify(value));
    } catch (err) {
      // Yazılamazsa seçim yalnızca bu sayfada kalır; başka bir şey yapılmaz.
    }
  }

  function getSelected() {
    const value = read(KEYS.selected, null);
    if (!Array.isArray(value)) {
      return null;
    }
    return value.filter(Number.isInteger);
  }

  function setSelected(ids) {
    write(KEYS.selected, ids);
  }

  function getHideTrace() {
    // Varsayılan açık (KARARLAR §3): yalnızca açıkça false yazıldıysa kapalı.
    return read(KEYS.hideTrace, true) !== false;
  }

  function setHideTrace(on) {
    write(KEYS.hideTrace, Boolean(on));
  }

  function getUnmatched() {
    const value = read(KEYS.unmatched, []);
    return Array.isArray(value) ? value.filter((t) => typeof t === "string") : [];
  }

  function addUnmatched(term) {
    const terms = getUnmatched();
    const key = term.toLocaleLowerCase("tr");
    if (terms.some((t) => t.toLocaleLowerCase("tr") === key)) {
      return;
    }
    terms.push(term);
    write(KEYS.unmatched, terms.slice(-MAX_UNMATCHED_TERMS));
  }

  // KARARLAR v0.11 (BR-11): müşteri bulunamayan terimi W1'de ✕ ile siler.
  function removeUnmatched(term) {
    const key = term.toLocaleLowerCase("tr");
    write(KEYS.unmatched, getUnmatched().filter((t) => t.toLocaleLowerCase("tr") !== key));
  }

  window.SafeMenuState = {
    getSelected,
    setSelected,
    getHideTrace,
    setHideTrace,
    getUnmatched,
    addUnmatched,
    removeUnmatched,
  };
})();
