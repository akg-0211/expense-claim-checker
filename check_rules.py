from src.rules import decide

# (naam, (grade, type, amount, has_receipt, purpose_clear), flags, expected)
cases = [
    ("clean claim",             ("G3", "meals", 900, True, True),               set(),                              "approve"),
    ("prohibited flag",         ("G3", "meals", 900, True, True),               {"prohibited_item"},                "reject"),
    ("exactly 110%",            ("G3", "meals", 1100, True, True),              set(),                              "human"),
    ("110% + 1 rupee",          ("G3", "meals", 1101, True, True),              set(),                              "reject"),
    ("guest list missing",      ("G2", "client_entertainment", 1400, True, True), {"guest_list_missing"},           "human"),
    ("reject beats human",      ("G2", "meals", 1200, True, True),              {"too_old"},                        "reject"),
    ("type not allowed for G1", ("G1", "client_entertainment", 500, True, True), set(),                             "reject"),
    ("receipt missing",         ("G3", "hotel", 4000, False, True),             set(),                              "human"),
    ("invalid amount",          ("G3", "meals", 0, True, True),                 set(),                              "human"),
    ("duplicate flag",          ("G3", "meals", 900, True, True),               {"duplicate"},                      "reject"),
]

for name, args, flags, expected in cases:
    got, reason = decide(*args, flags=flags)
    status = "OK      " if got == expected else "MISMATCH"
    print(f"{status} {name:26} -> {got:8} | {reason}")

# typo wala flag error dena chahiye
try:
    decide("G3", "meals", 900, True, True, flags={"duplicte"})
    print("MISMATCH typo flag: error nahi aaya")
except ValueError as e:
    print("OK       typo flag raises ->", e)