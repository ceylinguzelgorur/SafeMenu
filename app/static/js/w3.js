/*
 * W3: Yönetim girişi (SDD §6.2, §6.3; KARARLAR §7 giriş).
 * Kayıt ve "şifremi unuttum" yoktur. Şifre hiçbir yere yazılmaz ve loglanmaz.
 */
(function () {
  "use strict";

  const api = window.SafeMenuApi;
  const admin = window.SafeMenuAdmin;

  const MSG = {
    // SDD §6.3 ve KARARLAR §8
    wrongCredentials: "E-posta veya şifre hatalı.",
    // KARARLAR §8 (SDD §6.3'teki kısa metinden önceliklidir; sunucu da bunu döner)
    tooMany: "Çok fazla deneme. Lütfen biraz sonra tekrar deneyin.",
    // Sözlükte yok, bu ekran için önerildi (PR'da sorulacak)
    fillBoth: "E-posta ve şifreyi girin.",
    failed: "Giriş yapılamadı. Sayfayı yenileyip tekrar deneyin.",
    noScreen: "Giriş yapıldı, ancak henüz hazır bir yönetim ekranı yok.",
  };

  const form = document.getElementById("login-form");
  const email = document.getElementById("email");
  const password = document.getElementById("password");
  const toggle = document.getElementById("toggle-password");
  const loginBtn = document.getElementById("login-btn");
  const error = document.getElementById("login-error");
  const expired = document.getElementById("expired-banner");

  function showError(text) {
    error.textContent = text;
    error.hidden = false;
  }

  function goHome() {
    const home = admin.homeUrl();
    if (home) {
      window.location.replace(home);
    } else {
      showError(MSG.noScreen);
    }
  }

  toggle.addEventListener("click", () => {
    const show = password.type === "password";
    password.type = show ? "text" : "password";
    toggle.textContent = show ? "Gizle" : "Göster";
    toggle.setAttribute("aria-pressed", String(show));
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.hidden = true;

    if (!email.value.trim() || !password.value) {
      showError(MSG.fillBoth);
      return;
    }

    loginBtn.disabled = true;
    try {
      await api.login(email.value.trim(), password.value);
      password.value = "";
      admin.markSignedIn();
      goHome();
    } catch (err) {
      if (err.status === 401) {
        showError(MSG.wrongCredentials);
      } else if (err.status === 429) {
        showError(MSG.tooMany);
      } else if (err.status === 422) {
        showError(MSG.fillBoth);
      } else {
        showError(MSG.failed);
      }
      password.value = "";
      password.focus();
    } finally {
      loginBtn.disabled = false;
    }
  });

  // "?oturum=doldu" ile gelindiyse sarı bant (SDD §6.2 W3 c).
  expired.hidden = new URLSearchParams(window.location.search).get("oturum") !== "doldu";

  // Zaten giriş yapılmışsa doğrudan panele.
  api.me().then(goHome).catch(() => {
    email.focus();
  });
})();
