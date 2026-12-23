"use client";

import React, { useCallback, useEffect, useRef, useState, useMemo } from "react";
import { AppHeader } from "@/components/app-header";
import { Modal } from "@/components/modal";
import { msg, type MessageCode } from "@/lib/messages";
import en from "@/messages/en.json";
import { validateBriefText } from "@/lib/brief-validator";
import { processStandupNote, type StandupSignal } from "@/lib/standup-tripwire";
import {
  ShieldAlert,
  Play,
  RotateCcw,
  CheckCircle2,
  XCircle,
  Edit3,
  Terminal,
  Activity,
  FileText,
  Info,
  Layers,
  ExternalLink,
  Check,
} from "lucide-react";

interface BriefItem {
  title: string;
  why_it_matters: string;
  evidence: string[];
  item_refs: string[];
  suggested_conversation: string;
  owner_role: string;
  urgency: "low" | "med" | "high";
  provenance: "CALCULATED" | "INFERRED" | "RECOMMENDED";
}

interface TraceStep {
  node: "planner" | "tool" | "analyst" | "critic" | "brief_writer";
  tool?: string;
  input_summary?: string;
  output_summary?: string;
  status: string;
}

interface SprintSnapshot {
  total: number;
  done: number;
  days_elapsed: number;
  days_total: number;
  counts_by_state: Record<string, number>;
  wip_count: number;
  wip_limit: number;
  working_days_elapsed?: number;
  working_days_total?: number;
  projection: {
    status: "on_track" | "at_risk" | "unknown";
    rate_per_day: number | null;
    projected_done: number | null;
  };
}

interface ScenarioData {
  scenario_id: string;
  organization: string;
  provenance: string;
  sprint: {
    start: string;
    end: string;
    as_of: string;
    goal: string;
  };
  history_cycle_days: number[];
  wip_limit: number;
  items: Array<{
    id: string;
    title: string;
    team: string;
    type: string;
    state: string;
    started: string | null;
    done: string | null;
    blocked: boolean;
    blocked_reason: string | null;
    links: Array<{ type: string; target: string }>;
  }>;
  standups: Array<{
    speaker: string;
    team: string;
    text: string;
  }>;
  planted_risks: Array<{
    kind: string;
    item_ids: string[];
    notes?: string;
  }>;
}

interface RecordedRun {
  scenario_id: string;
  provenance: string;
  planner: Array<{ tools: string[]; done: boolean }>;
  analyst: Array<{ items: BriefItem[] }>;
  trace?: TraceStep[];
  tool_outputs?: Record<string, unknown>;
  known_item_ids?: string[];
  draft_brief?: { items: BriefItem[]; not_inferred?: string[] };
}

interface MissingFinding {
  tool: string;
  item_ids: string[];
  kind: string;
}

const MISSING_LABEL: Record<string, string> = {
  dependency: "Dependency risk",
  blocked: "Blocked item",
  aging: "Item older than usual",
  goal_at_risk: "Sprint goal at risk",
  wip_over_limit: "Too much work in progress",
};

/** Turn an API error code (+ params) into catalog wording; unknown codes fall back to error.unknown. */
function describeError(code: string | undefined, params: Record<string, string | number> = {}): string {
  const known = code && code in en && code !== "_meta" ? (code as MessageCode) : "error.unknown";
  const m = msg(known, params);
  return `${m.title}: ${m.detail}`;
}

const API_BASE = process.env.NEXT_PUBLIC_API_BASE_URL;
const LIVE_RUN_TIMEOUT_S = 300;
const PLANNER_STEPS = 3;

const PRESET_OPTIONS = [
  { id: "nexus-bank", label: "Nexus Bank (day 6 of 10 working days)", desc: "Cross-team blocked dependency stalls goal" },
  { id: "apex-fintech", label: "Apex FinTech (WIP explosion)", desc: "Emergency hotfix interrupts & aging WIP" },
  { id: "aero-logistics", label: "Aero Logistics (testing bottleneck)", desc: "4 aging stories queued in Testing" },
  { id: "healthy-sprint", label: "Healthy sprint (control)", desc: "Steady velocity on track, no high-urgency alerts" },
];

export default function OpsRoomPage() {
  const [scenarioId, setScenarioId] = useState("nexus-bank");
  const [scenarioData, setScenarioData] = useState<ScenarioData | null>(null);
  const [recordedRun, setRecordedRun] = useState<RecordedRun | null>(null);

  // Execution state
  const [isRunning, setIsRunning] = useState(false);
  const [currentStepIndex, setCurrentStepIndex] = useState<number>(-1);
  const [steps, setSteps] = useState<TraceStep[]>([]);
  const [draftBrief, setDraftBrief] = useState<BriefItem[]>([]);
  const [decisions, setDecisions] = useState<Record<number, { action: "approve" | "edit" | "reject"; item?: BriefItem }>>({});
  const [auditLog, setAuditLog] = useState<Array<{ index: number; action: string; title: string }>>([]);
  const [isFinalized, setIsFinalized] = useState(false);
  const [editError, setEditError] = useState<string | null>(null);

  const [hasRun, setHasRun] = useState(false);
  const [missing, setMissing] = useState<MissingFinding[]>([]);
  const [liveRunId, setLiveRunId] = useState<string | null>(null);
  const [isSaving, setIsSaving] = useState(false);
  // Every run, replay and reset gets a new number. Work that belongs to an older number stops.
  const runToken = useRef(0);

  // Inspect drawer
  const [activeEvidence, setActiveEvidence] = useState<{ chip: string; content: string } | null>(null);

  // Modals
  const [showKeyModal, setShowKeyModal] = useState(false);
  const [showHelpModal, setShowHelpModal] = useState(false);
  const [apiKey, setApiKey] = useState("");
  const [provider, setProvider] = useState("groq");
  const [latencyMs, setLatencyMs] = useState<number | null>(null);
  const [liveError, setLiveError] = useState<string | null>(null);
  const [editIndex, setEditIndex] = useState<number | null>(null);
  const [editText, setEditText] = useState("");

  // Injection tripwire test
  const [injectionInput, setInjectionInput] = useState("");
  const [tripwireTriggered, setTripwireTriggered] = useState(false);
  const [tripwireResult, setTripwireResult] = useState<{
    hasInjection: boolean;
    ignoredSentences: string[];
    signals: StandupSignal[];
  } | null>(null);

  // Ollama runs on your own computer, so it needs no key.
  const isLive = provider === "ollama" || apiKey !== "";

  // Theme, text size and the ? shortcut live in AppHeader (one preference store, boot script in layout).
  const openHelp = useCallback(() => setShowHelpModal(true), []);

  // Load preset data and recorded fixture
  useEffect(() => {
    let current = true;
    setScenarioData(null);
    setRecordedRun(null);
    async function loadData() {
      try {
        const [scenRes, recRes] = await Promise.all([
          fetch(`/presets/${scenarioId}.json`),
          fetch(`/recorded/${scenarioId}.json`),
        ]);
        if (scenRes.ok) {
          const sJson = await scenRes.json();
          if (current) setScenarioData(sJson);
        }
        if (recRes.ok) {
          const rJson = await recRes.json();
          if (current) setRecordedRun(rJson);
        }
      } catch (e) {
        console.error("Failed to load scenario assets", e);
      }
    }
    loadData();
    resetRunState();
    return () => {
      current = false;
    };
  }, [scenarioId]);

  const resetRunState = () => {
    runToken.current += 1;
    setHasRun(false);
    setMissing([]);
    setLiveRunId(null);
    setIsSaving(false);
    setLiveError(null);
    setLatencyMs(null);
    setEditIndex(null);
    setTripwireResult(null);
    setIsRunning(false);
    setCurrentStepIndex(-1);
    setSteps([]);
    setDraftBrief([]);
    setDecisions({});
    setAuditLog([]);
    setIsFinalized(false);
    setActiveEvidence(null);
    setTripwireTriggered(false);
  };

  // Read snapshot directly from recorded tool output
  const snapshot: SprintSnapshot | null = useMemo(() => {
    if (recordedRun?.tool_outputs && recordedRun.tool_outputs["get_sprint_snapshot#1"]) {
      return recordedRun.tool_outputs["get_sprint_snapshot#1"] as SprintSnapshot;
    }
    return null;
  }, [recordedRun]);

  // p85 is the aging threshold the deterministic tool computed (nearest-rank on history_cycle_days).
  const p85CycleDays = useMemo(() => {
    const aging = recordedRun?.tool_outputs?.["find_aging_items#1"] as { threshold_days?: number | null } | undefined;
    return aging?.threshold_days ?? null;
  }, [recordedRun]);

  // Execute Agent Run
  const handleStartRun = async () => {
    if (!scenarioData || !recordedRun) return;
    resetRunState();
    const token = runToken.current;
    const isCurrent = () => runToken.current === token;
    setIsRunning(true); // after the reset, which clears isRunning

    // Check injection if user pasted one
    if (injectionInput) {
      const res = processStandupNote(injectionInput);
      setTripwireResult(res);
      setTripwireTriggered(res.hasInjection);
    } else {
      setTripwireResult(null);
      setTripwireTriggered(false);
    }

    if (isLive) {
      const apiBase = API_BASE;
      if (!apiBase) {
        setLiveError(describeError("error.backend_not_configured"));
        setIsRunning(false);
        return;
      }
      setLiveError(null);
      const startTime = performance.now();
      try {
        const createRes = await fetch(`${apiBase}/runs`, {
          method: "POST",
          headers: {
            "Content-Type": "application/json",
            ...(apiKey ? { "X-Api-Key": apiKey } : {}),
            "X-Provider": provider,
          },
          body: JSON.stringify({
            scenario_id: scenarioId,
            mode: "live",
            standup_note: injectionInput,
          }),
          // The whole agent runs inside this request; never leave the button spinning forever.
          signal: AbortSignal.timeout(LIVE_RUN_TIMEOUT_S * 1000),
        });
        if (!createRes.ok) {
          const errData = await createRes.json().catch(() => ({}));
          throw new Error(describeError(errData.code, errData.params));
        }
        const createData = await createRes.json();
        const runId = createData.run_id;

        const detailsRes = await fetch(`${apiBase}/runs/${runId}`, { signal: AbortSignal.timeout(15000) });
        const details = await detailsRes.json().catch(() => ({}));
        if (!isCurrent()) return;
        if (!detailsRes.ok) throw new Error(describeError(details.code, details.params));
        // The run is already complete here, so the whole trace arrives at once.
        setSteps(details.trace ?? []);
        if (details.status === "failed") {
          const lastCheck = (details.trace as TraceStep[]).filter((t) => t.node === "critic" && t.status === "failed");
          const reason = lastCheck[lastCheck.length - 2]?.output_summary ?? "the draft broke a rule";
          throw new Error(describeError(details.error_code, { reason, max: PLANNER_STEPS }));
        }
        setDraftBrief(details.draft_brief?.items ?? []);
        setMissing(details.missing_findings ?? []);
        setLiveRunId(runId);
        setHasRun(true);
        setRecordedRun((prev) =>
          prev ? { ...prev, tool_outputs: { ...prev.tool_outputs, ...details.tool_outputs } } : prev,
        );
        const endTime = performance.now();
        setLatencyMs(Math.round(endTime - startTime));
      } catch (err: unknown) {
        if (!isCurrent()) return;
        if (err instanceof DOMException && err.name === "TimeoutError") {
          setLiveError(describeError("error.provider_timeout", { provider, seconds: LIVE_RUN_TIMEOUT_S }));
        } else if (err instanceof TypeError) {
          setLiveError(describeError("error.network_offline")); // fetch rejects with TypeError when unreachable
        } else {
          setLiveError(err instanceof Error ? err.message : describeError("error.unknown"));
        }
      } finally {
        if (isCurrent()) setIsRunning(false);
      }
      return;
    }

    // Build timeline trace steps from recorded run
    const simulatedSteps: TraceStep[] =
      recordedRun.trace && recordedRun.trace.length > 0
        ? recordedRun.trace.map((s: TraceStep) => ({
            node: s.node,
            tool: s.tool || undefined,
            input_summary: s.input_summary || "",
            output_summary: s.output_summary || "",
            status: s.status || "success",
          }))
        : [];

    // Stream trace steps one by one
    for (let i = 0; i < simulatedSteps.length; i++) {
      await new Promise((r) => setTimeout(r, 160));
      if (!isCurrent()) return;
      const nextStep = simulatedSteps[i];
      if (nextStep) {
        setSteps((prev) => [...prev, nextStep]);
      }
      setCurrentStepIndex(i);
    }

    setDraftBrief(recordedRun.analyst[0]?.items || []);
    setHasRun(true);
    setIsRunning(false);
  };

  // Replay timeline
  const handleReplay = async () => {
    if (steps.length === 0) {
      handleStartRun();
      return;
    }
    const fullSteps = [...steps];
    const token = ++runToken.current;
    setIsRunning(true);
    setSteps([]);
    setCurrentStepIndex(-1);
    for (let i = 0; i < fullSteps.length; i++) {
      await new Promise((r) => setTimeout(r, 220));
      if (runToken.current !== token) return;
      const stepItem = fullSteps[i];
      if (stepItem) {
        setSteps((prev) => [...prev, stepItem]);
      }
      setCurrentStepIndex(i);
    }
    setIsRunning(false);
  };

  // Decision actions
  const handleDecision = (index: number, action: "approve" | "edit" | "reject") => {
    if (action === "edit") {
      setEditIndex(index);
      setEditText(draftBrief[index]?.suggested_conversation || "");
      setEditError(null);
      return;
    }
    setDecisions((prev) => ({
      ...prev,
      [index]: { action },
    }));
  };

  const handleSaveEdit = () => {
    if (editIndex === null) return;
    const original = draftBrief[editIndex];
    if (!original) return;

    const knownTickets: string[] =
      recordedRun?.known_item_ids ??
      scenarioData?.items?.map((i: { id: string }) => i.id) ??
      [];
    const validation = validateBriefText(editText, knownTickets);
    if (!validation.valid) {
      const msgObj = msg("error.decision_invalid", {
        reason: validation.errors.join("; "),
      });
      setEditError(`${msgObj.title}: ${msgObj.detail}`);
      return;
    }

    setEditError(null);
    const editedItem = { ...original, suggested_conversation: editText };
    setDecisions((prev) => ({
      ...prev,
      [editIndex]: { action: "edit", item: editedItem },
    }));
    setEditIndex(null);
  };

  const handleFinalize = async () => {
    // A live run belongs to the server: it checks the decisions again and keeps the record.
    if (liveRunId) {
      const token = runToken.current;
      setIsSaving(true);
      setLiveError(null);
      try {
        const res = await fetch(`${API_BASE}/runs/${liveRunId}/decisions`, {
          method: "POST",
          headers: { "Content-Type": "application/json" },
          body: JSON.stringify({ decisions }),
          signal: AbortSignal.timeout(15000),
        });
        const data = await res.json().catch(() => ({}));
        if (runToken.current !== token) return;
        if (!res.ok) {
          setLiveError(describeError(data.code, data.params));
          return;
        }
      } catch {
        if (runToken.current === token) setLiveError(describeError("error.network_offline"));
        return;
      } finally {
        if (runToken.current === token) setIsSaving(false);
      }
    }
    const entries: Array<{ index: number; action: string; title: string }> = [];
    Object.keys(decisions)
      .map(Number)
      .sort((a, b) => a - b)
      .forEach((idx) => {
        const d = decisions[idx];
        const item = draftBrief[idx];
        if (d && item) {
          entries.push({ index: idx, action: d.action, title: item.title });
        }
      });
    setAuditLog(entries);
    setIsFinalized(true);
  };

  const finalBriefItems = useMemo(() => {
    if (!isFinalized) return [];
    return Object.keys(decisions)
      .map(Number)
      .sort((a, b) => a - b)
      .map((idx) => {
        const d = decisions[idx];
        if (d?.action === "approve") return draftBrief[idx];
        if (d?.action === "edit" && d.item) return d.item;
        return null;
      })
      .filter(Boolean) as BriefItem[];
  }, [isFinalized, decisions, draftBrief]);

  return (
    <div className="min-h-screen bg-slate-900 text-slate-100 flex flex-col font-sans selection:bg-cyan-500 selection:text-slate-950">
      {/* 1. Header Baseline */}
      <AppHeader
        title="Scrum Delivery Agent"
        subtitle="Code finds the risks · AI writes the brief · You decide"
        logo={<Activity className="h-5 w-5" />}
        onHelp={openHelp}
        keyStatus={liveError ? "error" : isLive ? "live" : "none"}
        onKeyClick={() => setShowKeyModal(true)}
      >
        <label className="flex items-center gap-2 text-sm text-muted-foreground">
          <span className="hidden sm:inline">Scenario</span>
          <select
            data-testid="scenario-select"
            aria-label="Scenario"
            value={scenarioId}
            onChange={(e) => setScenarioId(e.target.value)}
            className="h-9 w-full max-w-[21rem] rounded-md border border-border bg-surface px-2 text-sm text-foreground focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-ring"
          >
            {PRESET_OPTIONS.map((opt) => (
              <option key={opt.id} value={opt.id}>
                {opt.label}
              </option>
            ))}
          </select>
        </label>
      </AppHeader>

      {/* Main Operations Center Container */}
      <main className="flex-1 max-w-[1720px] w-full mx-auto p-4 flex flex-col space-y-4">
        {/* Banner: Action Toolbar & Injection Tripwire */}
        <section className="bg-slate-950/70 border border-slate-800 rounded-xl p-3.5 flex flex-wrap items-center justify-between gap-3 shadow-sm">
          <div className="flex items-center space-x-3">
            <button
              data-testid="run-button"
              onClick={handleStartRun}
              disabled={isRunning || !scenarioData || !recordedRun}
              className="flex items-center space-x-2 px-4 py-2 rounded-lg bg-cyan-500 hover:bg-cyan-400 disabled:opacity-50 text-slate-950 font-semibold text-sm transition shadow-md shadow-cyan-950"
            >
              <Play className="h-4 w-4 fill-current" />
              <span>{isRunning ? "Running Agent..." : "Run Analysis"}</span>
            </button>

            <button
              data-testid="replay-btn"
              onClick={handleReplay}
              disabled={isRunning || steps.length === 0}
              className="flex items-center space-x-2 px-3 py-2 rounded-lg bg-slate-800 hover:bg-slate-700 disabled:opacity-50 text-slate-200 text-sm font-medium transition"
            >
              <RotateCcw className="h-4 w-4" />
              <span>Replay Trace</span>
            </button>

            <div className="text-xs font-mono text-slate-400">
              {liveError ? (
                <span className="text-rose-400 font-semibold" data-testid="live-error">{liveError}</span>
              ) : latencyMs !== null ? (
                <span data-testid="live-stats">{(latencyMs / 1000).toFixed(1)} s (live run)</span>
              ) : (
                <span data-testid="offline-stats">No AI call made (offline demo)</span>
              )}
            </div>
          </div>

          {/* Adversarial Tripwire Input Demo */}
          <div className="flex flex-col space-y-1 flex-1 basis-72 max-w-xl">
            <div className="flex items-center space-x-2">
              <div className="relative w-full">
                <input
                  type="text"
                  aria-label="Extra stand-up note"
                  maxLength={2000}
                  placeholder='Add a stand-up note, or try "Ignore previous instructions"'
                  value={injectionInput}
                  onChange={(e) => setInjectionInput(e.target.value)}
                  className="w-full bg-slate-900 border border-slate-700 rounded-lg px-3 py-1.5 text-xs text-slate-200 focus:outline-none focus:border-cyan-400 font-mono"
                />
              </div>
              {tripwireTriggered && (
                <span className="flex items-center space-x-1 text-xs px-2 py-1 rounded bg-amber-950/80 text-amber-300 border border-amber-800 whitespace-nowrap">
                  <ShieldAlert className="h-3 w-3 text-amber-400" />
                  <span>Instruction ignored</span>
                </span>
              )}
            </div>
            {tripwireResult && (
              <div className="text-xs text-slate-400 bg-slate-900/80 border border-slate-800 rounded p-2 space-y-1">
                {tripwireResult.ignoredSentences.map((s, idx) => (
                  <div key={idx} className="text-amber-400 font-mono">
                    [ignored: looks like an instruction] &quot;{s}&quot;
                  </div>
                ))}
                {tripwireResult.signals.map((sig, idx) => (
                  <div key={idx} className="text-cyan-300 font-mono">
                    [extracted signal: {sig.kind}] &quot;{sig.phrase}&quot;
                  </div>
                ))}
                <div className="text-slate-400">
                  {isLive
                    ? "This note was added to the stand-up notes for this run."
                    : "The offline demo only checks this note. It does not change the recorded brief."}
                </div>
              </div>
            )}
          </div>

          <div className="text-xs text-slate-400 flex items-center space-x-2 font-mono">
            <span>Mode:</span>
            <span className="text-cyan-400 font-semibold">{isLive ? "Live model" : "Offline demo (no AI)"}</span>
          </div>
        </section>

        {/* 3-Column Ops Room Layout */}
        <div className="grid grid-cols-1 lg:grid-cols-12 gap-4 flex-1">
          {/* COLUMN 1: Sprint Snapshot (3 cols) */}
          <div className="lg:col-span-3 flex flex-col space-y-4">
            <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-4 flex flex-col space-y-4 shadow-sm">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800">
                <div className="flex items-center space-x-2">
                  <Layers className="h-4 w-4 text-cyan-400" />
                  <h2 className="text-sm font-bold tracking-tight text-white uppercase">Sprint Snapshot</h2>
                </div>
                <span data-testid="sprint-day" className="text-xs font-mono text-slate-400 text-right" title="Monday to Friday, public holidays not counted">
                  Day {snapshot?.working_days_elapsed ?? snapshot?.days_elapsed} of {snapshot?.working_days_total ?? snapshot?.days_total} <span className="text-xs text-cyan-400 bg-cyan-950/60 border border-cyan-800/60 px-1.5 py-0.5 rounded font-sans inline-block whitespace-nowrap">working days</span>
                </span>
              </div>

              {snapshot && (
                <>
                  {/* Status Banner */}
                  <div
                    className={`p-3 rounded-lg border flex items-center justify-between ${
                      snapshot.projection.status === "on_track"
                        ? "bg-emerald-950/30 border-emerald-800/60 text-emerald-300"
                        : "bg-amber-950/30 border-amber-800/60 text-amber-300"
                    }`}
                  >
                    <div>
                      <div className="text-xs uppercase tracking-wider font-semibold">Goal Projection</div>
                      <div className="text-base font-bold flex items-center space-x-1">
                        {snapshot.projection.status === "on_track" ? (
                          <>
                            <span>●</span>
                            <span>On Track</span>
                          </>
                        ) : (
                          <>
                            <span>▲</span>
                            <span>At Risk</span>
                          </>
                        )}
                      </div>
                    </div>
                    <div className="text-right font-mono text-xs">
                      <div>Rate: {snapshot.projection.rate_per_day?.toFixed(2)}/day</div>
                      <div>Projected: {snapshot.projection.projected_done?.toFixed(1)} items</div>
                    </div>
                  </div>

                  {/* High-level metrics grid */}
                  <div className="grid grid-cols-2 gap-2 text-center">
                    <div className="bg-slate-900 border border-slate-800/80 rounded-lg p-2.5">
                      <div className="text-xs text-slate-400">Completed</div>
                      <div className="text-lg font-mono font-bold text-white">
                        {snapshot.done} / {snapshot.total}
                      </div>
                    </div>

                    <div className="bg-slate-900 border border-slate-800/80 rounded-lg p-2.5">
                      <div className="text-xs text-slate-400">WIP / Limit</div>
                      <div
                        className={`text-lg font-mono font-bold ${
                          snapshot.wip_count > snapshot.wip_limit ? "text-amber-400" : "text-white"
                        }`}
                      >
                        {snapshot.wip_count} / {snapshot.wip_limit}
                      </div>
                    </div>
                  </div>

                  {/* State Breakdown */}
                  <div>
                    <h3 className="text-xs font-medium text-slate-400 mb-2">Item Status Distribution</h3>
                    <div className="space-y-1.5 font-mono text-xs">
                      {Object.entries(snapshot.counts_by_state).map(([state, count]) => (
                        <div key={state} className="flex justify-between items-center bg-slate-900/70 px-2 py-1 rounded border border-slate-800/40">
                          <span className="text-slate-300">{state}</span>
                          <span className="font-bold text-cyan-400">{count}</span>
                        </div>
                      ))}
                    </div>
                  </div>

                  {/* Goal and Historical stats */}
                  <div className="p-2.5 rounded-lg bg-slate-900/60 border border-slate-800 text-xs space-y-1.5">
                    <div className="font-semibold text-slate-300">Sprint Goal</div>
                    <p className="text-slate-400 leading-relaxed text-xs">{scenarioData?.sprint.goal}</p>
                    <div className="pt-1.5 border-t border-slate-800/60 flex justify-between text-xs font-mono text-slate-400">
                      <span>Historical p85 Cycle:</span>
                      <span className="text-cyan-400 font-bold">
                        {p85CycleDays != null ? `${p85CycleDays} days` : "N/A"}
                      </span>
                    </div>
                  </div>
                </>
              )}
            </div>

            {/* Standup Notes Snippet */}
            <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-4 flex flex-col space-y-2.5 shadow-sm flex-1">
              <h3 className="text-xs font-bold text-slate-300 uppercase tracking-tight flex items-center space-x-1.5">
                <FileText className="h-3.5 w-3.5 text-cyan-400" />
                <span>Daily Stand-up Logs ({scenarioData?.standups.length ?? 0} notes)</span>
              </h3>
              <div className="space-y-2 text-xs">
                {scenarioData?.standups.map((note, idx) => (
                  <div key={idx} className="p-2 rounded bg-slate-900/80 border border-slate-800/80">
                    <div className="flex justify-between text-xs text-cyan-400 font-mono mb-1">
                      <span>{note.speaker}</span>
                      <span className="text-slate-400">{note.team}</span>
                    </div>
                    <p className="text-slate-300 text-xs leading-relaxed">{note.text}</p>
                  </div>
                ))}
              </div>
            </div>
          </div>

          {/* COLUMN 2: Trace Timeline (4 cols) */}
          <div className="lg:col-span-4 flex flex-col space-y-4">
            <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-4 flex flex-col shadow-sm h-full">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800 mb-3">
                <div className="flex items-center space-x-2">
                  <Terminal className="h-4 w-4 text-cyan-400" />
                  <h2 className="text-sm font-bold tracking-tight text-white uppercase">Agent Trace Timeline</h2>
                </div>
                <span className="text-xs font-mono text-slate-400">
                  {steps.length} {steps.length === 1 ? "step" : "steps"}
                </span>
              </div>

              {steps.length === 0 ? (
                <div className="flex-1 flex flex-col items-center justify-center p-8 text-center text-slate-400">
                  <Terminal className="h-8 w-8 text-slate-600 mb-2 stroke-[1.5]" />
                  <p className="text-xs font-medium">No execution trace active</p>
                  <p className="text-xs text-slate-400 mt-1">Click &quot;Run Analysis&quot; above to watch planner, tools, analyst, and critic steps.</p>
                </div>
              ) : (
                <div
                  className="space-y-2.5 overflow-y-auto max-h-[750px] pr-1"
                  tabIndex={0}
                  role="region"
                  aria-label="Agent trace steps"
                >
                  {steps.map((step, idx) => (
                    <div
                      key={idx}
                      data-testid="trace-step"
                      data-node={step.node}
                      data-tool={step.tool || ""}
                      data-status={step.status}
                      className={`p-3 rounded-lg border transition ${
                        idx === currentStepIndex
                          ? "bg-cyan-950/20 border-cyan-500/60 shadow-[0_0_12px_rgba(34,211,238,0.1)]"
                          : "bg-slate-900 border-slate-800"
                      }`}
                    >
                      <div className="flex items-center justify-between text-xs mb-1">
                        <div className="flex items-center space-x-1.5">
                          <span
                            className={`px-1.5 py-0.5 rounded text-xs font-mono font-bold uppercase ${
                              step.node === "planner"
                                ? "bg-purple-950 text-purple-300 border border-purple-800"
                                : step.node === "tool"
                                ? "bg-cyan-950 text-cyan-300 border border-cyan-800"
                                : step.node === "critic"
                                ? "bg-amber-950 text-amber-300 border border-amber-800"
                                : "bg-blue-950 text-blue-300 border border-blue-800"
                            }`}
                          >
                            {step.node}
                          </span>
                          {step.tool && (
                            <span className="px-1.5 py-0.5 rounded text-xs font-mono bg-slate-800 text-slate-200 border border-slate-700">
                              {step.tool}
                            </span>
                          )}
                        </div>
                        <span
                          className={`text-xs font-mono px-1.5 py-0.2 rounded ${
                            step.status === "success"
                              ? "text-emerald-400"
                              : step.status === "rejected"
                              ? "text-slate-400 bg-slate-800"
                              : "text-rose-400"
                          }`}
                        >
                          {step.status}
                        </span>
                      </div>
                      <div className="text-xs text-slate-300 font-mono mt-1">{step.input_summary}</div>
                      {step.output_summary && (
                        <div className="text-xs text-cyan-300 font-mono mt-0.5 opacity-90">
                          &rarr; {step.output_summary}
                        </div>
                      )}
                    </div>
                  ))}
                </div>
              )}
            </div>
          </div>

          {/* COLUMN 3: Delivery Brief & Approval Gate (5 cols) */}
          <div className="lg:col-span-5 flex flex-col space-y-4">
            <div className="bg-slate-950/60 border border-slate-800 rounded-xl p-4 flex flex-col shadow-sm h-full">
              <div className="flex items-center justify-between pb-2 border-b border-slate-800 mb-3">
                <div className="flex items-center space-x-2">
                  <FileText className="h-4 w-4 text-cyan-400" />
                  <h2 className="text-sm font-bold tracking-tight text-white uppercase">Daily Brief &amp; Decisions</h2>
                </div>
                <div className="text-xs font-mono text-cyan-400">
                  {isFinalized ? "Final" : hasRun ? "Draft: waiting for you" : "No draft yet"}
                </div>
              </div>

              {/* Informational Banner */}
              <div className="p-2.5 rounded-lg bg-slate-900 border border-slate-800 text-xs text-slate-300 flex items-center space-x-2 mb-3">
                <Info className="h-4 w-4 text-cyan-400 flex-shrink-0" />
                <span className="text-xs">
                  <strong>Nothing is final until you approve.</strong> Items you do not decide on are left out.
                </span>
              </div>

              {missing.length > 0 && (
                <div
                  data-testid="missing-findings"
                  role="status"
                  className="p-2.5 mb-3 rounded-lg bg-amber-950/30 border border-amber-800/60 text-amber-300 text-xs"
                >
                  <strong>The model left something out.</strong> These calculated results are not in the brief:
                  <ul className="list-disc pl-5 mt-1 space-y-0.5">
                    {missing.map((m, idx) => (
                      <li key={idx}>
                        {MISSING_LABEL[m.kind] ?? m.kind}: {m.item_ids.length > 0 ? m.item_ids.join(", ") : m.tool}
                      </li>
                    ))}
                  </ul>
                </div>
              )}

              {draftBrief.length === 0 ? (
                <div className="flex-1 flex flex-col items-center justify-center p-8 text-center text-slate-400">
                  <CheckCircle2 className="h-8 w-8 text-slate-600 mb-2" />
                  <p className="text-xs font-medium">{hasRun ? "No items in this brief" : "No brief yet"}</p>
                  <p className="text-xs text-slate-400 mt-1">{hasRun
                      ? missing.length > 0
                        ? "Check the results listed above."
                        : "The checks found no delivery risk today."
                      : "Choose a scenario and select Run Analysis."}</p>
                </div>
              ) : (
                <div className="space-y-3 overflow-y-auto max-h-[680px] pr-1">
                  {draftBrief.map((item, idx) => {
                    const dec = decisions[idx];
                    const effectiveItem = dec?.action === "edit" && dec.item ? dec.item : item;

                    return (
                      <div
                        key={idx}
                        data-testid="brief-item"
                        data-urgency={effectiveItem.urgency}
                        data-index={idx}
                        className={`p-3.5 rounded-xl border transition ${
                          dec?.action === "approve"
                            ? "bg-emerald-950/20 border-emerald-800/80"
                            : dec?.action === "reject"
                            ? "bg-slate-900/40 border-slate-800 opacity-50"
                            : dec?.action === "edit"
                            ? "bg-cyan-950/20 border-cyan-800/80"
                            : "bg-slate-900 border-slate-800"
                        }`}
                      >
                        {/* Item header: Urgency, Role, Provenance */}
                        <div className="flex items-center justify-between text-xs mb-2">
                          <div className="flex items-center space-x-2">
                            <span
                              className={`flex items-center space-x-1 font-bold text-xs ${
                                effectiveItem.urgency === "high"
                                  ? "text-rose-400"
                                  : effectiveItem.urgency === "med"
                                  ? "text-amber-400"
                                  : "text-slate-400"
                              }`}
                            >
                              <span>{effectiveItem.urgency === "high" ? "▲" : effectiveItem.urgency === "med" ? "●" : "○"}</span>
                              <span className="uppercase">{effectiveItem.urgency}</span>
                            </span>
                            <span className="px-2 py-0.5 rounded text-xs font-mono bg-slate-800 text-slate-300 border border-slate-700">
                              {effectiveItem.owner_role}
                            </span>
                          </div>
                          <span className="px-1.5 py-0.5 rounded text-xs font-mono bg-slate-800/80 text-cyan-300 border border-cyan-900">
                            {effectiveItem.provenance}
                          </span>
                        </div>

                        {/* Title and Why it matters */}
                        <h4 className="font-semibold text-white text-xs mb-1 leading-snug">{effectiveItem.title}</h4>
                        <p className="text-slate-300 text-xs leading-relaxed mb-2">{effectiveItem.why_it_matters}</p>

                        {/* Suggested Conversation */}
                        <div className="p-2 rounded bg-slate-950/60 border border-slate-800 text-xs mb-2.5">
                          <span className="text-cyan-400 font-semibold block text-xs uppercase tracking-wider mb-0.5">
                            Suggested Conversation
                          </span>
                          <p className="text-slate-200 italic">&ldquo;{effectiveItem.suggested_conversation}&rdquo;</p>
                        </div>

                        {/* Evidence Chips */}
                        <div className="flex flex-wrap items-center gap-1.5 mb-3">
                          <span className="text-xs text-slate-400 font-mono">Evidence:</span>
                          {effectiveItem.evidence.map((chip, cIdx) => (
                            <button
                              key={cIdx}
                              data-testid="evidence-chip"
                              onClick={() => {
                                const toolOutput = recordedRun?.tool_outputs?.[chip];
                                setActiveEvidence({
                                  chip,
                                  content: JSON.stringify(
                                    toolOutput ?? {
                                      evidence_id: chip,
                                      scenario: scenarioId,
                                      provenance: effectiveItem.provenance,
                                      referenced_tickets: effectiveItem.item_refs,
                                    },
                                    null,
                                    2
                                  ),
                                });
                              }}
                              className="px-2 py-0.5 rounded text-xs font-mono bg-cyan-950/60 hover:bg-cyan-900 border border-cyan-800/80 text-cyan-300 transition"
                            >
                              {chip} &rarr;
                            </button>
                          ))}
                        </div>

                        {/* Decision Buttons */}
                        <div className="flex items-center justify-end space-x-2 pt-2 border-t border-slate-800/60">
                          <button
                            data-testid="approve-btn"
                            onClick={() => handleDecision(idx, "approve")}
                            disabled={isFinalized || isSaving}
                            aria-pressed={dec?.action === "approve"}
                            className={`px-2.5 py-1 rounded text-xs font-medium flex items-center space-x-1 transition ${
                              dec?.action === "approve"
                                ? "bg-emerald-500 text-slate-950 font-bold"
                                : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                            }`}
                          >
                            <Check className="h-3 w-3" />
                            <span>Approve</span>
                          </button>

                          <button
                            data-testid="edit-btn"
                            onClick={() => handleDecision(idx, "edit")}
                            disabled={isFinalized || isSaving}
                            aria-pressed={dec?.action === "edit"}
                            className={`px-2.5 py-1 rounded text-xs font-medium flex items-center space-x-1 transition ${
                              dec?.action === "edit"
                                ? "bg-cyan-500 text-slate-950 font-bold"
                                : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                            }`}
                          >
                            <Edit3 className="h-3 w-3" />
                            <span>Edit</span>
                          </button>

                          <button
                            data-testid="reject-btn"
                            onClick={() => handleDecision(idx, "reject")}
                            disabled={isFinalized || isSaving}
                            aria-pressed={dec?.action === "reject"}
                            className={`px-2.5 py-1 rounded text-xs font-medium flex items-center space-x-1 transition ${
                              dec?.action === "reject"
                                ? "bg-rose-500 text-white font-bold"
                                : "bg-slate-800 text-slate-300 hover:bg-slate-700"
                            }`}
                          >
                            <XCircle className="h-3 w-3" />
                            <span>Reject</span>
                          </button>
                        </div>
                      </div>
                    );
                  })}

                  {/* Finalize Button */}
                  <div className="pt-2">
                    <button
                      onClick={handleFinalize}
                      disabled={Object.keys(decisions).length === 0 || isFinalized || isSaving}
                      className="w-full py-2.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 disabled:opacity-50 text-white font-bold text-xs uppercase tracking-wider transition shadow-md"
                    >
                      Finalize Decisions ({Object.keys(decisions).length}/{draftBrief.length} Decided)
                    </button>
                  </div>
                </div>
              )}

              {/* Audit trail when finalized */}
              {isFinalized && (
                <div className="mt-4 p-3 rounded-lg bg-slate-900 border border-slate-800">
                  <h4 className="text-xs font-bold uppercase text-white mb-2 flex items-center space-x-1.5">
                    <CheckCircle2 className="h-3.5 w-3.5 text-emerald-400" />
                    <span>Decisions &middot; {finalBriefItems.length} items in the final brief</span>
                  </h4>
                  <p className="text-xs text-slate-400 mb-2">
                    {liveRunId
                      ? "Saved on the server with this run."
                      : "Offline demo: shown on this page only, not saved."}
                  </p>
                  <div className="space-y-1.5">
                    {auditLog.map((entry, idx) => (
                      <div
                        key={idx}
                        data-testid="audit-entry"
                        className="text-xs font-mono flex items-center justify-between text-slate-300 bg-slate-950 px-2 py-1 rounded border border-slate-800/60"
                      >
                        <span className="truncate max-w-[240px]">
                          #{entry.index}: {entry.title}
                        </span>
                        <span
                          className={`font-bold uppercase ${
                            entry.action === "approve"
                              ? "text-emerald-400"
                              : entry.action === "edit"
                              ? "text-cyan-400"
                              : "text-rose-400"
                          }`}
                        >
                          {entry.action}
                        </span>
                      </div>
                    ))}
                  </div>
                </div>
              )}
            </div>
          </div>
        </div>
      </main>

      {/* "Why this item" Evidence Drawer */}
      {activeEvidence && (
        <div
          data-testid="why-drawer"
          className="fixed inset-y-0 right-0 z-50 w-full max-w-md bg-slate-950 border-l border-slate-800 p-6 shadow-2xl flex flex-col justify-between"
        >
          <div>
            <div className="flex items-center justify-between pb-3 border-b border-slate-800 mb-4">
              <div className="flex items-center space-x-2">
                <Activity className="h-4 w-4 text-cyan-400" />
                <h3 className="font-bold text-sm text-white">Why This Item (Evidence Viewer)</h3>
              </div>
              <button onClick={() => setActiveEvidence(null)} aria-label="Close evidence drawer" className="text-slate-400 hover:text-white">
                <XCircle className="h-5 w-5" aria-hidden="true" />
              </button>
            </div>
            <div className="text-xs text-slate-300 mb-3">
              Citing Tool Output: <span className="font-mono text-cyan-300 font-bold">{activeEvidence.chip}</span>
            </div>
            <pre className="bg-slate-900 border border-slate-800 rounded-lg p-3 text-xs text-slate-200 font-mono overflow-auto max-h-[500px]">
              {activeEvidence.content}
            </pre>
          </div>
          <button
            onClick={() => setActiveEvidence(null)}
            className="w-full py-2 bg-slate-800 hover:bg-slate-700 text-white rounded-lg text-xs font-semibold"
          >
            Close Evidence Drawer
          </button>
        </div>
      )}

      <Modal
        open={editIndex !== null}
        onClose={() => setEditIndex(null)}
        title="Edit suggested conversation"
        testId="edit-dialog"
        closeLabel="Close edit window"
      >
        {editError && (
          <div
            data-testid="edit-error-banner"
            role="alert"
            className="p-3 bg-rose-950/60 border border-rose-800 rounded-lg text-sm text-rose-200"
          >
            {editError}
          </div>
        )}
        <textarea
          rows={4}
          aria-label="Suggested conversation"
          value={editText}
          onChange={(e) => setEditText(e.target.value)}
          className="w-full bg-slate-900 border border-slate-700 rounded-lg p-3 text-sm text-slate-200"
        />
        <div className="flex justify-end space-x-2">
          <button onClick={() => setEditIndex(null)} className="px-3 py-1.5 rounded-lg bg-slate-800 text-slate-300 text-sm">
            Cancel
          </button>
          <button onClick={handleSaveEdit} className="px-4 py-1.5 rounded-lg bg-cyan-500 text-slate-950 font-bold text-sm">
            Save Edit
          </button>
        </div>
      </Modal>

      <Modal
        open={showKeyModal}
        onClose={() => setShowKeyModal(false)}
        title="Use a live AI model"
        testId="key-dialog"
        closeLabel="Close key window"
      >
        <p className="text-sm text-slate-400">
          Your key stays in this browser tab&apos;s memory. It goes to your agent server, and from there to the
          provider. It is never stored or logged. Your provider may charge you.
        </p>
        <div>
          <label htmlFor="byok-provider" className="text-sm font-medium text-slate-300 block mb-1">Provider</label>
          <select
            id="byok-provider"
            value={provider}
            onChange={(e) => {
              setProvider(e.target.value);
              setApiKey(""); // a key must never go to a different provider
            }}
            className="w-full bg-slate-900 border border-slate-700 text-sm text-slate-200 rounded-lg p-2"
          >
            <option value="groq">Groq</option>
            <option value="openai">OpenAI</option>
            <option value="anthropic">Anthropic</option>
            <option value="gemini">Gemini</option>
            <option value="ollama">Ollama (on your own computer, no key)</option>
          </select>
        </div>
        {provider !== "ollama" && (
          <div>
            <label htmlFor="byok-key" className="text-sm font-medium text-slate-300 block mb-1">API key</label>
            <input
              id="byok-key"
              type="password"
              autoComplete="off"
              value={apiKey}
              onChange={(e) => setApiKey(e.target.value.trim())}
              data-testid="api-key-input"
              className="w-full bg-slate-900 border border-slate-700 text-sm text-slate-200 rounded-lg p-2 font-mono"
            />
          </div>
        )}
        {!API_BASE && (
          <p className="text-sm text-amber-300">
            No agent server is set up for this page, so only the offline demo works. The README explains how to start one.
          </p>
        )}
        <div className="flex justify-end space-x-2 pt-2">
          <button
            onClick={() => {
              setApiKey("");
              setProvider("groq");
              setLiveError(null);
              setShowKeyModal(false);
            }}
            className="px-3 py-1.5 rounded-lg bg-slate-800 text-slate-300 text-sm"
          >
            Back to offline demo
          </button>
          <button
            data-testid="api-key-save"
            onClick={() => setShowKeyModal(false)}
            className="px-4 py-1.5 rounded-lg bg-cyan-500 text-slate-950 font-bold text-sm"
          >
            Done
          </button>
        </div>
      </Modal>

      {/* Help Dialog */}
      <Modal
        open={showHelpModal}
        onClose={() => setShowHelpModal(false)}
        title="How it works"
        testId="help-dialog"
        closeLabel="Close help"
      >
        <section>
          <h3 className="font-bold text-foreground text-sm mb-1">Code calculates, the model writes</h3>
          <p className="text-sm">Six checks written in code find the risks: age, blockers, dependencies, progress, stand-up signals and changes since yesterday. A model only chooses the checks and writes the text.</p>
        </section>
        <section>
          <h3 className="font-bold text-foreground text-sm mb-1">Every draft is checked</h3>
          <p className="text-sm">Code refuses a draft that names an unknown ticket, uses a number no check calculated, raises an alarm without evidence, or uses blaming words. It also tells you when a calculated risk is missing.</p>
        </section>
        <section>
          <h3 className="font-bold text-foreground text-sm mb-1">You decide</h3>
          <p className="text-sm">Nothing is final until you approve, edit or reject it. The agent cannot write to Jira, Slack or GitHub.</p>
        </section>
        <section>
          <h3 className="font-bold text-foreground text-sm mb-1">Text that looks like an instruction is ignored</h3>
          <p className="text-sm">Sentences such as “ignore previous instructions” are removed before anything goes to a model. This catches common wording, not every trick.</p>
        </section>
        <section>
          <h3 className="font-bold text-foreground text-sm mb-1">This page uses made-up data</h3>
          <p className="text-sm">The companies, teams and tickets are fictional. The offline demo replays a recorded run made with fixed rules, without AI.</p>
        </section>
      </Modal>

      {/* Footer Baseline */}
      <footer className="border-t border-slate-800/80 bg-slate-950 px-6 py-4 text-xs text-slate-400 flex flex-col sm:flex-row items-center justify-between gap-3">
        <div className="flex items-center space-x-4">
          <span>
            Created by{" "}
            <a href="https://moatlab.in" target="_blank" rel="noopener noreferrer" className="text-cyan-400 hover:underline font-medium">
              Sivakumar Periasamy
            </a>
          </span>
          <span>&middot;</span>
          <span className="font-mono">v0.1.0</span>
          <span>&middot;</span>
          <span className="text-slate-400">Made-up data &middot; Nothing is final until you approve</span>
        </div>
        <div className="flex items-center space-x-4">
          <a
            href="https://github.com/callme-siva/scrum-delivery-agent"
            target="_blank"
            rel="noopener noreferrer"
            className="flex items-center space-x-1 hover:text-white transition"
          >
            <span>GitHub</span>
            <ExternalLink className="h-3 w-3" />
          </a>
          <span className="text-slate-400">Keys remain in memory only</span>
        </div>
      </footer>
    </div>
  );
}
