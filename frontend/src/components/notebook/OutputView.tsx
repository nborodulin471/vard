import { OutputRenderer } from "./output/OutputRenderer";
import type { CellExecutionStatus, CellOutput } from "../../types/ide";

interface OutputViewProps {
  output: CellOutput | null;
  status: CellExecutionStatus;
}

export const OutputView = ({ output, status }: OutputViewProps): JSX.Element => {
  return <OutputRenderer output={output} status={status} />;
};
