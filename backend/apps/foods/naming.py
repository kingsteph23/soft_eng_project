"""Telling when two foods are versions of "the same food", and choosing how to show an amount.

USDA lists many foods twice (once in SR Legacy, once in FNDDS) or with only cosmetic differences
in the name ("Bananas, raw" / "Banana, raw"). Foods are NEVER merged: every version keeps its
own row and its own nutrition. Versions whose names match after evening out those differences
are only GROUPED: search shows them as one result with its other versions listed underneath,
and automatic plans count them as one food for variety. Foods with different names (apple pie,
pumpkin pie) are never grouped, and a user's own custom foods are never grouped with anything.
"""

import re

PROGRAM_NOTE = re.compile(r"\(includes foods for usda'?s food distribution program\)")
NOT_SPECIFIED = re.compile(r"\bns as to [^,]*|\bnfs\b|\bnot further specified\b")
WORD = re.compile(r"[a-z0-9]+")


def same_food_key(name: str) -> str:
    """A key that is equal for names that differ only in plurals, punctuation, case, USDA's
    "NFS" / "NS as to ..." codes and its program note."""
    text = PROGRAM_NOTE.sub(" ", name.lower())
    text = NOT_SPECIFIED.sub(" ", text)
    words = []
    for word in WORD.findall(text):
        if len(word) > 3 and word.endswith("es") and word[-3] in "sxz":
            word = word[:-2]  # boxes -> box
        elif len(word) > 3 and word.endswith("s") and not word.endswith("ss"):
            word = word[:-1]  # bananas -> banana
        words.append(word)
    return " ".join(words)


# --- Household portions ------------------------------------------------------------------------
# USDA portion descriptions that are not something a person would measure with.
NOT_A_MEASURE = ("not specified", "guideline", "as purchased", "yield from", "nlea serving")


def best_portion(portions, grams: float):
    """The household measure that describes `grams` most naturally (e.g. 1 burrito, 1 1/2 cups):
    a count close to a quarter, ideally between 1/2 and 3. `portions` are objects or dicts with
    description and gram_weight. Returns the chosen one, or None (then show grams)."""
    best, best_score = None, None
    for portion in portions:
        description = _get(portion, "description").lower()
        weight = float(_get(portion, "gram_weight") or 0)
        if weight <= 0 or any(word in description for word in NOT_A_MEASURE):
            continue
        count = grams / weight
        if not 0.25 <= count <= 4:
            continue
        score = abs(count - round(count * 4) / 4) * 4  # 0 when it is a clean quarter
        score += 0 if 0.5 <= count <= 3 else 1
        score += abs(count - 1) * 0.1  # prefer counts near 1
        if best_score is None or score < best_score:
            best, best_score = portion, score
    return best


def _get(portion, field):
    return portion[field] if isinstance(portion, dict) else getattr(portion, field)
