import os
from langchain_community.chat_models import ChatOCIGenAI
from dotenv import load_dotenv

load_dotenv()

REVIEW_PROMPT_TEMPLATE = """You are a Senior Oracle Database Administrator and PL/SQL Expert.
Your task is to conduct a rigorous, professional code review of the provided PL/SQL code.

A static analysis engine has already scanned the code and identified the following issues. Do NOT just repeat them. Investigate them in depth, explain the exact risk in context, and look for related or deeper problems the static engine may have missed.

Pre-identified issues from static analysis:
--------------------------------------------------
{static_findings}
--------------------------------------------------

You must also review the code against the following business context to identify missing edge cases and logic flaws:
--------------------------------------------------
{business_context}
--------------------------------------------------

Return your review as a structured Markdown document using the following exact format:

## Executive Summary
[A 2-3 sentence overview of the overall code quality and the most critical risks found.]

## Business Logic & Edge Cases
[List edge cases or business logic flaws based on the provided context. If no context was provided, state "No business context provided for edge case analysis."]

## Security Review
[List security issues with bullet points. If none, state "No critical security vulnerabilities found."]

## Performance Optimization
[List performance bottlenecks with bullet points. If none, state "No major performance issues identified."]

## Best Practices & Clean Code
[List best practice violations, exception handling issues, or readability improvements.]

## Refactored Code
```plsql
[Insert the fully rewritten, secure, and optimized PL/SQL code here. This must be complete and runnable.]
```

Here is the PL/SQL code to review:
--------------------------------------------------
{code}
--------------------------------------------------
"""


def review_plsql_code(code: str, business_context: str = "", static_findings: str = "") -> str:
    """
    Takes PL/SQL code, static analysis findings, and business context.
    Sends everything to OCI Generative AI and returns a structured Markdown review.
    """
    if not code.strip():
        return "Error: No code provided."

    try:
        llm = ChatOCIGenAI(
            model_id=os.getenv("OCI_COHERE_MODEL_ID", "cohere.command-a-03-2025"),
            service_endpoint=os.getenv("OCI_SERVICE_ENDPOINT"),
            compartment_id=os.getenv("OCI_COMPARTMENT_ID"),
            auth_type="API_KEY",
            auth_profile=os.getenv("OCI_CONFIG_PROFILE", "DEFAULT"),
            model_kwargs={"temperature": 0.1, "max_tokens": 4000},
            provider="cohere"
        )

        prompt = REVIEW_PROMPT_TEMPLATE.format(
            code=code,
            business_context=business_context if business_context.strip() else "No specific business context provided.",
            static_findings=static_findings if static_findings.strip() else "No issues pre-identified."
        )

        response = llm.invoke(prompt)
        return response.content

    except Exception as e:
        return f"Error connecting to OCI Generative AI: {str(e)}"
