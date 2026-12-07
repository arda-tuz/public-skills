"""What happens on screen, tied to the words the speakers say (see references/marks.md).

SLIDES: guided style. Per slide part a list of (words said, place on the slide[, options]).
DEMO:   both styles. Per part of the demonstration a list of (words said, step[, options]).
Words said are written the way work/<speaker>/transcript.txt spells them.
"""

# The same kind of thing is always marked the same way.
LINE = {"pad": 2, "tip": "r"}                       # a row of a table, framed on its cell borders
WALK = {"do": "point", "tip": "r", "pad": 12}       # the pointer alone, going down rows already framed

SLIDES = {
    "A1": [
        ("a service desk", "Three agents, one queue"),
        ("how long people wait", ["Mean wait", "90th percentile"]),
    ],
    "A2": [
        ("arrivals come in", (120, 260, 420, 300), {"tip": "t"}),      # the left box of the diagram
        ("each agent", (640, 260, 420, 300), {"tip": "t"}),
        ("the M/M/c formula", "Erlang C"),
    ],
    "C1": [
        ("within two percent", "Simulated 4.12 min", LINE),
        ("the formula gives", "Erlang C 4.05 min", WALK),
    ],
}

ROW = "[data-testid=run-row-{new}]"                 # {new} comes from demo.vars in video.json

DEMO = {
    "B1": [
        ("upload the arrivals", {"do": "click", "role": "link", "name": "New run"}, {"shift": 0.5}),
        ("this file", {"do": "choose", "role": "button", "name": "Browse files", "file": "sample"}),
        ("three agents", {"do": "type", "css": "input[name=agents]", "value": "3", "clear": True}),
        ("start it", {"do": "click", "role": "button", "name": "Start run", "live": True}, {"shift": 0.2}),
        ("the progress", {"do": "mark", "textRe": "^Simulating ", "hold": 4.0}),
    ],
    "B2": [
        ("@start", {"do": "gate", "until": [{"text": "Run finished"}]}),
        ("the new run", {"do": "mark", "css": ROW}),
        ("open it", {"do": "click", "css": ROW + " a", "hasText": "Details"}),
        ("further down", {"do": "scroll", "heading": "^Waiting times", "above": 160}),
        ("the ninetieth percentile", {"do": "mark", "text": "90th percentile", "ancestor": "tr"}),
    ],
}
