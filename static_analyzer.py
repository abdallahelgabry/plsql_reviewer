import re
from dataclasses import dataclass
from typing import List


@dataclass
class AnalysisIssue:
    severity: str  # CRITICAL, HIGH, MEDIUM, LOW
    category: str
    description: str
    line_number: int = None


# Rules: each rule is a tuple of (pattern, severity, category, description)
RULES = [
    (
        r"\bSELECT\s+\*",
        "MEDIUM",
        "Performance",
        "SELECT * detected. Always select only required columns to reduce network I/O and avoid implicit dependency on table structure.",
    ),
    (
        r"\bCOMMIT\b",
        "CRITICAL",
        "Transaction Control",
        "COMMIT found inside the procedure body. Committing inside a reusable procedure removes the caller's ability to roll back, which can leave data in an inconsistent state.",
    ),
    (
        r"\bROLLBACK\b",
        "HIGH",
        "Transaction Control",
        "ROLLBACK found inside the procedure body. Transaction control should be managed by the calling application, not within reusable procedures.",
    ),
    (
        r"WHEN\s+OTHERS\s+THEN\s*\n?\s*NULL",
        "CRITICAL",
        "Exception Handling",
        "WHEN OTHERS THEN NULL detected. This silently swallows all exceptions, making bugs impossible to diagnose in production.",
    ),
    (
        r"WHEN\s+OTHERS\b(?!.*RAISE)(?!.*SQLERRM)(?!.*LOG)",
        "HIGH",
        "Exception Handling",
        "WHEN OTHERS handler does not re-raise, log, or record SQLERRM. Errors may be silently lost.",
    ),
    (
        r"(?i)(password|passwd|pwd|secret|api_key)\s*[:=]\s*['\"][^'\"]+['\"]",
        "CRITICAL",
        "Security",
        "Hardcoded credential detected. Passwords and secrets must never be hardcoded in PL/SQL source code.",
    ),
    (
        r"EXECUTE\s+IMMEDIATE\s+['\"].*\|\|",
        "CRITICAL",
        "Security",
        "Dynamic SQL built with string concatenation (||) inside EXECUTE IMMEDIATE. This is a SQL Injection vulnerability. Use bind variables instead.",
    ),
    (
        r"\bFOR\b.+\bLOOP\b[\s\S]{0,500}?\bINSERT\b|\bFOR\b.+\bLOOP\b[\s\S]{0,500}?\bUPDATE\b|\bFOR\b.+\bLOOP\b[\s\S]{0,500}?\bDELETE\b",
        "HIGH",
        "Performance",
        "DML statement (INSERT/UPDATE/DELETE) detected inside a FOR loop. Use BULK COLLECT with FORALL to process rows in bulk and reduce context switches between SQL and PL/SQL engines.",
    ),
    (
        r"\bSELECT\b(?!.*\bINTO\b)(?!.*\bFROM\b.*\bWHERE\b.*\bROWNUM\b)",
        "LOW",
        "Performance",
        "Consider whether queries returning large result sets need pagination with ROWNUM or FETCH FIRST.",
    ),
    (
        r"(?i)\bGRANT\s+\bALL\b",
        "HIGH",
        "Security",
        "GRANT ALL detected. Granting all privileges violates the principle of least privilege.",
    ),
    (
        r"(?i)\bAUTONOMOUS_TRANSACTION\b",
        "MEDIUM",
        "Transaction Control",
        "PRAGMA AUTONOMOUS_TRANSACTION detected. This commits independently of the parent transaction, which can cause data inconsistencies if not used carefully.",
    ),
]


def analyze(code: str) -> List[AnalysisIssue]:
    """
    Runs all static analysis rules against the provided PL/SQL code.
    Returns a list of AnalysisIssue objects sorted by severity.
    """
    issues = []
    lines = code.split("\n")

    for pattern, severity, category, description in RULES:
        # Check line by line
        for i, line in enumerate(lines, start=1):
            if re.search(pattern, line, re.IGNORECASE):
                issues.append(
                    AnalysisIssue(
                        severity=severity,
                        category=category,
                        description=description,
                        line_number=i,
                    )
                )
                break
        else:
            if re.search(pattern, code, re.IGNORECASE | re.MULTILINE):
                issues.append(
                    AnalysisIssue(
                        severity=severity,
                        category=category,
                        description=description,
                        line_number=None,
                    )
                )

    # Sort by severity
    severity_order = {"CRITICAL": 0, "HIGH": 1, "MEDIUM": 2, "LOW": 3}
    issues.sort(key=lambda x: severity_order.get(x.severity, 99))

    return issues


def format_for_prompt(issues: List[AnalysisIssue]) -> str:
    """
    Formats the static analysis issues into a string to inject into the AI prompt.
    """
    if not issues:
        return "No static analysis issues detected."

    lines = ["The following issues were pre-identified by a static analysis engine:"]
    for issue in issues:
        loc = f" (Line {issue.line_number})" if issue.line_number else ""
        lines.append(f"- [{issue.severity}] {issue.category}{loc}: {issue.description}")

    lines.append("\nPlease investigate these issues in depth and look for related problems the static engine may have missed.")
    return "\n".join(lines)
