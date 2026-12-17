// Shared progressive-enhancement UI behaviours:
// - submit button loading/spinner state + toast on success
// - dark-mode toggle
// - chat quick-reply chips
// - accessible live-region announcements
(function () {
    'use strict';

    function announce(message) {
        var region = document.getElementById('aria-live-region');
        if (region) region.textContent = message || '';
    }

    function spinnerFor(button) {
        var icon = button.querySelector('i');
        if (!icon || icon.dataset.loadingSpinner) return null;
        var spinner = document.createElement('i');
        spinner.className = 'fa-solid fa-spinner fa-spin';
        spinner.dataset.loadingSpinner = '1';
        icon.style.display = 'none';
        button.insertBefore(spinner, icon);
        return spinner;
    }

    function setLoading(button, loading) {
        if (!button) return;
        if (loading) {
            if (button.dataset.loading === '1') return;
            button.dataset.loading = '1';
            button.dataset.wasDisabled = button.disabled ? '1' : '0';
            button.disabled = true;
            button.setAttribute('aria-busy', 'true');
            button.classList.add('opacity-60', 'cursor-wait');
            var spinner = spinnerFor(button);
            if (!spinner) {
                button.classList.add('ui-loading');
            }
        } else {
            button.dataset.loading = '0';
            button.disabled = button.dataset.wasDisabled === '1';
            button.removeAttribute('aria-busy');
            button.classList.remove('opacity-60', 'cursor-wait');
            var sp = button.querySelector('[data-loading-spinner]');
            if (sp) {
                var original = sp.nextElementSibling;
                if (original) original.style.display = '';
                sp.remove();
            }
        }
    }

    // Disable the submitting button to prevent double posts and show a spinner.
    // Deferred with setTimeout so the form's own submit payload is unaffected.
    document.addEventListener('submit', function (event) {
        var form = event.target;
        if (!form || form.tagName !== 'FORM') return;
        if (form.dataset.noLoading === '1') return;
        var button = event.submitter || form.querySelector('button[type="submit"], input[type="submit"]');
        if (!button || button.tagName === 'INPUT') return;
        setTimeout(function () {
            if (document.body.contains(form)) setLoading(button, true);
        }, 0);
    });

    function restoreAllLoading() {
        document.querySelectorAll('[data-loading="1"]').forEach(function (btn) {
            setLoading(btn, false);
        });
    }

    document.addEventListener('htmx:beforeRequest', function (event) {
        var detail = event.detail || {};
        var elt = detail.elt;
        var config = detail.requestConfig || {};
        if (!elt) return;
        var verb = String(config.verb || '').toLowerCase();
        if (!elt.getAttribute('hx-post') && !elt.getAttribute('hx-delete') && !elt.getAttribute('hx-put') && !elt.getAttribute('hx-patch')) return;
        if (elt.tagName !== 'BUTTON' && elt.tagName !== 'INPUT') return;
        setTimeout(function () {
            if (document.body.contains(elt)) setLoading(elt, true);
        }, 0);
    });

    document.addEventListener('htmx:afterRequest', function (event) {
        var elt = event.detail && event.detail.elt;
        if (elt && elt.dataset && elt.dataset.loading === '1') {
            setLoading(elt, false);
        }
        var form = elt && elt.closest ? elt.closest('form') : null;
        if (form) {
            form.querySelectorAll('[data-loading="1"]').forEach(function (btn) {
                setLoading(btn, false);
            });
        }
    });
    document.addEventListener('htmx:responseError', function (event) {
        var xhr = event.detail && event.detail.xhr;
        var message = (xhr && xhr.responseText ? xhr.responseText : '').trim();
        if (message && message.length < 300 && window.showToast) {
            window.showToast(message, 'error');
        }
    });
    window.addEventListener('pageshow', restoreAllLoading);

    function uiText(key, fallback) {
        var el = document.getElementById('ui-i18n');
        return (el && el.dataset && el.dataset[key]) || fallback;
    }

    // Toast announcements for server-side saved/deleted actions.
    document.addEventListener('DOMContentLoaded', function () {
        var params = new URLSearchParams(window.location.search);
        if (params.get('saved') === '1' && window.showToast) {
            window.showToast(uiText('savedToast', 'Search saved — we will alert you when a matching tuition is posted.'));
        }
        if (params.get('deleted') === '1' && window.showToast) {
            window.showToast(uiText('deletedToast', 'Saved search removed.'));
        }
    });

    // Dark mode toggle (works on every page with a [data-theme-toggle] button).
    function syncThemeButtons() {
        var isDark = document.documentElement.classList.contains('dark');
        var actionLabel = uiText(isDark ? 'themeLightLabel' : 'themeDarkLabel', 'Toggle dark mode');
        document.querySelectorAll('[data-theme-toggle]').forEach(function (btn) {
            btn.setAttribute('aria-pressed', isDark ? 'true' : 'false');
            btn.setAttribute('aria-label', actionLabel);
            btn.setAttribute('title', actionLabel);
            var icon = btn.querySelector('i');
            if (icon) icon.className = isDark ? 'fa-solid fa-sun' : 'fa-solid fa-moon';
            var label = btn.querySelector('[data-theme-label]');
            if (label) {
                label.textContent = actionLabel;
            }
        });
    }
    document.addEventListener('click', function (event) {
        var btn = event.target.closest ? event.target.closest('[data-theme-toggle]') : null;
        if (!btn) return;
        document.documentElement.classList.toggle('dark');
        try {
            localStorage.setItem('fmht-theme', document.documentElement.classList.contains('dark') ? 'dark' : 'light');
        } catch (e) { /* ignore */ }
        syncThemeButtons();
    });
    document.addEventListener('DOMContentLoaded', syncThemeButtons);

    // Chat quick-reply chips fill-and-send the composer.
    document.addEventListener('click', function (event) {
        var chip = event.target.closest ? event.target.closest('[data-quick-reply]') : null;
        if (!chip) return;
        var text = chip.getAttribute('data-quick-reply') || '';
        var form = document.getElementById('chat-compose-form');
        if (!form) return;
        var input = form.querySelector('input[name="body"]');
        if (!input) return;
        input.value = text;
        input.focus();
        if (typeof form.requestSubmit === 'function') {
            form.requestSubmit();
        } else {
            form.submit();
        }
    });
})();
