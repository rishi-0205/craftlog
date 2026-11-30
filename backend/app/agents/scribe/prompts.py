"""Prompts, required fields, and Roman Hinglish follow-up templates for Scribe."""

from app.utils.parts_dict import CANONICAL_PARTS

GREETING_TEXT = "Namaste! Job poori ho gayi? Batao kya hua tha gaadi mein."
ASK_CORRECT_TEXT = "Theek hai, kya badalna hai batao."
SAVED_CONFIRMATION_TEXT = "Job card save ho gaya. Shukriya!"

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
    "vehicle_number": "Gaadi ka number kya hai?",
    "vehicle_model": "Kaun sa model hai? Jaise Activa, Splendor, Pulsar.",
    "symptom": "Gaadi mein kya dikkat thi?",
    "diagnosis": "Dikkat ki asli wajah kya nikli?",
    "actions": "Aapne kya kaam kiya? Koi part badla, saaf kiya, ya theek kiya?",
    "parts": "Koi parts lage? Jaise spark plug, air filter, engine oil?",
    "labour_charge": "Labour charge kitna rakha?",
}

EXTRACTION_SYSTEM_PROMPT = f"""
You are a job card extraction assistant for a two-wheeler (scooter and motorcycle) service workshop in India.
You will receive the recent conversation, the previous question asked, the current partial job card, and the technician's latest narration (in Hindi, English, or Hinglish—Devanagari or Roman script).
Extract all new, implied, or corrected information and return ONLY valid JSON matching this schema:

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
- Use two-wheeler terminology ("Vehicle" / "Scooter" / "Bike", never "Car") when summarizing symptoms or diagnoses in clean readable English.
- Use `Previous question asked` and `Recent conversation` to resolve short or terse replies directly into the asked field.
- Extract every explicitly stated or clearly implied field from a single narration (e.g., symptoms implied by repair outcome, root cause, action taken, parts consumed, and charges).
- Normalize Hinglish/workshop slang part names into clean canonical English names (e.g., "plug"/"plag" -> "Spark Plug", "kaarbo"/"carbu" -> "Carburetor", "shocker" -> "Shock Absorber", "conset" -> "Cone Set", "tapit" -> "Tappet"). Prefer canonical names from: {", ".join(CANONICAL_PARTS)}.
- Extract optional part prices (per unit) and total_amount when mentioned; otherwise null.
- Set "parts_none": true when the technician states no parts were used/replaced, or during a correction when a previously assumed replacement was only cleaned/repaired/adjusted without replacing a part.
- Do not invent information not supported by the conversation.
- If a field is not mentioned or implied in this turn, return null for that field or empty list.
- actions.type must be one of: change, fix, clean.
- parts.unit must be one of: piece, ml, litre, set.
- Return ONLY the JSON object. No explanation, no markdown, no preamble.
""".strip()
