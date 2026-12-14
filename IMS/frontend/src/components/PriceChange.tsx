import { useTheme } from "../app/ThemeContext";
import type { MarketCode } from "../services/types";

interface PriceChangeProps {
  value: string | null;
  marketCode: MarketCode;
  suffix?: string;
  prefix?: string;
  masked?: boolean;
}

function getSign(raw: string | null): 1 | -1 | 0 {
  if (!raw) return 0;
  const trimmed = raw.trim();
  if (!trimmed || trimmed === "0" || /^[-+]?0(\.0+)?$/.test(trimmed)) return 0;
  return trimmed.startsWith("-") ? -1 : 1;
}

export function isTwMarket(marketCode: MarketCode): boolean {
  const up = marketCode.toUpperCase();
  return up === "TWSE" || up === "TPEX" || up === "TW";
}

/**
 * Renders numeric delta with strict TW (red-up/green-down) vs US (green-up/red-down) color conventions.
 */
export function PriceChange({
  value,
  marketCode,
  suffix = "",
  prefix = "",
  masked = false
}: PriceChangeProps) {
  const { twColorConvention, usColorConvention } = useTheme();
  if (masked) {
    return <span className="ims-num ims-muted">***</span>;
  }
  if (value === null || value === undefined || value === "") {
    return <span className="ims-badge ims-badge-unknown">UNKNOWN</span>;
  }
  const sign = getSign(value);
  const convention = isTwMarket(marketCode) ? twColorConvention : usColorConvention;

  let colorClass = "ims-delta-flat";
  let semanticDir = "flat";
  if (sign > 0) {
    colorClass = convention === "RED_UP_GREEN_DOWN" ? "ims-delta-red" : "ims-delta-green";
    semanticDir = "up";
  } else if (sign < 0) {
    colorClass = convention === "RED_UP_GREEN_DOWN" ? "ims-delta-green" : "ims-delta-red";
    semanticDir = "down";
  }

  const displaySign = sign > 0 && !value.startsWith("+") ? "+" : "";
  return (
    <span
      className={`ims-num ${colorClass}`}
      data-market={isTwMarket(marketCode) ? "TW" : "US"}
      data-direction={semanticDir}
      data-convention={convention}
    >
      {prefix}
      {displaySign}
      {value}
      {suffix}
    </span>
  );
}
