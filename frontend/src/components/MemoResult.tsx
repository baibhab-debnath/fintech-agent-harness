export function MemoResult({ memoMarkdown }: { memoMarkdown: string }) {
  return (
    <div className="memo-result">
      <h2>Memo</h2>
      <pre>{memoMarkdown}</pre>
    </div>
  );
}
