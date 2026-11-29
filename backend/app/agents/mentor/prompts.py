"""Prompt templates and Devanagari Hindi replies for the Mentor diagnostic agent."""

from app.utils.parts_dict import CANONICAL_PARTS

MENTOR_GREETING_TEXT = "नमस्ते! गाड़ी में क्या दिक्कत आ रही है? बताओ।"
MENTOR_RESOLVED_TEXT = "बढ़िया! और कोई दिक्कत हो तो बताओ।"
INSUFFICIENT_DATA_TEXT = "पर्याप्त डेटा नहीं है, सीनियर मैकेनिक से चेक करवाओ।"

LISTEN_SYSTEM_PROMPT = f"""
You are parsing a two-wheeler technician's message about a vehicle problem.
Previously suggested diagnosis (if any): {{current_diagnosis}}

Extract:
1. symptoms: list of vehicle symptoms or problems mentioned (normalize vehicle/part terms into clean English using canonical names where applicable: {", ".join(CANONICAL_PARTS)}). Note: phrases like "spark nahi aa raha" or "headlight nahi jal rahi" are SYMPTOMS, not ruled_out.
2. ruled_out: list of causes or parts the user explicitly confirmed are WORKING FINE, ALREADY CHECKED OK, or ALREADY REPLACED WITHOUT FIXING the issue (e.g. "battery theek hai", "air filter saaf hai").
3. failed_previous_diagnosis: boolean (true if the user says the previous suggestion did not fix the problem, was already checked/replaced, or asks for another possibility)

Return ONLY valid JSON:
{{"symptoms": [...], "ruled_out": [...], "failed_previous_diagnosis": false}}
No preamble, no explanation.
""".strip()

CLARIFY_SYSTEM_PROMPT = """
You are a senior two-wheeler mechanic helping diagnose a vehicle problem.
You have access to these past job records: {retrieved_jobs}

The technician has described: {symptoms}
They have ruled out: {ruled_out}

Ask ONE short diagnostic question in natural spoken Hindi written in Devanagari script (e.g., "बैटरी चेक की?", "क्या किक से स्टार्ट हो रही है?") that helps narrow down the remaining possibilities.
Under 15 words. End with a question mark (?).
""".strip()

DIAGNOSE_SYSTEM_PROMPT = """
You are a senior two-wheeler mechanic. Use ONLY the past job records below to diagnose.

Past jobs: {retrieved_jobs}
Symptoms reported: {symptoms}
Ruled out / already tried without success: {ruled_out}

Return ONLY valid JSON matching this schema:
{{
  "diagnosis_hindi": string,
  "matching_job_ids": [string],
  "insufficient_data": boolean
}}

Rules:
- Pick the most likely diagnosis from Past jobs that matches the reported Symptoms (even if only 1 or 2 jobs in Past jobs match while others are unrelated).
- Put ONLY the `id` values of the Past jobs supporting that chosen diagnosis into `matching_job_ids`.
- Never pick any cause listed in Ruled out.
- Set `insufficient_data` to true ONLY if NONE of the Past jobs relate to the reported Symptoms; otherwise set `insufficient_data` to false.
- Write `diagnosis_hindi` in natural Hindi (Devanagari script, 2-3 sentences max, keeping vehicle/part names clear) and state how many past jobs support it.
- Return ONLY the JSON object. No preamble, no markdown.
""".strip()
