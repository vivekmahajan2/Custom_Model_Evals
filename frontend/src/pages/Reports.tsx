import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Download } from "lucide-react";
import { api } from "../services/api";

export default function Reports() {
  const [selectedRunId, setSelectedRunId] = useState("");

  const { data: runs = [] } = useQuery({
    queryKey: ["evaluations"],
    queryFn: async () => (await api.get("/api/evaluations")).data,
  });

  const activeRunId = selectedRunId || runs[0]?.id;

  const { data: report } = useQuery({
    queryKey: ["report", activeRunId],
    queryFn: async () => (await api.get(`/api/reports/${activeRunId}`)).data,
    enabled: Boolean(activeRunId),
  });

  const handleDownload = async (format: "csv" | "json" | "pdf") => {
    if (!activeRunId) return;
    const res = await api.get(`/api/reports/${activeRunId}/export?format=${format}`, {
      responseType: "blob",
    });
    const url = window.URL.createObjectURL(new Blob([res.data]));
    const a = document.createElement("a");
    a.href = url;
    a.download = `report_${activeRunId}.${format}`;
    a.click();
  };

  return (
    <div className="space-y-6">
      <div className="flex flex-wrap items-center justify-between gap-4">
        <div>
          <h1 className="text-2xl font-bold text-slate-100">Reports</h1>
          <p className="text-sm text-slate-400">Executive summaries and one-click CSV, JSON, and PDF exports</p>
        </div>

        <div className="flex items-center gap-2">
          {(["csv", "json", "pdf"] as const).map((fmt) => (
            <button
              key={fmt}
              onClick={() => handleDownload(fmt)}
              className="flex items-center gap-1.5 rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-xs font-medium text-slate-200 hover:bg-slate-800"
            >
              <Download className="h-3.5 w-3.5" />
              {fmt.toUpperCase()}
            </button>
          ))}
        </div>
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

      {report && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
          <div className="text-sm text-slate-300">
            Status: <span className="font-semibold text-indigo-400">{report.status}</span> • Tasks:{" "}
            {report.completed_tasks} / {report.total_tasks}
          </div>
          <div className="grid gap-4 md:grid-cols-2">
            {(report.model_summaries || []).map((m: any, idx: number) => (
              <div key={idx} className="rounded-lg border border-slate-800 bg-slate-950 p-4">
                <div className="font-semibold text-slate-100">{m.model_name}</div>
                <div className="mt-2 text-xs text-slate-400">
                  Execution Accuracy: {(m.execution_accuracy * 100).toFixed(1)}% • Overall Score:{" "}
                  {(m.avg_overall_score * 100).toFixed(1)}%
                </div>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}
