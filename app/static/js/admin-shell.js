/*
 * Yönetim kabuğu (W3, SDD §6.1-6.2). Her admin sayfası bu dosyayı yükler.
 *
 * - Sayfa açılışında GET /api/auth/me çağrılır; 401 gelirse giriş ekranına
 *   (W3) gidilir. Oturum bu sekmede daha önce açıldıysa "Oturum süresi doldu"
 *   bandı gösterilir.
 * - Sol menü (telefonda üstte, yana kayan): Yemekler, Malzemeler, Kategoriler,
 *   Alerjenler, Geçmiş, Çıkış (KARARLAR §8).
 * - Sayfa sırasında bir istek 401 dönerse aynı yönlendirme yapılır.
 *
 * Oturum çerezi HttpOnly'dir, JavaScript okumaz. sessionStorage'a yalnızca
 * "bu sekmede giriş yapıldı" işareti yazılır; e-posta ya da şifre yazılmaz.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;

  const LOGIN_URL = "/admin/";
  const SESSION_FLAG = "sm_admin_session";

  // Menü. ready: o ekran main'e girdiğinde true yapılır; hazır olmayan
  // bağlantı tıklanamaz (404 sayfasına gitmesin diye).
  const PAGES = [
    { key: "yemekler", label: "Yemekler", href: "/admin/yemekler/", ready: false },
    { key: "malzemeler", label: "Malzemeler", href: "/admin/malzemeler/", ready: true },
    { key: "kategoriler", label: "Kategoriler", href: "/admin/kategoriler/", ready: true },
    { key: "alerjenler", label: "Alerjenler", href: "/admin/alerjenler/", ready: true },
    { key: "gecmis", label: "Geçmiş", href: "/admin/gecmis/", ready: false },
  ];

  // Girişten sonra açılacak ilk hazır ekran.
  function homeUrl() {
    const first = PAGES.find((p) => p.ready);
    return first ? first.href : null;
  }

  function markSignedIn() {
    try {
      window.sessionStorage.setItem(SESSION_FLAG, "1");
    } catch (err) {
      // Depolama kapalıysa yalnızca "oturum doldu" bandı çıkmaz.
    }
  }

  function wasSignedIn() {
    try {
      return window.sessionStorage.getItem(SESSION_FLAG) === "1";
    } catch (err) {
      return false;
    }
  }

  function clearSignedIn() {
    try {
      window.sessionStorage.removeItem(SESSION_FLAG);
    } catch (err) {
      // yok say
    }
  }

  // İşaret burada silinmez: aynı anda iki istek 401 alırsa ikisi de aynı adrese
  // gitsin. İşaret yalnızca çıkışta silinir, girişte yeniden yazılır.
  let redirecting = false;

  function goToLogin() {
    if (redirecting) {
      return;
    }
    redirecting = true;
    window.location.replace(wasSignedIn() ? `${LOGIN_URL}?oturum=doldu` : LOGIN_URL);
  }

  // Sayfalar API hatasını buraya verir: 401 ise girişe yönlendirir ve true döner.
  function handleAuthError(err) {
    if (err && err.status === 401) {
      goToLogin();
      return true;
    }
    return false;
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

  function renderShell(container, activeKey, email) {
    const brand = el("p", "admin-brand", "SafeMenu Yönetim");

    const list = el("ul");
    PAGES.forEach((page) => {
      const li = el("li");
      if (page.ready) {
        const a = el("a", "admin-nav-link", page.label);
        a.href = page.href;
        if (page.key === activeKey) {
          a.setAttribute("aria-current", "page");
        }
        li.append(a);
      } else {
        const span = el("span", "admin-nav-link is-disabled", page.label);
        span.setAttribute("aria-disabled", "true");
        li.append(span);
      }
      list.append(li);
    });
    const nav = el("nav", "admin-nav");
    nav.setAttribute("aria-label", "Yönetim menüsü");
    nav.append(list);

    const user = el("p", "admin-user", email);
    const logoutBtn = el("button", "btn btn-quiet btn-small admin-logout", "Çıkış");
    logoutBtn.type = "button";
    logoutBtn.addEventListener("click", async () => {
      logoutBtn.disabled = true;
      try {
        await api.logout();
      } catch (err) {
        // Çıkış başarısız olsa da giriş ekranına dönülür; çerez 4 saatte biter.
      }
      clearSignedIn();
      window.location.replace(LOGIN_URL);
    });

    const side = el("div", "admin-side");
    side.append(brand, nav, user, logoutBtn);
    container.replaceChildren(side);
  }

  // Admin sayfası açılışı: oturumu doğrular, kabuğu çizer, sonra sayfayı başlatır.
  async function start(activeKey, onReady) {
    let me;
    try {
      me = await api.me();
    } catch (err) {
      if (!handleAuthError(err)) {
        document.body.textContent = "Sunucuya ulaşılamadı. Sayfayı yenileyin.";
      }
      return;
    }
    markSignedIn();
    const shell = document.getElementById("admin-shell");
    if (shell) {
      renderShell(shell, activeKey, me.email);
    }
    document.body.classList.remove("is-loading");
    if (typeof onReady === "function") {
      onReady(me);
    }
  }

  // Liste aramaları için anahtar (SDD §4.1 normalizasyonuyla aynı sıra):
  // İ → i, I → ı, küçük harf, sonra ı→i ş→s ğ→g ü→u ö→o ç→c â→a, boşluklar tek boşluk.
  // "sut" yazınca "Süt" bulunur. Yalnızca ekrandaki listeyi süzer; sunucuya gitmez.
  const FOLD = { ı: "i", ş: "s", ğ: "g", ü: "u", ö: "o", ç: "c", â: "a" };

  function searchKey(text) {
    return String(text)
      .replace(/İ/g, "i")
      .replace(/I/g, "ı")
      .toLowerCase()
      .replace(/[ışğüöçâ]/g, (ch) => FOLD[ch])
      .replace(/\s+/g, " ")
      .trim();
  }

  window.SafeMenuAdmin = {
    start,
    searchKey,
    handleAuthError,
    markSignedIn,
    homeUrl,
    LOGIN_URL,
  };
})();
