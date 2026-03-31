export interface ChartPoint {
  label: string;
  value: number;
}

export const chartPalette = {
  primary: "#3F5C8A",
  secondary: "#5FA6A0",
  accent: "#8FC7B9",
  grid: "#E5E7EB",
  background: "#FFFFFF",
} as const;

export interface SimpleBar {
  x: number;
  y: number;
  width: number;
  height: number;
  value: number;
  label: string;
}

const DEFAULT_PADDING = 24;

const getDomain = (points: ChartPoint[]): { min: number; max: number } => {
  if (points.length === 0) {
    return { min: 0, max: 1 };
  }

  const minValue = Math.min(...points.map((point) => point.value));
  const maxValue = Math.max(...points.map((point) => point.value));
  if (minValue === maxValue) {
    return { min: minValue - 1, max: maxValue + 1 };
  }

  return { min: minValue, max: maxValue };
};

const toY = (value: number, min: number, max: number, height: number, padding: number): number => {
  const drawable = height - padding * 2;
  const ratio = (value - min) / (max - min);
  return height - padding - ratio * drawable;
};

export const buildLinePath = (
  points: ChartPoint[],
  width: number,
  height: number,
  padding = DEFAULT_PADDING,
): string => {
  if (points.length === 0) {
    return "";
  }

  const { min, max } = getDomain(points);
  const stepX = points.length > 1 ? (width - padding * 2) / (points.length - 1) : 0;

  return points
    .map((point, index) => {
      const x = padding + index * stepX;
      const y = toY(point.value, min, max, height, padding);
      return `${index === 0 ? "M" : "L"} ${x.toFixed(2)} ${y.toFixed(2)}`;
    })
    .join(" ");
};

export const buildGridLines = (
  height: number,
  padding = DEFAULT_PADDING,
  ticks = 4,
): number[] => {
  const safeTicks = Math.max(2, ticks);
  const top = padding;
  const bottom = height - padding;
  const drawable = Math.max(1, bottom - top);
  const step = drawable / (safeTicks - 1);

  return Array.from({ length: safeTicks }, (_, index) => top + step * index);
};

export const getBarColor = (index: number): string => {
  const colors = [chartPalette.secondary, chartPalette.accent];
  return colors[index % colors.length] ?? chartPalette.secondary;
};

export const buildBars = (
  points: ChartPoint[],
  width: number,
  height: number,
  padding = DEFAULT_PADDING,
): SimpleBar[] => {
  if (points.length === 0) {
    return [];
  }

  const { min, max } = getDomain(points);
  const baseline = toY(0, min, max, height, padding);
  const totalWidth = width - padding * 2;
  const gap = Math.max(4, Math.floor(totalWidth / Math.max(points.length * 8, 1)));
  const barWidth = Math.max(6, (totalWidth - gap * (points.length - 1)) / points.length);

  return points.map((point, index) => {
    const x = padding + index * (barWidth + gap);
    const y = toY(point.value, min, max, height, padding);
    const normalizedY = Math.min(y, baseline);
    const barHeight = Math.max(1, Math.abs(baseline - y));

    return {
      x,
      y: normalizedY,
      width: barWidth,
      height: barHeight,
      value: point.value,
      label: point.label,
    };
  });
};
