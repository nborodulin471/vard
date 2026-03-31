import { useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { buildBars, buildGridLines, buildLinePath, chartPalette, getBarColor, type ChartPoint } from "../../../lib/simpleChart";
import type { SqlCellValue } from "../../../types/ide";

type ChartMode = "bar" | "line";

interface TableChartViewProps {
  columns: string[];
  rows: SqlCellValue[][];
}

const isNumeric = (value: SqlCellValue): value is number => typeof value === "number" && Number.isFinite(value);

const buildSeries = (columns: string[], rows: SqlCellValue[][]): ChartPoint[] | null => {
  if (columns.length === 0 || rows.length === 0) {
    return null;
  }

  let yIndex = -1;
  for (let index = 0; index < columns.length; index += 1) {
    if (rows.some((row) => isNumeric(row[index] ?? null))) {
      yIndex = index;
      break;
    }
  }
  if (yIndex === -1) {
    return null;
  }

  const xIndex = yIndex === 0 && columns.length > 1 ? 1 : 0;
  const maxPoints = 30;
  const points: ChartPoint[] = [];

  for (let index = 0; index < rows.length && points.length < maxPoints; index += 1) {
    const row = rows[index];
    if (!row) {
      continue;
    }

    const yValue = row[yIndex] ?? null;
    if (!isNumeric(yValue)) {
      continue;
    }
    const xValue = row[xIndex] ?? index + 1;
    points.push({
      label: String(xValue),
      value: yValue,
    });
  }

  return points.length >= 2 ? points : null;
};

export const TableChartView = ({ columns, rows }: TableChartViewProps): JSX.Element => {
  const { t } = useTranslation();
  const [mode, setMode] = useState<ChartMode>("bar");
  const points = useMemo(() => buildSeries(columns, rows), [columns, rows]);

  if (points === null) {
    return <p className="secondaryLine">{t("chart.availability")}</p>;
  }

  const chartWidth = 680;
  const chartHeight = 240;
  const chartGridLines = buildGridLines(chartHeight);
  const linePath = buildLinePath(points, chartWidth, chartHeight);
  const bars = buildBars(points, chartWidth, chartHeight);

  return (
    <div className="tableChartView">
      <div className="chartModeRow">
        <button type="button" onClick={() => setMode("bar")} className={mode === "bar" ? "activeChartMode" : ""}>
          {t("chart.bar")}
        </button>
        <button type="button" onClick={() => setMode("line")} className={mode === "line" ? "activeChartMode" : ""}>
          {t("chart.line")}
        </button>
      </div>

      <div className="chartCanvas">
        <svg viewBox={`0 0 ${chartWidth} ${chartHeight}`} role="img" aria-label="Table chart">
          <rect x="0" y="0" width={chartWidth} height={chartHeight} fill={chartPalette.background} />
          {chartGridLines.map((y, index) => (
            <line key={`grid-${index}`} x1="24" y1={y} x2={chartWidth - 24} y2={y} stroke={chartPalette.grid} />
          ))}
          <line
            x1="24"
            y1={chartHeight - 24}
            x2={chartWidth - 24}
            y2={chartHeight - 24}
            stroke={chartPalette.grid}
          />
          <line x1="24" y1="24" x2="24" y2={chartHeight - 24} stroke={chartPalette.grid} />

          {mode === "line" ? (
            <path
              d={linePath}
              fill="none"
              stroke={chartPalette.primary}
              strokeWidth="2"
              strokeLinecap="round"
            />
          ) : (
            bars.map((bar, index) => (
              <rect
                key={`${bar.label}-${index}`}
                x={bar.x}
                y={bar.y}
                width={bar.width}
                height={bar.height}
                fill={getBarColor(index)}
                rx="2"
                ry="2"
              />
            ))
          )}
        </svg>
      </div>
      <p className="secondaryLine">{t("chart.showingFirst", { count: Math.min(points.length, 30) })}</p>
    </div>
  );
};

