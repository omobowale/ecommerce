/*
 * The admin dashboard: a greeting for the time of day, and tooltips on the charts.
 * The tooltips only repeat what the bars and the "Show as a table" views already show.
 * Text from the page is set with textContent, never as HTML.
 */
(function () {
    "use strict";

    // "Good morning" etc., from the visitor's own clock
    var greeting = document.querySelector("[data-greeting]");
    if (greeting) {
        var hour = new Date().getHours();
        greeting.textContent = hour < 12 ? "Good morning" : hour < 18 ? "Good afternoon" : "Good evening";
    }

    var tip = document.createElement("div");
    tip.className = "dash-tooltip";
    tip.setAttribute("role", "tooltip");
    tip.setAttribute("aria-hidden", "true"); // the marks carry their own aria-label
    var tipValue = document.createElement("strong");
    var tipLabel = document.createElement("span");
    tip.append(tipValue, tipLabel);
    document.body.appendChild(tip);

    var current = null;

    function show(target) {
        current = target;
        tipValue.textContent = target.getAttribute("data-tip-value") || "";
        tipLabel.textContent = target.getAttribute("data-tip-label") || "";
        tip.classList.add("is-visible");
        place(target);
    }

    function hide() {
        current = null;
        tip.classList.remove("is-visible");
    }

    // Above the bar's end (or the bar itself for columns), kept inside the window
    function place(target) {
        var anchor = target.querySelector("[data-tip-anchor]") || target;
        var box = anchor.getBoundingClientRect();
        if (!box.width) box = target.getBoundingClientRect();
        var tipBox = tip.getBoundingClientRect();
        var x = box.left + box.width - tipBox.width / 2;
        if (target.classList.contains("vbars__col")) x = box.left + box.width / 2 - tipBox.width / 2;
        var y = box.top - tipBox.height - 10;
        if (y < 8) y = box.bottom + 10;
        x = Math.max(8, Math.min(x, window.innerWidth - tipBox.width - 8));
        tip.style.left = x + "px";
        tip.style.top = y + "px";
    }

    function markFrom(event) {
        return event.target instanceof Element ? event.target.closest("[data-tip-value]") : null;
    }

    document.addEventListener("pointerover", function (event) {
        var mark = markFrom(event);
        if (mark && mark !== current) show(mark);
    });

    document.addEventListener("pointerout", function (event) {
        var mark = markFrom(event);
        if (mark && !mark.contains(event.relatedTarget)) hide();
    });

    document.addEventListener("focusin", function (event) {
        var mark = markFrom(event);
        if (mark) show(mark);
    });

    document.addEventListener("focusout", function (event) {
        if (markFrom(event)) hide();
    });

    document.addEventListener("keydown", function (event) {
        if (event.key === "Escape") hide();
    });

    window.addEventListener("scroll", function () {
        if (current) place(current);
    }, { passive: true });
})();
