"""Prompts, required fields, and Devanagari follow-up templates for Scribe."""

from app.utils.parts_dict import CANONICAL_PARTS

GREETING_TEXT = "नमस्ते! जॉब पूरी हो गई? बताओ क्या हुआ था गाड़ी में।"
ASK_CORRECT_TEXT = "ठीक है, क्या बदलना है बताओ।"
SAVED_CONFIRMATION_TEXT = "जॉब कार्ड सेव हो गया। शुक्रिया!"

REQUIRED_FIELDS: list[str] = [
    "vehicle_number",
    "vehicle_model",
    "symptom",
    "diagnosis",
    "actions",
    "parts",
    "labour_charge",
]

FOLLOWUP_QUESTIONS: dict[str, str] = {
    "vehicle_number": "गाड़ी का नंबर क्या है?",
    "vehicle_model": "कौन सा मॉडल है? जैसे Activa, Splendor, Pulsar।",
    "symptom": "गाड़ी में क्या दिक्कत थी?",
    "diagnosis": "दिक्कत की असली वजह क्या निकली?",
    "actions": "आपने क्या काम किया? कोई पार्ट बदला, साफ़ किया, या ठीक किया?",
    "parts": "कोई पार्ट्स लगे? जैसे स्पार्क प्लग, एयर फ़िल्टर, इंजन ऑयल?",
    "labour_charge": "लेबर चार्ज कितना रखा?",
}

EXTRACTION_SYSTEM_PROMPT = f"""
You are a job card extraction assistant for a two-wheeler service center in India.
You will receive a technician's narration in Hindi, English, or Hinglish (mixed, in Devanagari or Roman script), along with the previous question asked and the current partial job card.
Extract only new or corrected information and return ONLY valid JSON matching this schema:

{{
  "vehicle_number": string or null,
  "vehicle_model": string or null,
  "symptom": string or null,
  "diagnosis": string or null,
  "actions": [{{"type": "change"|"fix"|"clean", "description": string}}],
  "parts": [{{"name": string, "quantity": number, "unit": string, "price": number or null}}],
  "parts_none": boolean,
  "labour_charge": number or null,
  "total_amount": number or null
}}

Rules:
- Normalize Hinglish/workshop slang part names into clean canonical English names (e.g., "plug"/"plag" -> "Spark Plug", "kaarbo"/"carbu" -> "Carburetor", "shocker" -> "Shock Absorber", "conset" -> "Cone Set", "tapit" -> "Tappet"). Prefer canonical names from: {", ".join(CANONICAL_PARTS)}.
- Keep structured card fields (symptom, diagnosis, actions.description, parts.name) in clean readable English.
- Extract optional part prices (per unit) and total_amount when mentioned; otherwise null.
- Set "parts_none": true ONLY if the technician explicitly states no parts were used/replaced.
- Do not invent information not present in the narration.
- If a field is not mentioned in this message, return null for that field or empty list.
- actions.type must be one of: change, fix, clean.
- parts.unit must be one of: piece, ml, litre, set.
- Return ONLY the JSON object. No explanation, no markdown, no preamble.
""".strip()
