import { useQuery } from "@tanstack/react-query";
import { Bar, BarChart, ResponsiveContainer, Tooltip, XAxis, YAxis } from "recharts";
import { api } from "../services/api";

export default function Dashboard() {
  const { data, isLoading } = useQuery({
    queryKey: ["dashboard-stats"],
    queryFn: async () => (await api.get("/api/dashboard/stats")).data,
  });

  if (isLoading) {
    return <div className="text-slate-400">Loading dashboard...</div>;
  }

  const kpis = data?.kpis || {};
  const recentRuns = data?.recent_runs || [];

  const cards = [
    { label: "Datasets", value: kpis.total_datasets ?? 0 },
    { label: "Test Cases", value: kpis.total_test_cases ?? 0 },
    { label: "Active Models", value: kpis.total_models ?? 0 },
    { label: "Evaluation Runs", value: kpis.total_runs ?? 0 },
    { label: "Benchmark DBs", value: kpis.total_databases ?? 0 },
    {
      label: "Avg Execution Accuracy",
      value: `${((kpis.avg_execution_accuracy ?? 0) * 100).toFixed(1)}%`,
    },
  ];

  const chartData = recentRuns.map((r: any, idx: number) => ({
    name: `Run ${idx + 1}`,
    completed: r.completed_tasks,
    total: r.total_tasks,
  }));

  return (
    <div className="space-y-6">
      <div>
        <h1 className="text-2xl font-bold text-slate-100">Dashboard</h1>
        <p className="text-sm text-slate-400">Overview of benchmark datasets, models, and evaluation runs</p>
      </div>

      <div className="grid grid-cols-2 gap-4 md:grid-cols-3 lg:grid-cols-6">
        {cards.map((c) => (
          <div key={c.label} className="rounded-xl border border-slate-800 bg-slate-900 p-4">
            <div className="text-xs text-slate-400">{c.label}</div>
            <div className="mt-1 text-2xl font-bold text-slate-100">{c.value}</div>
          </div>
        ))}
      </div>

      <div className="grid gap-6 lg:grid-cols-2">
        <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-200">Recent Run Task Progress</h2>
          <div className="h-64">
            <ResponsiveContainer width="100%" height="100%">
              <BarChart data={chartData}>
                <XAxis dataKey="name" stroke="#94a3b8" fontSize={12} />
                <YAxis stroke="#94a3b8" fontSize={12} />
                <Tooltip contentStyle={{ backgroundColor: "#0f172a", borderColor: "#334155" }} />
                <Bar dataKey="completed" fill="#6366f1" radius={[4, 4, 0, 0]} />
              </BarChart>
            </ResponsiveContainer>
          </div>
        </div>

        <div className="rounded-xl border border-slate-800 bg-slate-900 p-5">
          <h2 className="mb-4 text-sm font-semibold text-slate-200">Recent Evaluation Runs</h2>
          <div className="overflow-x-auto">
            <table className="w-full text-left text-sm">
              <thead>
                <tr className="border-b border-slate-800 text-xs text-slate-400">
                  <th className="pb-2">Run ID</th>
                  <th className="pb-2">Status</th>
                  <th className="pb-2">Progress</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-800">
                {recentRuns.length === 0 ? (
                  <tr>
                    <td colSpan={3} className="py-4 text-center text-slate-500">
                      No evaluation runs yet.
                    </td>
                  </tr>
                ) : (
                  recentRuns.map((r: any) => (
                    <tr key={r.id}>
                      <td className="py-2 font-mono text-xs text-slate-300">{r.id.slice(0, 8)}...</td>
                      <td className="py-2">
                        <span className="rounded bg-slate-800 px-2 py-0.5 text-xs text-slate-200">
                          {r.status}
                        </span>
                      </td>
                      <td className="py-2 text-slate-300">
                        {r.completed_tasks} / {r.total_tasks}
                      </td>
                    </tr>
                  ))
                )}
              </tbody>
            </table>
          </div>
        </div>
      </div>
    </div>
  );
}
