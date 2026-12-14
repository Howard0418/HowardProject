import type { MetricValueData } from "../services/types";

interface MetricValueProps {
  metric: MetricValueData | null | undefined;
  prefix?: string;
  suffix?: string;
  masked?: boolean;
}

/**
 * Displays tri-state exact Decimal strings without ever fabricating 0 for UNKNOWN / DIV_ZERO.
 */
export function MetricValue({
  metric,
  prefix = "",
  suffix = "",
  masked = false
}: MetricValueProps) {
  if (masked) {
    return <span className="ims-num ims-muted">****</span>;
  }
  if (metric?.status === "UNDEFINED_DIV_ZERO") {
    return (
      <span className="ims-badge ims-badge-unknown" title="除數為 0，無法計算">
        無法計算
      </span>
    );
  }
  if (!metric || metric.status === "UNKNOWN" || metric.value === null) {
    return (
      <span className="ims-badge ims-badge-unknown" title={metric?.reason || "缺少必要數值，不以 0 替代"}>
        UNKNOWN
      </span>
    );
  }
  return (
    <span className="ims-num">
      {prefix}
      {metric.value}
      {suffix}
      {metric.status === "ESTIMATED" && (
        <span className="ims-badge ims-badge-est" style={{ marginLeft: 6 }}>
          預估
        </span>
      )}
    </span>
  );
}
