"""Build docs/ReportSaathi_writeup.pdf.   Usage: python docs/make_writeup.py [repo_url]"""
import json
import sys
from pathlib import Path

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (Image, KeepTogether, ListFlowable, ListItem, Paragraph, SimpleDocTemplate,
                                Spacer, Table, TableStyle)

ROOT = Path(__file__).resolve().parents[1]
REPO = sys.argv[1] if len(sys.argv) > 1 else "github.com/YOUR-USERNAME/reportsaathi"
R = json.loads((ROOT / "eval" / "results.json").read_text())

F = "/usr/share/fonts/truetype/dejavu/"
pdfmetrics.registerFont(TTFont("DV", F + "DejaVuSans.ttf"))
pdfmetrics.registerFont(TTFont("DVB", F + "DejaVuSans-Bold.ttf"))
pdfmetrics.registerFont(TTFont("DVI", F + "DejaVuSans-Oblique.ttf"))
pdfmetrics.registerFontFamily("DV", normal="DV", bold="DVB", italic="DVI", boldItalic="DVB")

INK, ACCENT, MUTED = colors.HexColor("#1d3557"), colors.HexColor("#e63946"), colors.HexColor("#5c677d")
body = ParagraphStyle("b", fontName="DV", fontSize=10.5, leading=15, textColor=colors.HexColor("#222"),
                      alignment=TA_LEFT, spaceAfter=5)
small = ParagraphStyle("s", parent=body, fontSize=9, leading=12.5, textColor=MUTED)
h1 = ParagraphStyle("h1", fontName="DVB", fontSize=21, leading=25, textColor=INK, spaceAfter=2)
sub = ParagraphStyle("sub", parent=body, fontSize=11.5, leading=16, textColor=MUTED, spaceAfter=2)
h2 = ParagraphStyle("h2", fontName="DVB", fontSize=12.5, leading=16, textColor=INK, spaceBefore=9, spaceAfter=4, keepWithNext=1)
cell = ParagraphStyle("c", parent=body, fontSize=9.5, leading=12.5, spaceAfter=0)
cellb = ParagraphStyle("cb", parent=cell, fontName="DVB")


def P(t, s=body):
    return Paragraph(t, s)


def bullets(items):
    return ListFlowable([ListItem(P(i), leftIndent=12, value="•") for i in items], bulletType="bullet",
                        start="•", leftIndent=12, bulletFontName="DV", bulletFontSize=9, spaceAfter=4)


def img(path, width):
    from reportlab.lib.utils import ImageReader
    w, h = ImageReader(str(path)).getSize()
    return Image(str(path), width=width, height=width * h / w)


vs = R["verifier_stress_test"]
ng = R["number_guard"]
ex = R["extraction"]
pct = lambda x: f"{x * 100:.0f}%" if x in (0, 1) else f"{x * 100:.1f}%"

story = [
    P("ReportSaathi", h1),
    P("Understand your family's lab reports without trusting an AI blindly", sub),
    P(f"Vishal K R  ·  IIT Madras, B.Tech Engineering Design + M.Tech Automotive Engineering (2027)  ·  "
      f"<font color='#e63946'>{REPO}</font>", small),
    Spacer(1, 6),

    P("The problem", h2),
    P("In most Indian families, blood-test reports end up as PDFs scattered across WhatsApp chats. Every lab "
      "prints them differently: <i>FBS</i>, <i>Glucose Fasting</i> and <i>Fasting Blood Sugar</i> are the same "
      "test; one lab reports in mg/dL, another in mmol/L. Two things go wrong."),
    bullets([
        "<b>Nobody looks across years.</b> A single report says only \"normal\" or \"high\". It cannot say "
        "\"HbA1c has risen in three consecutive reports and, at this rate, crosses the prediabetic line in about "
        "8 months.\" That is the moment when lifestyle change helps most, and it is invisible on any one report.",
        "<b>Chatbots are not safe here.</b> Pasting a report into an LLM gives a fluent explanation, but a model "
        "can misread a value, confuse units, or invent a number. In health, one confident wrong number is worse "
        "than no answer.",
    ]),

    P("The idea: the AI proposes, code verifies", h2),
    P("ReportSaathi never treats the language model as the source of truth. LLMs do what they are good at: reading "
      "unfamiliar layouts and explaining in plain language, including Tamil, Hindi, Kannada, Telugu and Malayalam. "
      "Deterministic code decides what is <i>true</i>, and only verified facts reach the user."),
    img(ROOT / "docs" / "architecture.png", 174 * mm),
    Spacer(1, 4),
    bullets([
        "<b>Every value is traceable.</b> Each result is shown with the exact report line it came from. An extractor "
        "(rule-based or LLM) must cite a line number, and the verifier checks six things: the line exists; the "
        "test's name is on it; the value is printed on it, <i>outside</i> the reference-range text; the unit is "
        "printed and recognised; the value is physiologically possible; and no conflicting duplicate exists.",
        "<b>Status is arithmetic, not opinion.</b> Low / normal / high is computed from the report's own printed "
        "range after unit conversion. The LLM never decides it.",
        "<b>Early warnings, not just flags.</b> Reports are aligned by date and a trend line is fitted, so a value "
        "that is still \"normal\" but steadily heading out of range is surfaced months earlier.",
        "<b>A number guard on explanations.</b> Every number in the AI's explanation must exist in the verified "
        "facts; otherwise the whole answer is discarded and a safe template is shown, with the reason logged.",
        "<b>Nothing disappears silently.</b> A Trust log shows every blocked claim and why. It also works fully "
        "offline, and the AI steps are optional upgrades.",
    ]),

    P("Results", h2),
    P(f"I could not use real patient reports, so I wrote a generator for synthetic reports in three Indian lab "
      f"layouts, with ground truth. It includes the traps real reports have: SI units, alias names, H/L flags, "
      f"missing ranges, and interpretation tables that repeat test names with other numbers. To test the "
      f"verifier, I took {vs['changed_value']['corrupted']} correct results from {ex['reports']} reports and "
      f"corrupted them the way LLMs typically fail:"),
]

rows = [[P("Simulated LLM error", cellb), P("Cases", cellb), P("Blocked", cellb)]]
for k, label in [("changed_value", "Value changed (×0.7 to ×1.5)"), ("decimal_slip", "Decimal slip (×10)"),
                 ("wrong_line", "Cites the wrong line"), ("invented_test", "Invents a test not on the report"),
                 ("wrong_unit", "Wrong unit (e.g. mg/dL ↔ mmol/L)")]:
    rows.append([P(label, cell), P(str(vs[k]["corrupted"]), cell), P(f"<b>{pct(vs[k]['rate'])}</b>", cell)])
c = vs["clean_results_wrongly_blocked"]
rows.append([P("<i>Correct results wrongly blocked</i>", cell), P(str(c["clean"]), cell),
             P(f"<b>{pct(c['rate'])}</b>", cell)])
rows.append([P("Number guard: explanations with an invented number", cell), P(str(ng["fabricated_explanations"]), cell),
             P(f"<b>{pct(ng['block_rate'])}</b>", cell)])
t = Table(rows, colWidths=[112 * mm, 28 * mm, 28 * mm])
t.setStyle(TableStyle([
    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#e9eef5")),
    ("LINEBELOW", (0, 0), (-1, -1), 0.4, colors.HexColor("#d0d7e2")),
    ("VALIGN", (0, 0), (-1, -1), "MIDDLE"), ("TOPPADDING", (0, 0), (-1, -1), 3.5),
    ("BOTTOMPADDING", (0, 0), (-1, -1), 3.5),
]))
story += [t, Spacer(1, 8),
          P("In the app: values that are still in range but drifting get an early warning "
            "(synthetic 4-year sample).", small),
          img(ROOT / "docs" / "crop_warnings.png", 165 * mm), Spacer(1, 2)]

story += [
    P("What failed, and what I learned", h2),
    P("The first version was <b>not</b> perfect: it blocked 570 of 571 changed values and 437 of 441 invented "
      "tests. Looking at the escapes showed two failure modes I hadn't anticipated."),
    bullets([
        "<b>Reading the limit as the value.</b> On <font face='DV' color='#1d3557'>HbA1c : 7.1 % (Ref: &lt; 5.7)</font>, "
        "a fabricated value of 5.7 passed, because 5.7 <i>is</i> printed on the line. Fix: the value must appear "
        "outside the reference-range text.",
        "<b>Names inside names.</b> \"Cholesterol\" matched inside \"HDL Cholesterol\", so an invented Total "
        "Cholesterol passed. Fix: mask other tests' longer names before matching.",
    ]),
    P(f"Both fixes are now locked in with unit tests. The number guard still lets {100 - ng['block_rate'] * 100:.1f}% "
      "of fabrications through: it checks that a number <i>exists</i> in the verified facts, not that it is "
      "attached to the <i>right</i> test. That gap is the most important next step. The lesson I took away is "
      "that <b>a demo shows that something works, but only an evaluation shows how it fails</b>. In health AI, "
      "the failures are the part that matters."),
    P(f"Honest limits: the data is synthetic; rule extraction scores {pct(ex['recall'])} only because these are the "
      "layouts it was written for (unseen layouts are what the LLM extractor and verifier are for); text PDFs only, "
      "since phone photos need OCR; 13 common tests; and it explains, it never diagnoses."),

    P("How I used AI", h2),
    P("I built ReportSaathi with <b>Claude (Anthropic)</b> as a pair-programmer, and most of the code came out of "
      "that collaboration. I used AI the same way the product uses it: for speed and breadth, while treating "
      "its output as a proposal. The evaluation harness, unit tests and stress tests exist so that neither the "
      "product's AI nor the AI that helped write it is taken on trust."),

    P("Why this matters beyond the project", h2),
    P("Healthcare AI only earns trust if every number it shows can be traced and every claim checked. The same "
      "pattern (LLM proposes, deterministic checks verify, a guard sits between the model and the patient) is "
      "what I would want inside any AI clinical assistant. The timeline idea also generalises: repeated "
      "measurements of the same person, read as a trajectory rather than snapshots, can show a body drifting "
      "toward disease before any single test turns red. That is the direction of lifetime health management that "
      "Bayosthiti is building toward, and it is the kind of problem I want to work on."),

    P("Next", h2),
    bullets([
        "OCR for photographed reports, which is how most Indian families actually receive them.",
        "Claim-level grounding: check that each sentence pairs the right number with the right test.",
        "Measure the LLM extractor on real, consented, de-identified reports from different labs.",
    ]),
    Spacer(1, 4),
    P(f"Code, tests, evaluation and a 4-year demo: <font color='#e63946'>{REPO}</font>  ·  "
      "run <font face='DV'>streamlit run app.py</font>", small),
]


def footer(canv, doc):
    canv.saveState()
    canv.setFont("DV", 8)
    canv.setFillColor(MUTED)
    canv.drawString(18 * mm, 10 * mm, "ReportSaathi · Vishal K R")
    canv.drawRightString(A4[0] - 18 * mm, 10 * mm, f"{doc.page}")
    canv.restoreState()


out = ROOT / "docs" / "ReportSaathi_writeup.pdf"
SimpleDocTemplate(str(out), pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm, topMargin=16 * mm,
                  bottomMargin=18 * mm, title="ReportSaathi - write-up", author="Vishal K R").build(
    story, onFirstPage=footer, onLaterPages=footer)
print("wrote", out)
