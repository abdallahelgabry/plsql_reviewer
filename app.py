import streamlit as st
import difflib
import re
import time
from reviewer import review_plsql_code
from static_analyzer import analyze, format_for_prompt

st.set_page_config(page_title="AI PL/SQL Code Reviewer", layout="wide")

st.markdown(
    """
    <div style='text-align: center; margin-bottom: 30px;'>
        <h1>PL/SQL Code Reviewer</h1>
        <p style='color: gray;'>Powered by Cohere Command-A</p>
    </div>
    """,
    unsafe_allow_html=True
)

st.write("Paste your PL/SQL code and explain the business context. The app runs a static analysis first, then sends everything to OCI Generative AI for a deep review.")

input_method = st.radio("Choose Input Method:", ["Paste Code", "Upload .sql File"])

plsql_code = ""

if input_method == "Paste Code":
    plsql_code = st.text_area("Enter your PL/SQL Code here:", height=300, placeholder="CREATE OR REPLACE PROCEDURE...")
else:
    uploaded_file = st.file_uploader("Upload a PL/SQL file", type=["sql", "txt"])
    if uploaded_file is not None:
        plsql_code = uploaded_file.getvalue().decode("utf-8")
        st.code(plsql_code, language="sql")

st.markdown("### Business Context")
business_context = st.text_area(
    "Explain what this code is supposed to do (Optional). The AI uses this to find missing edge cases:",
    height=100,
    placeholder="Example: This procedure runs at month-end to calculate employee bonuses. It should ignore employees who joined after the 15th."
)

if st.button("Review Code", type="primary"):
    if not plsql_code.strip():
        st.warning("Please provide some PL/SQL code to review.")
    else:
        st.markdown("---")
        st.markdown("### Step 1: Static Analysis")

        issues = analyze(plsql_code)
        static_findings_prompt = format_for_prompt(issues)

        if issues:
            severity_colors = {
                "CRITICAL": "#ff4b4b",
                "HIGH":     "#ff8c00",
                "MEDIUM":   "#ffd700",
                "LOW":      "#4caf50",
            }

            cols = st.columns(4)
            severity_counts = {"CRITICAL": 0, "HIGH": 0, "MEDIUM": 0, "LOW": 0}
            for issue in issues:
                severity_counts[issue.severity] = severity_counts.get(issue.severity, 0) + 1

            labels = ["CRITICAL", "HIGH", "MEDIUM", "LOW"]
            for col, label in zip(cols, labels):
                count = severity_counts.get(label, 0)
                color = severity_colors[label]
                col.markdown(
                    f"<div style='background:{color};padding:12px;border-radius:8px;text-align:center;'>"
                    f"<strong style='color:white;font-size:1.1rem;'>{label}</strong><br>"
                    f"<span style='color:white;font-size:1.8rem;font-weight:bold;'>{count}</span></div>",
                    unsafe_allow_html=True
                )

            st.markdown("")
            for issue in issues:
                color = severity_colors.get(issue.severity, "#ccc")
                loc = f" — Line {issue.line_number}" if issue.line_number else ""
                st.markdown(
                    f"<div style='border-left:4px solid {color};padding:8px 12px;margin-bottom:6px;background:#1e1e1e;border-radius:4px;'>"
                    f"<strong style='color:{color};'>[{issue.severity}] {issue.category}{loc}</strong><br>"
                    f"<span style='color:#ddd;'>{issue.description}</span></div>",
                    unsafe_allow_html=True
                )
        else:
            st.success("No issues found by the static analysis engine.")

        st.markdown("---")
        st.markdown("### Step 2: AI Deep Review")

        with st.spinner("Sending to OCI Generative AI for deep review..."):
            review_result = review_plsql_code(plsql_code, business_context, static_findings_prompt)

        refactored_code = None
        match = re.search(r"```(?:plsql|sql)?\s*([\s\S]+?)```", review_result, re.IGNORECASE)
        if match:
            refactored_code = match.group(1).strip()

        st.markdown(review_result)

        if refactored_code:
            st.markdown("---")
            st.markdown("### Step 3: Diff — Original vs Refactored")

            original_lines = plsql_code.strip().splitlines(keepends=True)
            refactored_lines = refactored_code.strip().splitlines(keepends=True)

            diff = list(difflib.unified_diff(
                original_lines,
                refactored_lines,
                fromfile="Original",
                tofile="Refactored",
                lineterm=""
            ))

            if diff:
                diff_text = "\n".join(diff)
                st.code(diff_text, language="diff")
            else:
                st.info("The refactored code is identical to the original.")
