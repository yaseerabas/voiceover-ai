"use client";

import { toast as toastManager } from "@/components/ui/toast";

type ToastOptions = {
  title?: React.ReactNode;
  description?: React.ReactNode;
  timeout?: number;
};

function show(options: ToastOptions & { type?: string }) {
  return toastManager.add(options);
}

export const toast = {
  success: (message: string, options?: ToastOptions) =>
    show({ title: message, type: "success", ...options }),
  error: (message: string, options?: ToastOptions) =>
    show({ title: message, type: "error", ...options }),
  info: (message: string, options?: ToastOptions) =>
    show({ title: message, type: "info", ...options }),
  warning: (message: string, options?: ToastOptions) =>
    show({ title: message, type: "warning", ...options }),
};
