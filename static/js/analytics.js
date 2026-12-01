// Visit statistics for our own panel: records the page and how long it stays
// on screen. No third-party services, no data leaves this site.
(function () {
    "use strict";
    if (!window.fetch || navigator.webdriver) return;

    var viewId = null;
    var visibleMs = 0;
    var shownAt = document.visibilityState === "visible" ? Date.now() : null;
    var lastSent = -1;

    function seconds() {
        var ms = visibleMs + (shownAt ? Date.now() - shownAt : 0);
        return Math.round(ms / 1000);
    }

    function send(url, body, beacon) {
        var json = JSON.stringify(body);
        if (beacon && navigator.sendBeacon) {
            navigator.sendBeacon(url, new Blob([json], { type: "application/json" }));
            return null;
        }
        return fetch(url, {
            method: "POST",
            headers: { "Content-Type": "application/json" },
            body: json,
            credentials: "same-origin",
            keepalive: true
        });
    }

    function ping(beacon) {
        if (!viewId) return;
        var s = seconds();
        if (s === lastSent) return;
        lastSent = s;
        send("/a/ping/", { id: viewId, d: s }, beacon);
    }

    var tz = "";
    try { tz = Intl.DateTimeFormat().resolvedOptions().timeZone || ""; } catch (e) {}

    var req = send("/a/collect/", {
        p: location.pathname + location.search,
        r: document.referrer,
        t: document.title,
        l: document.documentElement.lang,
        tz: tz,
        s: screen.width + "x" + screen.height
    }, false);
    if (req) {
        req.then(function (r) { return r.status === 200 ? r.json() : null; })
            .then(function (d) { if (d && d.id) viewId = d.id; })
            .catch(function () {});
    }

    document.addEventListener("visibilitychange", function () {
        if (document.visibilityState === "visible") {
            shownAt = Date.now();
        } else {
            if (shownAt) visibleMs += Date.now() - shownAt;
            shownAt = null;
            ping(true);
        }
    });
    window.addEventListener("pagehide", function () { ping(true); });
    setInterval(function () { if (shownAt) ping(false); }, 15000);
})();
