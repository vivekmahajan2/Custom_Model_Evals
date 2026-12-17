import { useEffect, useState } from "react";
import { useQuery } from "@tanstack/react-query";
import { Save } from "lucide-react";
import { api } from "../services/api";

export default function Settings() {
  const { data } = useQuery({
    queryKey: ["settings"],
    queryFn: async () => (await api.get("/api/settings")).data,
  });

  const [weights, setWeights] = useState<Record<string, number>>({});
  const [saved, setSaved] = useState(false);

  useEffect(() => {
    if (data?.scoring_weights) {
      setWeights(data.scoring_weights);
    }
  }, [data]);

  const handleSave = async () => {
    await api.put("/api/settings", { scoring_weights: weights });
    setSaved(true);
    setTimeout(() => setSaved(false), 2000);
  };

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Settings</h1>
        <p className="text-sm text-slate-400">Configure scoring weights, sandbox limits, and provider status</p>
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-4">
          <h2 className="text-sm font-semibold text-slate-200">Scoring Formula Weights</h2>
          {Object.entries(weights).map(([key, val]) => (
            <div key={key} className="space-y-1">
              <div className="flex justify-between text-xs text-slate-300">
                <span>{key}</span>
                <span>{val.toFixed(2)}</span>
              </div>
              <input
                type="range"
                min="0"
                max="1"
                step="0.05"
                value={val}
                onChange={(e) => setWeights({ ...weights, [key]: parseFloat(e.target.value) })}
                className="w-full accent-indigo-500"
              />
            </div>
          ))}
          <button
            onClick={handleSave}
            className="flex items-center gap-2 rounded-lg bg-indigo-600 px-4 py-2 text-sm font-medium text-white hover:bg-indigo-500"
          >
            <Save className="h-4 w-4" />
            {saved ? "Saved!" : "Save Weights"}
          </button>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900 p-5 space-y-3">
          <h2 className="text-sm font-semibold text-slate-200">LLM Provider Status</h2>
          <div className="text-xs text-slate-300">
            OpenRouter:{" "}
            <span className={data?.providers?.openrouter_configured ? "text-emerald-400" : "text-amber-400"}>
              {data?.providers?.openrouter_configured ? `Configured (${data.providers.openrouter_key_masked})` : "Not configured"}
            </span>
          </div>
          <div className="text-xs text-slate-300">
            Groq:{" "}
            <span className={data?.providers?.groq_configured ? "text-emerald-400" : "text-amber-400"}>
              {data?.providers?.groq_configured ? `Configured (${data.providers.groq_key_masked})` : "Not configured"}
            </span>
          </div>
        </div>
      </div>
    </div>
  );
}
