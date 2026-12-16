"""Build from the team's English template draft. Run at repo root after checks."""

import json
from pathlib import Path
from docx import Document
from docx.shared import Cm, Pt, RGBColor
from docx.oxml import OxmlElement
from docx.oxml.ns import qn

d = Document(next(Path("sources").glob("*Taslak.docx")))
p = d.paragraphs
version = "V2 · Team"
ev = Path("evidence/v2")
rank = json.loads((ev / "search.json").read_text())
exp = json.loads((ev / "moderation.json").read_text())
cases = exp["rows"]
from statistics import mean
from PIL import Image

avg = mean(x["ms"] for x in cases) / 1000
live = [x for x in cases if x["method"] == "gemini"]


def correct(rows):
    return sum(x["decision"] == x["expected"] for x in rows)


assert (
    len(cases) == 15 and len(live) == 8 and correct(cases) == 9 and correct(live) == 5
)
assert rank["hits"] == [14, 18, 19, 19]
assert "Ran 32 tests" in (ev / "unit.log").read_text()
assert (ev / "capture.log").read_text().count("HAZIR") == 4
refs = [x.text for x in p[50:54]]
d.tables[0].cell(8, 0).text = ""
body = d._element.body
for e in list(body)[list(body).index(p[23]._p) : -1]:
    body.remove(e)


def font(r, size=12, bold=False, face="Times New Roman", color="000000"):
    r.font.name = face
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.color.rgb = RGBColor.from_string(color)
    return r


def write(t, bold=False, page=False, size=12):
    para = d.add_paragraph()
    f = para.paragraph_format
    f.page_break_before = page
    f.space_after = Pt(7)
    f.line_spacing = 1.12
    if not bold:
        f.alignment = 3
        f.first_line_indent = Cm(1.25)
    font(para.add_run(t), size, bold)
    return para


def head(t):
    h = write(t, True, True)
    if not t.startswith("Appendix C."):
        level = OxmlElement("w:outlineLvl")
        level.set(qn("w:val"), "0")
        h._p.get_or_add_pPr().append(level)
    return h


def setcell(cell, t, size=11, bold=False):
    cell.text = ""
    para = cell.paragraphs[0]
    font(para.add_run(t), size, bold)
    para.paragraph_format.space_after = Pt(3)
    para.paragraph_format.space_before = Pt(3)
    para.paragraph_format.line_spacing = 1


def addindex(table, t, num):
    c = table.add_row().cells
    setcell(c[0], t)
    setcell(c[1], str(num))


def grid(rows, widths):
    tab = d.add_table(rows=0, cols=len(widths))
    tab.autofit = False
    for col, w in zip(tab.columns, widths):
        col.width = Cm(w)
    for i, row in enumerate(rows):
        cells = tab.add_row().cells
        for c, t, w in zip(cells, row, widths):
            c.width = Cm(w)
            setcell(c, str(t), 9.5, i == 0)
            fill = OxmlElement("w:shd")
            fill.set(
                qn("w:fill"), "D1DCEB" if not i else "EDF2F7" if i % 2 else "FFFFFF"
            )
            c._tc.get_or_add_tcPr().append(fill)
    return tab


for i, t in [
    (
        11,
        "A student who types “veritabanı kilitlenmesi” can find a solved question titled “SQLite veri tabanı kilitli hatası” before publishing a duplicate. EngDesign Forum combines a Turkish question editor, suggestions and a single accepted answer. A modular Python application stores questions and two full-text indexes in SQLite. Optional model calls add a third search ranking and help screen contributions. Students can appeal a block to a moderator.",
    ),
    (
        13,
        f"On 24 fictional questions, the intended topic appeared in the top three for 14 of 20 fixed queries with the November ordering, 18 with weighted words and 19 after adding character trigrams. Adding embeddings also gave 19. The moderation system matched 9 of 15 predefined decisions, averaging {avg:.3f} seconds. Seven requests used the local fallback. All five borderline cases missed the intended review route. Browser checks covered two viewport sizes and two themes. These small experiments support a classroom demonstration and leave independent evaluation open.",
    ),
    (
        14,
        "Keywords: question answering, full-text search, SQLite, moderation, rank fusion",
    ),
]:
    p[i].clear()
    font(p[i].add_run(t))
    p[i].paragraph_format.line_spacing = 1.5
    p[i].paragraph_format.space_after = Pt(8)
    p[i].paragraph_format.first_line_indent = Cm(1.25 if i != 14 else 0)
toc, abbr, tables, figures = d.tables[3:7]
for i, num in enumerate([1, 1, 2, 2, 2, 2, 4, 5, 6, 6, 6, 7], 6):
    setcell(toc.cell(i, 1), str(num))
for name, num in [
    ("Appendix A. Verification and experiments", 7),
    ("Appendix B. Screenshots", 10),
    ("Appendix C. Application source code", 14),
]:
    addindex(toc, name, num)
for after, name, num in [
    (12, "4.1. A student journey", 4),
    (11, "3.3. Four design decisions", 3),
]:
    anchor = toc.rows[after]._tr
    items = (
        [(name, num)]
        if after == 11
        else [
            (name, num),
            ("4.2. Lists and constraints", 4),
            ("4.3. Search experiment", 5),
            ("4.4. Moderation experiment", 5),
        ]
    )
    for title, page_no in reversed(items):
        addindex(toc, title, page_no)
        anchor.addnext(toc.rows[-1]._tr)
for k, v in [
    ("BM25", "Best Matching 25"),
    ("RRF", "Reciprocal rank fusion"),
    ("SSE", "Server-sent events"),
]:
    addindex(abbr, k, v)
setcell(tables.cell(1, 0), "Table 4.1. From the recovered prototype to V2")
setcell(tables.cell(1, 1), "4")
for t, n in [
    ("A.1. Final-build checks", 7),
    ("A.2. Top three topic identifiers", 8),
    ("A.3. Moderation trials", 9),
]:
    addindex(tables, "Table " + t, n)
setcell(figures.cell(1, 0), "Figure 3.1. Request and storage paths")
shots = [
    ("desktop-light-suggest", "Suggestions for “veritabanı kilitlenmesi”"),
    ("desktop-light-solution", "Accepted answer on question 7"),
    ("desktop-dark-map", "Discussion map in dark mode"),
    ("desktop-light-live", "Live reply from a second session"),
    ("desktop-light-desk", "An appeal awaiting a decision"),
    ("desktop-light-lab", "Laboratory without a live key"),
    ("mobile-dark-ask", "Question editor on a phone"),
    ("mobile-light-solution", "Accepted answer on a phone"),
]
for i, (_, caption) in enumerate(shots):
    addindex(figures, f"Figure B.{i + 1}. {caption}", 10 + i // 2)
write("1. PROJECT INTRODUCTION", True)
write(
    "A student may remember a symptom and forget the exact technical term. A classmate has already solved a similar SQLite problem, but the answer is several replies down an older thread. Our goal is to let the student discover that thread while composing a question and recognize the answer its author accepted. The student is free to continue writing."
)
write(
    "The recovered November files and the interim report establish the baseline. We retained main.py as a behavior reference and replaced the original single-page index.html with the V2 interface. The interim commitments cover dislikes, nested replies, sorting and Gemini moderation. Suggestions and accepted answers are team additions. The V2 plan adds accounts, a discussion map, live updates and a moderation desk. The original Team 25 assignment sheet was unavailable and the team reported no instructor feedback. These feature choices are therefore attributed to the project documents."
)
write(
    "The demonstration runs on one computer with fictional course discussions. We ask two measurable questions. How often does the intended question reach the first three results? How often does the moderation decision match a label chosen in advance? Sections 2 and 3 motivate the design. Sections 4 and 5 report the experiments and their limits. The appendices provide the checks, browser captures and source code."
)
write("2. RELEVANT STUDIES AND LITERATURE REVIEW", True)
write(
    "Discourse (2019) uses tags to connect conversations across categories. We allow several tags per question so that a student can narrow a database category to Python. Inverted indexes map terms to documents (Manning et al., 2008). SQLite FTS5 supports prefixes, column weights and trigram tokenization (SQLite, n.d.). Our comparison separates the effect of ranking from the effect of adding new candidates."
)
write(
    "Cormack et al. (2009) combine ranked lists by reciprocal rank. This allows a word match and an embedding match to support the same question without comparing the magnitudes of their scores. An embedding incurs a network dependency, so we measure its incremental value against two local layers."
)
write(
    "Kumar et al. (2024) investigated community moderation and toxicity detection with language models. A general moderation result gives limited guidance about a Turkish classroom discussion. We separated strong technical criticism, direct insults and ambiguous remarks and recorded the actual decision method for every trial."
)
head("3. PROJECT MATERIALS")
write("3.1. Files and architecture", True)
write(
    "Python starts a local threaded HTTP server at 127.0.0.1. The browser uses JavaScript modules and local fonts. A seven-day session links a random cookie to an account through a stored SHA-256 digest. Passwords use scrypt with individual salts. The server checks the role and author ID on sensitive actions. A display name is only presentation data."
)
diagram = write(
    "Browser    →    web/js/api.js    →    forum/server.py    →    domain modules\n                               ↓                                              ↓\n              Server-sent events                      SQLite via forum/db.py\n                  after commit                       posts · tags · FTS5 · replies",
    True,
    False,
    11,
)
diagram.alignment = 1
write("Figure 3.1. Request and storage paths.", True, False, 11).alignment = 1
write(
    "A topic has one category and up to five distinct tags. Triggers update both indexes in the same transaction as the text and tag links. A failed write rolls back the whole operation. Foreign keys pair a parent or solution ID with its topic ID. A solution has one row per topic. Each voter has one row per question and removing a vote deletes that row."
)
write("3.1.1. Tagging and search", True)
write(
    "The search box waits 250 ms and the title editor waits 300 ms. Both start at three characters. Word prefixes use OR. We weight the title 8 because it names the problem, tags 4 because they narrow the subject and the body 1 because it contains incidental terms. Comments stay outside both indexes. The trigram layer folds Turkish letters and compares character triples. Joining adjacent terms also handles spacing differences."
)
write(
    "Each list adds 1 / (60 + rank) per topic. An exact tie favors the larger ID. Suggestions require either lexical proximity covering at least half the meaningful query length or a vector score at or above the calibrated cutoff. The shared box lists up to four matches. The question form expands up to three. A free-text search also admits direct word matches."
)
write("3.2. Content filtering", True)
write(
    "The server checks the title, text and tags or the reply before a write transaction. Gemini has three seconds to return a decision and a reason. A missing key, quota error, timeout or malformed reply activates the local list. The log stores the method, time and up to 40 characters. A held draft stays in the review queue. An edit leaves the prior version visible until approval."
)
head("3.3. Four design decisions")

for title, lines in [
    (
        "Application structure",
        [
            "One script, a modular application or separately deployed services.",
            "One Python process with separate HTTP, domain, storage and network modules.",
            "We can test each responsibility independently and launch the full demo with python3 main.py. SQLite provides transactions and FTS5 without another service.",
            "The modules share one failure domain. SQLite serializes writes, which limits growth under heavy concurrent activity.",
        ],
    ),
    (
        "Retrieval",
        [
            "Word prefixes alone, prefixes plus trigrams, or both with an optional vector list.",
            "Merge ranks and apply a stricter admission rule for suggestions.",
            "Trigrams can connect “kilitli” and “kilitlenmesi”. Embeddings offer another route when a student uses different terminology.",
            "The second index consumes space. Live embeddings require connectivity and can add up to two seconds to a query. A cached content hash guards against stale vectors.",
        ],
    ),
    (
        "Live replies",
        [
            "Page reload, periodic polling, server-sent events or WebSocket.",
            "Use SSE for notifications and ordinary HTTP for writes.",
            "The browser needs a one-way stream and can reconnect with EventSource (MDN, n.d.). Publishing after commit avoids announcing a rolled-back answer.",
            "Each open stream occupies a thread. The limit is 50. A full queue closes the stream and missed events may require refreshing the topic.",
        ],
    ),
    (
        "Moderation",
        [
            "An automatic decision, human-only review or a combination.",
            "Publish or block automatically and route uncertainty, appeals and reports to a moderator.",
            "An author can challenge an incorrect block. A moderator cannot adjudicate their own content. The local fallback keeps writing available offline.",
            "Review takes staff time. A model can fail to flag uncertainty, and an unreported error can persist. A blocked author may appeal once.",
        ],
    ),
]:
    write(title, True)
    for key, line in zip(["Options", "Choice", "Reason", "Cost"], lines):
        par = write(key + "    ", True, False, 11)
        font(par.add_run(line), 11)
        par.paragraph_format.space_after = Pt(5)
head("4. THE PROJECT")
write("Table 4.1. From the recovered prototype to V2.", True, False, 11)
grid(
    [
        ["Area", "November", "First reconstruction", "Final V2"],
        [
            "Structure",
            "main.py and index.html",
            "Python server and smaller browser files",
            "Domain modules, supplied V2 web client, one launch command",
        ],
        [
            "Identity",
            "Display names",
            "Server session for the demo",
            "Accounts, roles, profiles, badges and private saves",
        ],
        [
            "Discovery",
            "Prefix matches in newest order",
            "Weighted BM25 and related questions",
            "Trigrams, optional embeddings, a comparison lab and feedback",
        ],
        [
            "Discussion",
            "Comments and likes",
            "Bounded nesting, dislikes and a solution",
            "200 reply rows per topic, map, edits, live notices and a solution path",
        ],
        [
            "Ordering",
            "Recent topics",
            "New, likes and reply count",
            "Last activity, new, likes and query relevance",
        ],
        [
            "Moderation",
            "Local check verified",
            "Simulated model paths",
            "Live trials, local fallback, review queue, appeals and reports",
        ],
    ],
    [2.65, 3.35, 4.15, 5.65],
)
write("4.1. A student journey", True)
write(
    "A student types “veritabanı kilitlenmesi”. Topic 7 appears before submission. The student opens the accepted answer, follows its branch on the map or reports that the solution helped. Two reports by the same account on the same topic contribute one row. In a fresh test database the count began at zero. Two distinct test users and three clicks produced two rows. This is a self-report measure of usefulness."
)
write(
    "If the solution does not apply, the student can publish a new question. Another account votes and posts a reply. A live prompt lets the author open it without losing a draft. The owner can mark, replace or clear the solution. A deleted parent retains a placeholder when a child still needs the link. A removed solution clears the marker."
)
write("4.2. Lists and constraints", True)
write(
    "The list intersects query results with category, tag and optional open status, returning 12 rows per page. Search defaults to relevance. The normal feed uses the latest visible reply time or the creation time. Likes count positive votes. Visible nested replies count as comments. The V2 contract replaced the earlier comment-count order with activity and provides an open-only filter. Solved questions carry a visible label."
)
write(
    "No third-party runtime package is needed. The demo binds to the local machine. We used fictional input because enabling the remote service sends submitted text and search requests outside the machine. The source archive omits the key, sessions and local databases."
)
head("4.3. Search experiment")
write(
    "Before measurement, revision 8cb2114 fixed one expected topic for each of 20 Turkish queries. We started with the same 24 questions for every method. The November baseline reproduces the original prefix candidates sorted by descending topic ID. Hit@3 counts each target once if it appears in positions one to three. Appendix A lists every top three and miss."
)
write(
    "The November ordering scored 14/20 (70%). Weighted BM25 reached 18/20 (90%). Adding trigrams reached 19/20 (95%). Adding the embedding ranking gave 19/20 (95%). For “SQLite kilitli”, three newer records displaced topic 7 in November. Weighting moved it to first. Trigrams then recovered “veritabanı kilitlenmesi”. No method recovered topic 1 for “kelime başlangıcı”. The target uses the word “önek” and the vector layer also failed to admit it."
)
write(
    "We used gemini-embedding-2 with 768 dimensions. Before this comparison, 15 unrelated queries set a similarity cutoff of 0.63016407. One false suggestion remained for “konser bileti var mı”. This calibration set cannot estimate independent error. The 20 query vectors and the topic vectors allow offline replay. Set B is pending (bekliyor). No team-written file was available."
)
write("4.4. Moderation experiment", True)
write(
    f"Revision a13249b fixed 15 fictional texts and decisions before the live run. Each text went through the application once. Of 8 decisions returned by {exp['model']}, 5 matched. Of 7 handled locally, 4 matched. Overall agreement was 9/15. Mean time including fallback was {avg:.3f} s. The logged method identifies the fallback but cannot diagnose every service failure."
)
write(
    "All five technical criticisms passed. Four direct insults were blocked. The local list missed H4. None of the five borderline cases reached review. The quoted insult in S2 triggered a block. The remaining four were published. A simulated review response verifies the queue mechanics separately. The labels are our design expectations and lack independent annotator agreement."
)
write("5. CONCLUSIONS", True)
write(
    "Weighted words and character fragments recovered five more intended questions than the November ordering. Embeddings changed some ranks without improving Hit@3. A small collection with one target per query leaves little room for improvement. A future trial should use unseen queries and several acceptable answers. Moderation needs more contextual examples and review of missed cases before wider use."
)
head("ACKNOWLEDGEMENTS")
write(
    "We thank the CEN317 teaching staff. OpenAI Codex assisted with implementation, testing and documentation. Claude assisted with interface design, interface code and architectural review. The automated checks and fixed experimental inputs accompany the project."
)
write("REFERENCES", True)
refs += [
    "Cormack, G. V., Clarke, C. L. A., & Buettcher, S. (2009). Reciprocal rank fusion outperforms Condorcet and individual rank learning methods. SIGIR, 758–759. https://cormack.uwaterloo.ca/cormacksigir09-rrf.pdf",
    "MDN Web Docs. (n.d.). Using server-sent events. https://developer.mozilla.org/en-US/docs/Web/API/Server-sent_events/Using_server-sent_events",
]
for text in sorted(refs):
    para = write(text, False, False, 10.5)
    para.alignment = 0
    para.paragraph_format.left_indent = Cm(1.0)
    para.paragraph_format.first_line_indent = Cm(-1.0)
write("ABOUT THE AUTHORS AND AUTHOR CONTRIBUTIONS", True)
write(
    "All three authors study computer engineering at Çukurova University. The interim report, page 7, documents the November roles below. The team has yet to confirm the individual contributions for the final reconstruction. We leave the December work unassigned."
)
write(
    "Team member 1 worked on the Python server, database, topic storage and category handling in the prototype."
)
write(
    "Team member 2 worked on the browser interface, including the topic form and the controls for comments and likes."
)
write(
    "Team member 3 worked on tagging, FTS5 search and content filtering."
)
head("APPENDICES")
write("Appendix A. Verification and experiments", True)
write("Table A.1. Final-build checks on fresh local databases.", True, False, 11)
grid(
    [
        ["Check", "Expected", "Observed", "Record"],
        [
            "Clean startup",
            "Create demo with no key",
            "24 topics, two pages of 12, backup survived restart.",
            "U, S, B",
        ],
        [
            "Filter intersection",
            "Match category, tag and query",
            "Edited post matched all three. Old tag returned zero.",
            "U",
        ],
        [
            "Search scope",
            "Find prefixes and body text only in topics",
            "robo included 5, mutex found 2, reply-only term absent.",
            "U",
        ],
        [
            "Index integrity",
            "Refresh both indexes and roll back failures",
            "Edit, relink, delete and forced duplicate checks passed.",
            "S",
        ],
        [
            "Votes and order",
            "One vote per account, stable ties",
            "+1, +1, −1, 0 kept correct totals. Equal likes used descending ID.",
            "U",
        ],
        [
            "Parent and depth",
            "Reject invalid relationships",
            "Foreign topic rejected. Depth 51 posted and retained after parent deletion.",
            "S, B",
        ],
        [
            "Solution",
            "Only author, same topic",
            "403 for non-owner and 422 across topics. Replacement and removal passed.",
            "U",
        ],
        [
            "Accounts",
            "Reject expired sessions and repeated failures",
            "Expired digest rejected. Sixth failed sign-in returned 429.",
            "S, U",
        ],
        [
            "Web boundary",
            "Prevent path escape and executable user markup",
            "Outside paths returned 404. Script stayed text in a code block.",
            "U, C",
        ],
        [
            "Writers and stream",
            "Persist two writes and allow reconnect",
            "Both titles found. Reconnected stream received another author’s reply.",
            "U",
        ],
        [
            "Recovery",
            "Continue without remote service",
            "Simulated 429 led to local publish and block. Invalid replies fell back.",
            "U",
        ],
        [
            "Queue and privacy",
            "Hide held drafts and restrict decisions",
            "Simulated review stayed private. Member and self-decision denied.",
            "U",
        ],
        [
            "Live demo",
            "Preserve draft during new reply",
            "A reply from a second Chrome session triggered a prompt and preserved the draft.",
            "B",
        ],
        [
            "Suggestion and feedback",
            "Suggest 7, ignore weather, count unique pairs",
            "Topic 7 first, no weather result. Three clicks gave two records.",
            "U, B",
        ],
        [
            "Four layouts",
            "Open, vote, contest, reply and solve",
            "Two themes at 1366 × 900 and 390 × 844 passed.",
            "C",
        ],
    ],
    [3.15, 4.25, 6.55, 1.85],
)
write(
    "Evidence in evidence/v2/ uses U for unit.log (32 tests), S for sql.log, B for browser.log and C for capture.log. The original b7afd33 build was tested on 16 December 2026 with Python 3.10.12, SQLite 3.37.2 and Chrome 147. Public captures use anonymized demo accounts and temporary databases.",
    False,
    False,
    10.5,
)
head("Appendix A. Search results")
write(
    "Table A.2. Top three topic identifiers on set A. An asterisk marks a miss.",
    True,
    False,
    11,
)


def top(ids, target):
    return (", ".join(map(str, ids)) or "—") + (" *" if target not in ids else "")


grid(
    [["Query", "Goal", "November", "Words", "+ Trigrams", "+ Vectors"]]
    + [
        [r["query"], r["target"]] + [top(ids, r["target"]) for ids in r["top3"]]
        for r in rank["rows"]
    ]
    + [["Hit@3", "20"] + [str(n) + " / 20" for n in rank["hits"]]],
    [4.7, 1.3, 2.45, 2.35, 2.5, 2.5],
)
write("Every missed target", True)
write(
    "November missed “SQLite etiket arama”, “SQLite kilitli”, “python sözlük”, “sql eksik satırlar”, “veritabanı kilitlenmesi” and “kelime başlangıcı”. Words missed the last two. Both combined methods missed only “kelime başlangıcı”. The dash indicates an empty list."
)
write(
    "Adding vectors moved “robo” from first to second while preserving a hit. Hit@3 does not distinguish these positions. A useful alternative answer also receives no credit when it is absent from the single-target labels."
)
write(
    "Replay with python3 checks/experiment.py. The script calls the same laboratory function using recorded vectors. See checks/queries.tsv, evidence/v2/search.json and evidence/v2/replay.log. The interactive laboratory leaves a live method blank when its input is unavailable.",
    False,
    False,
    11,
)
head("Appendix A. Moderation results")
write(
    "Table A.3. Predefined labels, recorded decisions and elapsed milliseconds.",
    True,
    False,
    11,
)
rows = [["ID", "Fictional input", "Expected", "Decision", "Method", "ms"]]
for r in cases:
    rows.append(
        [
            r["id"],
            r["text"],
            r["expected"],
            r["decision"] + (" *" if r["expected"] != r["decision"] else ""),
            r["method"],
            r["ms"],
        ]
    )
grid(rows, [1.05, 7.3, 2.2, 2.1, 1.85, 1.3])
write(
    "An asterisk marks a mismatch. The six cases are H4 and S1 through S5. Local denotes a fallback after no usable model result. The application does not record the underlying error. The model-only denominator excludes those seven requests.",
    False,
    False,
    11,
)
write(
    "The timing covers assessment until a decision is available, including fallback. It excludes the pause between trials. See checks/moderation_cases.tsv and evidence/v2/moderation.json. No personal messages were submitted.",
    False,
    False,
    11,
)

for i, (name, caption) in enumerate(shots):
    if i % 2 == 0:
        head(f"Appendix B. Screenshots     /     {version}     /     {1 + i // 2}")
    path = ev / "screens" / (name + ".png")
    w, h = Image.open(path).size
    if i < 6:
        para = d.add_paragraph()
        para.alignment = 1
        para.paragraph_format.space_before = Pt(4)
        para.paragraph_format.space_after = Pt(5)
        para.add_run().add_picture(str(path), width=Cm(min(15.8, 9.4 * w / h)))
        write(f"Figure B.{i + 1}. {caption}.", True, False, 11).alignment = 1
    else:
        if i == 6:
            write(
                "Phone layouts   /   390 × 844 CSS pixels   /   Dark and light themes",
                True,
                False,
                11,
            )
            pair = d.add_table(rows=1, cols=2)
        cell = pair.cell(0, i - 6)
        para = cell.paragraphs[0]
        para.alignment = 1
        para.add_run().add_picture(str(path), width=Cm(7.2))
        font(cell.add_paragraph().add_run(f"Figure B.{i + 1}. {caption}."), 10, True)
        cell.paragraphs[-1].alignment = 1
write(
    "The delivery archive includes all 32 PNG captures, two themes at each width and the scripts that drive the local browser. These captures show keyless behavior. The fourth method in Figure B.6 requires a live query vector.",
    False,
    False,
    11,
)
files = [
    Path("main.py"),
    *sorted(Path("forum").glob("*.py")),
    Path("forum/schema.sql"),
    Path("web/index.html"),
    *sorted(Path("web").rglob("*.js")),
    *sorted(Path("web").rglob("*.css")),
]
page = 14
for file in files:
    lines = []
    for i, line in enumerate(file.read_text().splitlines(), 1):
        line = line.expandtabs(4)
        for start in range(0, max(1, len(line)), 93):
            lines.append((i, line[start : start + 93]))
    for j in range(0, len(lines), 67):
        part = lines[j : j + 67]
        head(f"Appendix C. Source code     /     {file}")
        write(
            f"EngDesign Forum   •   {version}   •   Lines {part[0][0]}–{part[-1][0]}   •   Long lines wrap for print.",
            True,
            False,
            10,
        )
        para = d.add_paragraph()
        f = para.paragraph_format
        f.space_before = Pt(0)
        f.space_after = Pt(0)
        f.line_spacing = Pt(9.4)
        f.widow_control = False
        f.keep_with_next = False
        font(
            para.add_run("\n".join(t for _, t in part)),
            7.55,
            False,
            "Liberation Mono",
            "172137",
        )
        page += 1
# Match the cover and front matter of the interim PDF.
for table in d.tables[:3]:
    for row in table.rows:
        for cell in row.cells:
            for para in cell.paragraphs:
                for run in para.runs:
                    run.font.color.rgb = RGBColor.from_string("000000")
for table in [toc, abbr, tables, figures]:
    table.autofit = False
    widths = (5, 10.8) if table is abbr else (14.3, 1.5)
    for col, w in zip(table.columns, widths):
        col.width = Cm(w)
    for i, row in enumerate(table.rows):
        for j, c in enumerate(row.cells):
            c.width = Cm(widths[j])
            c.paragraphs[0].alignment = 2 if j and table is not abbr else 0
            borders = OxmlElement("w:tcBorders")
            for side in ("top", "left", "bottom", "right"):
                edge = OxmlElement("w:" + side)
                edge.set(qn("w:val"), "nil")
                borders.append(edge)
            c._tc.get_or_add_tcPr().append(borders)
d.core_properties.title = "EngDesign Forum | Team 25 | Public copy"
d.core_properties.author = "Team 25"
d.save("delivery/CEN317_Takim25_Final.docx")
print("Expected physical pages:", page + 3)
