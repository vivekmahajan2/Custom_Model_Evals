import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { api } from "../services/api";

export default function Explorer() {
  const [selectedRunId, setSelectedRunId] = useState("");
  const [filterType, setFilterType] = useState("");
  const [selectedCase, setSelectedCase] = useState<any>(null);

  const { data: runs = [] } = useQuery({
    queryKey: ["evaluations"],
    queryFn: async () => (await api.get("/api/evaluations")).data,
  });

  const activeRunId = selectedRunId || runs[0]?.id;

  const { data: results = [] } = useQuery({
    queryKey: ["eval-results", activeRunId, filterType],
    queryFn: async () =>
      (await api.get(`/api/evaluations/${activeRunId}/results`, { params: filterType ? { filter_type: filterType } : {} }))
        .data,
    enabled: Boolean(activeRunId),
  });

  const activeCase = selectedCase || results[0];

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Test Case Explorer</h1>
          <p className="text-sm text-slate-400">Inspect side-by-side reference vs generated SQL and diagnostics</p>
        </div>

        <select
          value={activeRunId || ""}
          onChange={(e) => setSelectedRunId(e.target.value)}
          className="rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
        >
          {runs.map((r: any) => (
            <option key={r.id} value={r.id}>
              Run {r.id.slice(0, 8)} ({r.status})
            </option>
          ))}
        </select>
      </div>

      <div className="flex flex-wrap gap-2">
        {[
          { label: "All", val: "" },
          { label: "Correct", val: "correct" },
          { label: "Incorrect", val: "incorrect" },
          { label: "Syntax Error", val: "syntax_error" },
          { label: "Execution Error", val: "execution_error" },
        ].map((f) => (
          <button
            key={f.label}
            onClick={() => setFilterType(f.val)}
            className={`rounded-lg px-3 py-1.5 text-xs font-medium ${
              filterType === f.val ? "bg-indigo-600 text-white" : "bg-slate-900 text-slate-400 border border-slate-800"
            }`}
          >
            {f.label}
          </button>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="space-y-2 max-h-[520px] overflow-y-auto">
          {results.map((r: any) => (
            <button
              key={r.id}
              onClick={() => setSelectedCase(r)}
              className={`w-full rounded-xl border p-3 text-left ${
                activeCase?.id === r.id ? "border-indigo-500 bg-indigo-500/10" : "border-slate-800 bg-slate-900"
              }`}
            >
              <div className="flex items-center justify-between text-xs">
                <span className="font-medium text-indigo-400">{r.model_name}</span>
                <span className={r.execution_accuracy ? "text-emerald-400" : "text-rose-400"}>
                  {r.execution_accuracy ? "PASS" : "FAIL"}
                </span>
              </div>
              <div className="mt-1 line-clamp-2 text-xs text-slate-300">{r.question}</div>
            </button>
          ))}
        </div>

        <div className="lg:col-span-2 rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
          {activeCase ? (
            <>
              <div className="text-sm font-semibold text-slate-100">{activeCase.question}</div>
              <div className="grid gap-4 md:grid-cols-2">
                <div>
                  <div className="mb-1 text-xs text-slate-400">Reference SQL</div>
                  <pre className="overflow-x-auto rounded-lg bg-slate-950 p-3 text-xs text-emerald-300">
                    {activeCase.reference_sql}
                  </pre>
                </div>
                <div>
                  <div className="mb-1 text-xs text-slate-400">Generated SQL</div>
                  <pre className="overflow-x-auto rounded-lg bg-slate-950 p-3 text-xs text-indigo-300">
                    {activeCase.generated_sql || "-- No SQL generated"}
                  </pre>
                </div>
              </div>
              {activeCase.error_message && (
                <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 p-3 text-xs text-rose-300">
                  {activeCase.error_message}
                </div>
              )}
            </>
          ) : (
            <div className="text-sm text-slate-500">No test case results to display.</div>
          )}
        </div>
      </div>
    </div>
  );
}
