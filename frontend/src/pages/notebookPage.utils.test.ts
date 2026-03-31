import { describe, expect, it } from "vitest";
import {
  buildExportFileName,
  buildNotebookContextCells,
  getNotebookRoleForUser,
  parseIdParam,
  parseImportDocument,
} from "./notebookPage.utils";
import type { NotebookMember } from "../types/collaborationAccess";
import type { Cell } from "../types/ide";

const t = (key: string): string => key;

const buildCell = (overrides?: Partial<Cell>): Cell => ({
  id: 1,
  notebook_id: 10,
  order_index: 0,
  type: "code",
  language: "python",
  source: "print('x')",
  output: null,
  execution_status: "idle",
  created_at: "2026-01-01T00:00:00Z",
  updated_at: "2026-01-01T00:00:00Z",
  ...overrides,
});

describe("notebookPage.utils", () => {
  it("parses numeric route params and rejects invalid values", () => {
    expect(parseIdParam("42")).toBe(42);
    expect(parseIdParam(undefined)).toBeNull();
    expect(parseIdParam("abc")).toBeNull();
  });

  it("validates imported notebook document at basic contract level", () => {
    const payload = parseImportDocument(
      JSON.stringify({
        format: "collab_ide_notebook",
        version: "1.0",
        notebook: {
          title: "Demo notebook",
          metadata: { topic: "sql" },
        },
        cells: [],
      }),
      t,
    );

    expect(payload).toEqual({
      format: "collab_ide_notebook",
      version: "1.0",
      notebook: {
        title: "Demo notebook",
        metadata: { topic: "sql" },
      },
      cells: [],
    });
  });

  it("returns user-friendly errors for invalid import files", () => {
    expect(() => parseImportDocument("{", t)).toThrow("notebookPage.invalidJson");
    expect(() => parseImportDocument(JSON.stringify([]), t)).toThrow("notebookPage.notebookMustBeObject");
    expect(() =>
      parseImportDocument(
        JSON.stringify({
          format: "other",
          version: "1.0",
          notebook: { title: "Demo" },
          cells: [],
        }),
        t,
      ),
    ).toThrow("notebookPage.unsupportedFormat");
    expect(() =>
      parseImportDocument(
        JSON.stringify({
          format: "collab_ide_notebook",
          version: "1.0",
          notebook: {},
          cells: [],
        }),
        t,
      ),
    ).toThrow("notebookPage.invalidStructure");
  });

  it("builds stable export file names for demo downloads", () => {
    expect(buildExportFileName(" Sales Report 2026 ")).toBe("sales-report-2026.notebook.json");
    expect(buildExportFileName("###")).toBe("notebook.notebook.json");
  });

  it("returns current notebook role for the active user", () => {
    const members: NotebookMember[] = [
      {
        notebook_id: 11,
        user_id: 1,
        email: "owner@example.com",
        name: "Owner",
        role: "owner",
        created_at: "2026-01-01T00:00:00Z",
      },
      {
        notebook_id: 11,
        user_id: 2,
        email: "viewer@example.com",
        name: "Viewer",
        role: "viewer",
        created_at: "2026-01-01T00:00:00Z",
      },
    ];

    expect(getNotebookRoleForUser(members, 2)).toBe("viewer");
    expect(getNotebookRoleForUser(members, 999)).toBeNull();
    expect(getNotebookRoleForUser(members, null)).toBeNull();
  });

  it("builds AI context only from neighbor cells around the current selection", () => {
    const cells = [
      buildCell({ id: 10, order_index: 0, source: "first" }),
      buildCell({ id: 20, order_index: 1, source: "selected" }),
      buildCell({ id: 30, order_index: 2, type: "markdown", language: "markdown", source: "# note" }),
      buildCell({ id: 40, order_index: 3, source: "ignored" }),
    ];

    const context = buildNotebookContextCells(cells, 20, (cell) => `${cell.source}:live`);
    expect(context).toEqual([
      {
        cell_id: 10,
        order_index: 0,
        type: "code",
        language: "python",
        source: "first:live",
      },
      {
        cell_id: 30,
        order_index: 2,
        type: "markdown",
        language: "markdown",
        source: "# note:live",
      },
    ]);
    expect(buildNotebookContextCells(cells, null, (cell) => cell.source)).toEqual([]);
    expect(buildNotebookContextCells(cells, 999, (cell) => cell.source)).toEqual([]);
  });
});
