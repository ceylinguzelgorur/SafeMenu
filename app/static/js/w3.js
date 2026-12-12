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

  const LABEL = {
    idle: "Giriş yap",
    busy: "Giriş yapılıyor…",
    done: "✓ Giriş yapıldı",
  };

  const form = document.getElementById("login-form");
  const email = document.getElementById("email");
  const password = document.getElementById("password");
  const toggle = document.getElementById("toggle-password");
  const loginBtn = document.getElementById("login-btn");
  const loginLabel = document.getElementById("login-btn-label");
  const capsHint = document.getElementById("caps-hint");
  const error = document.getElementById("login-error");
  const expired = document.getElementById("expired-banner");
  const orbit = document.getElementById("allergen-orbit");

  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)");

  function showError(text) {
    error.classList.remove("is-info");
    error.textContent = text;
    error.hidden = false;
    // Kart hafifçe sallanır; animasyon her hatada yeniden başlasın diye
    // sınıf kaldırılıp bir sonraki karede geri eklenir.
    form.classList.remove("is-shaking");
    window.requestAnimationFrame(() => form.classList.add("is-shaking"));
  }

  // Hata değil bilgi (giriş başarılı): nötr kutu, sallanma yok.
  function showInfo(text) {
    error.classList.add("is-info");
    error.textContent = text;
    error.hidden = false;
  }

  function setState(state) {
    loginBtn.classList.toggle("is-busy", state === "busy");
    loginBtn.classList.toggle("is-done", state === "done");
    loginBtn.disabled = state !== "idle";
    loginBtn.setAttribute("aria-busy", String(state === "busy"));
    loginLabel.textContent = LABEL[state];
  }

  function goHome(delay) {
    const home = admin.homeUrl();
    if (!home) {
      setState("idle");
      showInfo(MSG.noScreen);
      return;
    }
    window.setTimeout(() => window.location.replace(home), delay);
  }

  form.addEventListener("animationend", (event) => {
    if (event.target === form) {
      form.classList.remove("is-shaking");
    }
  });

  toggle.addEventListener("click", () => {
    const show = password.type === "password";
    password.type = show ? "text" : "password";
    toggle.textContent = show ? "Gizle" : "Göster";
    toggle.setAttribute("aria-pressed", String(show));
    password.focus();
  });

  // Caps Lock açıkken şifre yanlış yazılmasın diye uyarı (yalnızca şifre alanında).
  function updateCaps(event) {
    if (typeof event.getModifierState === "function") {
      capsHint.hidden = !event.getModifierState("CapsLock");
    }
  }
  password.addEventListener("keydown", updateCaps);
  password.addEventListener("keyup", updateCaps);
  password.addEventListener("blur", () => {
    capsHint.hidden = true;
  });

  // Yazmaya başlayınca eski hata kaybolur.
  [email, password].forEach((input) => {
    input.addEventListener("input", () => {
      error.hidden = true;
    });
  });

  form.addEventListener("submit", async (event) => {
    event.preventDefault();
    error.hidden = true;

    if (!email.value.trim() || !password.value) {
      showError(MSG.fillBoth);
      (email.value.trim() ? password : email).focus();
      return;
    }

    setState("busy");
    try {
      await api.login(email.value.trim(), password.value);
      password.value = "";
      admin.markSignedIn();
      setState("done");
      goHome(reduceMotion.matches ? 0 : 450);
    } catch (err) {
      setState("idle");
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
    }
  });

  // Süs: alerjen simgelerinden biri sırayla safran rengine yanar
  // ("kontrol ediliyor" hissi). Hareket azaltma açıksa ya da sekme
  // görünmüyorsa çalışmaz. Hiçbir veriye dayanmaz.
  const tiles = Array.from(orbit.children);
  let litIndex = -1;
  let timer = null;

  function lightNext() {
    if (litIndex >= 0) {
      tiles[litIndex].classList.remove("is-lit");
    }
    let next = Math.floor(Math.random() * tiles.length);
    if (next === litIndex) {
      next = (next + 1) % tiles.length;
    }
    litIndex = next;
    tiles[litIndex].classList.add("is-lit");
  }

  function startOrbit() {
    if (timer || reduceMotion.matches || document.hidden) {
      return;
    }
    lightNext();
    timer = window.setInterval(lightNext, 1800);
  }

  function stopOrbit() {
    window.clearInterval(timer);
    timer = null;
  }

  document.addEventListener("visibilitychange", () => {
    if (document.hidden) {
      stopOrbit();
    } else {
      startOrbit();
    }
  });
  reduceMotion.addEventListener("change", () => {
    stopOrbit();
    startOrbit();
  });
  startOrbit();

  // "?oturum=doldu" ile gelindiyse sarı bant (SDD §6.2 W3 c).
  expired.hidden = new URLSearchParams(window.location.search).get("oturum") !== "doldu";

  // Zaten giriş yapılmışsa doğrudan panele.
  api.me().then(() => goHome(0)).catch(() => {
    email.focus();
  });
})();
