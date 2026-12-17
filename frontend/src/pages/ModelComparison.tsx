import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";

export default function ModelComparison() {
  const { data: metrics = [] } = useQuery({
    queryKey: ["model-compare"],
    queryFn: async () => (await api.post("/api/models/compare", { model_ids: [] })).data,
  });

  const chartData = metrics.map((m: any) => ({
    name: m.model_name,
    accuracy: Number((m.execution_accuracy * 100).toFixed(1)),
    overall: Number((m.avg_overall_score * 100).toFixed(1)),
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Model Comparison</h1>
        <p className="text-sm text-slate-400">Compare execution accuracy, latency, cost, and overall scores</p>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
        <h2 className="mb-4 text-sm font-semibold text-slate-200">Accuracy vs Overall Score (%)</h2>
        <div className="h-72">
          <ResponsiveContainer width="100%" height="100%">
            <BarChart data={chartData}>
              <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
              <YAxis stroke="#94a3b8" fontSize={12} />
              <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
              <Bar dataKey="accuracy" fill="#10b981" name="Execution Accuracy %" radius={[4, 4, 0, 0]} />
              <Bar dataKey="overall" fill="#6366f1" name="Overall Score %" radius={[4, 4, 0, 0]} />
            </BarChart>
          </ResponsiveContainer>
        </div>
      </div>

      <div className="rounded-xl border border-slate-800 bg-slate-900 p-5 overflow-x-auto">
        <table className="w-full text-left text-xs">
          <thead>
            <tr className="border-b border-slate-800 text-slate-400">
              <th className="pb-2">Model</th>
              <th className="pb-2">Exec Acc</th>
              <th className="pb-2">AST Match</th>
              <th className="pb-2">Syntax</th>
              <th className="pb-2">Schema F1</th>
              <th className="pb-2">Hallucination</th>
              <th className="pb-2">Gen Latency</th>
              <th className="pb-2">Cost</th>
              <th className="pb-2">Overall</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-800">
            {metrics.map((m: any, idx: number) => (
              <tr key={idx}>
                <td className="py-2 font-medium text-slate-200">{m.model_name}</td>
                <td className="py-2 text-emerald-400">{(m.execution_accuracy * 100).toFixed(1)}%</td>
                <td className="py-2 text-slate-300">{(m.exact_match_ast * 100).toFixed(1)}%</td>
                <td className="py-2 text-slate-300">{(m.syntax_validity_rate * 100).toFixed(1)}%</td>
                <td className="py-2 text-slate-300">{(m.schema_linking_accuracy * 100).toFixed(1)}%</td>
                <td className="py-2 text-rose-400">{(m.hallucination_rate * 100).toFixed(1)}%</td>
                <td className="py-2 text-slate-300">{m.avg_generation_latency_ms} ms</td>
                <td className="py-2 text-slate-300">${m.estimated_cost_usd.toFixed(4)}</td>
                <td className="py-2 font-semibold text-indigo-400">{(m.avg_overall_score * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
