"use client";

import { FormEvent, useMemo, useState } from "react";
import styles from "./page.module.css";

type Source = { title: string; url: string; snippet?: string };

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

export default function HomePage() {
  const [question, setQuestion] = useState("What are the latest H1B changes?");
  const [agents, setAgents] = useState<AgentState[]>(INITIAL_AGENTS);
  const [status, setStatus] = useState("Ready");
  const [consensus, setConsensus] = useState<Consensus | null>(null);
  const [answer, setAnswer] = useState("");
  const [sources, setSources] = useState<Source[]>([]);
  const [running, setRunning] = useState(false);
  const [error, setError] = useState("");

  const confidenceLabel = useMemo(() => {
    if (!consensus) return null;
    return `${Math.round(consensus.confidence)}%`;
  }, [consensus]);

  function resetUi() {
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

  async function onSubmit(e: FormEvent) {
    e.preventDefault();
    if (!question.trim() || running) return;
    setRunning(true);
    resetUi();

    try {
      const res = await fetch(`${API_URL}/api/ask/stream`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ question: question.trim() }),
      });

      if (!res.ok || !res.body) {
        // Fallback to non-streaming
        const full = await fetch(`${API_URL}/api/ask`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ question: question.trim() }),
        });
        if (!full.ok) {
          const err = await full.json().catch(() => ({}));
          throw new Error(err.detail || `Request failed (${full.status})`);
        }
        const data = await full.json();
        applyFinal(data);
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
        const chunks = buffer.split("\n\n");
        buffer = chunks.pop() || "";

        for (const chunk of chunks) {
          const lines = chunk.split("\n");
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
      applyFinal(data);
    }
    if (type === "error") {
      setError(String(payload.message || data.error || "error"));
    }
  }

  function applyFinal(data: Record<string, unknown>) {
    if (Array.isArray(data.agents)) {
      setAgents(
        (data.agents as AgentState[]).map((a) => ({
          ...a,
          status: a.status === "done" || a.status === "error" ? a.status : "done",
        })),
      );
    }
    if (data.consensus) setConsensus(data.consensus as Consensus);
    if (typeof data.answer === "string") setAnswer(data.answer);
    if (Array.isArray(data.sources)) setSources(data.sources as Source[]);
    setStatus("Complete");
  }

  return (
    <main className={styles.page}>
      <header className={styles.hero}>
        <p className={`${styles.kicker} mono`}>HackwithSeattle 2.0 · DuckDuckGo × RocketRide</p>
        <h1 className={`${styles.brand} display`}>Quorum</h1>
        <p className={styles.tagline}>
          Three independent agents search the live web. They must agree before you get an answer.
        </p>
      </header>

      <form className={styles.ask} onSubmit={onSubmit}>
        <label className={styles.label} htmlFor="q">
          Research question
        </label>
        <div className={styles.row}>
          <input
            id="q"
            className={styles.input}
            value={question}
            onChange={(e) => setQuestion(e.target.value)}
            placeholder="What are the latest H1B changes?"
            disabled={running}
          />
          <button className={styles.cta} type="submit" disabled={running || !question.trim()}>
            {running ? "Running…" : "Ask"}
          </button>
        </div>
      </form>

      <p className={`${styles.status} mono`} aria-live="polite">
        {status}
      </p>
      {error ? <p className={styles.error}>{error}</p> : null}

      <section className={styles.agents} aria-label="Search agents">
        {agents.map((agent) => (
          <article key={agent.agent_id} className={styles.agent}>
            <div className={styles.agentTop}>
              <h2>{agent.agent_name}</h2>
              <span className={`${styles.badge} mono ${styles[agent.status]}`}>
                {agent.status === "idle" && "Idle"}
                {agent.status === "searching" && "Searching…"}
                {agent.status === "done" && `✓ ${agent.sources.length} sources`}
                {agent.status === "error" && "Error"}
              </span>
            </div>
            <p className={styles.role}>{agent.role}</p>
            {agent.summary ? <p className={styles.summary}>{agent.summary}</p> : null}
            {agent.error ? <p className={styles.error}>{agent.error}</p> : null}
          </article>
        ))}
      </section>

      {consensus ? (
        <section className={styles.consensus} aria-label="Consensus">
          <div>
            <h2 className="display">Consensus</h2>
            <p className={`${styles.ratio} mono`}>
              {consensus.agreement_ratio} {consensus.agree ? "agree" : "split"}
            </p>
          </div>
          <div>
            <h3 className={styles.smallLabel}>Confidence</h3>
            <p className={`${styles.confidence} mono`}>{confidenceLabel}</p>
          </div>
          {consensus.rationale ? <p className={styles.rationale}>{consensus.rationale}</p> : null}
          {consensus.conflicts?.length ? (
            <div className={styles.conflicts}>
              <h3 className={styles.smallLabel}>Conflicts</h3>
              <ul>
                {consensus.conflicts.map((c) => (
                  <li key={c}>{c}</li>
                ))}
              </ul>
            </div>
          ) : null}
        </section>
      ) : null}

      {answer ? (
        <section className={styles.answer} aria-label="Final answer">
          <h2 className="display">Answer</h2>
          <pre className={styles.answerBody}>{answer}</pre>
          {sources.length ? (
            <div className={styles.sources}>
              <h3 className={styles.smallLabel}>Sources</h3>
              <ol>
                {sources.map((s) => (
                  <li key={s.url}>
                    <a href={s.url} target="_blank" rel="noreferrer">
                      {s.title || s.url}
                    </a>
                  </li>
                ))}
              </ol>
            </div>
          ) : null}
        </section>
      ) : null}

      <footer className={`${styles.footer} mono`}>
        Grounded by DuckDuckGo · Orchestrated for RocketRide Cloud
      </footer>
    </main>
  );
}
