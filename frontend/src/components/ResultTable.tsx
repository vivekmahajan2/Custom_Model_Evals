import React from "react";

interface ResultTableProps {
  columns: string[];
  rows: unknown[][];
  emptyText?: string;
}

export const ResultTable: React.FC<ResultTableProps> = ({
  columns,
  rows,
  emptyText = "No rows returned",
}) => {
  if (!columns.length) {
    return <div className="py-6 text-center text-sm text-slate-500">{emptyText}</div>;
  }

  return (
    <div className="overflow-x-auto rounded-lg border border-slate-800 bg-slate-900/50">
      <table className="w-full text-left text-xs">
        <thead className="border-b border-slate-800 bg-slate-900 text-slate-300">
          <tr>
            {columns.map((col, idx) => (
              <th key={idx} className="px-3 py-2 font-medium">
                {col}
              </th>
            ))}
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-800/60">
          {rows.length === 0 ? (
            <tr>
              <td colSpan={columns.length} className="px-3 py-4 text-center text-slate-500">
                {emptyText}
              </td>
            </tr>
          ) : (
            rows.map((row, rIdx) => (
              <tr key={rIdx} className="hover:bg-slate-800/40">
                {row.map((cell, cIdx) => (
                  <td key={cIdx} className="whitespace-nowrap px-3 py-2 font-mono text-slate-200">
                    {cell === null || cell === undefined ? (
                      <span className="text-slate-500 italic">NULL</span>
                    ) : (
                      String(cell)
                    )}
                  </td>
                ))}
              </tr>
            ))
          )}
        </tbody>
      </table>
    </div>
  );
};
