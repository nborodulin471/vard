import { useTranslation } from "react-i18next";
import type { TextExecutionOutput } from "../../../types/ide";

interface TextOutputBlockProps {
  output: TextExecutionOutput | null;
  error: string | null;
}

export const TextOutputBlock = ({ output, error }: TextOutputBlockProps): JSX.Element => {
  const { t } = useTranslation();

  if (error) {
    return <p className="errorLine">{error}</p>;
  }

  if (output === null) {
    return <p className="secondaryLine">{t("output.noTextOutput")}</p>;
  }

  const chunks: string[] = [];
  if (output.stdout.trim()) {
    chunks.push(`stdout:\n${output.stdout.trimEnd()}`);
  }
  if (output.stderr.trim()) {
    chunks.push(`stderr:\n${output.stderr.trimEnd()}`);
  }
  if (output.result !== null && output.result.trim()) {
    chunks.push(`result:\n${output.result.trim()}`);
  }

  if (chunks.length === 0) {
    return <p className="secondaryLine">{t("output.noOutput")}</p>;
  }

  return <pre>{chunks.join("\n\n")}</pre>;
};

