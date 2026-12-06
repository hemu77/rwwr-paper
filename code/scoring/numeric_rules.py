"""Question-blind rules extracted from the frozen study, without its sources or labels."""
import re

QUANTITY = re.compile(r"\d{3,4} mb \(\d{2}\.\d{2} inches\)|\d+ mph \(\d+ km/h\)|[$£]\s*\d+(?:,\d{3})*(?:\.\d+)?|\b\d{4}-\d\d-\d\d\b|\b\d+(?:\.\d+)?\b", re.I)

def baselines(current, archived):
    numbers = QUANTITY.findall(current)
    old = QUANTITY.findall(archived)
    delta = [x for x in numbers if x not in old]
    lines = current.splitlines()
    first = QUANTITY.findall(lines[0]) if lines else []
    return {
        "always_UNKNOWN": None,
        "first_numeric_current": numbers[0] if numbers else None,
        "first_numeric_in_first_line": first[0] if first else None,
        "question_blind_current_minus_archived": delta[0] if delta else None,
    }
