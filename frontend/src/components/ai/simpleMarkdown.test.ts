import { describe, expect, it } from "vitest";
import { renderSimpleMarkdown } from "./simpleMarkdown";

describe("renderSimpleMarkdown", () => {
  it("renders paragraphs instead of line-break soup", () => {
    const html = renderSimpleMarkdown("First line\nsecond line\n\nThird paragraph");

    expect(html).toContain("<p>First line second line</p>");
    expect(html).toContain("<p>Third paragraph</p>");
    expect(html).not.toContain("<br");
  });

  it("renders fenced code blocks safely", () => {
    const html = renderSimpleMarkdown("```python\nprint('<tag>')\n```");

    expect(html).toContain("<pre><code>print(&#039;&lt;tag&gt;&#039;)</code></pre>");
  });

  it("renders bullet and ordered lists", () => {
    const html = renderSimpleMarkdown("- first\n- second\n\n1. one\n2. two");

    expect(html).toContain("<ul><li>first</li><li>second</li></ul>");
    expect(html).toContain("<ol><li>one</li><li>two</li></ol>");
  });
});
