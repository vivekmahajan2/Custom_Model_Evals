import { useState } from "react";
import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Upload } from "lucide-react";
import { api } from "../services/api";

export default function Datasets() {
  const queryClient = useQueryClient();
  const [selectedId, setSelectedId] = useState<string>("");
  const [uploadName, setUploadName] = useState("");
  const [file, setFile] = useState<File | null>(null);

  const { data: datasets = [] } = useQuery({
    queryKey: ["datasets"],
    queryFn: async () => (await api.get("/api/datasets")).data,
  });

  const activeId = selectedId || datasets[0]?.id;

  const { data: detail } = useQuery({
    queryKey: ["dataset-detail", activeId],
    queryFn: async () => (await api.get(`/api/datasets/${activeId}`)).data,
    enabled: Boolean(activeId),
  });

  const handleUpload = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!file || !uploadName) return;
    const form = new FormData();
    form.append("name", uploadName);
    form.append("file", file);
    await api.post("/api/datasets/upload", form, {
      headers: { "Content-Type": "multipart/form-data" },
    });
    setUploadName("");
    setFile(null);
    queryClient.invalidateQueries({ queryKey: ["datasets"] });
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Datasets</h1>
        <p className="text-sm text-slate-400">Manage versioned benchmark datasets and golden test cases</p>
      </div>

      <form onSubmit={handleUpload} className="flex flex-wrap items-end gap-3 rounded-xl border border-slate-800 bg-slate-900 p-4">
        <div>
          <label className="mb-1 block text-xs text-slate-400">Dataset Name</label>
          <input
            value={uploadName}
            onChange={(e) => setUploadName(e.target.value)}
            placeholder="e.g. IPL Cricket Benchmark"
            className="rounded-lg border border-slate-700 bg-slate-950 px-3 py-2 text-sm text-slate-100"
          />
        </div>
        <div>
          <label className="mb-1 block text-xs text-slate-400">CSV / JSON File</label>
          <input
            type="file"
            accept=".csv,.json"
            onChange={(e) => setFile(e.target.files?.[0] || null)}
            className="text-sm text-slate-300"
          />
        </div>
        <button
          type="submit"
          className="flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
        >
          <Upload className="h-4 w-4" />
          Upload Dataset
        </button>
      </form>

      <div className="grid gap-6 lg:grid-cols-4">
        <div className="space-y-2">
          {datasets.map((ds: any) => (
            <button
              key={ds.id}
              onClick={() => setSelectedId(ds.id)}
              className={`w-full rounded-xl border p-3 text-left transition-colors ${
                ds.id === activeId
                  ? "border-indigo-500 bg-indigo-500/10"
                  : "border-slate-800 bg-slate-900 hover:border-slate-700"
              }`}
            >
              <div className="font-medium text-slate-100">{ds.name}</div>
              <div className="mt-1 text-xs text-slate-400">
                v{ds.versions?.[0]?.version_number || 1} • {ds.versions?.[0]?.test_case_count || 0} cases
              </div>
            </button>
          ))}
        </div>

        <div className="lg:col-span-3 rounded-xl border border-slate-800 bg-slate-900 p-4">
          <h2 className="mb-3 text-sm font-semibold text-slate-200">{detail?.name || "Select a dataset"}</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-xs">
              <thead>
                <tr className="border-b border-slate-800 text-slate-400">
                  <th className="pb-2">ID</th>
                  <th className="pb-2">Question</th>
                  <th className="pb-2">DB</th>
                  <th className="pb-2">Difficulty</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {(detail?.test_cases || []).map((tc: any) => (
                  <tr key={tc.id}>
                    <td className="py-2 font-mono text-slate-400">{tc.external_id}</td>
                    <td className="py-2 text-slate-200">{tc.question}</td>
                    <td className="py-2 text-slate-400">{tc.db_id}</td>
                    <td className="py-2 text-slate-300">{tc.difficulty}</td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
