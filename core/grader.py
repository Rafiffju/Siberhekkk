"""
core/grader.py — QC Grade Calculator

Implements the Sima Arome quality grading standard.
Grade thresholds are read from config.py so they can be
adjusted without touching this logic.

Grades:
  A      → Premium quality — cleared for top-tier production
  B      → Standard quality — cleared for regular production
  C      → Below standard — requires supervisor sign-off
  REJECT → Failed critical threshold — quarantine immediately
"""

import config


def calculate_grade(
    ripeness:       int,
    colour:         int,
    defects:        int,
    foreign_matter: int,
    class_name:     str = "",
) -> str:
    """
    Return the QC grade string ("A", "B", "C", or "REJECT")
    for the given metric values.

    Args:
        ripeness:       0-100 ripeness index (higher = more ripe/optimal)
        colour:         0-100 colour consistency (higher = more uniform)
        defects:        0-100 defect index (higher = more defects, LOWER is better)
        foreign_matter: 0-100 foreign matter index (higher = more contamination)
        class_name:     Detected class name (used for keyword-based overrides)

    Returns:
        Grade string: "A", "B", "C", or "REJECT"
    """
    name = class_name.lower()

    # ── Keyword Override: rotten/busuk class detected directly ───
    ROTTEN_KEYWORDS = ("rotten", "busuk", "decay", "spoil", "rusak")
    if any(kw in name for kw in ROTTEN_KEYWORDS):
        return "REJECT"

    # ── Metric-based REJECT ──────────────────────────────────────
    if defects > config.GRADE_C["max_defects"] or foreign_matter > config.GRADE_C["max_foreign"]:
        return "REJECT"

    # ── Grade A ──────────────────────────────────────────────────
    ga = config.GRADE_A
    if (ripeness       >= ga["ripeness"]    and
        colour         >= ga["colour"]      and
        defects        <= ga["max_defects"] and
        foreign_matter <= ga["max_foreign"]):
        return "A"

    # ── Grade B ──────────────────────────────────────────────────
    gb = config.GRADE_B
    if (ripeness       >= gb["ripeness"]    and
        colour         >= gb["colour"]      and
        defects        <= gb["max_defects"] and
        foreign_matter <= gb["max_foreign"]):
        return "B"

    # ── Grade C ──────────────────────────────────────────────────
    gc = config.GRADE_C
    if (ripeness >= gc["ripeness"] and
        colour   >= gc["colour"]   and
        defects  <= gc["max_defects"]):
        return "C"

    return "REJECT"


def grade_description(grade: str) -> str:
    """Return a human-readable description for the given grade."""
    DESCRIPTIONS = {
        "A":      "LOLOS — Bahan baku memenuhi standar premium Sima Arome. Lanjutkan ke produksi.",
        "B":      "LOLOS — Kualitas standar. Cocok untuk produksi reguler.",
        "C":      "PERLU REVIEW — Kualitas di bawah standar. Minta persetujuan supervisor.",
        "REJECT": "DITOLAK — Bahan baku tidak memenuhi standar QC. Karantina & audit lot.",
        "—":      "Menunggu data inspeksi...",
    }
    return DESCRIPTIONS.get(grade, "Menunggu data inspeksi...")
