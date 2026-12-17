// Toast notification system
// Shows a toast notification at the bottom right of the screen.
// Usage: showToast('Saved!') or showToast('Something went wrong', 'error')

function showToast(message, type) {
    const toastContainer = document.getElementById('toast-container');
    if (!toastContainer) return;

    const isError = type === 'error';
    const toast = document.createElement('div');
    toast.className = 'toast-notification' + (isError ? ' toast-error' : '');
    toast.setAttribute('role', isError ? 'alert' : 'status');
    toast.setAttribute('aria-live', isError ? 'assertive' : 'polite');

    const content = document.createElement('div');
    content.className = 'toast-content';

    const iconWrap = document.createElement('div');
    iconWrap.className = 'toast-icon';
    const icon = document.createElement('i');
    icon.className = isError ? 'fa-solid fa-triangle-exclamation text-white' : 'fa-solid fa-check text-white';
    iconWrap.appendChild(icon);

    const text = document.createElement('div');
    text.className = 'toast-message';
    text.textContent = message || '';

    const close = document.createElement('button');
    close.className = 'toast-close';
    close.type = 'button';
    const i18n = document.getElementById('ui-i18n');
    close.setAttribute('aria-label', (i18n && i18n.dataset.closeLabel) || 'Close notification');
    const closeIcon = document.createElement('i');
    closeIcon.className = 'fa-solid fa-x text-white';
    close.appendChild(closeIcon);
    close.addEventListener('click', () => toast.remove());

    content.appendChild(iconWrap);
    content.appendChild(text);
    content.appendChild(close);
    toast.appendChild(content);
    toastContainer.appendChild(toast);

    // Auto-dismiss after 5 seconds
    setTimeout(() => {
        toast.classList.add('toast-fade-out');
        setTimeout(() => {
            toast.remove();
        }, 300);
    }, 5000);
}

function toastClose() {
    const toast = document.getElementById('toast-container');
    if (toast) {
        toast.innerHTML = '';
    }
}
