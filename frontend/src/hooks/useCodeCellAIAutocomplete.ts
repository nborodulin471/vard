import { useCallback, useEffect, useRef, useState } from "react";
import type { editor as MonacoEditor } from "monaco-editor";
import { autocompleteCellSource } from "../api/aiApi";
import type { AISchemaContext } from "../types/ai";
import type { ExecutableCellLanguage } from "../types/ide";

interface UseCodeCellAIAutocompleteParams {
  cellId: number;
  language: ExecutableCellLanguage;
  schemaContext?: AISchemaContext | null;
}

interface UseCodeCellAIAutocompleteResult {
  isLoadingSuggestion: boolean;
  requestSuggestionAtCursor: (
    editorInstance: MonacoEditor.IStandaloneCodeEditor,
  ) => Promise<{ insertText: string; detail: string } | null>;
}

const MAX_COMPLETION_CHARS = 800;
const isDevAutocompleteLoggingEnabled = import.meta.env.DEV;

const debugAutocomplete = (event: string, payload?: Record<string, unknown>): void => {
  if (!isDevAutocompleteLoggingEnabled) {
    return;
  }
  if (payload) {
    // eslint-disable-next-line no-console
    console.debug(`[ai-autocomplete] ${event}`, payload);
    return;
  }
  // eslint-disable-next-line no-console
  console.debug(`[ai-autocomplete] ${event}`);
};

const truncateCompletion = (value: string): string => {
  if (value.length <= MAX_COMPLETION_CHARS) {
    return value;
  }
  return value.slice(0, MAX_COMPLETION_CHARS);
};

export const useCodeCellAIAutocomplete = ({
  cellId,
  language,
  schemaContext = null,
}: UseCodeCellAIAutocompleteParams): UseCodeCellAIAutocompleteResult => {
  const [isLoadingSuggestion, setIsLoadingSuggestion] = useState(false);
  const requestAbortRef = useRef<AbortController | null>(null);

  const requestCompletion = useCallback(
    async ({
      source,
      cursorOffset,
      signal,
    }: {
      source: string;
      cursorOffset: number;
      signal?: AbortSignal;
    }): Promise<{ insertText: string; detail: string } | null> => {
      try {
        debugAutocomplete("request-start", {
          cellId,
          language,
          sourceLength: source.length,
          cursorOffset,
        });
        const response = await autocompleteCellSource(
          {
            cell_id: cellId,
            language,
            source,
            cursor_offset: cursorOffset,
            notebook_context: [],
            schema_context: language === "sql" ? schemaContext : null,
          },
          signal,
        );

        const suggestion = response.suggestion;
        debugAutocomplete("request-finished", {
          provider: response.provider,
          model: response.model,
          hasSuggestion: suggestion !== null,
          insertText: suggestion?.insert_text ?? null,
        });
        if (suggestion === null) {
          return null;
        }

        return {
          insertText: truncateCompletion(suggestion.insert_text),
          detail: suggestion.detail ?? `${response.provider}/${response.model}`,
        };
      } catch (error) {
        if (signal?.aborted) {
          debugAutocomplete("request-aborted", {
            cellId,
            language,
          });
          return null;
        }
        debugAutocomplete("request-failed", {
          cellId,
          language,
          error: error instanceof Error ? error.message : String(error),
        });
        return null;
      }
    },
    [cellId, language, schemaContext],
  );

  const requestSuggestionAtCursor = useCallback(
    async (
      editorInstance: MonacoEditor.IStandaloneCodeEditor,
    ): Promise<{ insertText: string; detail: string } | null> => {
      const model = editorInstance.getModel();
      if (model === null) {
        return null;
      }

      if (requestAbortRef.current !== null) {
        debugAutocomplete("abort-previous-direct-request", { cellId, language });
        requestAbortRef.current.abort();
      }
      const abortController = new AbortController();
      requestAbortRef.current = abortController;

      const position = editorInstance.getPosition();
      if (position === null) {
        return null;
      }

      const source = model.getValue();
      const cursorOffset = model.getOffsetAt(position);

      setIsLoadingSuggestion(true);
      try {
        return await requestCompletion({
          source,
          cursorOffset,
          signal: abortController.signal,
        });
      } finally {
        if (requestAbortRef.current === abortController) {
          requestAbortRef.current = null;
        }
        setIsLoadingSuggestion(false);
      }
    },
    [requestCompletion],
  );

  useEffect(() => {
    return () => {
      requestAbortRef.current?.abort();
      requestAbortRef.current = null;
    };
  }, []);

  return {
    isLoadingSuggestion,
    requestSuggestionAtCursor,
  };
};
