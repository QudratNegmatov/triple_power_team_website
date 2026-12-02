// "Get in touch" pop-up: opens once for new visitors after a short delay.
(function () {
    "use strict";
    var dialog = document.getElementById("lead-popup");
    if (!dialog || typeof dialog.showModal !== "function") return;

    var DONE = "tpt_popup_done";
    var HIDE_UNTIL = "tpt_popup_hidden_until";
    var delay = parseInt(dialog.getAttribute("data-delay"), 10) || 6;
    var hideDays = parseInt(dialog.getAttribute("data-hide-days"), 10) || 7;

    function read(key) { try { return localStorage.getItem(key); } catch (e) { return null; } }
    function write(key, value) { try { localStorage.setItem(key, value); } catch (e) {} }

    if (read(DONE)) return;
    var hiddenUntil = parseInt(read(HIDE_UNTIL), 10) || 0;
    if (hiddenUntil > Date.now()) return;

    var form = dialog.querySelector(".lead-form");
    var done = dialog.querySelector(".lead-done");
    var status = dialog.querySelector(".lead-status");
    var submitted = false;

    function open() {
        if (dialog.open || document.querySelector("dialog[open]")) return;
        dialog.showModal();
        document.documentElement.classList.add("popup-open");
    }

    function close() {
        if (!submitted) write(HIDE_UNTIL, String(Date.now() + hideDays * 86400000));
        dialog.classList.add("is-closing");
        setTimeout(function () {
            dialog.classList.remove("is-closing");
            if (dialog.open) dialog.close();
            document.documentElement.classList.remove("popup-open");
        }, 180);
    }

    setTimeout(open, delay * 1000);

    dialog.querySelectorAll("[data-popup-close]").forEach(function (b) { b.addEventListener("click", close); });
    dialog.addEventListener("cancel", function (e) { e.preventDefault(); close(); });  // Esc
    dialog.addEventListener("click", function (e) { if (e.target === dialog) close(); });  // backdrop

    function clearErrors() {
        status.textContent = "";
        dialog.querySelectorAll(".lead-error").forEach(function (p) { p.hidden = true; p.textContent = ""; });
        dialog.querySelectorAll(".has-error").forEach(function (el) { el.classList.remove("has-error"); });
    }

    function showErrors(errors) {
        var first = null;
        Object.keys(errors || {}).forEach(function (name) {
            var box = dialog.querySelector('[data-field="' + name + '"]');
            if (!box) return;
            box.classList.add("has-error");
            var p = box.querySelector(".lead-error");
            p.textContent = errors[name].join(" ");
            p.hidden = false;
            if (!first) first = box.querySelector("input");
        });
        if (first) first.focus();
    }

    form.addEventListener("submit", function (e) {
        e.preventDefault();
        clearErrors();
        var button = form.querySelector("button[type=submit]");
        button.disabled = true;
        fetch(form.action, {
            method: "POST",
            body: new FormData(form),
            credentials: "same-origin",
            headers: { "X-Requested-With": "fetch" }
        })
            .then(function (r) { return r.json().then(function (data) { return { status: r.status, data: data }; }); })
            .then(function (res) {
                button.disabled = false;
                if (res.data.ok) {
                    submitted = true;
                    write(DONE, "1");
                    form.hidden = true;
                    done.querySelector("p").textContent = res.data.message;
                    done.hidden = false;
                    setTimeout(close, 4500);
                } else {
                    status.textContent = res.data.message || "";
                    showErrors(res.data.errors);
                }
            })
            .catch(function () {
                button.disabled = false;
                status.textContent = form.getAttribute("data-network-error");
            });
    });
})();
