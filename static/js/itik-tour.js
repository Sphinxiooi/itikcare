/* First-login guided tour (markup: templates/includes/onboarding_tour.html).
   Spotlights each step's target element, opening the mobile sidebar drawer when the
   target lives inside it. Skip and the final button both POST to complete_onboarding
   so the tour is never shown again. */
(function () {
    "use strict";
    var root = document.getElementById("itik-tour");
    var stepsEl = document.getElementById("itik-tour-steps");
    var labelsEl = document.getElementById("itik-tour-labels");
    if (!root || !stepsEl || !labelsEl) { return; }

    var steps = JSON.parse(stepsEl.textContent);
    var labels = JSON.parse(labelsEl.textContent);
    var spot = root.querySelector(".itik-tour__spot");
    var card = root.querySelector(".itik-tour__card");
    var progress = root.querySelector(".itik-tour__progress");
    var title = root.querySelector(".itik-tour__title");
    var body = root.querySelector(".itik-tour__body");
    var nextBtn = root.querySelector(".itik-tour__next");
    var backBtn = root.querySelector(".itik-tour__back");
    var skipBtn = root.querySelector(".itik-tour__skip");
    var sidebar = document.getElementById("sidebar");
    var index = 0;
    var PAD = 6;
    var MARGIN = 12;
    var RING = 3;      // width of the spotlight's green outline
    var CORNER = 22;   // closest the arrow may get to a card corner

    function isDrawer() { return window.matchMedia("(max-width: 767px)").matches; }

    // On phones the sidebar is an off-screen drawer: slide it in for sidebar targets only.
    function setDrawer(open) {
        if (!sidebar || !isDrawer()) { return; }
        sidebar.classList.toggle("-translate-x-full", !open);
    }

    // On phones the four main pages also sit in the bottom tab bar. Point at that tab
    // (where the farmer will actually tap) instead of opening the drawer.
    function tabFor(step) {
        var m = step.target && step.target.match(/^\[data-tour=(\w+)\]$/);
        if (!m || !isDrawer()) { return null; }
        var tab = document.querySelector('[data-tour-tab="' + m[1] + '"]');
        return tab && tab.getClientRects().length ? tab : null;
    }

    function place(step) {
        var target = tabFor(step) || (step.target ? document.querySelector(step.target) : null);
        card.classList.toggle("itik-tour__card--center", !target);
        card.classList.toggle("itik-tour__card--final", !!step.final);
        spot.classList.toggle("itik-tour__spot--none", !target);
        card.removeAttribute("data-arrow");
        if (!target) {
            // Drop the last step's inline position, or it would override the centred styles.
            card.style.top = card.style.left = "";
            spot.style.top = spot.style.left = spot.style.width = spot.style.height = "";
            return;
        }
        var r = target.getBoundingClientRect();
        var vw = window.innerWidth;
        var vh = window.innerHeight;
        // Keep the whole ring on screen: bottom tabs and the avatar touch the edges.
        var x = Math.max(RING, r.left - PAD);
        var y = Math.max(RING, r.top - PAD);
        spot.style.left = x + "px";
        spot.style.top = y + "px";
        spot.style.width = (Math.min(vw - RING, r.right + PAD) - x) + "px";
        spot.style.height = (Math.min(vh - RING, r.bottom + PAD) - y) + "px";

        var cw = card.offsetWidth;
        var ch = card.offsetHeight;
        var left;
        var top;
        var arrow;   // the card edge the arrow sits on, i.e. the side facing the target
        if (!isDrawer() && r.right + MARGIN + PAD + cw <= vw - MARGIN) {
            left = r.right + MARGIN + PAD;              // beside the target (desktop sidebar)
            top = r.top;
            arrow = "left";
        } else {
            left = r.left + r.width / 2 - cw / 2;       // below it (header icons)
            top = r.bottom + MARGIN + PAD;
            arrow = "up";
            if (top + ch > vh - MARGIN) {               // above it (bottom tab bar)
                top = r.top - ch - MARGIN - PAD;
                arrow = "down";
            }
        }
        left = Math.min(Math.max(MARGIN, left), vw - cw - MARGIN);
        top = Math.min(Math.max(MARGIN, top), vh - ch - MARGIN);
        card.style.left = left + "px";
        card.style.top = top + "px";

        // Aim the arrow at the middle of the target, staying clear of the rounded corners.
        var along = arrow === "left" ? r.top + r.height / 2 - top : r.left + r.width / 2 - left;
        var length = arrow === "left" ? ch : cw;
        card.style.setProperty("--arrow-at", Math.min(Math.max(CORNER, along), length - CORNER) + "px");
        card.setAttribute("data-arrow", arrow);
    }

    function show(i) {
        index = i;
        var step = steps[i];
        var inSidebar = !!(step.target && step.target.indexOf("data-tour") !== -1) && !tabFor(step);
        setDrawer(inSidebar);

        // Steps 1..N-2 are the numbered "stops"; the welcome and final cards are unnumbered.
        progress.textContent = (i === 0 || step.final)
            ? ""
            : labels.step.replace("{n}", i).replace("{total}", steps.length - 2);
        title.textContent = "";
        if (step.icon) {
            // The ItikCare logo mark (not an emoji) tops the welcome and final cards.
            var icon = document.createElement("img");
            icon.className = "itik-tour__icon";
            icon.alt = "";
            icon.src = root.dataset.logo;
            title.appendChild(icon);
        }
        title.appendChild(document.createTextNode(step.title));
        body.textContent = step.body;
        body.hidden = !step.body;   // the final card has a title only
        nextBtn.textContent = step.final ? labels.finish : (i === 0 ? labels.start : labels.next);
        backBtn.hidden = i === 0;
        skipBtn.hidden = !!step.final;

        place(step);
        // Let the drawer finish sliding (200ms) before measuring the target again.
        window.setTimeout(function () {
            place(step);
            card.focus({ preventScroll: true });
        }, inSidebar && isDrawer() ? 260 : 30);
    }

    function finish() {
        setDrawer(false);
        var form = document.createElement("form");
        form.method = "post";
        form.action = root.dataset.completeUrl;
        var token = document.createElement("input");
        token.type = "hidden";
        token.name = "csrfmiddlewaretoken";
        token.value = root.dataset.csrf;
        form.appendChild(token);
        document.body.appendChild(form);
        form.submit();
    }

    nextBtn.addEventListener("click", function () {
        if (steps[index].final) { finish(); } else { show(index + 1); }
    });
    backBtn.addEventListener("click", function () { if (index > 0) { show(index - 1); } });
    skipBtn.addEventListener("click", finish);
    document.addEventListener("keydown", function (e) {
        if (root.hidden) { return; }
        if (e.key === "Escape") { finish(); }
        else if (e.key === "ArrowRight") { nextBtn.click(); }
        else if (e.key === "ArrowLeft") { backBtn.click(); }
    });
    window.addEventListener("resize", function () { if (!root.hidden) { show(index); } });

    root.hidden = false;
    show(0);
})();
