import { useState } from "react";
import { useQuery } from "@tanstack/react-query";
import Editor from "@monaco-editor/react";
import { Play, Sparkles } from "lucide-react";
import { api } from "../services/api";

export default function Playground() {
  const [question, setQuestion] = useState("Find the top 5 customers by total sales.");
  const [dbId, setDbId] = useState("sales_db");
  const [modelId, setModelId] = useState("");
  const [sql, setSql] = useState("SELECT 1 AS test;");
  const [execResult, setExecResult] = useState<any>(null);
  const [genError, setGenError] = useState("");
  const [loadingGen, setLoadingGen] = useState(false);
  const [loadingExec, setLoadingExec] = useState(false);

  const { data: dbs = [] } = useQuery({
    queryKey: ["databases"],
    queryFn: async () => (await api.get("/api/databases")).data,
  });

  const { data: models = [] } = useQuery({
    queryKey: ["models"],
    queryFn: async () => (await api.get("/api/models")).data,
  });

  const { data: schema } = useQuery({
    queryKey: ["schema", dbId],
    queryFn: async () => (await api.get(`/api/databases/${dbId}/schema`)).data,
    enabled: Boolean(dbId),
  });

  const handleGenerate = async () => {
    const selectedModel = modelId || models[0]?.id;
    if (!selectedModel) return;
    setGenError("");
    setLoadingGen(true);
    try {
      const { data } = await api.post("/api/playground/generate", {
        question,
        db_id: dbId,
        model_id: selectedModel,
      });
      if (data.error_message) {
        setGenError(data.error_message);
      } else {
        setSql(data.sql);
      }
    } catch (err: any) {
      setGenError(err.response?.data?.detail || "Generation failed");
    } finally {
      setLoadingGen(false);
    }
  };

  const handleExecute = async () => {
    setLoadingExec(true);
    try {
      const { data } = await api.post("/api/playground/execute", {
        db_id: dbId,
        sql,
      });
      setExecResult(data);
    } finally {
      setLoadingExec(false);
    }
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">SQL Playground</h1>
        <p className="text-sm text-slate-400">Generate SQL from natural language and execute in the read-only sandbox</p>
      </div>

      <div className="grid gap-4 md:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs text-slate-400">Target Database</label>
          <select
            value={dbId}
            onChange={(e) => setDbId(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
          >
            {dbs.map((d: any) => (
              <option key={d.id} value={d.name}>
                {d.name} ({d.db_type})
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs text-slate-400">Model</label>
          <select
            value={modelId || models[0]?.id || ""}
            onChange={(e) => setModelId(e.target.value)}
            className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
          >
            {models.map((m: any) => (
              <option key={m.id} value={m.id}>
                {m.display_name}
              </option>
            ))}
          </select>
        </div>

        <div className="flex items-end gap-2">
          <button
            onClick={handleGenerate}
            disabled={loadingGen}
            className="flex flex-1 items-center justify-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500 disabled:opacity-50"
          >
            <Sparkles className="h-4 w-4" />
            {loadingGen ? "Generating..." : "Generate SQL"}
          </button>
          <button
            onClick={handleExecute}
            disabled={loadingExec}
            className="flex items-center gap-2 rounded-lg bg-emerald-600 px-4 py-2 text-sm font-medium text-white hover:bg-emerald-500 disabled:opacity-50"
          >
            <Play className="h-4 w-4" />
            Run
          </button>
        </div>
      </div>

      <div>
        <label className="mb-1 block text-xs text-slate-400">Natural Language Question</label>
        <input
          value={question}
          onChange={(e) => setQuestion(e.target.value)}
          className="w-full rounded-lg border border-slate-700 bg-slate-900 px-3 py-2 text-sm text-slate-100"
        />
      </div>

      {genError && (
        <div className="rounded-lg border border-rose-500/40 bg-rose-500/10 px-4 py-2 text-sm text-rose-300">
          {genError}
        </div>
      )}

      <div className="grid gap-6 lg:grid-cols-3">
        <div className="lg:col-span-2 overflow-hidden rounded-xl border border-slate-800 bg-slate-900">
          <div className="border-b border-slate-800 px-4 py-2 text-xs font-medium text-slate-400">SQL Editor</div>
          <Editor
            height="260px"
            defaultLanguage="sql"
            theme="vs-dark"
            value={sql}
            onChange={(val) => setSql(val || "")}
            options={{ minimap: { enabled: false }, fontSize: 13 }}
          />
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
          <h3 className="mb-2 text-xs font-semibold uppercase tracking-wider text-slate-400">Schema Viewer</h3>
          <div className="max-h-60 space-y-2 overflow-y-auto text-xs">
            {(schema?.tables || []).map((t: any) => (
              <div key={t.name} className="rounded border border-slate-800 bg-slate-950 p-2">
                <div className="font-semibold text-indigo-400">{t.name}</div>
                <div className="mt-1 text-slate-400">
                  {t.columns.map((c: any) => `${c.name} (${c.type})`).join(", ")}
                </div>
              </div>
            ))}
          </div>
        </div>
      </div>

      {execResult && (
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-4">
          <div className="mb-2 flex items-center justify-between text-xs text-slate-400">
            <span>
              {execResult.success
                ? `Returned ${execResult.row_count} rows in ${execResult.execution_latency_ms} ms`
                : "Execution Error"}
            </span>
          </div>
          {execResult.error_message ? (
            <div className="text-sm text-rose-400">{execResult.error_message}</div>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-left text-xs">
                <thead>
                  <tr className="border-b border-slate-800 text-slate-400">
                    {execResult.columns.map((col: string) => (
                      <th key={col} className="px-3 py-2">
                        {col}
                      </th>
                    ))}
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-800">
                  {execResult.rows.map((row: any[], idx: number) => (
                    <tr key={idx}>
                      {row.map((cell, cIdx) => (
                        <td key={cIdx} className="px-3 py-2 text-slate-200">
                          {cell === null ? <span className="text-slate-500">NULL</span> : String(cell)}
                        </td>
                      ))}
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
