import { render, screen, fireEvent } from "@testing-library/react";
import { describe, expect, it } from "vitest";
import { ThemeProvider, useTheme } from "../../src/app/ThemeContext";
import { MetricValue } from "../../src/components/MetricValue";
import { MockBanner } from "../../src/components/MockBanner";
import { PriceChange } from "../../src/components/PriceChange";

function ThemeProbe() {
  const { theme, toggleTheme } = useTheme();
  return (
    <div>
      <span data-testid="theme-val">{theme}</span>
      <button onClick={toggleTheme}>切換主題</button>
    </div>
  );
}

describe("TASK-035 Frontend Core Components", () => {
  it("renders non-dismissible MockBanner in mock mode and hides in prod", () => {
    const { rerender } = render(<MockBanner environment="mock" />);
    const banner = screen.getByTestId("mock-environment-banner");
    expect(banner.textContent).toContain("[MOCK 模擬環境]");
    expect(banner.textContent).toContain("禁止自動下單");
    expect(banner.querySelector("button")).toBeNull();

    rerender(<MockBanner environment="prod" />);
    expect(screen.queryByTestId("mock-environment-banner")).toBeNull();
  });

  it("enforces TW red-up/green-down and US green-up/red-down color conventions", () => {
    render(
      <ThemeProvider>
        <PriceChange value="15.00" marketCode="TWSE" />
        <PriceChange value="-1.50" marketCode="TWSE" />
        <PriceChange value="3.60" marketCode="NASDAQ" />
        <PriceChange value="-2.90" marketCode="NYSE" />
      </ThemeProvider>
    );
    const twUp = screen.getByText("+15.00");
    const twDown = screen.getByText("-1.50");
    const usUp = screen.getByText("+3.60");
    const usDown = screen.getByText("-2.90");

    expect(twUp.className).toContain("ims-delta-red");
    expect(twDown.className).toContain("ims-delta-green");
    expect(usUp.className).toContain("ims-delta-green");
    expect(usDown.className).toContain("ims-delta-red");
  });

  it("renders UNKNOWN and UNDEFINED_DIV_ZERO without fabricating 0", () => {
    render(
      <div>
        <MetricValue metric={{ value: null, status: "UNKNOWN" }} />
        <MetricValue metric={{ value: null, status: "UNDEFINED_DIV_ZERO" }} />
        <MetricValue metric={{ value: "1050.00", status: "ESTIMATED" }} prefix="NT$ " />
      </div>
    );
    expect(screen.getByText("UNKNOWN")).toBeTruthy();
    expect(screen.getByText("無法計算")).toBeTruthy();
    expect(screen.getByText(/NT\$ 1050\.00/)).toBeTruthy();
    expect(screen.getByText("預估")).toBeTruthy();
  });

  it("toggles dark and light theme on document root", () => {
    render(
      <ThemeProvider>
        <ThemeProbe />
      </ThemeProvider>
    );
    expect(screen.getByTestId("theme-val").textContent).toBe("dark");
    expect(document.documentElement.getAttribute("data-theme")).toBe("dark");

    fireEvent.click(screen.getByText("切換主題"));
    expect(screen.getByTestId("theme-val").textContent).toBe("light");
    expect(document.documentElement.getAttribute("data-theme")).toBe("light");
  });
});
