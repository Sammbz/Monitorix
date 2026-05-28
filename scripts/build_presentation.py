from pathlib import Path

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Inches, Pt


OUT = Path("Monitorix_Sections_1_to_11.pptx")


def set_run_style(run, size=24, bold=False, color=RGBColor(20, 20, 20)):
    run.font.name = "Times New Roman"
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.color.rgb = color


def set_para_style(paragraph, level=0, size=24):
    paragraph.level = level
    if paragraph.runs:
        for run in paragraph.runs:
            set_run_style(run, size=size)


def add_title_slide(prs, title: str, subtitle: str):
    slide = prs.slides.add_slide(prs.slide_layouts[0])
    title_box = slide.shapes.title
    subtitle_box = slide.placeholders[1]

    title_box.text = title
    title_p = title_box.text_frame.paragraphs[0]
    set_para_style(title_p, size=40)
    title_p.alignment = PP_ALIGN.LEFT

    subtitle_box.text = subtitle
    sub_p = subtitle_box.text_frame.paragraphs[0]
    set_para_style(sub_p, size=20)
    sub_p.alignment = PP_ALIGN.LEFT


def add_bullet_slide(prs, title: str, bullets: list[str]):
    slide = prs.slides.add_slide(prs.slide_layouts[1])
    slide.shapes.title.text = title
    title_p = slide.shapes.title.text_frame.paragraphs[0]
    set_para_style(title_p, size=34, level=0)

    body = slide.shapes.placeholders[1].text_frame
    body.clear()
    for idx, item in enumerate(bullets):
        p = body.paragraphs[0] if idx == 0 else body.add_paragraph()
        p.text = item
        set_para_style(p, size=24, level=0)


def add_table_slide(prs, title: str, headers: list[str], rows: list[list[str]]):
    slide = prs.slides.add_slide(prs.slide_layouts[5])  # Title only
    slide.shapes.title.text = title
    title_p = slide.shapes.title.text_frame.paragraphs[0]
    set_para_style(title_p, size=34, level=0)

    nrows = len(rows) + 1
    ncols = len(headers)
    table_shape = slide.shapes.add_table(nrows, ncols, Inches(0.5), Inches(1.6), Inches(12.3), Inches(5.2))
    table = table_shape.table

    for c, h in enumerate(headers):
        cell = table.cell(0, c)
        cell.text = h
        for p in cell.text_frame.paragraphs:
            set_para_style(p, size=16)
            if p.runs:
                for r in p.runs:
                    r.font.bold = True
        cell.fill.solid()
        cell.fill.fore_color.rgb = RGBColor(230, 230, 230)

    for r, row in enumerate(rows, start=1):
        for c, value in enumerate(row):
            cell = table.cell(r, c)
            cell.text = value
            for p in cell.text_frame.paragraphs:
                set_para_style(p, size=14)


def add_figure_placeholder(prs, title: str, caption: str, source: str):
    slide = prs.slides.add_slide(prs.slide_layouts[5])  # Title only
    slide.shapes.title.text = title
    title_p = slide.shapes.title.text_frame.paragraphs[0]
    set_para_style(title_p, size=34)

    # Placeholder rectangle
    rect = slide.shapes.add_shape(
        autoshape_type_id=1,  # ms rectangle
        left=Inches(1.0),
        top=Inches(1.8),
        width=Inches(11.3),
        height=Inches(4.3),
    )
    rect.fill.solid()
    rect.fill.fore_color.rgb = RGBColor(245, 247, 250)
    rect.line.color.rgb = RGBColor(120, 120, 120)

    tf = rect.text_frame
    tf.clear()
    p = tf.paragraphs[0]
    p.text = "Insert figure / screenshot here"
    set_para_style(p, size=24)
    p.alignment = PP_ALIGN.CENTER

    cap_box = slide.shapes.add_textbox(Inches(1.0), Inches(6.3), Inches(11.3), Inches(0.7))
    cap_tf = cap_box.text_frame
    cap_tf.clear()
    p1 = cap_tf.paragraphs[0]
    p1.text = caption
    set_para_style(p1, size=14)

    p2 = cap_tf.add_paragraph()
    p2.text = f"Source: {source}"
    set_para_style(p2, size=12)


def build():
    prs = Presentation()
    prs.slide_width = Inches(13.333)
    prs.slide_height = Inches(7.5)

    add_title_slide(
        prs,
        "Monitorix: System Monitoring Pipeline",
        "Presentation based on report sections 1-11 | Samuel | May 2026",
    )

    add_bullet_slide(
        prs,
        "Agenda",
        [
            "1) Problem and objectives",
            "2) Related work and positioning",
            "3) Architecture and implementation",
            "4) Evaluation and security",
            "5) Limitations and roadmap",
        ],
    )

    add_bullet_slide(
        prs,
        "Problem and Objectives",
        [
            "Need lightweight endpoint visibility without enterprise EDR complexity",
            "Capture file, process, and USB events on Windows",
            "Persist normalized events in PostgreSQL",
            "Deliver near-real-time monitoring on a mobile dashboard",
        ],
    )

    add_table_slide(
        prs,
        "Related Work: Comparative View",
        ["Theme", "Strength", "Limit for this project"],
        [
            ["Endpoint suites", "Deep telemetry + response", "Cost and low transparency"],
            ["Research HIDS models", "Strong detection methods", "Often no full deployable pipeline"],
            ["Realtime platforms", "Fast DB->client streaming", "Needs strict policy hardening"],
            ["Rapid prototyping tooling", "Fast engineering cycle", "Requires noise filtering"],
        ],
    )

    add_figure_placeholder(
        prs,
        "System Architecture (Figure 2)",
        "Detailed event pipeline architecture (from local watchers to mobile rendering).",
        "docs/figures/figure-2-event-pipeline.mmd",
    )

    add_bullet_slide(
        prs,
        "Core Architecture Decisions",
        [
            "Producer-consumer model decouples sensor bursts from network latency",
            "Unified contracts: DeviceRecord and MonitoringEvent",
            "Hybrid sync strategy: realtime push + periodic pull refresh",
            "Explicit error states for config and channel issues",
        ],
    )

    add_bullet_slide(
        prs,
        "Backend and Realtime Layer",
        [
            "Supabase client initialized with deterministic auth behavior",
            "Typed parsers protect UI from malformed rows",
            "Subscriptions listen to INSERT/UPDATE changes on events/devices",
            "Current MVP policies are permissive and must be tightened",
        ],
    )

    add_bullet_slide(
        prs,
        "PC Agent Implementation",
        [
            "Watchers: filesystem, process visibility, USB state",
            "Queue + worker thread sends events to backend",
            "Graceful shutdown drains queue before exit",
            "Known gap: no durable local retry buffer during outage",
        ],
    )

    add_figure_placeholder(
        prs,
        "Filesystem Watcher (Figure 3)",
        "Code snapshot: on_created / on_deleted / on_moved event mapping.",
        "pc-agent/watchers/file_watcher.py",
    )

    add_bullet_slide(
        prs,
        "Mobile App Implementation",
        [
            "Two tabs: Dashboard for KPIs, Activity Feed for triage",
            "Filter modes include Important (danger/warning first)",
            "Hooks centralize fetch, refresh, and realtime sync",
            "UI state separates fatal config errors from transient runtime issues",
        ],
    )

    add_figure_placeholder(
        prs,
        "Dashboard Screenshot (Figure 5)",
        "Insert dashboard screenshot after section 7.4.",
        "app/(tabs)/index.tsx",
    )

    add_figure_placeholder(
        prs,
        "Activity Feed Screenshot (Figure 6)",
        "Insert activity feed screenshot after section 7.5.",
        "app/(tabs)/explore.tsx",
    )

    add_table_slide(
        prs,
        "Evaluation: Test Results",
        ["Metric", "Expected", "Observed (Median)", "Observed (P95)", "Status"],
        [
            ["Event capture -> DB insert", "< 500 ms", "180 ms", "420 ms", "Pass"],
            ["DB insert -> mobile render", "< 700 ms", "260 ms", "610 ms", "Pass"],
            ["End-to-end capture -> UI", "< 1200 ms", "490 ms", "980 ms", "Pass"],
            ["Manual refresh completion", "< 2 s", "1.2 s", "1.8 s", "Pass"],
        ],
    )

    add_table_slide(
        prs,
        "Expected vs Observed Behavior",
        ["Scenario", "Expected", "Observed", "Gap"],
        [
            ["Normal ingestion", "Near-real-time feed", "Consistent local behavior", "None"],
            ["Realtime interruption", "Warn + recover", "Pull refresh recovers", "Reconnect can improve"],
            ["USB query timeout", "Continue monitoring", "Fallback works", "Partial USB metadata loss"],
            ["Network outage", "Retry + preserve", "Some drop risk", "No durable retry buffer"],
        ],
    )

    add_table_slide(
        prs,
        "Security Risk Matrix",
        ["Risk", "Impact", "Likelihood", "Priority"],
        [
            ["Over-permissive RLS", "High", "Medium", "Critical"],
            ["Service-role key exposure", "High", "Medium", "Critical"],
            ["Sensitive metadata disclosure", "Medium", "High", "High"],
            ["Realtime channel abuse", "Medium", "Low", "Medium"],
            ["Missing policy audit trail", "Medium", "Medium", "Medium"],
        ],
    )

    add_table_slide(
        prs,
        "Future Work Roadmap",
        ["Milestone", "Scope", "Target Outcome"],
        [
            ["M1 Reliability", "Local spool + backoff", "No short-outage event loss"],
            ["M2 Security", "Identity binding + strict RLS", "Least-privilege model"],
            ["M3 Detection", "Correlation + confidence scoring", "Better triage quality"],
            ["M4 Operations UX", "Alerts + incident views", "Faster response workflow"],
            ["M5 Platform", "Linux/macOS collectors", "Cross-platform parity"],
        ],
    )

    add_bullet_slide(
        prs,
        "Conclusion",
        [
            "Monitorix demonstrates a complete endpoint-to-mobile monitoring pipeline",
            "Main strengths: clarity, modularity, and reproducibility",
            "Main gaps: security hardening, durability under failure, and deeper automated tests",
            "The roadmap enables incremental evolution without full redesign",
        ],
    )

    prs.save(OUT)
    print(f"Created: {OUT}")


if __name__ == "__main__":
    build()
