// Apply the saved theme before paint (blocking script loaded in <head>).
(function () {
    try {
        if (localStorage.getItem('fmht-theme') === 'dark') {
            document.documentElement.classList.add('dark');
        }
    } catch (e) { /* localStorage unavailable */ }
})();
