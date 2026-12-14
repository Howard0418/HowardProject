import { describe, expect, it } from "vitest";
import { detectPushCapability } from "../../src/sw/pushSupport";

describe("TASK-039 RWD & PWA Web Push Capability", () => {
  it("flags iOS Safari non-standalone mode as needing Add-to-Home-Screen install", () => {
    const iosBrowser = detectPushCapability(
      "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15",
      false
    );
    expect(iosBrowser.isIosDevice).toBe(true);
    expect(iosBrowser.isStandalonePwa).toBe(false);
    expect(iosBrowser.needsIosHomeScreenInstall).toBe(true);

    const iosStandalone = detectPushCapability(
      "Mozilla/5.0 (iPhone; CPU iPhone OS 17_4 like Mac OS X) AppleWebKit/605.1.15",
      true
    );
    expect(iosStandalone.needsIosHomeScreenInstall).toBe(false);

    const desktopWin = detectPushCapability(
      "Mozilla/5.0 (Windows NT 10.0; Win64; x64) Chrome/130.0.0.0",
      false
    );
    expect(desktopWin.isIosDevice).toBe(false);
    expect(desktopWin.needsIosHomeScreenInstall).toBe(false);
  });
});
