// Simple toast notification system (client-side)
// For production, consider using react-hot-toast or similar

type ToastType = 'success' | 'error' | 'info' | 'warning';

interface Toast {
  id: string;
  message: string;
  type: ToastType;
}

let toasts: Toast[] = [];
let listeners: ((toasts: Toast[]) => void)[] = [];

const generateId = () => Math.random().toString(36).substr(2, 9);

function notifyListeners() {
  listeners.forEach((listener) => listener(toasts));
}

export const toast = {
  success: (message: string) => {
    const id = generateId();
    const newToast = { id, message, type: 'success' as ToastType };
    toasts = [newToast, ...toasts];
    notifyListeners();
    setTimeout(() => {
      toasts = toasts.filter((t) => t.id !== id);
      notifyListeners();
    }, 3000);
  },

  error: (message: string) => {
    const id = generateId();
    const newToast = { id, message, type: 'error' as ToastType };
    toasts = [newToast, ...toasts];
    notifyListeners();
    setTimeout(() => {
      toasts = toasts.filter((t) => t.id !== id);
      notifyListeners();
    }, 5000);
  },

  info: (message: string) => {
    const id = generateId();
    const newToast = { id, message, type: 'info' as ToastType };
    toasts = [newToast, ...toasts];
    notifyListeners();
    setTimeout(() => {
      toasts = toasts.filter((t) => t.id !== id);
      notifyListeners();
    }, 3000);
  },

  warning: (message: string) => {
    const id = generateId();
    const newToast = { id, message, type: 'warning' as ToastType };
    toasts = [newToast, ...toasts];
    notifyListeners();
    setTimeout(() => {
      toasts = toasts.filter((t) => t.id !== id);
      notifyListeners();
    }, 4000);
  },

  subscribe: (listener: (toasts: Toast[]) => void) => {
    listeners.push(listener);
    return () => {
      listeners = listeners.filter((l) => l !== listener);
    };
  },
};

export type { Toast, ToastType };
