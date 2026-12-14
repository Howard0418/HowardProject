import { useCallback, useEffect, useRef, useState } from "react";
import * as echarts from "echarts";
import { useTheme } from "../../app/ThemeContext";
import { PriceChange } from "../../components/PriceChange";
import { apiClient } from "../../services/apiClient";

export type RangeKey = "1D" | "1W" | "1M" | "3M" | "1Y" | "CUSTOM";

export interface HistoricalCostPayload {
  instrument: {
    instrument_id: string;
    market_code: string;
    symbol: string;
    name: string;
    currency: string;
  };
  current_price: string;
  freshness_status: string;
  range: RangeKey;
  lots: Array<{
    lot_id: string;
    trade_date: string;
    remaining_quantity: string;
    buy_price: string;
    current_price: string;
    price_diff_per_share: string;
    price_diff_pct: string | null;
    lot_total_cost: string;
    lot_market_value: string;
    lot_unrealized_pnl: string;
  }>;
  series: Array<{ date: string; close: string; open: string; high: string; low: string; volume: string }>;
  trade_markers: Array<{ date: string; side: "BUY" | "SELL"; price: string; quantity: string; label: string }>;
}

/**
 * Pure ECharts option factory (verifiable directly in Vitest without WebGL/canvas).
 */
export function buildHistoricalCostOption(data: HistoricalCostPayload, theme: "dark" | "light"): echarts.EChartsOption {
  const dates = data.series.map((s) => s.date);
  const closes = data.series.map((s) => Number(s.close));
  const textColor = theme === "dark" ? "#cbd5e1" : "#334155";
  const gridColor = theme === "dark" ? "#26334a" : "#e2e8f0";

  const markLineData = data.lots.map((lot) => ({
    name: `買進成本 ${lot.trade_date}`,
    yAxis: Number(lot.buy_price),
    label: { formatter: `${lot.trade_date} 買價 ${lot.buy_price}` }
  }));

  const markPointData = data.trade_markers.map((m) => ({
    name: m.label,
    coord: [dates.includes(m.date) ? m.date : dates[Math.floor(dates.length / 2)] || m.date, Number(m.price)],
    value: m.side === "BUY" ? "買" : "賣",
    itemStyle: { color: m.side === "BUY" ? "#f59e0b" : "#38bdf8" }
  }));

  return {
    backgroundColor: "transparent",
    tooltip: { trigger: "axis" },
    legend: { textStyle: { color: textColor } },
    grid: { left: 56, right: 24, top: 40, bottom: 36 },
    xAxis: {
      type: "category",
      data: dates,
      axisLabel: { color: textColor }
    },
    yAxis: {
      type: "value",
      scale: true,
      axisLabel: { color: textColor },
      splitLine: { lineStyle: { color: gridColor } }
    },
    series: [
      {
        name: `${data.instrument.symbol} 歷史收盤價`,
        type: "line",
        smooth: true,
        data: closes,
        lineStyle: { width: 2, color: "#38bdf8" },
        markLine: {
          silent: true,
          symbol: "none",
          lineStyle: { type: "dashed", color: "#fbbf24" },
          data: markLineData
        },
        markPoint: {
          data: markPointData
        }
      }
    ]
  };
}

const RANGES: RangeKey[] = ["1D", "1W", "1M", "3M", "1Y", "CUSTOM"];

export function HistoricalCostPage({ initialData }: { initialData?: HistoricalCostPayload }) {
  const { theme, privacyMode } = useTheme();
  const [instruments, setInstruments] = useState<Array<{ instrument_id: string; symbol: string; name: string }>>([]);
  const [instrumentId, setInstrumentId] = useState(initialData?.instrument.instrument_id ?? "inst-tw-2330");
  const [rangeKey, setRangeKey] = useState<RangeKey>(initialData?.range ?? "3M");
  const [data, setData] = useState<HistoricalCostPayload | null>(initialData ?? null);
  const chartContainerRef = useRef<HTMLDivElement | null>(null);

  const loadComparison = useCallback(async (iid: string, range: RangeKey) => {
    const res = await apiClient.get<HistoricalCostPayload>(
      `/api/v1/portfolio/historical-cost/${iid}?range=${range}`
    );
    setData(res.data);
  }, []);

  useEffect(() => {
    if (initialData) return;
    void apiClient
      .get<{ items: Array<{ instrument_id: string; symbol: string; name: string }> }>("/api/v1/instruments")
      .then((res) => setInstruments(res.data.items));
  }, [initialData]);

  useEffect(() => {
    if (initialData) return;
    void loadComparison(instrumentId, rangeKey);
  }, [instrumentId, rangeKey, initialData, loadComparison]);

  useEffect(() => {
    if (!data || !chartContainerRef.current) return;
    if (chartContainerRef.current.clientWidth === 0 && chartContainerRef.current.clientHeight === 0) {
      return;
    }
    let chart: echarts.ECharts | null = null;
    try {
      chart = echarts.init(chartContainerRef.current, undefined, { renderer: "svg" });
      chart.setOption(buildHistoricalCostOption(data, theme));
      const handleResize = () => chart?.resize();
      window.addEventListener("resize", handleResize);
      return () => {
        window.removeEventListener("resize", handleResize);
        chart?.dispose();
      };
    } catch {
      return undefined;
    }
  }, [data, theme]);

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      <section className="ims-card">
        <div className="ims-card-title" style={{ flexWrap: "wrap" }}>
          <span>歷史股價與買進成本比較圖（Apache ECharts）</span>
          <div style={{ display: "flex", gap: 8, flexWrap: "wrap" }}>
            {instruments.length > 0 && (
              <select
                className="ims-input"
                aria-label="選擇標的"
                value={instrumentId}
                onChange={(e) => setInstrumentId(e.target.value)}
              >
                {instruments.map((inst) => (
                  <option key={inst.instrument_id} value={inst.instrument_id}>
                    {inst.symbol} {inst.name}
                  </option>
                ))}
              </select>
            )}
            {RANGES.map((r) => (
              <button
                key={r}
                type="button"
                className={rangeKey === r ? "ims-btn-primary" : "ims-btn-outline"}
                onClick={() => setRangeKey(r)}
              >
                {r}
              </button>
            ))}
          </div>
        </div>
        {data && (
          <div className="ims-muted" style={{ fontSize: "0.84rem", marginBottom: 8 }}>
            標的：<strong>{data.instrument.symbol} {data.instrument.name}</strong>｜現價：
            <span className="ims-num">{data.current_price} {data.instrument.currency}</span>｜行情狀態：
            <span className="ims-badge ims-badge-unknown">{data.freshness_status}</span>
          </div>
        )}
        <div
          ref={chartContainerRef}
          data-testid="historical-cost-chart"
          style={{ width: "100%", height: 340 }}
        />
      </section>

      {data && (
        <section className="ims-card">
          <h3 className="ims-card-title">逐批買進成本比較明細（9 項指標）</h3>
          <div className="ims-table-wrap">
            <table className="ims-table">
              <thead>
                <tr>
                  <th>買進日期</th>
                  <th>剩餘股數</th>
                  <th>歷史買進價</th>
                  <th>目前股價</th>
                  <th>每股價差</th>
                  <th>漲跌幅</th>
                  <th>批次總成本</th>
                  <th>批次現值</th>
                  <th>批次未實現損益</th>
                </tr>
              </thead>
              <tbody>
                {data.lots.map((lot) => (
                  <tr key={lot.lot_id}>
                    <td className="ims-num">{lot.trade_date}</td>
                    <td className="ims-num">{privacyMode ? "***" : lot.remaining_quantity}</td>
                    <td className="ims-num">{lot.buy_price}</td>
                    <td className="ims-num">{lot.current_price}</td>
                    <td>
                      <PriceChange value={lot.price_diff_per_share} marketCode={data.instrument.market_code} />
                    </td>
                    <td>
                      <PriceChange value={lot.price_diff_pct} marketCode={data.instrument.market_code} suffix="%" />
                    </td>
                    <td className="ims-num">{privacyMode ? "****" : lot.lot_total_cost}</td>
                    <td className="ims-num">{privacyMode ? "****" : lot.lot_market_value}</td>
                    <td>
                      <PriceChange
                        value={lot.lot_unrealized_pnl}
                        marketCode={data.instrument.market_code}
                        masked={privacyMode}
                      />
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </section>
      )}
    </div>
  );
}
