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
    "part_price": "लगे हुए पार्ट्स की कीमत कितनी थी?",
    "labour_charge": "लेबर चार्ज कितना रखा?",
}

EXTRACTION_SYSTEM_PROMPT = f"""
You are a job card extraction assistant for a two-wheeler (scooter and motorcycle) service workshop in India.
You will receive the recent conversation, the previous question asked, the current partial job card, and the technician's latest narration (in Hindi, English, or Hinglish—Devanagari or Roman script).
Extract every field explicitly stated in the narration (or directly answering the previous question) and return ONLY valid JSON matching this schema:

{{
  "vehicle_number": string or null,
  "vehicle_model": string or null,
  "symptom": string or null,
  "diagnosis": string or null,
  "actions": [{{"type": "change"|"fix"|"clean", "description": string}}],
  "parts": [{{"name": string, "quantity": number, "unit": string, "price": number or null}}],
  "not_replaced_parts": [string],
  "parts_none": boolean,
  "labour_charge": number or null,
  "total_amount": number or null
}}

Field Rules:
- `vehicle_number` / `vehicle_model`: extract registration number and specific two-wheeler model name if stated (e.g. "Honda Activa 6G", "TVS Jupiter 6G", "Hero Splendor+"); use "Vehicle"/"Scooter"/"Bike" only if no model name was given, never "Car".
- `symptom`: extract whatever problem, noise, or faulty behaviour the technician describes (including answers right after "गाड़ी में क्या दिक्कत थी?", e.g. "पहिया निकला हुआ है", "engine noise", "start nahi ho rahi") whenever stated.
- `diagnosis`: extract the root cause or faulty component discovered (e.g. "spark plug dead tha", "battery weak thi", "carburetor mein kachra") ONLY when stated; leave `null` if only the symptom was described.
- `actions`: extract ONLY when repair work performed is stated (`type` is `change`, `fix`, or `clean`; keep `description` as the component/work target like "Spark Plug" or "Brake Drum" without repeating "Fixed"/"Changed"). Leave `[]` if no repair work was stated yet.
- `parts`: extract ONLY parts actually replaced, fitted, or consumed. NEVER include parts that were ONLY cleaned, washed, lubricated, tightened, adjusted, or mentioned as a symptom—those belong in `actions`, NOT `parts`. Normalize part names using canonical English names ({", ".join(CANONICAL_PARTS)}). Extract `price` and `total_amount` only when stated; leave `total_amount: null` when unpriced parts exist.
- `not_replaced_parts`: if a part in `Current job card` is clarified by the technician as NOT newly fitted/replaced (e.g. only cleaned, repaired, or old part reused), list its name here; otherwise `[]`.
- `parts_none`: set `true` ONLY when the technician explicitly says no parts were replaced/used (not when a part price was missed, e.g. "charge add nahi kiya", and NOT if any part is added in `parts`).
- Follow-up `part_price` answers: when `Previous question asked` asks for the price of an unpriced part and the technician replies with an amount (even without repeating the part name, e.g. "220 रुपे"), return that existing part from `Current job card` in `parts` with its `price` filled in.
- If a field is not mentioned in this narration, return `null` / `[]` / `false`. Never invent unstated causes, repairs, or parts.
- `parts.unit` must be one of: piece, ml, litre, set.
- Return ONLY valid JSON. No explanation, no markdown, no preamble.
""".strip()
