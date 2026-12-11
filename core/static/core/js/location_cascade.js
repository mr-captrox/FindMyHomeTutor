/* Structured Bangladesh location cascade (Division -> District -> Upazila -> Ward/Union -> Area).
   Progressive enhancement: selects are server-rendered with the current path's
   options; this script refreshes dependent selects via /api/locations/ and
   (optionally) syncs legacy free-text inputs (city / area / location). */
(function () {
    'use strict';
    var LEVELS = ['division', 'district', 'upazila', 'ward_union', 'area'];
    var cache = {};

    function selectsByLevel(group) {
        var map = {};
        LEVELS.forEach(function (level) {
            map[level] = group.querySelector('[data-geo-level="' + level + '"]');
        });
        return map;
    }

    function placeholderFor(select) {
        var first = select.options && select.options[0];
        return first ? first.textContent : '';
    }

    function populate(select, options, selected) {
        if (!select) return;
        var label = placeholderFor(select) || 'Select';
        select.innerHTML = '';
        var empty = document.createElement('option');
        empty.value = '';
        empty.textContent = label;
        select.appendChild(empty);
        (options || []).forEach(function (value) {
            var opt = document.createElement('option');
            opt.value = value;
            opt.textContent = value;
            select.appendChild(opt);
        });
        if (selected && Array.prototype.some.call(select.options, function (o) { return o.value === selected; })) {
            select.value = selected;
        } else {
            select.value = '';
        }
    }

    function currentParams(selects, uptoIndex) {
        var params = new URLSearchParams();
        for (var i = 0; i < uptoIndex; i++) {
            var sel = selects[LEVELS[i]];
            if (sel && sel.value) params.set(LEVELS[i], sel.value);
        }
        return params;
    }

    function fetchOptions(apiUrl, params) {
        var key = apiUrl + '?' + params.toString();
        if (cache[key]) return Promise.resolve(cache[key]);
        return fetch(key, { headers: { 'Accept': 'application/json' }, credentials: 'same-origin' })
            .then(function (r) { return r.json(); })
            .then(function (data) {
                cache[key] = data.options || [];
                return cache[key];
            })
            .catch(function () { return []; });
    }

    function syncLegacyInputs(group, selects) {
        var cityId = group.getAttribute('data-sync-city');
        var areaId = group.getAttribute('data-sync-area');
        var locationId = group.getAttribute('data-sync-location');
        var byId = function (id) { return id ? document.getElementById(id) : null; };
        var district = selects.district && selects.district.value;
        var area = selects.area && selects.area.value;
        if (cityId && district) { var c = byId(cityId); if (c) c.value = district; }
        if (areaId && area) { var a = byId(areaId); if (a) a.value = area; }
        if (locationId) {
            var loc = byId(locationId);
            if (loc) {
                var parts = [area, selects.ward_union && selects.ward_union.value,
                             selects.upazila && selects.upazila.value, district,
                             selects.division && selects.division.value]
                    .filter(Boolean)
                    .filter(function (v, i, arr) { return arr.indexOf(v) === i; });
                if (parts.length) loc.value = parts.join(', ');
            }
        }
    }

    function loadLevel(group, selects, apiUrl, levelIndex, keepSelected) {
        var level = LEVELS[levelIndex];
        var select = selects[level];
        if (!select) return Promise.resolve();
        var params = currentParams(selects, levelIndex);
        // No parent selected -> nothing to load below the top level.
        if (levelIndex > 0 && !selects[LEVELS[levelIndex - 1]].value) {
            populate(select, [], '');
            return Promise.resolve();
        }
        return fetchOptions(apiUrl, params).then(function (options) {
            var selected = keepSelected ? (select.getAttribute('data-selected') || select.value) : '';
            populate(select, options, selected);
        });
    }

    function refreshBelow(group, selects, apiUrl, fromIndex) {
        var chain = Promise.resolve();
        for (var i = fromIndex + 1; i < LEVELS.length; i++) {
            (function (idx) {
                chain = chain.then(function () { return loadLevel(group, selects, apiUrl, idx, false); });
            })(i);
        }
        return chain.then(function () { syncLegacyInputs(group, selects); });
    }

    function initGroup(group) {
        if (group.getAttribute('data-geo-init') === '1') return;
        group.setAttribute('data-geo-init', '1');
        var apiUrl = group.getAttribute('data-api-url') || '/api/locations/';
        var selects = selectsByLevel(group);

        // Initialise dependent levels from the server-rendered selections.
        var chain = Promise.resolve();
        for (var i = 1; i < LEVELS.length; i++) {
            (function (idx) {
                chain = chain.then(function () { return loadLevel(group, selects, apiUrl, idx, true); });
            })(i);
        }
        chain.then(function () { syncLegacyInputs(group, selects); });

        LEVELS.forEach(function (level, idx) {
            var select = selects[level];
            if (!select || select.getAttribute('data-geo-bound') === '1') return;
            select.setAttribute('data-geo-bound', '1');
            select.addEventListener('change', function () {
                select.setAttribute('data-selected', select.value);
                // Clear deeper selections before reloading their options.
                for (var j = idx + 1; j < LEVELS.length; j++) {
                    var deeper = selects[LEVELS[j]];
                    if (deeper) { deeper.value = ''; deeper.setAttribute('data-selected', ''); }
                }
                refreshBelow(group, selects, apiUrl, idx);
            });
        });
    }

    function initAll(root) {
        (root || document).querySelectorAll('[data-geo-cascade]').forEach(initGroup);
    }

    document.addEventListener('DOMContentLoaded', function () { initAll(document); });
    document.addEventListener('htmx:afterSwap', function (event) {
        initAll(event.detail && event.detail.target ? event.detail.target : document);
    });
    window.initLocationCascades = initAll;
})();
