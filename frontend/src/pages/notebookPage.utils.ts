import type { AINotebookContextCell } from "../types/ai";
import type { NotebookMember, NotebookRole } from "../types/collaborationAccess";
import type { Cell } from "../types/ide";
import {
  APP_NOTEBOOK_FORMAT,
  APP_NOTEBOOK_VERSION,
  type AppNotebookDocument,
} from "../types/notebookTransfer";

type Translate = (key: string) => string;

const isObject = (value: unknown): value is Record<string, unknown> => {
  return typeof value === "object" && value !== null && !Array.isArray(value);
};

export const parseIdParam = (value: string | undefined): number | null => {
  if (!value) {
    return null;
  }

  const parsed = Number(value);
  return Number.isFinite(parsed) ? parsed : null;
};

/**
 * Выполняет только базовую проверку импортируемого JSON.
 * Подробную валидацию структуры ячеек выполняет backend.
 */
export const parseImportDocument = (raw: string, t: Translate): AppNotebookDocument => {
  let parsed: unknown;
  try {
    parsed = JSON.parse(raw);
  } catch {
    throw new Error(t("notebookPage.invalidJson"));
  }

  if (!isObject(parsed)) {
    throw new Error(t("notebookPage.notebookMustBeObject"));
  }

  if (parsed.format !== APP_NOTEBOOK_FORMAT || parsed.version !== APP_NOTEBOOK_VERSION) {
    throw new Error(t("notebookPage.unsupportedFormat"));
  }

  if (!isObject(parsed.notebook) || typeof parsed.notebook.title !== "string" || !Array.isArray(parsed.cells)) {
    throw new Error(t("notebookPage.invalidStructure"));
  }

  return {
    format: APP_NOTEBOOK_FORMAT,
    version: APP_NOTEBOOK_VERSION,
    notebook: {
      title: parsed.notebook.title,
      metadata: isObject(parsed.notebook.metadata) ? parsed.notebook.metadata : {},
    },
    cells: parsed.cells as AppNotebookDocument["cells"],
  };
};

export const buildExportFileName = (title: string): string => {
  const safe = title.trim().toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/(^-|-$)/g, "");
  return `${safe || "notebook"}.notebook.json`;
};

export const downloadJsonFile = (fileName: string, payload: unknown): void => {
  const blob = new Blob([JSON.stringify(payload, null, 2)], { type: "application/json" });
  const href = URL.createObjectURL(blob);

  const anchor = document.createElement("a");
  anchor.href = href;
  anchor.download = fileName;
  anchor.click();

  URL.revokeObjectURL(href);
};

export const getNotebookRoleForUser = (
  members: NotebookMember[],
  userId: number | null,
): NotebookRole | null => {
  if (userId === null) {
    return null;
  }

  return members.find((member) => member.user_id === userId)?.role ?? null;
};

/**
 * Для AI-панели берем только соседние ячейки вокруг текущей.
 * Такой контекст остается коротким и предсказуемым для демонстрации MVP.
 */
export const buildNotebookContextCells = (
  cells: Cell[],
  selectedCellId: number | null,
  resolveCellSource: (cell: Cell) => string,
): AINotebookContextCell[] => {
  if (selectedCellId === null) {
    return [];
  }

  const orderedCells = [...cells].sort((left, right) => left.order_index - right.order_index || left.id - right.id);
  const selectedIndex = orderedCells.findIndex((cell) => cell.id === selectedCellId);
  if (selectedIndex === -1) {
    return [];
  }

  return [orderedCells[selectedIndex - 1], orderedCells[selectedIndex + 1]]
    .filter((cell): cell is Cell => cell !== undefined)
    .map((cell) => ({
      cell_id: cell.id,
      order_index: cell.order_index,
      type: cell.type,
      language: cell.language,
      source: resolveCellSource(cell),
    }));
};
