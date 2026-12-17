"""Report generation and CSV / JSON / PDF export service."""
import csv
import io
import json
from typing import Any

from reportlab.lib import colors
from reportlab.lib.pagesizes import letter
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle


def build_report_csv(results: list[dict[str, Any]]) -> str:
    output = io.StringIO()
    fieldnames = [
        "model_name",
        "db_id",
        "question",
        "execution_accuracy",
        "exact_match_string",
        "exact_match_ast",
        "syntax_valid",
        "execution_success",
        "schema_linking_score",
        "generation_latency_ms",
        "execution_latency_ms",
        "estimated_cost_usd",
        "overall_score",
        "error_message",
        "generated_sql",
        "reference_sql",
    ]
    writer = csv.DictWriter(output, fieldnames=fieldnames, extrasaction="ignore")
    writer.writeheader()
    for r in results:
        writer.writerow(r)
    return output.getvalue()


def build_report_pdf(report_data: dict[str, Any]) -> bytes:
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=letter, title=report_data.get("title", "SQL-EvalForge Report"))
    styles = getSampleStyleSheet()
    elements = []

    elements.append(Paragraph(report_data.get("title", "SQL-EvalForge Evaluation Report"), styles["Title"]))
    elements.append(Spacer(1, 12))
    elements.append(
        Paragraph(
            f"Evaluation Run ID: {report_data.get('evaluation_run_id')} | Status: {report_data.get('status')}",
            styles["Normal"],
        )
    )
    elements.append(Spacer(1, 16))

    elements.append(Paragraph("Model Performance Summary", styles["Heading2"]))
    summary_rows = [["Model", "Exec Acc", "Exact AST", "Syntax", "Avg Gen (ms)", "Score"]]
    for m in report_data.get("model_metrics", []):
        summary_rows.append(
            [
                m["model_name"],
                f"{m['execution_accuracy'] * 100:.1f}%",
                f"{m['exact_match_ast'] * 100:.1f}%",
                f"{m['syntax_validity_rate'] * 100:.1f}%",
                f"{m['avg_generation_latency_ms']:.1f}",
                f"{m['avg_overall_score']:.3f}",
            ]
        )

    tbl = Table(summary_rows, repeatRows=1)
    tbl.setStyle(
        TableStyle(
            [
                ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#1e293b")),
                ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
                ("GRID", (0, 0), (-1, -1), 0.5, colors.grey),
                ("FONTSIZE", (0, 0), (-1, -1), 9),
                ("PADDING", (0, 0), (-1, -1), 6),
            ]
        )
    )
    elements.append(tbl)
    elements.append(Spacer(1, 16))

    failed = report_data.get("failed_cases", [])[:15]
    if failed:
        elements.append(Paragraph(f"Failed Test Cases (Top {len(failed)})", styles["Heading2"]))
        for f_case in failed:
            elements.append(
                Paragraph(
                    f"<b>[{f_case['model_name']}]</b> {f_case['question']} — <i>{f_case.get('error_message') or 'Mismatch'}</i>",
                    styles["Normal"],
                )
            )
            elements.append(Spacer(1, 6))

    doc.build(elements)
    return buffer.getvalue()
