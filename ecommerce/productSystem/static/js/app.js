/*
 * Front-end behaviour for the store:
 * themes, dropdown menus, toasts, add-to-cart without a page reload, dialogs,
 * quantity steppers, the description editor, image upload preview,
 * the custom colour picker, the live preview on the product form,
 * search suggestions, and the password show/hide button and strength meter.
 *
 * Everything works without JavaScript too; this file only makes it nicer.
 */
(function () {
    "use strict";

    const $ = (selector, root = document) => root.querySelector(selector);
    const $$ = (selector, root = document) => Array.from(root.querySelectorAll(selector));
    const html = document.documentElement;

    /* ------------------------------------------------------------------
       Theme
       ------------------------------------------------------------------ */

    const THEME_KEY = "theme";
    const THEMES = ["system", "light", "dark", "ocean", "rose", "forest"];
    const darkQuery = window.matchMedia("(prefers-color-scheme: dark)");

    // The admin saves "auto" for "follow the device"; anything unknown also means "system"
    function savedTheme() {
        let choice = "system";
        try {
            choice = localStorage.getItem(THEME_KEY) || "system";
        } catch (error) {
            /* storage unavailable */
        }
        return THEMES.includes(choice) ? choice : "system";
    }

    function applyTheme(choice) {
        html.dataset.theme = choice === "system" ? (darkQuery.matches ? "dark" : "light") : choice;
        html.dataset.themeChoice = choice;
        $$("[data-theme-option]").forEach((option) => {
            const active = option.dataset.themeOption === choice;
            option.classList.toggle("is-active", active);
            option.setAttribute("aria-checked", String(active));
        });
    }

    function setTheme(choice) {
        try {
            localStorage.setItem(THEME_KEY, choice);
        } catch (error) {
            /* storage unavailable (private mode): the theme still applies to this page */
        }
        html.classList.add("theme-transition");
        applyTheme(choice);
        window.setTimeout(() => html.classList.remove("theme-transition"), 350);
    }

    applyTheme(savedTheme());
    darkQuery.addEventListener("change", () => {
        if (savedTheme() === "system") applyTheme("system");
    });
    // Keep other open tabs in step
    window.addEventListener("storage", (event) => {
        if (event.key === THEME_KEY) applyTheme(savedTheme());
    });

    /* ------------------------------------------------------------------
       Dropdown menus
       ------------------------------------------------------------------ */

    function closeDropdowns(except) {
        $$("[data-dropdown].is-open").forEach((dropdown) => {
            if (dropdown === except) return;
            dropdown.classList.remove("is-open");
            const toggle = $("[data-dropdown-toggle]", dropdown);
            if (toggle) toggle.setAttribute("aria-expanded", "false");
        });
    }

    /* ------------------------------------------------------------------
       Toasts
       ------------------------------------------------------------------ */

    const TOAST_ICONS = {
        success: "fa-circle-check",
        warning: "fa-triangle-exclamation",
        error: "fa-circle-exclamation",
        info: "fa-circle-info",
    };

    function dismissToast(toast) {
        if (!toast || toast.classList.contains("is-leaving")) return;
        toast.classList.add("is-leaving");
        toast.addEventListener("animationend", () => toast.remove(), { once: true });
        window.setTimeout(() => toast.remove(), 400); // in case animations are turned off
    }

    function armToast(toast) {
        let timer = window.setTimeout(() => dismissToast(toast), 5000);
        toast.addEventListener("mouseenter", () => window.clearTimeout(timer));
        toast.addEventListener("mouseleave", () => {
            timer = window.setTimeout(() => dismissToast(toast), 2500);
        });
    }

    function showToast(level, message, withCartLink) {
        const template = $("#toast-template");
        const region = $("[data-toasts]");
        if (!template || !region) return;

        const toast = template.content.firstElementChild.cloneNode(true);
        toast.classList.add(`toast--${level}`);
        $(".toast__icon i", toast).classList.add(TOAST_ICONS[level] || TOAST_ICONS.info);
        $(".toast__text", toast).textContent = message;
        $(".toast__action", toast).hidden = !withCartLink;
        region.appendChild(toast);
        armToast(toast);

        const visible = $$("[data-toast]:not(.is-leaving)", region);
        if (visible.length > 3) dismissToast(visible[0]);
    }

    $$("[data-toast]").forEach(armToast);

    /* ------------------------------------------------------------------
       Clicks: theme options, dropdowns, dialogs, toasts, steppers
       ------------------------------------------------------------------ */

    document.addEventListener("click", (event) => {
        const target = event.target;

        const themeOption = target.closest("[data-theme-option]");
        if (themeOption) {
            setTheme(themeOption.dataset.themeOption);
            closeDropdowns();
            return;
        }

        const toggle = target.closest("[data-dropdown-toggle]");
        if (toggle) {
            const dropdown = toggle.closest("[data-dropdown]");
            const open = !dropdown.classList.contains("is-open");
            closeDropdowns(dropdown);
            dropdown.classList.toggle("is-open", open);
            toggle.setAttribute("aria-expanded", String(open));
            return;
        }

        const dialogOpener = target.closest("[data-dialog-open]");
        if (dialogOpener) {
            const dialog = document.getElementById(dialogOpener.dataset.dialogOpen);
            if (dialog && typeof dialog.showModal === "function") {
                event.preventDefault(); // without JS the link opens the confirmation page instead
                closeDropdowns();
                dialog.showModal();
            }
            return;
        }

        const dialogCloser = target.closest("[data-dialog-close]");
        if (dialogCloser) {
            dialogCloser.closest("dialog").close();
            return;
        }

        const toastClose = target.closest("[data-toast-close]");
        if (toastClose) {
            dismissToast(toastClose.closest("[data-toast]"));
            return;
        }

        const passwordToggle = target.closest("[data-password-toggle]");
        if (passwordToggle) {
            showPassword(passwordToggle, passwordToggle.getAttribute("aria-pressed") !== "true");
            return;
        }

        const stepButton = target.closest("[data-step]");
        if (stepButton) {
            const input = $("input", stepButton.closest("[data-stepper]"));
            if (!input || input.disabled) return;
            const min = input.min === "" ? -Infinity : Number(input.min);
            const max = input.max === "" ? Infinity : Number(input.max);
            const next = (Number(input.value) || 0) + Number(stepButton.dataset.step);
            input.value = Math.min(max, Math.max(min, next));
            input.dispatchEvent(new Event("input", { bubbles: true }));
            return;
        }

        if (!target.closest("[data-dropdown]")) closeDropdowns();
    });

    // Clicking the dark area around a dialog closes it
    $$("dialog.modal").forEach((dialog) => {
        dialog.addEventListener("click", (event) => {
            if (event.target === dialog) dialog.close();
        });
    });

    document.addEventListener("keydown", (event) => {
        if (event.key === "Escape") closeDropdowns();

        // Press "/" anywhere to jump to the search box
        const active = document.activeElement;
        const typing = active && (/^(INPUT|TEXTAREA|SELECT)$/.test(active.tagName) || active.isContentEditable);
        if (event.key === "/" && !typing && !event.ctrlKey && !event.metaKey && !event.altKey) {
            const search = $("[data-search-input]");
            if (search) {
                event.preventDefault();
                search.focus();
                search.select();
            }
        }
    });

    // Sort dropdown applies as soon as it changes
    $$("[data-autosubmit]").forEach((select) => {
        select.addEventListener("change", () => select.form.submit());
    });

    /* ------------------------------------------------------------------
       Add to cart without reloading the page
       ------------------------------------------------------------------ */

    function updateCartCount(count) {
        $$("[data-cart-count]").forEach((badge) => {
            badge.textContent = count;
            badge.hidden = !count;
            badge.classList.remove("is-bumped");
            void badge.offsetWidth; // restart the animation
            badge.classList.add("is-bumped");
        });
    }

    document.addEventListener("submit", async (event) => {
        const form = event.target.closest("form[data-ajax-cart]");
        if (!form || !window.fetch) return;
        event.preventDefault();

        const button = $("[type=submit]", form);
        const icon = $("i", button);
        const iconClass = icon ? icon.className : "";
        button.classList.add("is-loading");
        if (icon) icon.className = "fa-solid fa-spinner fa-spin";

        let data = null;
        try {
            const response = await fetch(form.action, {
                method: "POST",
                body: new FormData(form),
                headers: { Accept: "application/json" },
                credentials: "same-origin",
            });
            if (response.ok) data = await response.json();
        } catch (error) {
            data = null;
        }

        button.classList.remove("is-loading");
        if (icon) icon.className = iconClass;

        if (!data) {
            form.submit(); // fall back to a normal form post
            return;
        }

        updateCartCount(data.cart_count);
        showToast(data.level, data.message, data.level === "success");

        if (data.level === "success" && icon) {
            button.classList.add("is-success");
            icon.className = "fa-solid fa-check";
            window.setTimeout(() => {
                button.classList.remove("is-success");
                icon.className = iconClass;
            }, 1400);
        }

        // Product page: keep the quantity box and "in your cart" note up to date
        const note = $("[data-in-cart-note]", form);
        if (note) {
            note.hidden = !data.in_cart;
            $("[data-in-cart-count]", note).textContent = data.in_cart;
        }
        const quantity = $("[data-quantity-input]", form);
        if (quantity) {
            const max = Math.max(data.can_add, 1);
            quantity.max = max;
            quantity.value = Math.min(Number(quantity.value) || 1, max);
            quantity.disabled = data.can_add === 0;
        }
        if (data.can_add === 0) button.disabled = true;
    });

    /* ------------------------------------------------------------------
       Description markup
       Same rules as the rich_text / plain_text filters in
       templatetags/product_extras.py, used for the editor's preview.
       ------------------------------------------------------------------ */

    const escapeHtml = (text) =>
        text
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#x27;");

    const inlineMarkup = (text) =>
        text
            .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
            .replace(/~~(.+?)~~/g, "<del>$1</del>")
            .replace(/\*(\S(?:.*?\S)?)\*/g, "<em>$1</em>");

    function renderRichText(text) {
        const out = [];
        let paragraph = [];
        let listTag = null;

        const flushParagraph = () => {
            if (paragraph.length) out.push(`<p>${paragraph.join("<br>")}</p>`);
            paragraph = [];
        };
        const closeList = () => {
            if (listTag) out.push(`</${listTag}>`);
            listTag = null;
        };
        const openList = (tag) => {
            if (listTag === tag) return;
            closeList();
            out.push(`<${tag}>`);
            listTag = tag;
        };

        // Escape first, so the only HTML in the result is the tags added below
        escapeHtml(text)
            .replace(/\r\n?/g, "\n")
            .split("\n")
            .forEach((rawLine) => {
                const line = rawLine.trim();
                let match;
                if (!line) {
                    flushParagraph();
                    closeList();
                } else if ((match = line.match(/^[-*]\s+(.*)$/))) {
                    flushParagraph();
                    openList("ul");
                    out.push(`<li>${inlineMarkup(match[1])}</li>`);
                } else if ((match = line.match(/^\d+[.)]\s+(.*)$/))) {
                    flushParagraph();
                    openList("ol");
                    out.push(`<li>${inlineMarkup(match[1])}</li>`);
                } else if ((match = line.match(/^#{1,3}\s+(.*)$/))) {
                    flushParagraph();
                    closeList();
                    out.push(`<h3>${inlineMarkup(match[1])}</h3>`);
                } else if ((match = line.match(/^&gt;\s?(.*)$/))) {
                    flushParagraph();
                    closeList();
                    out.push(`<blockquote>${inlineMarkup(match[1])}</blockquote>`);
                } else {
                    closeList();
                    paragraph.push(inlineMarkup(line));
                }
            });

        flushParagraph();
        closeList();
        return out.join("");
    }

    const BLOCK_PREFIX = /^\s*([-*]\s+|\d+[.)]\s+|#{1,3}\s+|>\s?)/;

    function plainText(text) {
        return text
            .split(/\r\n?|\n/)
            .map((line) => line.replace(BLOCK_PREFIX, "").trim())
            .filter(Boolean)
            .join(" ")
            .replace(/\*\*(.+?)\*\*/g, "$1")
            .replace(/~~(.+?)~~/g, "$1")
            .replace(/\*(\S(?:.*?\S)?)\*/g, "$1");
    }

    /* ------------------------------------------------------------------
       Description editor (toolbar + write/preview tabs)
       ------------------------------------------------------------------ */

    const LINE_PREFIX_TESTS = {
        ul: /^\s*[-*]\s+/,
        ol: /^\s*\d+[.)]\s+/,
        heading: /^\s*#{1,3}\s+/,
        quote: /^\s*>\s?/,
    };

    function initEditor(editor) {
        const textarea = $("textarea", editor);
        if (!textarea) return;
        const preview = $("[data-editor-preview]", editor);
        const counter = $("[data-editor-count]", editor);
        const formatButtons = $$("[data-format]", editor);
        const tabs = $$("[data-editor-tab]", editor);
        const maxLength = Number(textarea.getAttribute("maxlength")) || 0;

        function updateCount() {
            if (!counter) return;
            const length = textarea.value.length;
            counter.textContent = maxLength ? `${length} / ${maxLength}` : `${length} characters`;
            counter.classList.toggle("is-near-limit", maxLength > 0 && length > maxLength * 0.9);
        }

        // Replace part of the text. execCommand keeps Ctrl+Z working; setRangeText is the fallback.
        function replaceRange(start, end, text) {
            textarea.focus();
            textarea.setSelectionRange(start, end);
            const done = text !== "" && document.execCommand && document.execCommand("insertText", false, text);
            if (!done) {
                textarea.setRangeText(text, start, end, "end");
                textarea.dispatchEvent(new Event("input", { bubbles: true }));
            }
        }

        function toggleWrap(marker, placeholder) {
            const value = textarea.value;
            let start = textarea.selectionStart;
            let end = textarea.selectionEnd;
            // Leave surrounding spaces outside the markers
            while (start < end && /\s/.test(value[start])) start += 1;
            while (end > start && /\s/.test(value[end - 1])) end -= 1;

            const before = value.slice(start - marker.length, start);
            const after = value.slice(end, end + marker.length);
            if (start >= marker.length && before === marker && after === marker) {
                // Already formatted: remove the markers
                replaceRange(start - marker.length, end + marker.length, value.slice(start, end));
                textarea.setSelectionRange(start - marker.length, end - marker.length);
                return;
            }

            const selected = value.slice(start, end) || placeholder;
            replaceRange(start, end, marker + selected + marker);
            textarea.setSelectionRange(start + marker.length, start + marker.length + selected.length);
        }

        function toggleLinePrefix(kind) {
            const value = textarea.value;
            const start = textarea.selectionStart;
            const end = textarea.selectionEnd;
            const lineStart = start === 0 ? 0 : value.lastIndexOf("\n", start - 1) + 1;
            let lineEnd = value.indexOf("\n", end > start && value[end - 1] === "\n" ? end - 1 : end);
            if (lineEnd === -1) lineEnd = value.length;

            const lines = value.slice(lineStart, lineEnd).split("\n");
            const filled = lines.filter((line) => line.trim());
            const prefixFor = (n) => ({ ul: "- ", ol: `${n}. `, heading: "## ", quote: "> " })[kind];

            if (!filled.length) {
                // Empty line: just start the block
                replaceRange(lineStart, lineEnd, prefixFor(1));
                return;
            }

            const removing = filled.every((line) => LINE_PREFIX_TESTS[kind].test(line));
            let number = 0;
            const result = lines
                .map((line) => {
                    if (!line.trim()) return line;
                    const bare = line.replace(BLOCK_PREFIX, "");
                    if (removing) return bare;
                    number += 1;
                    return prefixFor(number) + bare;
                })
                .join("\n");

            replaceRange(lineStart, lineEnd, result);
            textarea.setSelectionRange(lineStart, lineStart + result.length);
        }

        function applyFormat(format) {
            if (textarea.hidden) return;
            if (format === "bold") toggleWrap("**", "bold text");
            else if (format === "italic") toggleWrap("*", "italic text");
            else if (format === "strike") toggleWrap("~~", "struck text");
            else toggleLinePrefix(format);

            const button = $(`[data-format="${format}"]`, editor);
            if (button) {
                button.classList.add("is-pressed");
                window.setTimeout(() => button.classList.remove("is-pressed"), 180);
            }
        }

        function setMode(mode) {
            const previewing = mode === "preview";
            tabs.forEach((tab) => {
                const active = tab.dataset.editorTab === mode;
                tab.classList.toggle("is-active", active);
                tab.setAttribute("aria-selected", String(active));
            });
            if (previewing) preview.innerHTML = renderRichText(textarea.value);
            preview.hidden = !previewing;
            textarea.hidden = previewing;
            formatButtons.forEach((button) => {
                button.disabled = previewing;
            });
            if (!previewing) textarea.focus();
        }

        formatButtons.forEach((button) => {
            button.addEventListener("mousedown", (event) => event.preventDefault()); // keep the text selected
            button.addEventListener("click", () => applyFormat(button.dataset.format));
        });
        tabs.forEach((tab) => tab.addEventListener("click", () => setMode(tab.dataset.editorTab)));

        textarea.addEventListener("keydown", (event) => {
            const shortcut = (event.ctrlKey || event.metaKey) && !event.altKey;
            if (shortcut && event.key.toLowerCase() === "b") {
                event.preventDefault();
                applyFormat("bold");
                return;
            }
            if (shortcut && event.key.toLowerCase() === "i") {
                event.preventDefault();
                applyFormat("italic");
                return;
            }

            // Enter inside a list continues it; Enter on an empty item ends it
            if (event.key !== "Enter" || event.shiftKey || shortcut) return;
            const position = textarea.selectionStart;
            if (position !== textarea.selectionEnd) return;
            const value = textarea.value;
            const lineStart = position === 0 ? 0 : value.lastIndexOf("\n", position - 1) + 1;
            const line = value.slice(lineStart, position);
            const bullet = line.match(/^(\s*)([-*])\s+(.*)$/);
            const numbered = line.match(/^(\s*)(\d+)([.)])\s+(.*)$/);
            if (!bullet && !numbered) return;

            event.preventDefault();
            const content = bullet ? bullet[3] : numbered[4];
            if (!content.trim()) {
                replaceRange(lineStart, position, "");
                return;
            }
            const prefix = bullet
                ? `${bullet[1]}${bullet[2]} `
                : `${numbered[1]}${Number(numbered[2]) + 1}${numbered[3]} `;
            replaceRange(position, position, `\n${prefix}`);
        });

        // If the form is submitted from the preview tab with an empty description, show the box again
        textarea.addEventListener("invalid", () => setMode("write"));
        textarea.addEventListener("input", updateCount);
        updateCount();
    }

    /* ------------------------------------------------------------------
       Image dropzone
       ------------------------------------------------------------------ */

    const ALLOWED_IMAGE_TYPES = ["image/jpeg", "image/png", "image/webp", "image/gif"];
    const formatBytes = (bytes) =>
        bytes >= 1024 * 1024 ? `${(bytes / (1024 * 1024)).toFixed(1)} MB` : `${Math.max(1, Math.round(bytes / 1024))} KB`;

    function initDropzone(zone) {
        const input = $("input[type=file]", zone);
        const image = $("[data-dropzone-img]", zone);
        const removeButton = $("[data-dropzone-remove]", zone);
        const field = zone.closest(".field") || zone.parentElement;
        const errorBox = $("[data-dropzone-error]", field);
        const removeCheckbox = $("[data-remove-image]", field);
        const maxBytes = Number(zone.dataset.maxBytes) || 5 * 1024 * 1024;
        let objectUrl = null;

        function showError(message) {
            if (!errorBox) return;
            errorBox.replaceChildren();
            errorBox.hidden = !message;
            if (!message) return;
            const icon = document.createElement("i");
            icon.className = "fa-solid fa-circle-exclamation";
            errorBox.append(icon, ` ${message}`);
        }

        function setImage(src) {
            zone.classList.toggle("has-file", Boolean(src));
            if (src) image.src = src;
            else image.removeAttribute("src");
            document.dispatchEvent(new CustomEvent("product-image-change", { detail: { src: src || "" } }));
        }

        ["dragenter", "dragover"].forEach((type) => zone.addEventListener(type, () => zone.classList.add("is-dragging")));
        ["dragleave", "dragend", "drop"].forEach((type) =>
            zone.addEventListener(type, () => zone.classList.remove("is-dragging"))
        );

        input.addEventListener("change", () => {
            const file = input.files && input.files[0];
            showError("");
            if (!file) return;
            if (!ALLOWED_IMAGE_TYPES.includes(file.type)) {
                input.value = "";
                showError("Please choose a JPG, PNG, WebP or GIF image.");
                return;
            }
            if (file.size > maxBytes) {
                input.value = "";
                showError(`That image is ${formatBytes(file.size)}. The limit is ${formatBytes(maxBytes)}.`);
                return;
            }
            if (objectUrl) URL.revokeObjectURL(objectUrl);
            objectUrl = URL.createObjectURL(file);
            if (removeCheckbox) removeCheckbox.checked = false;
            setImage(objectUrl);
        });

        if (removeButton) {
            removeButton.addEventListener("click", (event) => {
                event.preventDefault();
                input.value = "";
                if (removeCheckbox) removeCheckbox.checked = true;
                showError("");
                setImage(null);
            });
        }
    }

    /* ------------------------------------------------------------------
       Custom colour swatch
       ------------------------------------------------------------------ */

    $$("[data-custom-color]").forEach((picker) => {
        const option = picker.closest(".swatch-option");
        const radio = $("[data-custom-color-radio]", option);
        const dot = $(".swatch-option__dot", option);
        const choose = () => {
            radio.value = picker.value;
            radio.checked = true;
            dot.style.setProperty("--swatch", picker.value);
            dot.classList.add("has-color");
            radio.dispatchEvent(new Event("change", { bubbles: true }));
        };
        picker.addEventListener("click", choose);
        picker.addEventListener("input", choose);
        picker.addEventListener("change", choose);
    });

    /* ------------------------------------------------------------------
       Live preview card on the product form
       ------------------------------------------------------------------ */

    function initLivePreview(form) {
        const card = $("[data-live-preview]");
        if (!card) return;
        const part = (name) => $(`[data-live="${name}"]`, card);
        const currency = card.dataset.currency || "";
        const money = new Intl.NumberFormat("en-US", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
        const field = (name) => form.elements.namedItem(name);

        function update() {
            part("name").textContent = field("name").value.trim() || "Product name";

            const price = parseFloat(field("price").value);
            part("price").textContent = currency + money.format(Number.isFinite(price) ? price : 0);

            part("description").textContent =
                plainText(field("description").value) || "Your description will appear here.";

            const checked = form.querySelector('input[name="color"]:checked');
            part("swatch").style.setProperty("--swatch", checked ? checked.value : "transparent");
            part("color").textContent = checked ? checked.dataset.label || checked.value.toUpperCase() : "No colour";
        }

        document.addEventListener("product-image-change", (event) => {
            const src = event.detail.src;
            const image = part("image");
            image.hidden = !src;
            if (src) image.src = src;
            part("placeholder").hidden = Boolean(src);
            part("media").classList.toggle("has-image", Boolean(src));
        });

        form.addEventListener("input", update);
        form.addEventListener("change", update);
        update();
    }

    /* ------------------------------------------------------------------
       Search suggestions: matching products drop down under the search box.
       Arrow keys move through them, Enter opens one (or the full results
       page when none is picked), Escape closes the list.
       ------------------------------------------------------------------ */

    function element(tag, className, text) {
        const node = document.createElement(tag);
        if (className) node.className = className;
        if (text !== undefined) node.textContent = text;
        return node;
    }

    // The text with the first match of the query wrapped in <mark> (built as DOM nodes, never as HTML)
    function highlightMatch(text, query) {
        const fragment = document.createDocumentFragment();
        const needle = query.toLowerCase();
        const haystack = text.toLowerCase();
        const found = needle ? haystack.indexOf(needle) : -1;
        // Lower-casing changes the length of a few letters; then just show the plain text
        if (found === -1 || haystack.length !== text.length) {
            fragment.append(text);
            return fragment;
        }
        fragment.append(
            text.slice(0, found),
            element("mark", "", text.slice(found, found + needle.length)),
            text.slice(found + needle.length)
        );
        return fragment;
    }

    function resultItem(result, index, query) {
        const item = element("li", "search-result");
        item.id = `search-option-${index}`;
        item.setAttribute("role", "option");
        item.setAttribute("aria-selected", "false");

        const link = element("a", "search-result__link");
        link.href = result.url;
        link.tabIndex = -1;

        const media = element("span", "search-result__media");
        if (result.image) {
            const image = element("img");
            image.src = result.image;
            image.alt = "";
            media.append(image);
        } else {
            media.append(element("i", "fa-solid fa-image"));
        }

        const body = element("span", "search-result__body");
        const name = element("span", "search-result__name");
        name.append(highlightMatch(result.name, query));
        body.append(name);
        if (result.snippet) {
            // Only the description matched: show the part that did
            const snippet = element("span", "search-result__snippet");
            snippet.append(highlightMatch(result.snippet, query));
            body.append(snippet);
        } else {
            const meta = element("span", `search-result__meta search-result__meta--${result.stock}`);
            const dot = element("i", "fa-solid fa-circle search-result__dot");
            dot.setAttribute("aria-hidden", "true");
            meta.append(dot, element("span", "", result.stock_label));
            body.append(meta);
        }

        link.append(media, body, element("span", "search-result__price", result.price));
        item.append(link);
        return item;
    }

    function initSearch(form) {
        const input = $("[data-search-input]", form);
        const panel = $("[data-search-panel]", form);
        const list = $("[data-search-list]", form);
        const endpoint = form.dataset.searchUrl;
        if (!input || !panel || !list || !endpoint || !window.fetch) return;

        const count = $("[data-search-count]", form);
        const empty = $("[data-search-empty]", form);
        const emptyText = $("[data-search-empty-text]", form);
        const seeAll = $("[data-search-all]", form);
        const seeAllText = $("[data-search-all-text]", form);
        const cache = new Map();
        let controller = null;
        let timer = null;
        let active = -1;

        const options = () => $$("[role=option]", list);

        function setActive(index) {
            const items = options();
            active = index;
            items.forEach((item, i) => {
                const on = i === active;
                item.classList.toggle("is-active", on);
                item.setAttribute("aria-selected", String(on));
                if (on) item.scrollIntoView({ block: "nearest" });
            });
            if (active >= 0 && items[active]) input.setAttribute("aria-activedescendant", items[active].id);
            else input.removeAttribute("aria-activedescendant");
        }

        function open() {
            panel.hidden = false;
            form.classList.add("is-open");
            input.setAttribute("aria-expanded", "true");
        }

        function close() {
            window.clearTimeout(timer);
            panel.hidden = true;
            form.classList.remove("is-open");
            input.setAttribute("aria-expanded", "false");
            setActive(-1);
        }

        function render(data) {
            const found = data.results.length > 0;
            list.replaceChildren(...data.results.map((result, index) => resultItem(result, index, data.query)));
            list.hidden = !found;
            empty.hidden = found;
            emptyText.textContent = `No products match “${data.query}”`;
            count.textContent = found ? `${data.total} found` : "No matches";
            seeAll.hidden = !found;
            seeAll.href = data.see_all;
            seeAllText.textContent =
                data.total > data.results.length ? `See all ${data.total} results` : `Show results for “${data.query}”`;
            setActive(-1);
            open();
        }

        async function lookup() {
            const query = input.value.trim();
            if (!query) {
                close();
                return;
            }
            if (cache.has(query)) {
                render(cache.get(query));
                return;
            }

            if (controller) controller.abort();
            const mine = new AbortController();
            controller = mine;
            form.classList.add("is-loading");
            try {
                const response = await fetch(`${endpoint}?${new URLSearchParams({ q: query })}`, {
                    headers: { Accept: "application/json" },
                    credentials: "same-origin",
                    signal: mine.signal,
                });
                if (!response.ok) throw new Error(`Search failed (${response.status})`);
                const data = await response.json();
                cache.set(query, data);
                // Only show it if it still matches what's typed and the user hasn't moved on
                if (input.value.trim() === query && document.activeElement === input) render(data);
            } catch (error) {
                if (error.name !== "AbortError") close(); // pressing Enter still opens the normal results page
            } finally {
                if (controller === mine) form.classList.remove("is-loading");
            }
        }

        input.addEventListener("input", () => {
            window.clearTimeout(timer);
            if (!input.value.trim()) {
                close();
                return;
            }
            timer = window.setTimeout(lookup, 150);
        });

        input.addEventListener("focus", () => {
            if (input.value.trim()) lookup();
        });

        input.addEventListener("keydown", (event) => {
            const items = options();
            if (event.key === "ArrowDown" || event.key === "ArrowUp") {
                event.preventDefault();
                if (panel.hidden) {
                    lookup();
                    return;
                }
                if (!items.length) return;
                if (event.key === "ArrowDown") setActive(active + 1 >= items.length ? 0 : active + 1);
                else setActive(active <= 0 ? items.length - 1 : active - 1);
            } else if (event.key === "Enter" && !panel.hidden && items[active]) {
                event.preventDefault();
                window.location.assign($("a", items[active]).href);
            } else if (event.key === "Escape" && !panel.hidden) {
                event.preventDefault(); // keep the text; a second Escape clears it
                close();
            }
        });

        // Hovering a result highlights it, like the arrow keys do
        list.addEventListener("mousemove", (event) => {
            const item = event.target.closest("[role=option]");
            const index = item ? options().indexOf(item) : -1;
            if (index !== -1 && index !== active) setActive(index);
        });

        // Clicking inside the list must not take focus away from the box before the link opens
        panel.addEventListener("mousedown", (event) => event.preventDefault());

        form.addEventListener("focusout", (event) => {
            if (!form.contains(event.relatedTarget)) close();
        });

        // Coming back with the browser's Back button: start closed
        window.addEventListener("pageshow", close);
    }

    /* ------------------------------------------------------------------
       Passwords: show/hide button and the strength meter on the signup form
       ------------------------------------------------------------------ */

    function showPassword(button, visible) {
        const input = $("input", button.closest(".input-icon"));
        if (!input) return;
        input.type = visible ? "text" : "password";
        button.setAttribute("aria-pressed", String(visible));
        button.setAttribute("aria-label", visible ? "Hide password" : "Show password");
        $("i", button).className = `fa-solid ${visible ? "fa-eye-slash" : "fa-eye"}`;
    }

    // Hide passwords again before sending, so browsers still offer to save them
    document.addEventListener("submit", (event) => {
        $$('[data-password-toggle][aria-pressed="true"]', event.target).forEach((button) => showPassword(button, false));
    });

    const STRENGTH_LABELS = ["", "Weak", "Fair", "Good", "Strong"];

    // A rough guide only: the server still checks the real rules (length, common passwords, ...)
    function passwordScore(password) {
        if (!password) return { level: 0, label: "" };
        if (password.length < 8) return { level: 1, label: "Too short" };
        if (/^\d+$/.test(password)) return { level: 1, label: "Weak" };

        const kinds = [/[a-z]/, /[A-Z]/, /\d/, /[^A-Za-z0-9]/].filter((pattern) => pattern.test(password)).length;
        let level = 2;
        if (password.length >= 12) level += 1;
        if (kinds >= 3) level += 1;
        if (kinds === 1 && password.length < 12) level -= 1;
        if (/(.)\1\1/.test(password)) level -= 1; // "aaa", "111"
        level = Math.max(1, Math.min(4, level));
        return { level, label: STRENGTH_LABELS[level] };
    }

    function initPasswordStrength(input) {
        const form = input.form;
        const meter = $("[data-strength]", form);
        const label = $("[data-strength-label]", form);
        const confirm = $("[data-password-confirm]", form);

        function update() {
            const password = input.value;
            const score = passwordScore(password);
            if (meter) {
                meter.hidden = !password;
                meter.dataset.level = score.level;
                label.textContent = score.label;
            }
            const rules = {
                length: password.length >= 8,
                letters: password.length > 0 && !/^\d+$/.test(password),
                match: password.length > 0 && Boolean(confirm) && confirm.value === password,
            };
            Object.entries(rules).forEach(([name, met]) => {
                const item = $(`[data-rule="${name}"]`, form);
                if (item) item.classList.toggle("is-met", met);
            });
        }

        input.addEventListener("input", update);
        if (confirm) confirm.addEventListener("input", update);
        update();
    }

    $$("[data-search]").forEach(initSearch);
    $$("[data-password-strength]").forEach(initPasswordStrength);
    $$("[data-editor]").forEach(initEditor);
    $$("[data-dropzone]").forEach(initDropzone);
    $$("[data-product-form]").forEach(initLivePreview);
})();
