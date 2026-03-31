import { useCallback, useEffect, useMemo, useState } from "react";
import { useTranslation } from "react-i18next";
import { useNavigate, useParams } from "react-router-dom";
import { exportNotebookRequest } from "../api/notebooksApi";
import { useAuth } from "../auth/AuthContext";
import { AIAssistantPanel } from "../components/ai/AIAssistantPanel";
import { AppHeader } from "../components/layout/AppHeader";
import { ThreePanelLayout } from "../components/layout/ThreePanelLayout";
import { NotebookEditor } from "../components/notebook/NotebookEditor";
import { NotebookMembersModal } from "../components/notebook/NotebookMembersModal";
import { NotebookSidebar } from "../components/notebook/NotebookSidebar";
import { useCells } from "../hooks/useCells";
import { useAutosave } from "../hooks/useAutosave";
import { useCsvImports } from "../hooks/useCsvImports";
import { useNotebookMembers } from "../hooks/useNotebookMembers";
import { useNotebooks } from "../hooks/useNotebooks";
import { useNotebookRealtime } from "../hooks/useNotebookRealtime";
import { useNotebookYjs } from "../hooks/useNotebookYjs";
import { useProjects } from "../hooks/useProjects";
import type { AINotebookContextCell, AISchemaContext } from "../types/ai";
import type { NotebookRole } from "../types/collaborationAccess";
import type { Cell } from "../types/ide";
import {
  buildExportFileName,
  buildNotebookContextCells,
  downloadJsonFile,
  getNotebookRoleForUser,
  parseIdParam,
  parseImportDocument,
} from "./notebookPage.utils";

export const NotebookPage = (): JSX.Element => {
  const { t } = useTranslation();
  const { projectId, notebookId } = useParams();
  const navigate = useNavigate();
  const { user, token } = useAuth();
  const selectedProjectId = parseIdParam(projectId);
  const selectedNotebookId = parseIdParam(notebookId);

  const { projects, error: projectsError } = useProjects();
  const { notebooks, error: notebooksError, createNotebook, importNotebook } = useNotebooks(selectedProjectId);
  const {
    csvImports,
    isLoading: isLoadingCsvImports,
    isImporting: isImportingCsv,
    deletingCsvTableNames,
    error: csvImportsError,
    importCsv,
    deleteCsvImport,
  } = useCsvImports();
  const { members, error: membersError, isLoading: membersLoading, isSaving: membersSaving, inviteMember, updateRole } =
    useNotebookMembers(selectedNotebookId);

  const currentNotebookRole = useMemo<NotebookRole | null>(() => {
    return getNotebookRoleForUser(members, user?.id ?? null);
  }, [members, user?.id]);

  const canEditNotebook = currentNotebookRole === "owner" || currentNotebookRole === "editor";
  const canManageMembers = currentNotebookRole === "owner";

  const { clientId, error: realtimeError, lastEvent, sendEvent } = useNotebookRealtime(
    selectedNotebookId,
    token,
  );
  const collaboration = useNotebookYjs(selectedNotebookId, token, canEditNotebook, user?.name ?? user?.email ?? null);

  const {
    cells,
    error: cellsError,
    addCellByType,
    deleteCell,
    moveCell,
    updateCell,
    runCell,
  } = useCells(selectedNotebookId, canEditNotebook, {
    clientId,
    incomingEvent: lastEvent,
    sendEvent,
  });
  const cellsById = useMemo(() => {
    return new Map(cells.map((cell) => [cell.id, cell] as const));
  }, [cells]);

  const autosave = useAutosave({
    enabled: canEditNotebook,
    debounceMs: 900,
    getPersistedSource: (cellId: number) => {
      return cellsById.get(cellId)?.source;
    },
    getLiveSource: (cellId: number) => {
      const cell = cellsById.get(cellId);
      if (!cell) {
        return undefined;
      }
      return collaboration.getCellSource(cell.id, cell.source);
    },
    persistSource: async (cellId: number, source: string) => {
      await updateCell(cellId, { source });
    },
  });

  const [isCreatingNotebook, setIsCreatingNotebook] = useState(false);
  const [isExportingNotebook, setIsExportingNotebook] = useState(false);
  const [isImportingNotebook, setIsImportingNotebook] = useState(false);
  const [selectedCellId, setSelectedCellId] = useState<number | null>(null);
  const [isMembersModalOpen, setIsMembersModalOpen] = useState(false);
  const [transferError, setTransferError] = useState<string | null>(null);

  const getUiErrorMessage = useCallback(
    (error: unknown, fallbackKey: string): string => {
      return error instanceof Error ? error.message : t(fallbackKey);
    },
    [t],
  );

  const selectedNotebook = useMemo(() => {
    return notebooks.find((notebook) => notebook.id === selectedNotebookId) ?? null;
  }, [notebooks, selectedNotebookId]);
  const selectedProject = useMemo(() => {
    return projects.find((project) => project.id === selectedProjectId) ?? null;
  }, [projects, selectedProjectId]);
  const canCreateNotebook = selectedProject !== null && user !== null && selectedProject.owner_id === user.id;

  useEffect(() => {
    setIsMembersModalOpen(false);
  }, [selectedNotebookId]);

  useEffect(() => {
    if (selectedProjectId === null) {
      return;
    }
    const firstNotebook = notebooks[0];
    if (selectedNotebookId === null && firstNotebook) {
      navigate(`/projects/${selectedProjectId}/notebooks/${firstNotebook.id}`, { replace: true });
    }
  }, [selectedProjectId, selectedNotebookId, notebooks, navigate]);

  useEffect(() => {
    if (cells.length === 0) {
      setSelectedCellId(null);
      return;
    }

    const isSelectedCellPresent = selectedCellId !== null && cells.some((cell) => cell.id === selectedCellId);
    if (!isSelectedCellPresent) {
      setSelectedCellId(cells[0]?.id ?? null);
    }
  }, [cells, selectedCellId]);

  const selectedCell = useMemo<Cell | null>(() => {
    if (selectedCellId === null) {
      return null;
    }

    return cellsById.get(selectedCellId) ?? null;
  }, [cellsById, selectedCellId]);

  const selectedCellSource = useMemo(() => {
    if (selectedCell === null) {
      return "";
    }
    return collaboration.getCellSource(selectedCell.id, selectedCell.source);
  }, [collaboration, selectedCell]);
  const schemaContext: AISchemaContext | null = null;

  const notebookContext = useMemo<AINotebookContextCell[]>(() => {
    return buildNotebookContextCells(cells, selectedCellId, (cell) => {
      return collaboration.getCellSource(cell.id, cell.source);
    });
  }, [cells, collaboration, selectedCellId]);

  const handleCreateNotebook = async (): Promise<void> => {
    if (!canCreateNotebook) {
      return;
    }

    const title = window.prompt(t("notebookPage.notebookTitlePrompt"), t("common.newNotebook"));
    if (!title || !title.trim()) {
      return;
    }

    setIsCreatingNotebook(true);
    try {
      const notebook = await createNotebook(title.trim());
      if (notebook && selectedProjectId !== null) {
        navigate(`/projects/${selectedProjectId}/notebooks/${notebook.id}`);
      }
    } finally {
      setIsCreatingNotebook(false);
    }
  };

  const handleExportNotebook = async (): Promise<void> => {
    if (selectedNotebookId === null) {
      return;
    }

    setTransferError(null);
    setIsExportingNotebook(true);
    try {
      const payload = await exportNotebookRequest(selectedNotebookId);
      const fileName = buildExportFileName(selectedNotebook?.title ?? `notebook-${selectedNotebookId}`);
      downloadJsonFile(fileName, payload);
    } catch (error) {
      setTransferError(getUiErrorMessage(error, "notebookPage.failedExport"));
    } finally {
      setIsExportingNotebook(false);
    }
  };

  const handleImportNotebook = async (file: File): Promise<void> => {
    if (selectedProjectId === null) {
      return;
    }

    setTransferError(null);
    setIsImportingNotebook(true);
    try {
      const rawText = await file.text();
      const payload = parseImportDocument(rawText, t);
      const response = await importNotebook(payload);
      if (response) {
        navigate(`/projects/${selectedProjectId}/notebooks/${response.notebook.id}`);
      }
    } catch (error) {
      setTransferError(getUiErrorMessage(error, "notebookPage.failedImport"));
    } finally {
      setIsImportingNotebook(false);
    }
  };

  const handleImportCsv = async (file: File): Promise<void> => {
    await importCsv(file);
  };

  const handleDeleteCsvImport = async (tableName: string): Promise<void> => {
    await deleteCsvImport(tableName);
  };

  const handleSourceChange = (cellId: number, source: string): void => {
    autosave.queueCellSource(cellId, source);
  };

  const handleSaveSource = async (cellId: number, source: string): Promise<void> => {
    await autosave.saveNow(cellId, source);
  };

  const handleInviteMember = async (email: string, role: Exclude<NotebookRole, "owner">): Promise<void> => {
    await inviteMember({ email, role });
  };

  const handleUpdateMemberRole = async (userId: number, role: Exclude<NotebookRole, "owner">): Promise<void> => {
    await updateRole(userId, role);
  };

  const errorMessage =
    transferError ??
    csvImportsError ??
    projectsError ??
    notebooksError ??
    cellsError ??
    membersError ??
    realtimeError ??
    collaboration.error;
  const subtitle = t("notebookPage.subtitle");

  return (
    <div className="pageContainer notebookPageRoot">
      <AppHeader
        title={t("notebookPage.title")}
        subtitle={subtitle}
        onManageMembers={selectedNotebookId !== null ? () => setIsMembersModalOpen(true) : null}
      />

      <ThreePanelLayout
        left={
          <NotebookSidebar
            notebooks={notebooks}
            selectedNotebookId={selectedNotebookId}
            onCreateNotebook={handleCreateNotebook}
            isCreatingNotebook={isCreatingNotebook}
            canCreateNotebook={canCreateNotebook}
            onExportNotebook={handleExportNotebook}
            onImportNotebook={handleImportNotebook}
            onImportCsv={handleImportCsv}
            onDeleteCsvImport={handleDeleteCsvImport}
            csvImports={csvImports}
            isLoadingCsvImports={isLoadingCsvImports}
            canExportNotebook={selectedNotebookId !== null}
            canImportNotebook={canCreateNotebook}
            canImportCsv={true}
            isExportingNotebook={isExportingNotebook}
            isImportingNotebook={isImportingNotebook}
            isImportingCsv={isImportingCsv}
            deletingCsvTableNames={deletingCsvTableNames}
          />
        }
        center={
          <NotebookEditor
            notebook={selectedNotebook}
            cells={cells}
            selectedCellId={selectedCellId}
            onSelectCell={setSelectedCellId}
            onAddCell={addCellByType}
            onMoveCell={moveCell}
            onUpdateCell={updateCell}
            onSourceChange={handleSourceChange}
            onSaveSource={handleSaveSource}
            onRunCell={runCell}
            onDeleteCell={deleteCell}
            schemaContext={schemaContext}
            collaboration={collaboration}
            canEdit={canEditNotebook}
          />
        }
        right={
          <AIAssistantPanel
            selectedCell={selectedCell}
            selectedCellSource={selectedCellSource}
            notebookContext={notebookContext}
            schemaContext={schemaContext}
          />
        }
      />

      <NotebookMembersModal
        isOpen={isMembersModalOpen}
        notebookTitle={selectedNotebook?.title ?? null}
        members={members}
        currentUserId={user?.id ?? null}
        canManage={canManageMembers}
        isLoading={membersLoading}
        isSaving={membersSaving}
        error={membersError}
        onClose={() => setIsMembersModalOpen(false)}
        onInvite={handleInviteMember}
        onChangeRole={handleUpdateMemberRole}
      />

      {errorMessage ? <p className="errorLine">{errorMessage}</p> : null}
    </div>
  );
};

