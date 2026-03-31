import { useTranslation } from "react-i18next";
import { TableOutputBlock } from "./TableOutputBlock";
import { TextOutputBlock } from "./TextOutputBlock";
import type { CellExecutionStatus, CellOutput } from "../../../types/ide";

interface OutputRendererProps {
  output: CellOutput | null;
  status: CellExecutionStatus;
}

export const OutputRenderer = ({ output, status }: OutputRendererProps): JSX.Element => {
  const { t } = useTranslation();

  return (
    <div className="outputView">
      <div className="outputHeader">
        <strong>{t("common.execution")}</strong>
        <span>{t(`output.status.${status}`)}</span>
      </div>

      {output === null ? (
        <p className="secondaryLine">{t("output.noOutput")}</p>
      ) : output.output_type === "table" ? (
        <TableOutputBlock output={output.table} error={output.error} />
      ) : (
        <TextOutputBlock output={output.text} error={output.error} />
      )}
    </div>
  );
};

