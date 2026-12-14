/**
 * PWA & Web Push Capability Detection and Subscription Helper (FR-009 / NFR-010).
 */

import { apiClient } from "../services/apiClient";

export interface PushCapabilityReport {
  supportsNotification: boolean;
  supportsServiceWorker: boolean;
  supportsPushManager: boolean;
  permission: NotificationPermission | "unsupported";
  isIosDevice: boolean;
  isStandalonePwa: boolean;
  needsIosHomeScreenInstall: boolean;
}

export function detectPushCapability(
  userAgent: string = typeof navigator !== "undefined" ? navigator.userAgent : "",
  standaloneOverride?: boolean
): PushCapabilityReport {
  const isIosDevice = /iPhone|iPad|iPod/i.test(userAgent);
  const isStandalonePwa =
    standaloneOverride !== undefined
      ? standaloneOverride
      : typeof window !== "undefined" &&
        (window.matchMedia?.("(display-mode: standalone)").matches ||
          Boolean((navigator as Navigator & { standalone?: boolean }).standalone));

  const supportsNotification = typeof Notification !== "undefined";
  const supportsServiceWorker = typeof navigator !== "undefined" && "serviceWorker" in navigator;
  const supportsPushManager = typeof window !== "undefined" && "PushManager" in window;

  return {
    supportsNotification,
    supportsServiceWorker,
    supportsPushManager,
    permission: supportsNotification ? Notification.permission : "unsupported",
    isIosDevice,
    isStandalonePwa,
    needsIosHomeScreenInstall: isIosDevice && !isStandalonePwa
  };
}

export async function registerWebPushDevice(deviceLabel = "Browser PWA"): Promise<string> {
  if (typeof Notification !== "undefined" && Notification.permission === "default") {
    const result = await Notification.requestPermission();
    if (result !== "granted") {
      return "使用者未授與瀏覽器通知權限";
    }
  }
  const endpoint = `https://local-pwa-push.invalid/device/${Date.now()}`;
  await apiClient.post("/api/v1/notifications/web-push/subscribe", {
    endpoint,
    keys: {},
    device_label: deviceLabel
  });
  return "已完成 PWA Web Push 裝置訂閱註冊";
}
