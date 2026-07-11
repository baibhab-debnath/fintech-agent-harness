import { marked } from "marked";

export function Markdown({ content }: { content: string }) {
  const html = marked(content) as string;
  return <div className="markdown" dangerouslySetInnerHTML={{ __html: html }} />;
}
