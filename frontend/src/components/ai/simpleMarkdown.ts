const escapeHtml = (value: string): string => {
  return value
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;")
    .replace(/'/g, "&#039;");
};

const renderInlineMarkdown = (value: string): string => {
  const escaped = escapeHtml(value);
  return escaped
    .replace(/`([^`]+)`/g, "<code>$1</code>")
    .replace(/\*\*(.+?)\*\*/g, "<strong>$1</strong>")
    .replace(/\*(.+?)\*/g, "<em>$1</em>");
};

const isBulletLine = (line: string): boolean => /^\s*[-*]\s+/.test(line);

const isOrderedLine = (line: string): boolean => /^\s*\d+\.\s+/.test(line);

const renderParagraph = (lines: string[]): string => {
  const content = lines.map((line) => line.trim()).join(" ").trim();
  return content ? `<p>${renderInlineMarkdown(content)}</p>` : "";
};

const renderHeading = (line: string): string => {
  const match = line.match(/^(#{1,3})\s+(.*)$/);
  if (!match) {
    return "";
  }

  const [, hashes = "", rawContent = ""] = match;
  const level = hashes.length;
  const content = rawContent.trim();
  return `<h${level}>${renderInlineMarkdown(content)}</h${level}>`;
};

const renderList = (lines: string[], ordered: boolean): string => {
  const tag = ordered ? "ol" : "ul";
  const items = lines
    .map((line) => {
      const content = ordered
        ? line.replace(/^\s*\d+\.\s+/, "")
        : line.replace(/^\s*[-*]\s+/, "");
      return `<li>${renderInlineMarkdown(content.trim())}</li>`;
    })
    .join("");

  return `<${tag}>${items}</${tag}>`;
};

const renderCodeBlock = (lines: string[]): string => {
  const content = escapeHtml(lines.join("\n"));
  return `<pre><code>${content}</code></pre>`;
};

export const renderSimpleMarkdown = (value: string): string => {
  const normalized = value.replace(/\r\n/g, "\n").trim();
  if (!normalized) {
    return "";
  }

  const lines = normalized.split("\n");
  const blocks: string[] = [];
  let index = 0;

  while (index < lines.length) {
    const line = lines[index]?.trimEnd() ?? "";

    if (!line.trim()) {
      index += 1;
      continue;
    }

    if (line.startsWith("```")) {
      index += 1;
      const codeLines: string[] = [];
      while (index < lines.length && !lines[index]!.trim().startsWith("```")) {
        codeLines.push(lines[index] ?? "");
        index += 1;
      }
      if (index < lines.length && lines[index]!.trim().startsWith("```")) {
        index += 1;
      }
      blocks.push(renderCodeBlock(codeLines));
      continue;
    }

    if (/^#{1,3}\s+/.test(line)) {
      blocks.push(renderHeading(line));
      index += 1;
      continue;
    }

    if (isBulletLine(line)) {
      const listLines: string[] = [];
      while (index < lines.length && isBulletLine(lines[index] ?? "")) {
        listLines.push(lines[index] ?? "");
        index += 1;
      }
      blocks.push(renderList(listLines, false));
      continue;
    }

    if (isOrderedLine(line)) {
      const listLines: string[] = [];
      while (index < lines.length && isOrderedLine(lines[index] ?? "")) {
        listLines.push(lines[index] ?? "");
        index += 1;
      }
      blocks.push(renderList(listLines, true));
      continue;
    }

    const paragraphLines: string[] = [];
    while (
      index < lines.length &&
      (lines[index]?.trim() ?? "") !== "" &&
      !lines[index]!.trim().startsWith("```") &&
      !/^#{1,3}\s+/.test(lines[index] ?? "") &&
      !isBulletLine(lines[index] ?? "") &&
      !isOrderedLine(lines[index] ?? "")
    ) {
      paragraphLines.push(lines[index] ?? "");
      index += 1;
    }
    blocks.push(renderParagraph(paragraphLines));
  }

  return blocks.filter(Boolean).join("");
};
