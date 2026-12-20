/*
 * W8: Değişiklik geçmişi (SDD §6.2; KARARLAR §7.3, §7.4; FR-2.14, FR-2.15, BR-13).
 *
 * Liste GET /api/admin/audit-logs?entity_type=&q=&from=&to= (yeniden eskiye,
 * en çok 100 kayıt). Yalnızca okuma: bu ekranda değiştiren istek yoktur.
 * Satıra tıklanınca (ya da "Ayrıntı") önce/sonra penceresi açılır.
 *
 * Önce/sonra içeriği sunucunun sakladığı anlık görüntüdür. Ekran yalnızca
 * kimlikleri adlara çevirir (kategori, malzeme, alerjen, etkilenen yemekler);
 * alerjen ya da güvenlik hesabı yapmaz.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const MSG = {
    loadFailed: "Geçmiş yüklenemedi. Sayfayı yenileyin.",
    badRange: "Başlangıç tarihi bitiş tarihinden sonra olamaz.",
    badDate: "Tarih geçersiz.",
  };

  const SOURCE = { admin: "admin", seed: "seed", cli: "cli" };
  const WHO = { seed: "Sistem", cli: "Geliştirici" };
  const ACTION = {
    create: "ekleme",
    update: "güncelleme",
    deactivate: "pasife alma",
    activate: "aktifleştirme",
    availability: "stok",
  };
  const ENTITY = { meal: "Yemek", ingredient: "Malzeme", allergen: "Alerjen", category: "Kategori" };
  const RISK = { contains: "İçerir", trace: "Eser" };

  // Alan adları ve sırası (KARARLAR §7.3 anlık görüntü alanları). id gösterilmez.
  const FIELDS = {
    meal: [
      ["name", "Ad"],
      ["description", "Açıklama"],
      ["price", "Fiyat"],
      ["category_id", "Kategori"],
      ["ingredient_ids", "Malzemeler"],
      ["image_url", "Fotoğraf"],
      ["is_available", "Stok"],
      ["is_active", "Durum"],
    ],
    ingredient: [
      ["name", "Ad"],
      ["allergens", "Alerjenler"],
      ["no_allergen_declared", "Alerjen yok beyanı"],
      ["is_active", "Durum"],
    ],
    allergen: [
      ["name", "Ad"],
      ["official_name", "Resmî ad"],
      ["aliases", "Eş anlamlılar"],
      ["is_active", "Durum"],
    ],
    category: [
      ["name", "Ad"],
      ["sort_order", "Sıra"],
      ["is_active", "Durum"],
    ],
  };

  const els = {
    form: document.getElementById("filter-form"),
    type: document.getElementById("entity-type"),
    from: document.getElementById("date-from"),
    to: document.getElementById("date-to"),
    search: document.getElementById("search-input"),
    clear: document.getElementById("clear-btn"),
    error: document.getElementById("page-error"),
    rows: document.getElementById("audit-rows"),
    empty: document.getElementById("empty-state"),
    detail: document.getElementById("audit-detail"),
    detailMeta: document.getElementById("detail-meta"),
    detailBody: document.getElementById("detail-body"),
  };

  let logs = [];
  let lastOpener = null;
  let loadSeq = 0;
  let searchTimer = 0;
  // Kimlik → ad sözlükleri; yüklenemezse "#12" yazılır.
  const names = { meal: new Map(), ingredient: new Map(), allergen: new Map(), category: new Map() };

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

  function pill(text, kind) {
    return el("span", `pill pill-${kind}`, text);
  }

  const DATE_FMT = new Intl.DateTimeFormat("tr-TR", {
    timeZone: "Europe/Istanbul",
    day: "2-digit",
    month: "2-digit",
    year: "numeric",
    hour: "2-digit",
    minute: "2-digit",
  });

  const PRICE_FMT = new Intl.NumberFormat("tr-TR", { maximumFractionDigits: 2 });

  function formatDate(iso) {
    const d = new Date(iso);
    return Number.isNaN(d.getTime()) ? iso : DATE_FMT.format(d);
  }

  function nameOf(kind, id) {
    return names[kind].get(id) || `#${id}`;
  }

  function showError(text) {
    els.error.textContent = text;
    els.error.hidden = false;
  }

  function hideError() {
    els.error.hidden = true;
    els.error.textContent = "";
  }

  /* ---------------- Değer gösterimi ---------------- */

  function formatValue(entity, key, value) {
    if (value === null || value === undefined || value === "") {
      return "—";
    }
    switch (key) {
      case "is_active":
        return value ? "Aktif" : "Pasif";
      case "is_available":
        return value ? "Var" : "Tükendi";
      case "no_allergen_declared":
        return value ? "Evet" : "Hayır";
      case "price": {
        const n = Number(value);
        return Number.isFinite(n) ? `${PRICE_FMT.format(n)} TL` : `${value} TL`;
      }
      case "category_id":
        return nameOf("category", value);
      case "ingredient_ids":
        return Array.isArray(value) && value.length
          ? value.map((id) => nameOf("ingredient", id)).join(", ")
          : "—";
      case "aliases":
        return Array.isArray(value) && value.length ? value.join(", ") : "—";
      case "allergens": {
        if (!Array.isArray(value) || value.length === 0) {
          return "—";
        }
        const groups = { contains: [], trace: [] };
        value.forEach((row) => {
          (groups[row.risk_level] || groups.contains).push(nameOf("allergen", row.allergen_id));
        });
        return Object.keys(groups)
          .filter((risk) => groups[risk].length)
          .map((risk) => `${RISK[risk]}: ${groups[risk].join(", ")}`)
          .join(" · ");
      }
      default:
        return String(value);
    }
  }

  function sameValue(a, b) {
    return JSON.stringify(a ?? null) === JSON.stringify(b ?? null);
  }

  /* ---------------- Liste ---------------- */

  function rowFor(log, index) {
    const tr = el("tr");
    tr.dataset.index = String(index);

    const who = log.source === "admin" ? log.admin_email || "—" : WHO[log.source] || log.source;
    const entity = el("span", "audit-entity");
    entity.append(el("span", "audit-entity-type", `${ENTITY[log.entity_type] || log.entity_type}:`), document.createTextNode(` ${log.entity_name}`));

    const open = el("button", "btn btn-quiet btn-small audit-open", "Ayrıntı");
    open.type = "button";
    open.setAttribute("aria-haspopup", "dialog");
    open.setAttribute("aria-label", `${log.entity_name}, ${ACTION[log.action] || log.action}: ayrıntı`);

    tr.append(
      cell("Tarih", el("time", "audit-date", formatDate(log.created_at))),
      cell("Kaynak", pill(SOURCE[log.source] || log.source, `source-${log.source}`)),
      cell("Kim", who, "audit-who"),
      cell("İşlem", pill(ACTION[log.action] || log.action, `action-${log.action}`)),
      cell("Varlık", entity),
      cell(undefined, open, "cell-actions"),
    );
    tr.querySelector("time").dateTime = log.created_at;
    return tr;
  }

  function render() {
    els.rows.replaceChildren(...logs.map(rowFor));
    els.empty.hidden = logs.length > 0;
  }

  function skeleton() {
    const rows = [];
    for (let i = 0; i < 5; i += 1) {
      const tr = el("tr", "is-skeleton");
      for (let c = 0; c < 6; c += 1) {
        const td = el("td");
        td.append(el("span", "skeleton-bar"));
        tr.append(td);
      }
      rows.push(tr);
    }
    els.rows.replaceChildren(...rows);
    els.empty.hidden = true;
  }

  /* ---------------- Ayrıntı ---------------- */

  function metaRow(term, value) {
    return [el("dt", "", term), el("dd", "", value)];
  }

  function changeBlock(label, beforeText, afterText, mode) {
    const block = el("section", "audit-change");
    block.append(el("h3", "", label));
    if (mode !== "after-only") {
      const b = el("div", "audit-before");
      b.append(el("strong", "", "Önce"), el("span", "", beforeText));
      block.append(b);
    }
    if (mode !== "before-only") {
      const a = el("div", "audit-after");
      a.append(el("strong", "", "Sonra"), el("span", "", afterText));
      block.append(a);
    }
    return block;
  }

  function openDetail(log, opener) {
    lastOpener = opener;
    const fields = FIELDS[log.entity_type] || [];
    const before = log.before || null;
    const after = log.after || null;

    els.detailMeta.replaceChildren(
      ...metaRow("Varlık", `${log.entity_name} (${ENTITY[log.entity_type] || log.entity_type})`),
      ...metaRow("İşlem", ACTION[log.action] || log.action),
      ...metaRow("Tarih", formatDate(log.created_at)),
      ...metaRow("Kim", log.source === "admin" ? log.admin_email || "—" : WHO[log.source] || log.source),
    );

    const blocks = [];
    fields.forEach(([key, label]) => {
      const hasBefore = before && key in before;
      const hasAfter = after && key in after;
      if (!hasBefore && !hasAfter) {
        return;
      }
      if (before && after) {
        if (sameValue(before[key], after[key])) {
          return; // yalnızca değişen alanlar
        }
        blocks.push(changeBlock(label, formatValue(log.entity_type, key, before[key]), formatValue(log.entity_type, key, after[key])));
      } else if (after) {
        blocks.push(changeBlock(label, "", formatValue(log.entity_type, key, after[key]), "after-only"));
      } else {
        blocks.push(changeBlock(label, formatValue(log.entity_type, key, before[key]), "", "before-only"));
      }
    });

    if (Array.isArray(log.affected_meal_ids) && log.affected_meal_ids.length) {
      const block = el("section", "audit-change");
      block.append(el("h3", "", "Etkilenen yemekler"));
      block.append(el("div", "audit-affected", log.affected_meal_ids.map((id) => nameOf("meal", id)).join(", ")));
      blocks.push(block);
    }

    if (blocks.length === 0) {
      blocks.push(el("p", "audit-nochange", "Bu kayıtta gösterilecek alan değişikliği yok."));
    }
    els.detailBody.replaceChildren(...blocks);
    els.detail.showModal();
    els.detail.scrollTop = 0;
  }

  els.rows.addEventListener("click", (event) => {
    const tr = event.target instanceof Element ? event.target.closest("tr[data-index]") : null;
    if (!tr) {
      return;
    }
    const log = logs[Number(tr.dataset.index)];
    if (log) {
      openDetail(log, tr.querySelector(".audit-open"));
    }
  });

  // Arka plana dokununca kapanır; kapanınca odak açan düğmeye döner.
  els.detail.addEventListener("click", (event) => {
    if (event.target === els.detail) {
      els.detail.close();
    }
  });
  els.detail.addEventListener("close", () => {
    if (lastOpener && document.contains(lastOpener)) {
      lastOpener.focus();
    }
  });

  /* ---------------- Veri ---------------- */

  function currentQuery() {
    const params = new URLSearchParams();
    if (els.type.value) {
      params.set("entity_type", els.type.value);
    }
    const q = els.search.value.trim();
    if (q) {
      params.set("q", q);
    }
    if (els.from.value) {
      params.set("from", els.from.value);
    }
    if (els.to.value) {
      params.set("to", els.to.value);
    }
    return params;
  }

  async function loadLogs() {
    const params = currentQuery();
    els.clear.hidden = params.toString() === "";
    // Tarih aralığını sunucuya gitmeden de denetle (sunucu da 422 invalid_range döner).
    if (els.from.value && els.to.value && els.from.value > els.to.value) {
      showError(MSG.badRange);
      return;
    }
    const seq = ++loadSeq;
    skeleton();
    try {
      const query = params.toString();
      const result = await api.request("GET", `/api/admin/audit-logs${query ? `?${query}` : ""}`);
      if (seq !== loadSeq) {
        return; // daha yeni bir istek var
      }
      hideError();
      logs = Array.isArray(result) ? result : [];
      render();
    } catch (err) {
      if (seq !== loadSeq || admin.handleAuthError(err)) {
        return;
      }
      logs = [];
      els.rows.replaceChildren();
      if (err && err.status === 422) {
        const rule = err.fields.length ? err.fields[0].rule : "";
        showError(rule === "invalid_range" ? MSG.badRange : MSG.badDate);
      } else {
        showError(MSG.loadFailed);
      }
    }
  }

  // Ad sözlükleri. Biri yüklenemezse ekran yine çalışır, kimlik yazılır.
  async function loadNames() {
    const tasks = [
      ["meal", () => api.adminListMeals({ status: "all" })],
      ["ingredient", () => api.adminListIngredients()],
      ["allergen", () => api.adminListAllergens()],
      ["category", () => api.adminListCategories()],
    ];
    await Promise.all(
      tasks.map(async ([kind, fn]) => {
        try {
          const list = await fn();
          (Array.isArray(list) ? list : []).forEach((item) => names[kind].set(item.id, item.name));
        } catch (err) {
          admin.handleAuthError(err);
        }
      }),
    );
  }

  els.form.addEventListener("submit", (event) => {
    event.preventDefault();
    window.clearTimeout(searchTimer);
    loadLogs();
  });
  [els.type, els.from, els.to].forEach((input) => input.addEventListener("change", loadLogs));
  els.search.addEventListener("input", () => {
    window.clearTimeout(searchTimer);
    searchTimer = window.setTimeout(loadLogs, 350);
  });
  els.clear.addEventListener("click", () => {
    els.form.reset();
    window.clearTimeout(searchTimer);
    loadLogs();
  });

  admin.start("gecmis", async () => {
    skeleton();
    await loadNames();
    loadLogs();
  });
})();
