import { useState } from "react";
import { useTranslation } from "react-i18next";
import { SqlOutputTable } from "../SqlOutputTable";
import { TableChartView } from "./TableChartView";
import type { TableExecutionOutput } from "../../../types/ide";

type ViewMode = "table" | "chart";

interface TableOutputBlockProps {
  output: TableExecutionOutput | null;
  error: string | null;
}

export const TableOutputBlock = ({ output, error }: TableOutputBlockProps): JSX.Element => {
  const { t } = useTranslation();
  const [viewMode, setViewMode] = useState<ViewMode>("table");

  if (output === null) {
    return <p className="secondaryLine">{t("output.noTableOutput")}</p>;
  }

  if (error) {
    return <SqlOutputTable columns={output.columns} rows={output.rows} rowCount={output.row_count} error={error} />;
  }

  return (
    <div className="tableOutputBlock">
      <div className="outputModeRow">
        <button
          type="button"
          className={viewMode === "table" ? "activeOutputMode" : ""}
          onClick={() => setViewMode("table")}
        >
          {t("common.table")}
        </button>
        <button
          type="button"
          className={viewMode === "chart" ? "activeOutputMode" : ""}
          onClick={() => setViewMode("chart")}
          disabled={output.row_count === 0}
        >
          {t("common.chart")}
        </button>
      </div>

      {viewMode === "table" ? (
        <SqlOutputTable columns={output.columns} rows={output.rows} rowCount={output.row_count} error={error} />
      ) : (
        <TableChartView columns={output.columns} rows={output.rows} />
      )}
    </div>
  );
};

