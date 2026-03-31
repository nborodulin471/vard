import type { ComponentProps } from "react";
import { render, screen, waitFor } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { vi } from "vitest";
import { AIAssistantPanel } from "./AIAssistantPanel";
import { suggestCellImprovement } from "../../api/aiApi";
import type { AISuggestResponse } from "../../types/ai";
import type { Cell } from "../../types/ide";

vi.mock("../../api/aiApi", () => ({
  suggestCellImprovement: vi.fn(),
}));

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, params?: Record<string, string | number>) => {
      const map: Record<string, string> = {
        "common.aiAssistant": "AI Assistant",
        "common.loading": "Loading...",
        "common.manage": "Manage",
        "common.open": "Open",
        "aiPanel.selectedCell": `Selected cell #${params?.id} (${params?.language})`,
        "aiPanel.selectCell": "Select a cell to start",
        "aiPanel.selectCellError": "Select a cell to request AI suggestion.",
        "aiPanel.queryPlaceholder": "Enter your AI request...",
        "aiPanel.send": "Send",
        "aiPanel.responsesEmpty": "Responses will appear after your request.",
        "aiPanel.defaultPrompt": "Suggest code improvements and briefly explain changes.",
        "aiPanel.noSuggestions": "AI did not return suggestions for this request.",
        "aiPanel.clickToApply": "Click code to apply it to the current cell.",
        "aiPanel.applyingCode": "Applying code...",
        "aiPanel.failedApplySuggestion": "Failed to apply suggestion",
        "aiPanel.notebookMembers": "Notebook members",
        "aiPanel.noMembers": "No members loaded.",
        "aiPanel.liveCollaborators": "Live collaborators",
        "aiPanel.onlyYou": "Only you in this notebook.",
        "aiPanel.provider": "Provider",
      };
      return map[key] ?? key;
    },
    i18n: { language: "en" },
  }),
}));

const mockSuggestCellImprovement = vi.mocked(suggestCellImprovement);

const selectedCell: Cell = {
  id: 7,
  notebook_id: 10,
  order_index: 0,
  type: "code",
  language: "python",
  source: "print('base')",
  output: null,
  execution_status: "idle",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
};

const buildSuggestResponse = (): AISuggestResponse => ({
  response: "print('improved')",
});

const renderPanel = (overrides?: Partial<ComponentProps<typeof AIAssistantPanel>>) => {
  render(
    <AIAssistantPanel
      selectedCell={selectedCell}
      selectedCellSource={selectedCell.source}
      notebookContext={[]}
      {...overrides}
    />,
  );
};

describe("AIAssistantPanel integration", () => {
  beforeEach(() => {
    vi.clearAllMocks();
  });

  it("AI-SUG-001: sends suggest request and renders model response", async () => {
    mockSuggestCellImprovement.mockResolvedValueOnce(buildSuggestResponse());
    const user = userEvent.setup();
    renderPanel();

    await user.type(screen.getByPlaceholderText("Enter your AI request..."), "Refactor this cell");
    await user.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => {
      expect(mockSuggestCellImprovement).toHaveBeenCalledTimes(1);
    });
    expect(mockSuggestCellImprovement).toHaveBeenCalledWith({
      cell_id: selectedCell.id,
      language: "python",
      source: "print('base')",
      user_prompt: "Refactor this cell",
      response_language: "en",
      notebook_context: [],
      schema_context: null,
      chat_history: [],
    });

    expect(await screen.findByText(/print\('improved'\)/)).toBeInTheDocument();
  });

  it("AI-SUG-003: with no selected cell request is not sent and UI shows select-cell guidance", async () => {
    const user = userEvent.setup();
    renderPanel({ selectedCell: null, selectedCellSource: "" });

    const sendButton = screen.getByRole("button", { name: "Send" });
    expect(sendButton).toBeDisabled();
    expect(screen.getByText("Select a cell to start")).toBeInTheDocument();

    await user.click(sendButton);
    expect(mockSuggestCellImprovement).not.toHaveBeenCalled();
  });

  it("uses default prompt and forwards notebook_context when user input is empty", async () => {
    mockSuggestCellImprovement.mockResolvedValueOnce(buildSuggestResponse());
    const user = userEvent.setup();
    const notebookContext = [
      {
        cell_id: 100,
        order_index: 0,
        type: "code" as const,
        language: "python" as const,
        source: "x = 1",
      },
      {
        cell_id: 101,
        order_index: 2,
        type: "markdown" as const,
        language: "markdown" as const,
        source: "# note",
      },
    ];

    renderPanel({ notebookContext });
    await user.click(screen.getByRole("button", { name: "Send" }));

    await waitFor(() => {
      expect(mockSuggestCellImprovement).toHaveBeenCalledTimes(1);
    });
    expect(mockSuggestCellImprovement).toHaveBeenCalledWith({
      cell_id: selectedCell.id,
      language: "python",
      source: "print('base')",
      user_prompt: "Suggest code improvements and briefly explain changes.",
      response_language: "en",
      notebook_context: notebookContext,
      schema_context: null,
      chat_history: [],
    });
  });

  it("renders fenced code blocks, lists and paragraphs in AI response", async () => {
    mockSuggestCellImprovement.mockResolvedValueOnce({
      response: "First paragraph line\nsecond line\n\n- item one\n- item two\n\n```python\nprint('demo')\n```",
    });
    const user = userEvent.setup();
    renderPanel();

    await user.type(screen.getByPlaceholderText("Enter your AI request..."), "Show structured answer");
    await user.click(screen.getByRole("button", { name: "Send" }));

    const paragraph = await screen.findByText("First paragraph line second line");
    expect(paragraph.tagName).toBe("P");

    const firstListItem = await screen.findByText("item one");
    const secondListItem = await screen.findByText("item two");
    expect(firstListItem.tagName).toBe("LI");
    expect(secondListItem.tagName).toBe("LI");

    const codeBlock = screen.getByText("print('demo')");
    expect(codeBlock.tagName).toBe("CODE");
    expect(codeBlock.closest("pre")).not.toBeNull();
  });
});
