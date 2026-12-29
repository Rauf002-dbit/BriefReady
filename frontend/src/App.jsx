import { useState } from "react";

const API = "http://127.0.0.1:8000";

export default function App() {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  async function analyse() {
    setError("");
    setResult(null);
    setLoading(true);
    try {
      const res = await fetch(`${API}/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (!res.ok) throw new Error();
      setResult(await res.json());
    } catch {
      setError("Analysis failed. Check that the backend is running and try again.");
    } finally {
      setLoading(false);
    }
  }

  return (
    <main style={{ maxWidth: 800, margin: "40px auto", padding: 16 }}>
      <h1>BriefReady</h1>
      <textarea
        rows={6}
        style={{ width: "100%" }}
        maxLength={5000}
        placeholder="Paste the client's request here"
        value={text}
        onChange={(e) => setText(e.target.value)}
      />
      <button onClick={analyse} disabled={loading || !text.trim()}>
        {loading ? "Analysing..." : "Analyse"}
      </button>
      {error && <p style={{ color: "red" }}>{error}</p>}

      {result && (
        <section>
          {result.sample && <p><b>Sample data, not a real analysis yet.</b></p>}
          <h2>Original request</h2>
          <p>{result.original}</p>
          <h2>Findings</h2>
          <ul>
            {result.findings.map((f) => (
              <li key={f.item}>
                <b>{f.status}:</b> {f.item}
                {f.evidence && <em> ("{f.evidence}")</em>}
              </li>
            ))}
          </ul>
          <h2>Questions for the client</h2>
          <ul>
            {result.questions.map((q) => <li key={q}>{q}</li>)}
          </ul>
        </section>
      )}
    </main>
  );
}