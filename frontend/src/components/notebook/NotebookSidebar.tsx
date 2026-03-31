import { useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { Link } from "react-router-dom";
import type { Notebook } from "../../types/ide";
import type { CsvImportItem } from "../../types/schema";
import { useEffect } from "react";

interface NotebookSidebarProps {
  notebooks: Notebook[];
  selectedNotebookId: number | null;
  onCreateNotebook: () => Promise<void>;
  isCreatingNotebook: boolean;
  canCreateNotebook: boolean;
  onExportNotebook: () => Promise<void>;
  onImportNotebook: (file: File) => Promise<void>;
  onImportCsv: (file: File) => Promise<void>;
  onDeleteCsvImport: (tableName: string) => Promise<void>;
  csvImports: CsvImportItem[];
  isLoadingCsvImports: boolean;
  canExportNotebook: boolean;
  canImportNotebook: boolean;
  canImportCsv: boolean;
  isExportingNotebook: boolean;
  isImportingNotebook: boolean;
  isImportingCsv: boolean;
  deletingCsvTableNames: string[];
}

export const NotebookSidebar = ({
  notebooks,
  selectedNotebookId,
  onCreateNotebook,
  isCreatingNotebook,
  canCreateNotebook,
  onExportNotebook,
  onImportNotebook,
  onImportCsv,
  onDeleteCsvImport,
  csvImports,
  isLoadingCsvImports,
  canExportNotebook,
  canImportNotebook,
  canImportCsv,
  isExportingNotebook,
  isImportingNotebook,
  isImportingCsv,
  deletingCsvTableNames,
}: NotebookSidebarProps): JSX.Element => {
  const { t } = useTranslation();
  const importInputRef = useRef<HTMLInputElement | null>(null);
  const importCsvInputRef = useRef<HTMLInputElement | null>(null);
  const copiedResetTimerRef = useRef<number | null>(null);
  const [copiedTableName, setCopiedTableName] = useState<string | null>(null);
  const [isUsageHintVisible, setIsUsageHintVisible] = useState(false);

  useEffect(() => {
    return () => {
      if (copiedResetTimerRef.current !== null) {
        window.clearTimeout(copiedResetTimerRef.current);
      }
    };
  }, []);

  const handleCopyTableName = async (tableName: string): Promise<void> => {
    try {
      if (navigator.clipboard?.writeText) {
        await navigator.clipboard.writeText(tableName);
      } else {
        const textarea = document.createElement("textarea");
        textarea.value = tableName;
        textarea.setAttribute("readonly", "true");
        textarea.style.position = "absolute";
        textarea.style.left = "-9999px";
        document.body.appendChild(textarea);
        textarea.select();
        document.execCommand("copy");
        document.body.removeChild(textarea);
      }
      setCopiedTableName(tableName);
      if (copiedResetTimerRef.current !== null) {
        window.clearTimeout(copiedResetTimerRef.current);
      }
      copiedResetTimerRef.current = window.setTimeout(() => {
        setCopiedTableName((prev) => (prev === tableName ? null : prev));
        copiedResetTimerRef.current = null;
      }, 1200);
    } catch {
      // Keep UI silent on clipboard errors in MVP.
    }
  };

  const buildCsvImportMeta = (item: CsvImportItem): string => {
    const parts: string[] = [];
    if (item.source_file) {
      parts.push(t("notebookSidebar.sourceFile", { file: item.source_file }));
    }
    parts.push(t("notebookSidebar.rowsCount", { count: item.imported_rows }));
    return parts.join(" · ");
  };

  return (
    <div className="stack">
      <section className="panelSection">
        <div className="sectionRow">
          <h2>{t("notebookSidebar.csvImports")}</h2>
          <div className="csvSectionActions">
            <button
              type="button"
              className="csvImportActionButton"
              onClick={() => setIsUsageHintVisible((prev) => !prev)}
              title={t("notebookSidebar.usageHintTitle")}
              aria-label={t("notebookSidebar.usageHintTitle")}
              aria-expanded={isUsageHintVisible}
            >
              <svg viewBox="0 0 16 16" aria-hidden="true" className="csvActionIcon">
                <path
                  d="M8 7.1v4m0-6.2a.8.8 0 1 0 0-1.6.8.8 0 0 0 0 1.6Zm0 9.6A6.6 6.6 0 1 1 8 1.3a6.6 6.6 0 0 1 0 13.2Z"
                  fill="none"
                  stroke="currentColor"
                  strokeWidth="1.2"
                  strokeLinecap="round"
                  strokeLinejoin="round"
                />
              </svg>
            </button>
            <button
              type="button"
              className="csvImportAddButton"
              disabled={!canImportCsv || isImportingCsv}
              onClick={() => importCsvInputRef.current?.click()}
              title={t("notebookSidebar.importCsv")}
              aria-label={t("notebookSidebar.importCsv")}
            >
              {isImportingCsv ? "..." : "+"}
            </button>
          </div>
        </div>
        {isUsageHintVisible ? (
          <pre className="csvUsageHint">{t("notebookSidebar.usageHint", { table: "<table_name>" })}</pre>
        ) : null}
        <div className="buttonRow">
          <input
            ref={importCsvInputRef}
            type="file"
            accept=".csv,text/csv"
            className="hiddenInput"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) {
                void onImportCsv(file);
              }
              event.target.value = "";
            }}
          />
        </div>
        <ul className="sideList">
          {isLoadingCsvImports && csvImports.length === 0 ? (
            <li className="secondaryLine">{t("common.loading")}</li>
          ) : null}
          {csvImports.map((item) => (
            <li key={item.table_name} className="csvImportItem" title={item.table_name}>
              <div className="csvImportMain">
                <div className="csvImportText">
                  <strong>{item.table_name}</strong>
                  <span className="csvImportMeta">{buildCsvImportMeta(item)}</span>
                </div>
              </div>
              <div className="csvImportActions">
                <button
                  type="button"
                  className="csvImportActionButton csvImportActionButtonInline"
                  onClick={() => void handleCopyTableName(item.table_name)}
                  title={copiedTableName === item.table_name ? t("notebookSidebar.copied") : t("notebookSidebar.copyTableName")}
                  aria-label={`${t("notebookSidebar.copyTableName")} ${item.table_name}`}
                >
                  {copiedTableName === item.table_name ? (
                    <svg viewBox="0 0 16 16" aria-hidden="true" className="csvActionIcon">
                      <path d="M6.5 11.3 3.2 8l1.1-1.1 2.2 2.2 5.2-5.2L12.8 5z" fill="currentColor" />
                    </svg>
                  ) : (
                    <svg viewBox="0 0 16 16" aria-hidden="true" className="csvActionIcon">
                      <path
                        d="M5 2.5h7.5v9H11V4H5zM3.5 4H10v9.5H3.5zM5 5.5H8.5M5 7.5H8.5M5 9.5H8.5"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.2"
                        strokeLinecap="round"
                      />
                    </svg>
                  )}
                </button>
                <button
                  type="button"
                  className="csvImportActionButton csvImportActionButtonDanger"
                  disabled={deletingCsvTableNames.includes(item.table_name)}
                  onClick={() => void onDeleteCsvImport(item.table_name)}
                  title={t("common.delete")}
                  aria-label={`${t("common.delete")} ${item.table_name}`}
                >
                  {deletingCsvTableNames.includes(item.table_name) ? (
                    "..."
                  ) : (
                    <svg viewBox="0 0 16 16" aria-hidden="true" className="csvActionIcon">
                      <path
                        d="M6 2.5h4l.5 1H13v1.3H3V3.5h2.5zM4.5 6h7l-.6 7.5H5.1zM6.7 7.2v4.8M9.3 7.2v4.8"
                        fill="none"
                        stroke="currentColor"
                        strokeWidth="1.2"
                        strokeLinecap="round"
                      />
                    </svg>
                  )}
                </button>
              </div>
            </li>
          ))}
          {!isLoadingCsvImports && csvImports.length === 0 ? (
            <li className="secondaryLine">{t("notebookSidebar.noCsvImports")}</li>
          ) : null}
        </ul>
      </section>

      <section className="panelSection">
        <div className="sectionRow">
          <h2>{t("notebookSidebar.notebooks")}</h2>
          <div className="notebookSectionActions">
            <button
              type="button"
              className="csvImportActionButton"
              onClick={() => void onExportNotebook()}
              disabled={!canExportNotebook || isExportingNotebook}
              title={isExportingNotebook ? t("notebookSidebar.exporting") : t("common.export")}
              aria-label={isExportingNotebook ? t("notebookSidebar.exporting") : t("common.export")}
            >
              {isExportingNotebook ? (
                "..."
              ) : (
                <svg viewBox="0 0 16 16" aria-hidden="true" className="csvActionIcon">
                  <path
                    d="M8 2.5v6.5m0 0 2.3-2.3M8 9 5.7 6.7M3.5 10.5v2h9v-2"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              )}
            </button>
            <button
              type="button"
              className="csvImportActionButton"
              disabled={!canImportNotebook || isImportingNotebook}
              onClick={() => importInputRef.current?.click()}
              title={isImportingNotebook ? t("notebookSidebar.importing") : t("common.import")}
              aria-label={isImportingNotebook ? t("notebookSidebar.importing") : t("common.import")}
            >
              {isImportingNotebook ? (
                "..."
              ) : (
                <svg viewBox="0 0 16 16" aria-hidden="true" className="csvActionIcon">
                  <path
                    d="M8 13.5V7m0 0 2.3 2.3M8 7 5.7 9.3M3.5 5.5v-2h9v2"
                    fill="none"
                    stroke="currentColor"
                    strokeWidth="1.2"
                    strokeLinecap="round"
                    strokeLinejoin="round"
                  />
                </svg>
              )}
            </button>
            <button
              type="button"
              className="csvImportActionButton"
              onClick={() => void onCreateNotebook()}
              disabled={isCreatingNotebook || !canCreateNotebook}
              title={t("common.newNotebook")}
              aria-label={t("common.newNotebook")}
            >
              {isCreatingNotebook ? "..." : "+"}
            </button>
          </div>
          <input
            ref={importInputRef}
            type="file"
            accept="application/json,.json"
            className="hiddenInput"
            onChange={(event) => {
              const file = event.target.files?.[0];
              if (file) {
                void onImportNotebook(file);
              }
              // Reset so selecting same file again still triggers onChange.
              event.target.value = "";
            }}
          />
        </div>
        <ul className="sideList">
          {notebooks.map((notebook) => (
            <li key={notebook.id}>
              <Link
                to={`/projects/${notebook.project_id}/notebooks/${notebook.id}`}
                className={selectedNotebookId === notebook.id ? "activeLink" : ""}
              >
                {notebook.title}
              </Link>
            </li>
          ))}
          {notebooks.length === 0 ? <li className="secondaryLine">{t("notebookSidebar.noNotebooks")}</li> : null}
        </ul>
      </section>
    </div>
  );
};
