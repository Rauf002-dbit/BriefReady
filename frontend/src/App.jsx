import { useEffect, useState } from "react";

const API = import.meta.env.VITE_API_URL || "http://127.0.0.1:8000";

const PRESETS = [
  {
    label: "Vague E-commerce",
    text: "Build a modern e-commerce website with payment functionality as soon as possible.",
  },
  {
    label: "Detailed SaaS Landing",
    text: "We need a 5 pages SaaS landing website with a contact form, blog, and Stripe checkout. Launch by Nov 15. We will provide text and images.",
  },
  {
    label: "Urgent Mobile App",
    text: "Need a simple booking mobile app quickly with login and user-friendly design, etc.",
  },
];

function HighlightedText({ text, findings, activeFindingId }) {
  if (!findings || findings.length === 0) return <p className="highlighted-box">{text}</p>;

  const spans = [];
  findings.forEach((f) => {
    if (!f.evidence) return;
    const idx = text.toLowerCase().indexOf(f.evidence.toLowerCase());
    if (idx !== -1) {
      spans.push({
        id: f.id,
        start: idx,
        end: idx + f.evidence.length,
        status: f.status,
        item: f.item,
      });
    }
  });

  spans.sort((a, b) => a.start - b.start);
  const merged = [];
  for (const s of spans) {
    if (merged.length === 0 || s.start >= merged[merged.length - 1].end) {
      merged.push(s);
    }
  }

  const parts = [];
  let cursor = 0;
  merged.forEach((s, i) => {
    if (s.start > cursor) {
      parts.push(<span key={`t-${i}`}>{text.slice(cursor, s.start)}</span>);
    }
    parts.push(
      <mark
        key={`m-${i}`}
        className={`${s.status === "Confirmed" ? "hl-confirmed" : "hl-unclear"} ${
          activeFindingId === s.id ? "hl-active" : ""
        }`}
        title={`${s.status}: ${s.item}`}
      >
        {text.slice(s.start, s.end)}
      </mark>
    );
    cursor = s.end;
  });
  if (cursor < text.length) {
    parts.push(<span key="t-end">{text.slice(cursor)}</span>);
  }

  return <div className="highlighted-box">{parts}</div>;
}

export default function App() {
  const [text, setText] = useState("");
  const [result, setResult] = useState(null);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);
  const [activeTab, setActiveTab] = useState("findings");
  const [filterStatus, setFilterStatus] = useState("All");
  const [copiedMsg, setCopiedMsg] = useState("");
  const [activeFindingId, setActiveFindingId] = useState(null);

  // Editable states
  const [brief, setBrief] = useState(null);
  const [checklist, setChecklist] = useState([]);
  const [questions, setQuestions] = useState([]);

  // Pre-warm Render backend on page load so cold starts don't block the first click
  useEffect(() => {
    fetch(`${API}/`).catch(() => {});
  }, []);

  async function analyse() {
    setError("");
    setLoading(true);
    try {
      const res = await fetch(`${API}/analyze`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ text }),
      });
      if (!res.ok) {
        const errData = await res.json().catch(() => ({}));
        throw new Error(errData.detail || "Analysis failed.");
      }
      const data = await res.json();
      setResult(data);
      setBrief(data.brief);
      setChecklist(data.checklist || []);
      setQuestions(data.questions || []);
      setActiveTab("findings");
    } catch (err) {
      setError(err.message || "Analysis failed. Check that the backend is running.");
    } finally {
      setLoading(false);
    }
  }

  function copyText(content, label) {
    navigator.clipboard.writeText(content);
    setCopiedMsg(`${label} copied!`);
    setTimeout(() => setCopiedMsg(""), 2200);
  }

  function copyBrief() {
    if (!brief) return;
    const md = [
      "# Project Brief (Draft)",
      `**Project Overview:** ${brief.project_overview}`,
      `**Confirmed Deliverables:** ${(brief.confirmed_deliverables || []).join(", ") || "To be confirmed"}`,
      `**Confirmed Features:** ${(brief.confirmed_features || []).join(", ") || "To be confirmed"}`,
      `**Constraints & Timeline:** ${brief.constraints_and_timeline}`,
      `**Content & Responsibilities:** ${brief.content_and_responsibilities}`,
      `**Open Decisions:**\n${(brief.open_decisions || []).map((d) => `- ${d}`).join("\n") || "None"}`,
    ].join("\n\n");
    copyText(md, "Brief");
  }

  function copyChecklist() {
    const md = checklist
      .map((c) => `- [${c.checked ? "x" : " "}] ${c.text} (${c.status})`)
      .join("\n");
    copyText(md, "Checklist");
  }

  function copyQuestions() {
    const md = questions
      .map((q, i) => `${i + 1}. [${q.category}] ${q.question}`)
      .join("\n");
    copyText(md, "Questions");
  }

  function buildClientEmail() {
    if (!brief) return "";
    const confirmedList = [
      ...(brief.confirmed_deliverables || []),
      ...(brief.confirmed_features || []),
    ];
    const qList = questions.map((q, i) => `${i + 1}. ${q.question}`).join("\n");
    return [
      "Subject: Quick questions to finalize your project brief",
      "",
      "Hi,",
      "",
      "Thanks for sharing your project request! Here is what I have confirmed so far:",
      confirmedList.length > 0 ? confirmedList.map((c) => `- ${c}`).join("\n") : "- (Pending confirmation)",
      "",
      "Before I prepare a final quote and timeline, could you please clarify these points?",
      qList || "- No open questions.",
      "",
      "Best regards,",
    ].join("\n");
  }

  function getScopeRisk(completeness) {
    if (!completeness) return { label: "Unknown", cls: "status-Unclear" };
    if (completeness.score_percent >= 75) return { label: "Low Risk (Ready to Quote)", cls: "status-Confirmed" };
    if (completeness.score_percent >= 50) return { label: "Medium Risk (Clarify First)", cls: "status-Unclear" };
    return { label: "High Risk (Do Not Quote Yet)", cls: "status-Missing" };
  }

  const filteredFindings = (result?.findings || []).filter(
    (f) => filterStatus === "All" || f.status === filterStatus
  );

  return (
    <div className="container">
      <header className="header">
        <div>
          <h1>BriefReady</h1>
          <p className="subtitle">
            Turn informal client requests into evidence-linked project briefs — no assumptions.
          </p>
        </div>
        <div className="badges">
          <span className="pill">No data saved</span>
          <span className="pill">Edit before sharing</span>
          {result && (
            <span className="pill">
              Mode: {result.analysis_mode === "ai" ? "AI + Verified" : "Rule-Based"}
            </span>
          )}
        </div>
      </header>

      <div className="grid">
        {/* Left Column: Input & Original Message */}
        <section className="card">
          <h2 style={{ marginTop: 0, fontSize: "1.1rem" }}>1. Client Request</h2>
          <div className="presets">
            {PRESETS.map((p) => (
              <button
                key={p.label}
                type="button"
                className="preset-btn"
                onClick={() => setText(p.text)}
              >
                Try: {p.label}
              </button>
            ))}
          </div>
          <textarea
            rows={6}
            maxLength={5000}
            placeholder="Paste the client's chat message or email here..."
            value={text}
            onChange={(e) => setText(e.target.value)}
          />
          <div className="actions-row">
            <span style={{ fontSize: "0.8rem", color: "#64748b" }}>
              {text.length} / 5000 chars
            </span>
            <div style={{ display: "flex", gap: 8 }}>
              <button
                type="button"
                className="btn btn-secondary"
                onClick={() => {
                  setText("");
                  setResult(null);
                  setError("");
                }}
              >
                Clear
              </button>
              <button
                type="button"
                className="btn"
                onClick={analyse}
                disabled={loading || !text.trim()}
              >
                {loading ? "Analysing..." : "Analyse Request"}
              </button>
            </div>
          </div>
          {error && <div className="error-box">{error}</div>}

          {result && (
            <div style={{ marginTop: 20 }}>
              <h3 style={{ fontSize: "0.95rem", marginBottom: 6 }}>
                Original Wording (Evidence Highlighted)
              </h3>
              <p style={{ fontSize: "0.78rem", color: "#64748b", margin: "0 0 6px" }}>
                <span className="hl-confirmed">Confirmed</span>{" "}
                <span className="hl-unclear">Unclear / Vague</span>
              </p>
              <HighlightedText
                text={result.original}
                findings={result.findings}
                activeFindingId={activeFindingId}
              />
            </div>
          )}
        </section>

        {/* Right Column: Analysis, Brief, Checklist, Questions */}
        <section className="card">
          {!result ? (
            <div style={{ color: "#64748b", padding: "30px 10px", textAlign: "center" }}>
              <p style={{ fontSize: "1rem", fontWeight: 600, color: "#0f172a" }}>
                Paste a client request to generate your brief
              </p>
              <p style={{ fontSize: "0.88rem" }}>
                BriefReady separates confirmed requirements from vague wording and missing
                decisions, links every finding to the original text, and prepares prioritised
                questions.
              </p>
            </div>
          ) : (
            <>
              {/* Completeness Indicator & Scope Risk */}
              <div style={{ marginBottom: 16 }}>
                <div style={{ display: "flex", justifyContent: "space-between", alignItems: "center", fontSize: "0.85rem", gap: 8, flexWrap: "wrap" }}>
                  <div>
                    <strong>Brief Completeness: </strong>
                    <span>
                      {result.completeness.confirmed_sections} / {result.completeness.total_sections}{" "}
                      sections ({result.completeness.score_percent}%)
                    </span>
                  </div>
                  <span className={`status-badge ${getScopeRisk(result.completeness).cls}`}>
                    {getScopeRisk(result.completeness).label}
                  </span>
                </div>
                <div className="progress-bar">
                  <div
                    className="progress-fill"
                    style={{ width: `${result.completeness.score_percent}%` }}
                  />
                </div>
                <div style={{ display: "flex", flexWrap: "wrap", gap: 6 }}>
                  {result.completeness.sections.map((s) => (
                    <span
                      key={s.name}
                      className={`status-badge status-${s.status}`}
                    >
                      {s.name}: {s.status}
                    </span>
                  ))}
                </div>
              </div>

              {/* Tabs */}
              <div className="tabs">
                <button
                  type="button"
                  className={`tab ${activeTab === "findings" ? "active" : ""}`}
                  onClick={() => setActiveTab("findings")}
                >
                  Findings ({result.findings.length})
                </button>
                <button
                  type="button"
                  className={`tab ${activeTab === "brief" ? "active" : ""}`}
                  onClick={() => setActiveTab("brief")}
                >
                  Editable Brief
                </button>
                <button
                  type="button"
                  className={`tab ${activeTab === "checklist" ? "active" : ""}`}
                  onClick={() => setActiveTab("checklist")}
                >
                  Checklist ({checklist.length})
                </button>
                <button
                  type="button"
                  className={`tab ${activeTab === "questions" ? "active" : ""}`}
                  onClick={() => setActiveTab("questions")}
                >
                  Questions ({questions.length})
                </button>
                <button
                  type="button"
                  className={`tab ${activeTab === "email" ? "active" : ""}`}
                  onClick={() => setActiveTab("email")}
                >
                  Client Email
                </button>
                <button
                  type="button"
                  className="preset-btn"
                  style={{ marginLeft: "auto" }}
                  onClick={() => window.print()}
                >
                  Print / PDF
                </button>
                {copiedMsg && (
                  <span style={{ marginLeft: "auto", fontSize: "0.8rem", color: "#166534", fontWeight: 600 }}>
                    {copiedMsg}
                  </span>
                )}
              </div>

              {/* Tab 1: Findings */}
              {activeTab === "findings" && (
                <div>
                  <div style={{ display: "flex", gap: 6, marginBottom: 12, flexWrap: "wrap" }}>
                    {["All", "Confirmed", "Unclear", "Missing"].map((st) => (
                      <button
                        key={st}
                        type="button"
                        className="preset-btn"
                        style={{
                          fontWeight: filterStatus === st ? 700 : 400,
                          borderColor: filterStatus === st ? "#2563eb" : undefined,
                        }}
                        onClick={() => setFilterStatus(st)}
                      >
                        {st}
                      </button>
                    ))}
                  </div>
                  {filteredFindings.map((f) => (
                    <div
                      key={f.id}
                      className="finding-card"
                      style={{ cursor: f.evidence ? "pointer" : "default" }}
                      onClick={() => f.evidence && setActiveFindingId(f.id)}
                    >
                      <div className="finding-top">
                        <strong>{f.item}</strong>
                        <span className={`status-badge status-${f.status}`}>{f.status}</span>
                      </div>
                      <div style={{ fontSize: "0.82rem", color: "#64748b", marginTop: 2 }}>
                        {f.category} • {f.reason}
                      </div>
                      {f.evidence && (
                        <div className="evidence-quote">Source: "{f.evidence}"</div>
                      )}
                    </div>
                  ))}
                </div>
              )}

              {/* Tab 2: Editable Brief */}
              {activeTab === "brief" && brief && (
                <div>
                  <div className="field-group">
                    <label>Project Overview</label>
                    <input
                      type="text"
                      value={brief.project_overview || ""}
                      onChange={(e) => setBrief({ ...brief, project_overview: e.target.value })}
                    />
                  </div>
                  <div className="field-group">
                    <label>Constraints & Timeline</label>
                    <input
                      type="text"
                      value={brief.constraints_and_timeline || ""}
                      onChange={(e) =>
                        setBrief({ ...brief, constraints_and_timeline: e.target.value })
                      }
                    />
                  </div>
                  <div className="field-group">
                    <label>Content & Responsibilities</label>
                    <input
                      type="text"
                      value={brief.content_and_responsibilities || ""}
                      onChange={(e) =>
                        setBrief({ ...brief, content_and_responsibilities: e.target.value })
                      }
                    />
                  </div>
                  <div className="field-group">
                    <label>Confirmed Deliverables & Features</label>
                    <input
                      type="text"
                      value={[
                        ...(brief.confirmed_deliverables || []),
                        ...(brief.confirmed_features || []),
                      ].join(", ")}
                      onChange={(e) =>
                        setBrief({
                          ...brief,
                          confirmed_deliverables: e.target.value
                            .split(",")
                            .map((s) => s.trim())
                            .filter(Boolean),
                          confirmed_features: [],
                        })
                      }
                    />
                  </div>
                  <button type="button" className="btn" onClick={copyBrief}>
                    Copy Brief (Markdown)
                  </button>
                </div>
              )}

              {/* Tab 3: Checklist */}
              {activeTab === "checklist" && (
                <div>
                  {checklist.map((item, idx) => (
                    <div key={item.id} className="checklist-item">
                      <input
                        type="checkbox"
                        checked={item.checked}
                        onChange={(e) => {
                          const next = [...checklist];
                          next[idx] = { ...item, checked: e.target.checked };
                          setChecklist(next);
                        }}
                      />
                      <input
                        type="text"
                        value={item.text}
                        onChange={(e) => {
                          const next = [...checklist];
                          next[idx] = { ...item, text: e.target.value };
                          setChecklist(next);
                        }}
                      />
                    </div>
                  ))}
                  <button type="button" className="btn" onClick={copyChecklist}>
                    Copy Checklist
                  </button>
                </div>
              )}

              {/* Tab 4: Prioritised Questions */}
              {activeTab === "questions" && (
                <div>
                  {questions.map((q, idx) => (
                    <div key={q.id} className="finding-card">
                      <div className="finding-top" style={{ marginBottom: 6 }}>
                        <span style={{ fontSize: "0.8rem", fontWeight: 600, color: "#2563eb" }}>
                          {q.category}
                        </span>
                        <span className="pill">{q.priority} Priority</span>
                      </div>
                      <input
                        type="text"
                        value={q.question}
                        onChange={(e) => {
                          const next = [...questions];
                          next[idx] = { ...q, question: e.target.value };
                          setQuestions(next);
                        }}
                      />
                    </div>
                  ))}
                  <button type="button" className="btn" onClick={copyQuestions}>
                    Copy Questions for Client
                  </button>
                </div>
              )}

              {/* Tab 5: Client Email Draft */}
              {activeTab === "email" && (
                <div>
                  <p style={{ fontSize: "0.85rem", color: "#64748b", marginTop: 0 }}>
                    Ready-to-send email combining confirmed scope and prioritised questions:
                  </p>
                  <textarea rows={11} readOnly value={buildClientEmail()} />
                  <div style={{ marginTop: 10 }}>
                    <button
                      type="button"
                      className="btn"
                      onClick={() => copyText(buildClientEmail(), "Client Email")}
                    >
                      Copy Client Email
                    </button>
                  </div>
                </div>
              )}
            </>
          )}
        </section>
      </div>
    </div>
  );
}
