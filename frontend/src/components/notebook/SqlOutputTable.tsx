import { useTranslation } from "react-i18next";
import type { SqlCellValue } from "../../types/ide";

interface SqlOutputTableProps {
  columns: string[];
  rows: SqlCellValue[][];
  rowCount: number;
  error: string | null;
}

const renderCellValue = (value: SqlCellValue): string => {
  if (value === null) {
    return "NULL";
  }
  return String(value);
};

export const SqlOutputTable = ({ columns, rows, rowCount, error }: SqlOutputTableProps): JSX.Element => {
  const { t } = useTranslation();

  if (error) {
    return <p className="errorLine">{error}</p>;
  }

  if (columns.length === 0) {
    return <p className="secondaryLine">{t("sqlOutput.noColumns")}</p>;
  }

  return (
    <div className="sqlOutputTableWrap">
      <p className="secondaryLine">{t("sqlOutput.rows", { count: rowCount })}</p>
      <div className="sqlOutputTableScroll">
        <table className="sqlOutputTable">
          <thead>
            <tr>
              {columns.map((column) => (
                <th key={column}>{column}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.length === 0 ? (
              <tr>
                <td colSpan={columns.length}>{t("sqlOutput.noRows")}</td>
              </tr>
            ) : (
              rows.map((row, rowIndex) => (
                <tr key={rowIndex}>
                  {columns.map((column, columnIndex) => (
                    <td key={`${column}-${rowIndex}`}>{renderCellValue(row[columnIndex] ?? null)}</td>
                  ))}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
};

