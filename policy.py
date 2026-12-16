import json
import re

class InvalidEvidence(ValueError):
    pass

def token(p, key, pattern):
    value = p.get(key)
    if not isinstance(value, str) or len(value) > 128 or not re.fullmatch(pattern, value):
        raise InvalidEvidence(f"Invalid {key}.")
    return value

def choice(p, key, options):
    value = p.get(key)
    if not isinstance(value, str) or value not in options:
        raise InvalidEvidence(f"Invalid {key}.")
    return value

def integer(p, key, lower, upper):
    value = p.get(key)
    if type(value) is not int or not lower <= value <= upper:
        raise InvalidEvidence(f"{key} must be an integer between {lower} and {upper}.")
    return value

TITLE = "Returns Routing Desk"
INTRO = "Route synthetic returns by product class, tamper state and sale age. Decisions are recorded but never issue refunds."
FIELDS=[
 {"name":"rma","label":"Synthetic return ID","default":"RMA-1001"},
 {"name":"kind","label":"Product class","options":["general","battery","food"]},
 {"name":"condition","label":"Condition","options":["sealed","opened","damaged"]},
 {"name":"age","label":"Days from delivery","kind":"number","default":5},
]
def decide(p, history):
    rma=token(p,"rma",r"RMA-[0-9]{4,8}")
    kind=choice(p,"kind",{"general","battery","food"})
    condition=choice(p,"condition",{"sealed","opened","damaged"})
    age=integer(p,"age",0,365)
    if any(r["rma"]==rma for r,o in history if o!="duplicate"):
        return "duplicate","An existing disposition is retained."
    if kind=="battery" and condition!="sealed":
        return "quarantine",f"{rma} needs restricted safety review; do not restock."
    if kind=="food":
        return "manual-review",f"{rma} is perishable and ineligible for automatic restock."
    if age>30:
        return "out-of-window",f"{rma} is outside the 30-day automatic return window."
    if condition=="sealed":
        return "restock",f"{rma} qualifies for ordinary stock review."
    return "inspection",f"{rma} requires condition inspection before disposition."
