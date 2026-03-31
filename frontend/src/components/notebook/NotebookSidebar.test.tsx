import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { describe, expect, it, vi } from "vitest";
import { NotebookSidebar } from "./NotebookSidebar";

vi.mock("react-i18next", () => ({
  useTranslation: () => ({
    t: (key: string, values?: Record<string, string | number>) => {
      const map: Record<string, string> = {
        "common.loading": "Loading...",
        "common.delete": "Delete",
        "common.export": "Export",
        "common.import": "Import",
        "common.newNotebook": "New notebook",
        "notebookSidebar.csvImports": "CSV imports",
        "notebookSidebar.importCsv": "Import CSV",
        "notebookSidebar.noCsvImports": "No imported CSV tables",
        "notebookSidebar.copyTableName": "Copy table name",
        "notebookSidebar.copied": "Copied",
        "notebookSidebar.usageHintTitle": "How to use",
        "notebookSidebar.usageHint": `Use table '${values?.table ?? "<table_name>"}'`,
        "notebookSidebar.sourceFile": `File: ${values?.file ?? ""}`,
        "notebookSidebar.rowsCount": `Rows: ${values?.count ?? 0}`,
        "notebookSidebar.notebooks": "Notebooks",
        "notebookSidebar.noNotebooks": "No notebooks",
        "notebookSidebar.exporting": "Exporting...",
        "notebookSidebar.importing": "Importing...",
      };
      return map[key] ?? key;
    },
  }),
}));

const buildProps = () => ({
  notebooks: [
    {
      id: 1,
      project_id: 10,
      title: "Notebook A",
      created_at: "2026-01-01T00:00:00Z",
      updated_at: "2026-01-01T00:00:00Z",
    },
  ],
  selectedNotebookId: 1,
  onCreateNotebook: vi.fn().mockResolvedValue(undefined),
  isCreatingNotebook: false,
  canCreateNotebook: true,
  onExportNotebook: vi.fn().mockResolvedValue(undefined),
  onImportNotebook: vi.fn().mockResolvedValue(undefined),
  onImportCsv: vi.fn().mockResolvedValue(undefined),
  onDeleteCsvImport: vi.fn().mockResolvedValue(undefined),
  csvImports: [
    {
      schema: "public",
      table_name: "sales_demo",
      source_file: "sales.csv",
      imported_rows: 2,
      columns: ["id", "amount"],
      imported_at: "2026-01-01T00:00:00Z",
      description: null,
    },
  ],
  isLoadingCsvImports: false,
  canExportNotebook: true,
  canImportNotebook: true,
  canImportCsv: true,
  isExportingNotebook: false,
  isImportingNotebook: false,
  isImportingCsv: false,
  deletingCsvTableNames: [] as string[],
});

describe("NotebookSidebar", () => {
  it("shows CSV metadata and toggles inline usage hint", async () => {
    const user = userEvent.setup();
    const props = buildProps();

    render(
      <MemoryRouter>
        <NotebookSidebar {...props} />
      </MemoryRouter>,
    );

    expect(screen.getByText("sales_demo")).toBeInTheDocument();
    expect(screen.getByText("File: sales.csv · Rows: 2")).toBeInTheDocument();
    expect(screen.queryByText("Use table '<table_name>'")).not.toBeInTheDocument();

    await user.click(screen.getByRole("button", { name: "How to use" }));
    expect(screen.getByText("Use table '<table_name>'")).toBeInTheDocument();
  });

  it("passes selected CSV file to import handler", async () => {
    const user = userEvent.setup();
    const props = buildProps();

    render(
      <MemoryRouter>
        <NotebookSidebar {...props} />
      </MemoryRouter>,
    );

    const input = document.querySelector('input[type="file"][accept=".csv,text/csv"]') as HTMLInputElement;
    const file = new File(["id\n1"], "demo.csv", { type: "text/csv" });

    await user.upload(input, file);

    expect(props.onImportCsv).toHaveBeenCalledTimes(1);
    expect(props.onImportCsv).toHaveBeenCalledWith(file);
  });

  it("shows loading text while CSV imports are loading", () => {
    const props = buildProps();
    props.csvImports = [];
    props.isLoadingCsvImports = true;

    render(
      <MemoryRouter>
        <NotebookSidebar {...props} />
      </MemoryRouter>,
    );

    expect(screen.getByText("Loading...")).toBeInTheDocument();
    expect(screen.queryByText("No imported CSV tables")).not.toBeInTheDocument();
  });
});
