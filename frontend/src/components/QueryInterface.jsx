import { useState } from "react";

export default function QueryInterface({
  caseId,
  onSubmit,
}) {
  const [query, setQuery] = useState("");
  const [loading, setLoading] = useState(false);

  async function handleSubmit() {
    if (!query.trim()) return;

    setLoading(true);

    try {
      const response = await fetch(
        `http://localhost:8000/cases/${caseId}/query/`,
        {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
          },
          body: JSON.stringify({
            query: query.trim(),
          }),
        }
      );

      const data = await response.json();

      onSubmit?.(data);

    } finally {
      setLoading(false);
    }
  }

  return (
    <section>
      <h3>Ask a question</h3>

      <textarea
        value={query}
        onChange={(event) =>
          setQuery(event.target.value)
        }
        placeholder="e.g. Who appears in the CCTV near the entrance?"
        rows={4}
      />

      <button
        type="button"
        onClick={handleSubmit}
        disabled={loading || !query.trim()}
      >
        {loading ? "Processing..." : "Submit query"}
      </button>
    </section>
  );
}