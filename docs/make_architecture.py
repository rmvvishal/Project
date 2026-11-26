import matplotlib.pyplot as plt
from matplotlib.patches import FancyBboxPatch
fig, ax = plt.subplots(figsize=(11, 3.4)); ax.axis("off"); ax.set_xlim(0, 110); ax.set_ylim(0, 34)
def box(x, y, w, h, title, sub, fc):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle="round,pad=0.4,rounding_size=1.5", fc=fc, ec="#264653", lw=1.2))
    ax.text(x + w/2, y + h - 3.2, title, ha="center", va="top", fontsize=10.5, weight="bold", color="#1d3557")
    ax.text(x + w/2, y + h - 7.4, sub, ha="center", va="top", fontsize=8, color="#333", linespacing=1.35)
def arrow(x1, y1, x2, y2, label=""):
    ax.annotate("", (x2, y2), (x1, y1), arrowprops=dict(arrowstyle="-|>", color="#264653", lw=1.4))
    if label: ax.text((x1+x2)/2, (y1+y2)/2 + 1.2, label, ha="center", fontsize=7.5, color="#555")
box(1, 9, 15, 17, "Lab PDFs", "any lab, any\nyear, SI or\nconventional\nunits", "#f1faee")
box(21, 18, 19, 13, "Rule extractor", "known layouts\nworks offline", "#e9f5f2")
box(21, 2, 19, 13, "LLM extractor", "unseen layouts\nmust cite a line no.", "#fff4e6")
box(46, 6, 21, 23, "Verifier", "line exists · name on line\nvalue on line (not the range)\nunit printed + known\nphysiologically possible\nno conflicting duplicate", "#e63946" + "22")
box(73, 18, 16, 13, "Timeline", "trends +\nearly warnings", "#e9f5f2")
box(73, 2, 16, 13, "Explainer", "LLM writes in\nTamil/Hindi/…", "#fff4e6")
box(94, 2, 15, 13, "Number guard", "every number\nmust be verified", "#e63946" + "22")
box(94, 18, 15, 13, "User", "results with\nsource line +\ndoctor questions", "#f1faee")
arrow(16, 20, 21, 24); arrow(16, 15, 21, 9)
arrow(40, 24, 46, 21); arrow(40, 9, 46, 13)
arrow(67, 21, 73, 24, "verified"); arrow(67, 13, 73, 9)
arrow(89, 24, 94, 24); arrow(89, 9, 94, 9); arrow(101.5, 15, 101.5, 18)
ax.text(56.5, 4.2, "rejected claims → Trust log", ha="center", fontsize=7.5, color="#e63946", style="italic")
plt.tight_layout(); plt.savefig("docs/architecture.png", dpi=200, bbox_inches="tight")
