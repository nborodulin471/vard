import { useEffect, useRef, useState } from "react";
import { useTranslation } from "react-i18next";
import { suggestCellImprovement } from "../../api/aiApi";
import { env } from "../../config/env";
import type { AINotebookContextCell, AISchemaContext } from "../../types/ai";
import type { Cell } from "../../types/ide";
import { renderSimpleMarkdown } from "./simpleMarkdown";

interface AIAssistantPanelProps {
  selectedCell: Cell | null;
  selectedCellSource: string;
  notebookContext: AINotebookContextCell[];
  schemaContext?: AISchemaContext | null;
}

interface ChatEntry {
  id: string;
  role: "user" | "assistant";
  text: string;
}

export const AIAssistantPanel = ({
  selectedCell,
  selectedCellSource,
  notebookContext,
  schemaContext = null,
}: AIAssistantPanelProps): JSX.Element => {
  const maxQueryChars = env.aiMessageMaxChars;
  const { t, i18n } = useTranslation();
  const [messages, setMessages] = useState<ChatEntry[]>([]);
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [query, setQuery] = useState("");
  const chatEndRef = useRef<HTMLDivElement | null>(null);
  const canSend = selectedCell !== null && !isLoading;
  useEffect(() => {
    if (chatEndRef.current && typeof chatEndRef.current.scrollIntoView === "function") {
      chatEndRef.current.scrollIntoView({ behavior: "smooth", block: "end" });
    }
  }, [messages, isLoading]);

  const handleSend = async (): Promise<void> => {
    if (selectedCell === null) {
      setError(t("aiPanel.selectCellError"));
      return;
    }

    const prompt = query.trim().slice(0, maxQueryChars) || t("aiPanel.defaultPrompt");
    const responseLanguage: "ru" | "en" = i18n.language.startsWith("ru") ? "ru" : "en";
    const userMessage: ChatEntry = {
      id: `user-${Date.now()}`,
      role: "user",
      text: prompt,
    };

    setMessages((prev) => [...prev, userMessage]);
    setIsLoading(true);
    setError(null);
    setQuery("");
    try {
      const aiResponse = await suggestCellImprovement({
        cell_id: selectedCell.id,
        language: selectedCell.language,
        source: selectedCellSource,
        user_prompt: prompt,
        response_language: responseLanguage,
        notebook_context: notebookContext,
        schema_context: schemaContext,
        chat_history: messages.map((message) => ({ role: message.role, text: message.text })),
      });
      const content = aiResponse.response.trim();
      const assistantMessages: ChatEntry[] = [
        {
          id: `assistant-${Date.now()}`,
          role: "assistant",
          text: content || t("aiPanel.noSuggestions"),
        },
      ];

      setMessages((prev) => [...prev, ...assistantMessages]);
    } catch (requestError) {
      setError(requestError instanceof Error ? requestError.message : t("aiPanel.failedLoadSuggestion"));
    } finally {
      setIsLoading(false);
    }
  };

  return (
    <div className="aiAssistantPanelRoot">
      <div className="aiAssistantCard">
        <div className="aiAssistantHeader">
          <h2>{t("common.aiAssistant")}</h2>
          <p className="secondaryLine">
            {selectedCell ? t("aiPanel.selectedCell", { id: selectedCell.id, language: selectedCell.language }) : t("aiPanel.selectCell")}
          </p>
        </div>

        <div className="aiChatThread">
          {messages.length === 0 ? <p className="secondaryLine">{t("aiPanel.responsesEmpty")}</p> : null}
          {messages.map((message) => (
            <div key={message.id} className={`aiChatMessage ${message.role === "user" ? "userMessage" : "assistantMessage"}`}>
              <div className="aiChatMarkdown" dangerouslySetInnerHTML={{ __html: renderSimpleMarkdown(message.text) }} />
            </div>
          ))}
          <div ref={chatEndRef} />
        </div>

        <textarea
          className="aiQueryInput"
          value={query}
          onChange={(event) => setQuery(event.target.value.slice(0, maxQueryChars))}
          placeholder={t("aiPanel.queryPlaceholder")}
          disabled={!canSend}
          maxLength={maxQueryChars}
          rows={3}
          onKeyDown={(event) => {
            if (event.key === "Enter" && !event.shiftKey) {
              event.preventDefault();
              void handleSend();
            }
          }}
        />
        <div className="aiComposerRow">
          <p className="secondaryLine aiComposerMeta">{query.length}/{maxQueryChars}</p>
          <button type="button" className="aiSendButton" onClick={() => void handleSend()} disabled={!canSend}>
            {isLoading ? t("common.loading") : t("aiPanel.send")}
          </button>
        </div>

        {error ? <p className="errorLine">{error}</p> : null}
      </div>
    </div>
  );
};
