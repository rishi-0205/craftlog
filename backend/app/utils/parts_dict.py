"""Colloquial workshop slang to canonical two-wheeler part names."""

import re

PARTS_SYNONYMS: dict[str, str] = {
    "plug": "Spark Plug",
    "plag": "Spark Plug",
    "spark plug": "Spark Plug",
    "sparkplug": "Spark Plug",
    "kaarbo": "Carburetor",
    "carbu": "Carburetor",
    "karbo": "Carburetor",
    "carburetor": "Carburetor",
    "carburettor": "Carburetor",
    "air filter": "Air Filter",
    "oil filter": "Oil Filter",
    "chain": "Drive Chain",
    "belt": "Drive Belt",
    "battery": "Battery",
    "brake pad": "Brake Pad",
    "brake pads": "Brake Pad",
    "disc pad": "Brake Pad",
    "brake shoe": "Brake Shoe",
    "tyre": "Tyre",
    "tire": "Tyre",
    "headlight": "Headlight Bulb",
    "headlight bulb": "Headlight Bulb",
    "indicator": "Indicator Bulb",
    "indicator bulb": "Indicator Bulb",
    "engine oil": "Engine Oil",
    "coolant": "Coolant",
    "clutch cable": "Clutch Cable",
    "clutch plate": "Clutch Plate",
    "clutch disk": "Clutch Plate",
    "brake cable": "Brake Cable",
    "accelerator cable": "Accelerator Cable",
    "throttle cable": "Accelerator Cable",
    "fuel filter": "Fuel Filter",
    "petcock": "Fuel Valve",
    "fuel valve": "Fuel Valve",
    "shock": "Shock Absorber",
    "shocker": "Shock Absorber",
    "shock absorber": "Shock Absorber",
    "conset": "Cone Set",
    "cone set": "Cone Set",
    "tapit": "Tappet",
    "tappet": "Tappet",
}

CANONICAL_PARTS: list[str] = sorted(set(PARTS_SYNONYMS.values()))

_SORTED_TERMS = sorted(PARTS_SYNONYMS.keys(), key=len, reverse=True)
_TRANSCRIPT_PATTERN = re.compile(
    r"\b(" + "|".join(re.escape(term) for term in _SORTED_TERMS) + r")\b",
    flags=re.IGNORECASE,
)


def normalize_part_name(raw: str) -> str:
    """Normalize a raw or colloquial part name to its canonical English form."""
    cleaned = raw.strip()
    if not cleaned:
        return cleaned
    return PARTS_SYNONYMS.get(cleaned.lower(), cleaned.title())


def normalize_transcript(transcript: str) -> str:
    """Replace known colloquial part names in text using word-boundary matching."""
    if not transcript:
        return transcript

    def _replace(match: re.Match[str]) -> str:
        return PARTS_SYNONYMS[match.group(0).lower()]

    return _TRANSCRIPT_PATTERN.sub(_replace, transcript)
