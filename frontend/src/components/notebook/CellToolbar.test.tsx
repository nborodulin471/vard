import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { describe, expect, it, vi } from "vitest";
import { CellToolbar } from "./CellToolbar";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string) => {
      const map: Record<string, string> = {
        "cellToolbar.moveUp": "Move up",
        "cellToolbar.moveDown": "Move down",
        "cellToolbar.aiLoading": "AI loading",
        "cellToolbar.aiIdle": "AI idle",
        "cellToolbar.aiComplete": "AI Complete",
        "common.run": "Run",
        "common.delete": "Delete",
        "common.preview": "Preview",
        "common.edit": "Edit",
      };
      return map[key] ?? key;
    },
  }),
}));

describe("CellToolbar", () => {
  it("renders working code-cell actions and move controls", async () => {
    const user = userEvent.setup();
    const onMoveUp = vi.fn().mockResolvedValue(undefined);
    const onMoveDown = vi.fn().mockResolvedValue(undefined);
    const onRun = vi.fn().mockResolvedValue(undefined);
    const onDelete = vi.fn().mockResolvedValue(undefined);
    const onAiComplete = vi.fn().mockResolvedValue(undefined);

    render(
      <CellToolbar
        cellType="code"
        language="python"
        canMoveUp={true}
        canMoveDown={false}
        onMoveUp={onMoveUp}
        onMoveDown={onMoveDown}
        onRun={onRun}
        onDelete={onDelete}
        onAiComplete={onAiComplete}
      />,
    );

    await user.click(screen.getByRole("button", { name: "Move up" }));
    await user.click(screen.getByRole("button", { name: "AI Complete" }));
    await user.click(screen.getByRole("button", { name: "Run" }));
    await user.click(screen.getByRole("button", { name: "Delete" }));

    expect(onMoveUp).toHaveBeenCalledTimes(1);
    expect(onAiComplete).toHaveBeenCalledTimes(1);
    expect(onRun).toHaveBeenCalledTimes(1);
    expect(onDelete).toHaveBeenCalledTimes(1);
    expect(screen.getByRole("button", { name: "Move down" })).toBeDisabled();
    expect(screen.getByText("AI idle")).toBeInTheDocument();
  });

  it("disables AI complete while suggestion is loading", () => {
    render(
      <CellToolbar
        cellType="code"
        language="python"
        canMoveUp={true}
        canMoveDown={true}
        onMoveUp={vi.fn().mockResolvedValue(undefined)}
        onMoveDown={vi.fn().mockResolvedValue(undefined)}
        onAiComplete={vi.fn().mockResolvedValue(undefined)}
        isAiSuggesting={true}
      />,
    );

    expect(screen.getByRole("button", { name: "AI Complete" })).toBeDisabled();
    expect(screen.getByText("AI loading")).toBeInTheDocument();
  });

  it("keeps move controls disabled in read-only mode and allows markdown preview toggle", async () => {
    const user = userEvent.setup();
    const onTogglePreview = vi.fn();

    render(
      <CellToolbar
        cellType="markdown"
        canMoveUp={true}
        canMoveDown={true}
        onMoveUp={vi.fn().mockResolvedValue(undefined)}
        onMoveDown={vi.fn().mockResolvedValue(undefined)}
        onTogglePreview={onTogglePreview}
        isReadOnly={true}
      />,
    );

    expect(screen.getByRole("button", { name: "Move up" })).toBeDisabled();
    expect(screen.getByRole("button", { name: "Move down" })).toBeDisabled();

    await user.click(screen.getByRole("button", { name: "Preview" }));
    expect(onTogglePreview).toHaveBeenCalledTimes(1);
  });
});
