import React, { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { DiffEditor } from "@monaco-editor/react";
import { api } from "../services/api";
import { PageHeader } from "../components/PageHeader";
import { ResultTable } from "../components/ResultTable";
import { EvaluationResultItem, EvaluationRun } from "../types";

const FILTERS = [
  { key: "", label: "All" },
  { key: "correct", label: "Correct" },
  { key: "incorrect", label: "Incorrect" },
  { key: "syntax_error", label: "Syntax Error" },
  { key: "execution_error", label: "Execution Error" },
  { key: "hallucinated", label: "Hallucinated Schema" },
];

export const TestCaseExplorer: React.FC = () => {
  const [runId, setRunId] = useState("");
  const [filterType, setFilterType] = useState("");
  const [selected, setSelected] = useState<EvaluationResultItem | null>(null);

  const { data: runs = [] } = useQuery<EvaluationRun[]>({
    queryKey: ["evaluations"],
    queryFn: async () => (await api.get("/api/evaluations")).data,
  });

  useEffect(() => {
    if (runs.length && !runId) setRunId(runs[0].id);
  }, [runs, runId]);

  const { data: results = [] } = useQuery<EvaluationResultItem[]>({
    queryKey: ["eval-results", runId, filterType],
    enabled: Boolean(runId),
    queryFn: async () =>
      (
        await api.get(`/api/evaluations/${runId}/results`, {
          params: filterType ? { filter_type: filterType } : {},
        })
      ).data,
  });

  useEffect(() => {
    if (results.length) setSelected(results[0]);
    else setSelected(null);
  }, [results]);

  return (
    <div className="space-y-6">
      <PageHeader
        title="Test Case Explorer"
        subtitle="Inspect side-by-side SQL diffs, execution outputs, and hallucinated schema references"
        actions={
          <select
            value={runId}
            onChange={(e) => setRunId(e.target.value)}
            className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-1.5 text-xs text-slate-100"
          >
            {runs.map((r) => (
              <option key={r.id} value={r.id}>
                {r.dataset_name} ({r.id.slice(0, 8)})
              </option>
            ))}
          </select>
        }
      />

      <div className="flex flex-wrap gap-2">
        {FILTERS.map((f) => (
          <button
            key={f.key}
            onClick={() => setFilterType(f.key)}
            className={`rounded-full px-3 py-1 text-xs font-medium transition ${
              filterType === f.key
                ? "bg-indigo-600 text-white"
                : "border border-slate-800 bg-slate-900 text-slate-400 hover:text-slate-200"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-12">
        <div className="max-h-[620px] space-y-2 overflow-y-auto pr-1 lg:col-span-4">
          {results.map((r) => (
            <div
              key={r.id}
              onClick={() => setSelected(r)}
              className={`cursor-pointer rounded-lg border p-3 transition ${
                selected?.id === r.id
                  ? "border-indigo-500/50 bg-indigo-500/10"
                  : "border-slate-800 bg-slate-900/60 hover:border-slate-700"
              }`}
            >
              <div className="flex items-center justify-between text-[11px]">
                <span className="font-medium text-slate-300">{r.model_name}</span>
                <span className={r.execution_accuracy ? "text-emerald-400" : "text-rose-400"}>
                  {r.execution_accuracy ? "PASS" : "FAIL"}
                </span>
              </div>
              <p className="mt-1 line-clamp-2 text-xs text-slate-200">{r.question}</p>
            </div>
          ))}
        </div>

        <div className="space-y-4 lg:col-span-8">
          {selected ? (
            <>
              <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                <div className="mb-2 flex flex-wrap items-center justify-between gap-2">
                  <span className="text-sm font-semibold text-slate-100">{selected.question}</span>
                  <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-indigo-300">
                    Score: {(selected.overall_score * 100).toFixed(1)}%
                  </span>
                </div>
                {selected.error_message && (
                  <div className="mb-3 rounded border border-rose-500/30 bg-rose-500/10 p-2 text-xs font-mono text-rose-300">
                    {selected.error_message}
                  </div>
                )}
                {selected.hallucinated_references.length > 0 && (
                  <div className="mb-3 rounded border border-amber-500/30 bg-amber-500/10 p-2 text-xs text-amber-300">
                    Hallucinated Schema: {selected.hallucinated_references.join(", ")}
                  </div>
                )}
                <div className="overflow-hidden rounded-lg border border-slate-800">
                  <DiffEditor
                    height="220px"
                    language="sql"
                    theme="vs-dark"
                    original={selected.reference_sql}
                    modified={selected.generated_sql}
                    options={{ readOnly: true, minimap: { enabled: false }, renderSideBySide: true }}
                  />
                </div>
              </div>

              <div className="grid grid-cols-1 gap-4 md:grid-cols-2">
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                  <h3 className="mb-2 text-xs font-semibold uppercase text-slate-400">Expected Output</h3>
                  <ResultTable
                    columns={selected.expected_result_json?.columns || []}
                    rows={selected.expected_result_json?.rows || []}
                  />
                </div>
                <div className="rounded-xl border border-slate-800 bg-slate-900/60 p-4">
                  <h3 className="mb-2 text-xs font-semibold uppercase text-slate-400">Generated Output</h3>
                  <ResultTable
                    columns={selected.generated_result_json?.columns || []}
                    rows={selected.generated_result_json?.rows || []}
                  />
                </div>
              </div>
            </>
          ) : (
            <div className="rounded-xl border border-slate-800 bg-slate-900/50 p-12 text-center text-sm text-slate-500">
              Select a test case result to inspect.
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
