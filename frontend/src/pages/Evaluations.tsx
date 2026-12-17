import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Play, RotateCcw, Square } from "lucide-react";
import { api } from "../services/api";

export default function Evaluations() {
  const queryClient = useQueryClient();
  const [selectedVersionId, setSelectedVersionId] = useState("");
  const [selectedModels, setSelectedModels] = useState<string[]>([]);

  const { data: datasets = [] } = useQuery({
    queryKey: ["datasets"],
    queryFn: async () => (await api.get("/api/datasets")).data,
  });

  const { data: models = [] } = useQuery({
    queryKey: ["models"],
    queryFn: async () => (await api.get("/api/models")).data,
  });

  const { data: runs = [] } = useQuery({
    queryKey: ["evaluations"],
    queryFn: async () => (await api.get("/api/evaluations")).data,
    refetchInterval: 3000,
  });

  const toggleModel = (id: string) => {
    setSelectedModels((prev) => (prev.includes(id) ? prev.filter((m) => m !== id) : [...prev, id]));
  };

  const handleLaunch = async () => {
    const versionId = selectedVersionId || datasets[0]?.versions?.[0]?.id;
    const modelIds = selectedModels.length ? selectedModels : models.slice(0, 1).map((m: any) => m.id);
    if (!versionId || modelIds.length === 0) return;

    await api.post("/api/evaluations/run", {
      dataset_version_id: versionId,
      model_ids: modelIds,
    });
    queryClient.invalidateQueries({ queryKey: ["evaluations"] });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Evaluations</h1>
        <p className="text-sm text-slate-400">Launch batch evaluation runs and monitor Celery worker progress</p>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
        <h2 className="text-sm font-semibold text-slate-200">Launch New Evaluation Run</h2>
        <div className="grid gap-4 md:grid-cols-2">
          <div>
            <label className="mb-1 block text-xs text-slate-400">Dataset Version</label>
            <select
              value={selectedVersionId || datasets[0]?.versions?.[0]?.id || ""}
              onChange={(e) => setSelectedVersionId(e.target.value)}
              className="w-full rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
            >
              {datasets.flatMap((ds: any) =>
                (ds.versions || []).map((v: any) => (
                  <option key={v.id} value={v.id}>
                    {ds.name} (v{v.version_number} • {v.test_case_count} cases)
                  </option>
                ))
              )}
            </select>
          </div>

          <div>
            <label className="mb-1 block text-xs text-slate-400">Models</label>
            <div className="flex flex-wrap gap-2">
              {models.map((m: any) => (
                <button
                  key={m.id}
                  type="button"
                  onClick={() => toggleModel(m.id)}
                  className={`rounded-lg border px-3 py-1.5 text-xs font-medium ${
                    selectedModels.includes(m.id)
                      ? "border-indigo-500 bg-indigo-500/20 text-indigo-300"
                      : "border-slate-700 bg-slate-950 text-slate-400"
                  }`}
                >
                  {m.display_name}
                </button>
              ))}
            </div>
          </div>
        </div>

        <button
          onClick={handleLaunch}
          className="flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
        >
          <Play className="h-4 w-4" />
          Start Batch Run
        </button>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
        <h2 className="mb-4 text-sm font-semibold text-slate-200">Evaluation Runs</h2>
        <div className="space-y-3">
          {runs.map((r: any) => {
            const pct = r.total_tasks > 0 ? Math.round((r.completed_tasks / r.total_tasks) * 100) : 0;
            return (
              <div key={r.id} className="rounded-lg border border-slate-800 bg-slate-950 p-4">
                <div className="flex items-center justify-between">
                  <div className="font-mono text-xs text-slate-300">{r.id}</div>
                  <div className="flex items-center gap-2">
                    <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-200">{r.status}</span>
                    {r.status === "running" && (
                      <button
                        onClick={() => api.post(`/api/evaluations/${r.id}/cancel`)}
                        className="rounded p-1 text-rose-400 hover:bg-slate-800"
                        title="Cancel"
                      >
                        <Square className="h-3.5 w-3.5" />
                      </button>
                    )}
                    {r.status === "cancelled" && (
                      <button
                        onClick={() => api.post(`/api/evaluations/${r.id}/resume`)}
                        className="rounded p-1 text-emerald-400 hover:bg-slate-800"
                        title="Resume"
                      >
                        <RotateCcw className="h-3.5 w-3.5" />
                      </button>
                    )}
                  </div>
                </div>
                <div className="mt-2 h-2 w-full overflow-hidden rounded-full bg-slate-800">
                  <div className="h-full bg-indigo-500 transition-all" style={{ width: `${pct}%` }} />
                </div>
                <div className="mt-1 text-xs text-slate-400">
                  {r.completed_tasks} / {r.total_tasks} tasks ({pct}%)
                </div>
              </div>
            );
          })}
        </div>
      </div>
    </div>
  );
}
