// Student profile pages – small enhancements; everything works without JS.
(function () {
  "use strict";

  // Focus the error summary (or confirmation) after load, so keyboard and
  // screen-reader users hear the outcome first.
  var auto = document.querySelector("[data-autofocus]");
  if (auto) auto.focus();

  // Error-summary links move focus to the field itself, not just scroll.
  document.querySelectorAll(".sp-errors a[href^='#']").forEach(function (link) {
    link.addEventListener("click", function (e) {
      var target = document.getElementById(link.getAttribute("href").slice(1));
      if (!target) return;
      e.preventDefault();
      var input = target.matches("input,select,textarea") ? target : target.querySelector("input,select,textarea");
      target.scrollIntoView({ block: "center" });
      (input || target).focus({ preventScroll: true });
    });
  });

  // Once the learner edits an invalid field, drop the red state.
  document.querySelectorAll(".is-invalid").forEach(function (el) {
    el.addEventListener("input", function () { el.classList.remove("is-invalid"); }, { once: true });
    el.addEventListener("change", function () { el.classList.remove("is-invalid"); }, { once: true });
  });

  // Show / hide password.
  document.querySelectorAll("[data-reveal]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      var input = document.getElementById(btn.dataset.reveal);
      if (!input) return;
      var show = input.type === "password";
      input.type = show ? "text" : "password";
      btn.setAttribute("aria-pressed", String(show));
      btn.setAttribute("aria-label", show ? "Hide password" : "Show password");
      btn.querySelector("i").className = show ? "bi bi-eye-slash" : "bi bi-eye";
    });
  });

  // Quick-fill availability columns.
  document.querySelectorAll("[data-fill]").forEach(function (btn) {
    btn.addEventListener("click", function () {
      document.querySelectorAll(".sp-avail__row").forEach(function (row) {
        var boxes = row.querySelectorAll("input[type=checkbox]");
        if (btn.dataset.fill === "clear") boxes.forEach(function (b) { b.checked = false; });
        else if (boxes[+btn.dataset.fill]) boxes[+btn.dataset.fill].checked = true;
      });
    });
  });

  // Show the learner's local equivalent of the UTC slots.
  var offset = -new Date().getTimezoneOffset();
  if (offset !== 0 && window.Intl) {
    var tz = Intl.DateTimeFormat().resolvedOptions().timeZone || "your time zone";
    var h = Math.floor(Math.abs(offset) / 60), m = Math.abs(offset) % 60;
    var utc = "UTC" + (offset > 0 ? "+" : "-") + h + (m ? ":" + String(m).padStart(2, "0") : "");
    document.querySelectorAll("[data-localtime]").forEach(function (n) {
      n.textContent = " (you’re in " + tz + ", " + utc + ")";
      n.hidden = false;
    });
    var fmt = function (hh, mm) {
      var t = (((+hh * 60 + +mm + offset) % 1440) + 1440) % 1440;
      return String(Math.floor(t / 60)).padStart(2, "0") + ":" + String(t % 60).padStart(2, "0");
    };
    document.querySelectorAll("[data-slot-label]").forEach(function (el) {
      var r = el.dataset.slotLabel.match(/(\d{2}):(\d{2})\s*-\s*(\d{2}):(\d{2})/);
      if (!r) return;
      var small = document.createElement("small");
      small.className = "sp-localtime";
      small.textContent = "your time " + fmt(r[1], r[2]) + "–" + fmt(r[3], r[4]);
      el.appendChild(small);
    });
  }
})();
