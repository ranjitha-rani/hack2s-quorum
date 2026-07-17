"use client";

import { FormEvent, useEffect, useMemo, useRef, useState } from "react";
import styles from "./page.module.css";

type Source = { title: string; url: string; snippet?: string; text?: string };
type RunMode = "fast" | "deep";
type InputMode = "question" | "url" | "pdf" | "sources";

type AgentState = {
  agent_id: string;
  agent_name: string;
  role: string;
  status: "idle" | "searching" | "done" | "error";
  sources: Source[];
  summary?: string;
  error?: string | null;
};

type Consensus = {
  agree: boolean;
  agreement_ratio: string;
  confidence: number;
  overlapping_facts: string[];
  conflicts: string[];
  rationale: string;
};

type ChatTurn = {
  id: string;
  question: string;
  answer: string;
  sources: Source[];
  consensus: Consensus | null;
};

const INITIAL_AGENTS: AgentState[] = [
  {
    agent_id: "alpha",
    agent_name: "Agent Alpha",
    role: "Official Sources",
    status: "idle",
    sources: [],
  },
  {
    agent_id: "bravo",
    agent_name: "Agent Bravo",
    role: "News",
    status: "idle",
    sources: [],
  },
  {
    agent_id: "charlie",
    agent_name: "Agent Charlie",
    role: "Academic & Community",
    status: "idle",
    sources: [],
  },
];

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://localhost:8000";
const LEGACY_HISTORY_KEY = "quorum.chat.v1";

const SAMPLE_QUERIES = [
  "What does current research say about citation faithfulness in large language models?",
  "What are the latest benchmarks for evaluating LLM research assistants?",
  "What are the latest H-1B visa rule changes in the US?",
  "Has the EU AI Act started applying yet, and what parts are active now?",
];

const INPUT_MODES: { id: InputMode; label: string; hint: string }[] = [
  { id: "question", label: "Question", hint: "Ask a live research question." },
  { id: "url", label: "URL", hint: "Analyze one paper, article, or source link." },
  { id: "pdf", label: "PDF", hint: "Extract and summarize one uploaded paper." },
  { id: "sources", label: "Sources", hint: "Compare 3-5 links or papers." },
];

function sourceCode(source: Source, index: number) {
  const arxiv = source.url.match(/arxiv\.org\/(?:abs|html|pdf)\/([0-9.]+v?\d*)/i);
  if (arxiv?.[1]) return `arXiv:${arxiv[1]}`;
  const acl = source.url.match(/aclanthology\.org\/([^/?#]+)/i);
  if (acl?.[1]) return `ACL:${acl[1]}`;
  const doi = source.url.match(/doi\.org\/(.+)$/i) || source.url.match(/\/doi\/(?:full\/)?([^?#]+)/i);
  if (doi?.[1]) return `DOI:${decodeURIComponent(doi[1]).slice(0, 22)}`;
  return `Source ${index + 1}`;
}

function buildFollowUps(question: string, sourceList: Source[], currentAnswer: string) {
  if (!question.trim() || (!sourceList.length && !currentAnswer)) return SAMPLE_QUERIES;

  const q = compactTopic(question);
  const sourceTitles = sourceList
    .map((s) => compactTitle(s.title))
    .filter(Boolean);
  const researchy = /research|paper|citation|faithfulness|hallucination|llm|rag|benchmark|agent/i.test(q);

  const suggestions = researchy
    ? [
        `Where does the evidence disagree on ${q}?`,
        `What benchmarks evaluate ${q}?`,
        `What methods improve ${q}?`,
        `What are the strongest caveats around ${q}?`,
      ]
    : [
        `What changed most recently about ${q}?`,
        `Which official sources support the answer about ${q}?`,
        `What are the main disagreements or uncertainties around ${q}?`,
        `Give me a timeline of the latest developments on ${q}.`,
      ];

  if (sourceTitles[0]) {
    suggestions[0] = `What does "${sourceTitles[0]}" contribute to this answer?`;
  }
  if (sourceTitles[1]) {
    suggestions[1] = `Compare "${sourceTitles[0]}" with "${sourceTitles[1]}".`;
  }

  return Array.from(new Set(suggestions)).slice(0, 4);
}

function compactTopic(question: string) {
  let q = question.trim().replace(/[?.!]+$/, "");
  q = q.replace(/^Use the previous answer as context and go deeper on:\s*/i, "");
  q = q.replace(/^What does\s+"([^"]+)"\s+contribute to this answer$/i, "$1");
  q = q.replace(/^Compare\s+"([^"]+)".*$/i, "$1");
  q = q.replace(/^Summarize the strongest evidence for and against\s+/i, "");
  q = q.replace(/^What methods are researchers using to improve\s+/i, "");
  q = q.replace(/^Which papers disagree or show limitations around\s+/i, "");
  q = q.replace(/^What benchmarks or datasets are used to evaluate\s+/i, "");
  q = q.replace(/\s+/g, " ").trim();
  return q.length > 82 ? `${q.slice(0, 79).trim()}...` : q;
}

function compactTitle(title: string) {
  const clean = title
    .replace(/\s+/g, " ")
    .replace(/\s+\.\.\.$/, "")
    .replace(/^PDF\s+/i, "")
    .trim();
  return clean.length > 70 ? `${clean.slice(0, 67).trim()}...` : clean;
}

function agentStatusText(agent: AgentState) {
  if (agent.status === "searching") return `Searching ${agent.role.toLowerCase()}...`;
  if (agent.status === "done") return `Found ${agent.sources.length} relevant source${agent.sources.length === 1 ? "" : "s"}.`;
  if (agent.status === "error") return agent.error || "This lane could not find reliable sources.";
  return "Will activate after you ask.";
}

function answerSections(answer: string) {
  const sections: { title: string; lines: string[] }[] = [];
  let current: { title: string; lines: string[] } | null = null;
  for (const raw of answer.split(/\r?\n/)) {
    const line = raw.trim();
    if (!line) continue;
    if (
      [
        "Summary",
        "Key findings",
        "Source map",
        "Evidence from PDF",
        "Caveats",
        "Confidence note",
        "Sources:",
        "Disagreements:",
      ].includes(line)
    ) {
      current = { title: line.replace(":", ""), lines: [] };
      sections.push(current);
      continue;
    }
    if (!current) {
      current = { title: "Summary", lines: [] };
      sections.push(current);
    }
    current.lines.push(line);
  }
  return sections.filter((section) => section.title !== "Sources");
}

function sectionHint(title: string) {
  if (title === "Key findings") return "Synthesized across all source agents, not one bullet per agent.";
  if (title === "Source map") return "Which cited sources support the findings above.";
  return "";
}

function AnswerCard({
  title = "Answer",
  answer,
  consensus,
}: {
  title?: string;
  answer: string;
  consensus: Consensus | null;
}) {
  const sections = answerSections(answer);
  const confidence = consensus ? `${Math.round(consensus.confidence)}%` : null;
  return (
    <section className={styles.answer} aria-label={title}>
      <div className={styles.answerHeader}>
        <div>
          <p className={styles.smallLabel}>Research brief</p>
          <h2>{title}</h2>
        </div>
        {consensus ? (
          <div className={styles.consensusCompact}>
            <span>{consensus.agreement_ratio} agree</span>
            <strong>{confidence}</strong>
          </div>
        ) : null}
      </div>
      <div className={styles.answerBody}>
        {sections.map((section) => (
          <section key={section.title} className={styles.answerSection}>
            <h3>{section.title}</h3>
            {sectionHint(section.title) ? (
              <p className={styles.sectionHint}>{sectionHint(section.title)}</p>
            ) : null}
            {section.lines.some((line) => line.startsWith("- ")) ? (
              <ul>
                {section.lines.map((line) => (
                  <li key={line}>{line.replace(/^- /, "")}</li>
                ))}
              </ul>
            ) : (
              section.lines.map((line) => <p key={line}>{line}</p>)
            )}
          </section>
        ))}
        {consensus?.conflicts?.length ? (
          <section className={styles.answerSection}>
            <h3>Conflicts</h3>
            <ul>
              {consensus.conflicts.map((c) => (
                <li key={c}>{c}</li>
              ))}
            </ul>
          </section>
        ) : null}
      </div>
    </section>
  );
}

function SourceCards({
  sources,
  title = "Source receipts",
}: {
  sources: Source[];
  title?: string;
}) {
  if (!sources.length) return null;
  return (
    <section className={styles.sources} aria-label={title}>
      <div className={styles.sourcesHeader}>
        <h2>{title}</h2>
        <span className="mono">{sources.length} verified links</span>
      </div>
      <div className={styles.sourceList}>
        {sources.map((s, index) => (
          <a key={s.url} href={s.url} target="_blank" rel="noreferrer">
            <span className={`${styles.sourceNumber} mono`}>[{index + 1}]</span>
            <span className={`${styles.sourceCode} mono`}>{sourceCode(s, index)}</span>
            <strong>{s.title || s.url}</strong>
            {s.snippet ? <small>{s.snippet}</small> : null}
          </a>
        ))}
      </div>
    </section>
  );
}

export default function HomePage() {
  const [question, setQuestion] = useState("");
  const [inputMode, setInputMode] = useState<InputMode>("question");
  const [urlInput, setUrlInput] = useState("");
  const [sourceCollection, setSourceCollection] = useState("");
  const [pdfFile, setPdfFile] = useState<File | null>(null);
  const [pdfInputKey, setPdfInputKey] = useState(0);
  const [agents, setAgents] = useState<AgentState[]>(INITIAL_AGENTS);
  const [status, setStatus] = useState("Ready");
  const [consensus, setConsensus] = useState<Consensus | null>(null);
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");
  const [mode, setMode] = useState<RunMode>("fast");
  const [lastAsked, setLastAsked] = useState("");
  const submittedDisplayRef = useRef("");
  const runFinalizedRef = useRef(false);
  const [turns, setTurns] = useState<ChatTurn[]>([]);
  const [activeContextId, setActiveContextId] = useState<string | null>(null);

  useEffect(() => {
    window.localStorage.removeItem(LEGACY_HISTORY_KEY);
  }, []);

  const confidenceLabel = useMemo(() => {
    if (!consensus) return null;
    return `${Math.round(consensus.confidence)}%`;
  }, [consensus]);

  function resetUi() {
    runFinalizedRef.current = false;
    setAgents(INITIAL_AGENTS.map((a) => ({ ...a, sources: [], summary: "", error: null })));
    setConsensus(null);
    setAnswer("");
    setSources([]);
    setError("");
    setStatus("Searching…");
  }

  function upsertAgent( partial: Partial<AgentState> & { agent_id: string }) {
    setAgents((prev) =>
      prev.map((a) => (a.agent_id === partial.agent_id ? { ...a, ...partial } : a)),
    );
  }

  function continueFromTurn(turn: ChatTurn) {
    setActiveContextId(turn.id);
    setInputMode("question");
    setQuestion(`Go deeper on ${compactTopic(turn.question)}`);
  }

  function clearActiveInput() {
    setQuestion("");
    setUrlInput("");
    setSourceCollection("");
    setPdfFile(null);
    setPdfInputKey((key) => key + 1);
  }

  function isRunnable() {
    if (running) return false;
    if (inputMode === "question") return Boolean(question.trim());
    if (inputMode === "url") return Boolean(urlInput.trim());
    if (inputMode === "pdf") return Boolean(pdfFile);
    return sourceCollection
      .split(/\r?\n/)
      .map((line) => line.trim())
      .filter(Boolean).length >= 2;
  }

  async function buildSubmissionQuestion(): Promise<{ payload: string; display: string }> {
    if (inputMode === "question") {
      const text = question.trim();
      return { payload: text, display: text };
    }

    if (inputMode === "url") {
      const url = urlInput.trim();
      return {
        display: `Analyze this link: ${url}`,
        payload: [
        "Analyze this paper/link as a research assistant.",
        `Primary URL: ${url}`,
        "Summarize the key claim, evidence, limitations, and what current live sources say about it.",
        "Cite source URLs for every factual claim.",
        ].join("\n"),
      };
    }

    if (inputMode === "sources") {
      const links = sourceCollection
        .split(/\r?\n/)
        .map((line) => line.trim())
        .filter(Boolean)
        .slice(0, 5);
      return {
        display: `Compare ${links.length} sources`,
        payload: [
        "Compare this source collection as a research assistant.",
        ...links.map((link, index) => `${index + 1}. ${link}`),
        "Identify agreement, disagreement, methods, limitations, and which source supports each finding.",
        "Also search the live web for corroborating or conflicting sources.",
        ].join("\n"),
      };
    }

    return { payload: "", display: "" };
  }

  async function submitPdfAnalysis() {
    if (!pdfFile) return;
    const display = `Analyze uploaded PDF: ${pdfFile.name}`;
    submittedDisplayRef.current = display;
    setLastAsked(display);
    setRunning(true);
    resetUi();
    setStatus("Reading PDF...");

    const form = new FormData();
    form.append("file", pdfFile);
    const res = await fetch(`${API_URL}/api/pdf/analyze`, {
      method: "POST",
      body: form,
    });
    if (!res.ok) {
      const err = await res.json().catch(() => ({}));
      throw new Error(err.detail || `PDF analysis failed (${res.status})`);
    }
    const data = await res.json();
    clearActiveInput();
    applyFinal(data, display);
  }

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!isRunnable()) return;
    setRunning(true);

    try {
      if (inputMode === "pdf") {
        await submitPdfAnalysis();
        return;
      }
      const submittedQuestion = await buildSubmissionQuestion();
      if (!submittedQuestion.payload.trim()) return;
      submittedDisplayRef.current = submittedQuestion.display;
      setLastAsked(submittedQuestion.display);
      clearActiveInput();
      resetUi();

      const res = await fetch(`${API_URL}/api/ask/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: submittedQuestion.payload, mode }),
      });

      if (!res.ok || !res.body) {
        // Fallback to non-streaming
        const full = await fetch(`${API_URL}/api/ask`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: submittedQuestion.payload, mode }),
        });
        if (!full.ok) {
          const err = await full.json().catch(() => ({}));
          throw new Error(err.detail || `Request failed (${full.status})`);
        }
        const data = await full.json();
        applyFinal(data, submittedQuestion.display);
        setRunning(false);
        return;
      }

      const reader = res.body.getReader();
      const decoder = new TextDecoder();
      let buffer = "";

      while (true) {
        const { value, done } = await reader.read();
        if (done) break;
        buffer += decoder.decode(value, { stream: true });
        const chunks = buffer.split(/\r?\n\r?\n/);
        buffer = chunks.pop() || "";

        for (const chunk of chunks) {
          const lines = chunk.split(/\r?\n/);
          let eventType = "message";
          let dataLine = "";
          for (const line of lines) {
            if (line.startsWith("event:")) eventType = line.slice(6).trim();
            if (line.startsWith("data:")) dataLine += line.slice(5).trim();
          }
          if (!dataLine) continue;
          let payload: { message?: string; data?: Record<string, unknown> };
          try {
            payload = JSON.parse(dataLine);
          } catch {
            continue;
          }
          handleEvent(eventType, payload);
        }
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong");
      setStatus("Error");
    } finally {
      setRunning(false);
    }
  }

  function handleEvent(
    type: string,
    payload: { message?: string; data?: Record<string, unknown> },
  ) {
    const data = payload.data || {};
    if (payload.message) setStatus(payload.message);

    if (runFinalizedRef.current && type.startsWith("agent_")) {
      return;
    }

    if (type === "agent_start") {
      upsertAgent({
        agent_id: String(data.agent_id),
        agent_name: String(data.agent_name || ""),
        role: String(data.role || ""),
        status: "searching",
      });
    }
    if (type === "agent_done") {
      upsertAgent({
        agent_id: String(data.agent_id),
        agent_name: String(data.agent_name || ""),
        role: String(data.role || ""),
        status: "done",
        sources: (data.sources as Source[]) || [],
        summary: String(data.summary || ""),
      });
    }
    if (type === "agent_error") {
      upsertAgent({
        agent_id: String(data.agent_id),
        status: "error",
        error: String(data.error || "failed"),
      });
    }
    if (type === "consensus") {
      setConsensus(data as unknown as Consensus);
    }
    if (type === "answer") {
      setAnswer(String(data.answer || ""));
      setSources((data.sources as Source[]) || []);
    }
    if (type === "done" && data.answer) {
      runFinalizedRef.current = true;
      applyFinal(data);
    }
    if (type === "error") {
      setError(String(payload.message || data.error || "error"));
    }
  }

  function applyFinal(data: Record<string, unknown>, displayQuestion?: string) {
    const finalQuestion =
      displayQuestion || submittedDisplayRef.current || lastAsked || (typeof data.question === "string" ? data.question : "");
    const finalAnswer = typeof data.answer === "string" ? data.answer : "";
    const finalSources = Array.isArray(data.sources) ? (data.sources as Source[]) : [];
    const finalConsensus = data.consensus ? (data.consensus as Consensus) : null;
    if (Array.isArray(data.agents)) {
      setAgents(
        (data.agents as AgentState[]).map((a) => ({
          ...a,
          status: a.status === "done" || a.status === "error" ? a.status : "done",
        })),
      );
    }
    if (finalConsensus) setConsensus(finalConsensus);
    if (finalAnswer) setAnswer(finalAnswer);
    if (finalSources.length) setSources(finalSources);
    if (finalQuestion && finalAnswer) {
      setTurns((prev) => {
        const id = `${Date.now()}-${finalQuestion}`;
        const withoutDuplicate = prev.filter(
          (turn) => !(turn.question === finalQuestion && turn.answer === finalAnswer),
        );
        return [
          ...withoutDuplicate,
          {
            id,
            question: finalQuestion,
            answer: finalAnswer,
            sources: finalSources,
            consensus: finalConsensus,
          },
        ].slice(-8);
      });
    }
    setStatus("Complete");
  }

  const totalSources = sources.length || agents.reduce((count, agent) => count + agent.sources.length, 0);
  const completeAgents = agents.filter((agent) => agent.status === "done").length;
  const latestTurn = turns[turns.length - 1];
  const suggestionQuestion = lastAsked || latestTurn?.question || "";
  const suggestionSources = sources.length ? sources : latestTurn?.sources || [];
  const suggestionAnswer = answer || latestTurn?.answer || "";
  const suggestedQueries = buildFollowUps(suggestionQuestion, suggestionSources, suggestionAnswer);
  const hasRun = Boolean(lastAsked || running || answer || consensus);
  const visibleTurns = turns.filter(
    (turn) => !(turn.question === lastAsked && turn.answer === answer),
  );
  const showContextPanel = Boolean(visibleTurns.length && hasRun);
  const activeContext = visibleTurns.find((turn) => turn.id === activeContextId) || visibleTurns[visibleTurns.length - 1];
  const askDisabled = !isRunnable();
  const pipelineSteps = [
    {
      label: "Question",
      detail: lastAsked || "Waiting for input",
      state: hasRun ? "done" : "idle",
    },
    {
      label: "Source agents",
      detail: hasRun ? `${completeAgents}/3 complete` : "Hidden until search starts",
      state: running ? "active" : completeAgents ? "done" : "idle",
    },
    {
      label: "Consensus",
      detail: consensus ? `${consensus.agreement_ratio} · ${confidenceLabel}` : "Agreement check",
      state: consensus ? "done" : running ? "active" : "idle",
    },
    {
      label: "Writer",
      detail: answer ? "Cited brief ready" : "Synthesis",
      state: answer ? "done" : running && consensus ? "active" : "idle",
    },
  ];

  return (
    <main className={styles.page}>
      <nav className={styles.topbar} aria-label="Quorum">
        <div className={styles.logoMark} aria-hidden="true">
          Q
        </div>
        <div>
          <p className={styles.product}>Quorum</p>
          <p className={styles.productSub}>Consensus Research</p>
        </div>
      </nav>

      <section className={styles.stage} aria-label="Research workspace">
        <div className={styles.stageHeader}>
          <div>
            <p className={`${styles.kicker} mono`}>NO SINGLE SOURCE OF TRUTH</p>
            <h1 className={styles.brand}>Ask the web. Make it prove itself.</h1>
          </div>
          {hasRun ? <div className={styles.scoreboard} aria-label="Run summary">
            <div>
              <strong>{completeAgents}/3</strong>
              <span>agents</span>
            </div>
            <div>
              <strong>{totalSources}</strong>
              <span>sources</span>
            </div>
            <div>
              <strong>{confidenceLabel || "--"}</strong>
              <span>confidence</span>
            </div>
          </div> : null}
        </div>

        <div className={styles.queryPanel}>
          <form className={styles.ask} onSubmit={onSubmit}>
            <div className={styles.inputModes} aria-label="Research input type">
              {INPUT_MODES.map((item) => (
                <button
                  key={item.id}
                  className={`${styles.inputMode} ${inputMode === item.id ? styles.inputModeActive : ""}`}
                  type="button"
                  onClick={() => setInputMode(item.id)}
                  disabled={running}
                  title={item.hint}
                >
                  {item.label}
                </button>
              ))}
            </div>
            <div className={styles.row}>
              {inputMode === "question" ? (
                <input
                  id="q"
                  className={styles.input}
                  value={question}
                  onChange={(e) => setQuestion(e.target.value)}
                  placeholder="Ask a research question..."
                  disabled={running}
                  aria-label="Research question"
                />
              ) : null}
              {inputMode === "url" ? (
                <input
                  className={styles.input}
                  value={urlInput}
                  onChange={(e) => setUrlInput(e.target.value)}
                  placeholder="Paste a paper, article, arXiv, GitHub, or policy URL..."
                  disabled={running}
                  aria-label="URL to analyze"
                />
              ) : null}
              {inputMode === "pdf" ? (
                <label className={styles.fileInput}>
                  <span>{pdfFile ? pdfFile.name : "Upload one PDF paper..."}</span>
                  <input
                    key={pdfInputKey}
                    type="file"
                    accept="application/pdf,.pdf"
                    disabled={running}
                    onChange={(e) => setPdfFile(e.target.files?.[0] || null)}
                  />
                </label>
              ) : null}
              {inputMode === "sources" ? (
                <textarea
                  className={`${styles.input} ${styles.textarea}`}
                  value={sourceCollection}
                  onChange={(e) => setSourceCollection(e.target.value)}
                  placeholder={"Paste 3-5 source links, one per line..."}
                  disabled={running}
                  aria-label="Source links to compare"
                  rows={3}
                />
              ) : null}
              <button className={styles.cta} type="submit" disabled={askDisabled}>
                {running ? "Searching" : "Ask"}
              </button>
            </div>
            <p className={styles.inputHint}>{INPUT_MODES.find((item) => item.id === inputMode)?.hint}</p>
            <div className={styles.controlsRow}>
              <div className={styles.modeRow} aria-label="Run mode">
                <button
                  className={`${styles.modeButton} ${mode === "fast" ? styles.modeActive : ""}`}
                  type="button"
                  onClick={() => setMode("fast")}
                  disabled={running}
                >
                  Fast
                </button>
                <button
                  className={`${styles.modeButton} ${mode === "deep" ? styles.modeActive : ""}`}
                  type="button"
                  onClick={() => setMode("deep")}
                  disabled={running}
                >
                  Deep
                </button>
              </div>
              <p className={`${styles.status} mono`} aria-live="polite">
                {status}
              </p>
            </div>
          </form>

          <div className={styles.queryChips} aria-label="Suggested questions">
            {suggestedQueries.map((sample) => (
              <button
                key={sample}
                type="button"
                onClick={() => {
                  setInputMode("question");
                  setQuestion(sample);
                }}
                disabled={running}
              >
                {sample}
              </button>
            ))}
          </div>
          {error ? <p className={styles.error}>{error}</p> : null}
        </div>

        {hasRun ? (
          <section className={styles.pipeline} aria-label="Research pipeline">
            {pipelineSteps.map((step, index) => (
              <div key={step.label} className={`${styles.pipelineStep} ${styles[step.state]}`}>
                <span className={`${styles.stepIndex} mono`}>{index + 1}</span>
                <div>
                  <strong>{step.label}</strong>
                  <small>{step.detail}</small>
                </div>
              </div>
            ))}
          </section>
        ) : null}

        {hasRun ? (
          <section className={styles.agents} aria-label="Search agents">
            {agents.map((agent) => (
              <article key={agent.agent_id} className={`${styles.agent} ${styles[agent.status]}`}>
                <div className={styles.agentTop}>
                  <div>
                    <h2>{agent.agent_name}</h2>
                    <p className={styles.role}>{agent.role}</p>
                  </div>
                  <span className={`${styles.badge} mono`}>
                    {agent.status === "idle" && "Queued"}
                    {agent.status === "searching" && "Searching"}
                    {agent.status === "done" && `${agent.sources.length} sources`}
                    {agent.status === "error" && "Error"}
                  </span>
                </div>
                <div className={styles.agentTrack}>
                  <span />
                </div>
                <p className={styles.summary}>{agentStatusText(agent)}</p>
                {agent.sources.length ? (
                  <ul className={styles.agentSources}>
                    {agent.sources.slice(0, 2).map((source) => (
                      <li key={source.url}>{source.title}</li>
                    ))}
                  </ul>
                ) : null}
              </article>
            ))}
          </section>
        ) : null}

        {hasRun ? (
          <div className={`${styles.responseArea} ${showContextPanel ? styles.withContext : ""}`}>
            <div className={styles.currentResponse}>
              {answer ? (
                <AnswerCard title="Answer" answer={answer} consensus={consensus} />
              ) : (
                <section className={styles.pendingAnswer} aria-label="Answer pending">
                  <div className={styles.spinner} aria-hidden="true" />
                  <p>{running ? "Building a cited research brief..." : "Answer will appear here."}</p>
                </section>
              )}
              <SourceCards sources={sources} />
            </div>

            {showContextPanel ? (
              <aside className={styles.thread} aria-label="Previous research context">
                <div className={styles.threadHeader}>
                  <h2>Context</h2>
                  <span className="mono">{visibleTurns.length} prior turn{visibleTurns.length === 1 ? "" : "s"}</span>
                </div>
                {visibleTurns.slice(-3).map((turn) => (
                  <article
                    key={turn.id}
                    className={`${styles.turn} ${activeContext?.id === turn.id ? styles.turnActive : ""}`}
                  >
                    <div className={styles.turnQuestion}>
                      <span className="mono">Earlier</span>
                      <p>{turn.question}</p>
                    </div>
                    <p className={styles.turnSummary}>
                      {answerSections(turn.answer)
                        .find((section) => section.title === "Summary")
                        ?.lines.find((line) => !line.startsWith("Consensus:")) || "Previous answer saved."}
                    </p>
                    <button
                      type="button"
                      onClick={() => continueFromTurn(turn)}
                      disabled={running}
                    >
                      Continue from this
                    </button>
                  </article>
                ))}
                {activeContext ? (
                  <div className={styles.contextOpen}>
                    <div className={styles.threadHeader}>
                      <h2>Opened context</h2>
                      <span className="mono">{activeContext.sources.length} links</span>
                    </div>
                    {answerSections(activeContext.answer)
                      .filter((section) => section.title === "Summary" || section.title === "Key findings")
                      .map((section) => (
                        <section key={section.title} className={styles.contextSection}>
                          <h3>{section.title}</h3>
                          {section.lines.some((line) => line.startsWith("- ")) ? (
                            <ul>
                              {section.lines.slice(0, 4).map((line) => (
                                <li key={line}>{line.replace(/^- /, "")}</li>
                              ))}
                            </ul>
                          ) : (
                            section.lines
                              .filter((line) => !line.startsWith("Consensus:"))
                              .slice(0, 2)
                              .map((line) => <p key={line}>{line}</p>)
                          )}
                        </section>
                      ))}
                    <div className={styles.contextSources}>
                      {activeContext.sources.slice(0, 4).map((source, index) => (
                        <a key={source.url} href={source.url} target="_blank" rel="noreferrer">
                          <span className="mono">[{index + 1}]</span>
                          {compactTitle(source.title)}
                        </a>
                      ))}
                    </div>
                  </div>
                ) : null}
              </aside>
            ) : null}
          </div>
        ) : null}
      </section>

      <footer className={`${styles.footer} mono`}>
        Quorum does not ask one model to sound confident. It asks three live-web agents to prove
        each other right.
      </footer>
    </main>
  );
}
