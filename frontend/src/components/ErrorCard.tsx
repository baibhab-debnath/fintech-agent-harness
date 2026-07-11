export function ErrorCard({ error }: { error: unknown }) {
  return <p className="error-card">{String(error)}</p>;
}
