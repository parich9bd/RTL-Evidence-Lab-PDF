"""One horizontal table per page, with a single header row."""
import json
import sys
import unicodedata
from collections import defaultdict
from dataclasses import asdict, dataclass
from itertools import groupby

import pdfplumber


@dataclass(frozen=True)
class Cell:
    page: int
    bbox: tuple[float, float, float, float]
    value: str
    header: str | None
    status: str


def label(words):
    """Decode visual presentation forms only for the supported header grammar."""
    runs = []
    for word in words:
        text = word["text"]
        if all("\ufb50" <= char <= "\ufeff" and unicodedata.bidirectional(char) == "AL"
               for char in text):
            # Reorder visual Arabic glyphs by RTL position, then expand forms.
            glyphs = sorted(word["chars"], key=lambda char: -char["x0"])
            text = unicodedata.normalize("NFKC", "".join(g["text"] for g in glyphs))
            runs.append(("rtl", text))
        elif text.isascii() and text.isalpha():
            runs.append(("ltr", text))
        else:
            return None
    directions = [direction for direction, _ in runs]
    if directions == ["ltr", "rtl"]:
        # Supported bilingual form has a Persian base and Latin suffix.
        return f"{runs[1][1]} {runs[0][1]}"
    if directions == ["rtl"] or (runs and all(d == "ltr" for d in directions)):
        return " ".join(text for _, text in runs)
    return None


def column(word, edges):
    for i, (left, right) in enumerate(zip(edges, edges[1:])):
        if left <= word["x0"] and word["x1"] <= right:
            return i
    return None


def baseline(page, headers, rows):
    labels = [label([word]) for word in headers]
    for row in rows:
        for index, word in enumerate(row):
            header = labels[index] if index < len(labels) else None
            yield word, header, len(row) != len(labels)


def geometry(page, headers, rows):
    edges = sorted({line["x0"] for line in page.lines
                    if line["width"] == 0 and line["top"] <= headers[0]["top"]
                    and line["bottom"] >= rows[-1][-1]["bottom"]})
    groups = defaultdict(list)
    for word in headers:
        groups[column(word, edges)].append(word)
    labels = {slot: label(group) for slot, group in groups.items() if slot is not None}
    for row in rows:
        values = defaultdict(list)
        for word in row:
            values[column(word, edges)].append(word)
        for slot, tokens in values.items():
            header = labels.get(slot) if len(tokens) == 1 else None
            for token in tokens:
                yield token, header, len(groups[slot]) > 1


def geometry_v2(page, headers, rows):
    """Use repeated horizontal overlap and header proximity for borderless pages."""
    edges = [line for line in page.lines if line["width"] == 0
             and line["top"] <= headers[0]["top"]
             and line["bottom"] >= rows[-1][-1]["bottom"]]
    if len(edges) >= 2:
        yield from geometry(page, headers, rows)
        return

    # Build connected components of overlapping value boxes across different rows.
    tokens = [(r, word) for r, row in enumerate(rows) for word in row]
    parent = list(range(len(tokens)))

    def root(index):
        while parent[index] != index:
            index = parent[index]
        return index

    for i, (row, word) in enumerate(tokens):
        for j in range(i):
            other_row, other = tokens[j]
            if row != other_row and min(word["x1"], other["x1"]) > max(word["x0"], other["x0"]):
                parent[root(i)] = root(j)
    groups = defaultdict(list)
    for i, item in enumerate(tokens):
        groups[root(i)].append(item)
    columns = []
    for items in groups.values():
        if len({r for r, _ in items}) < 2 or len({r for r, _ in items}) != len(items):
            continue
        columns.append((min(w["x0"] for _, w in items),
                        max(w["x1"] for _, w in items), items))
    columns.sort(key=lambda col: col[0])
    # Overlapping columns or word-to-column ties are not safely distinguishable.
    header_groups = defaultdict(list)
    ambiguous = set()
    for word in headers:
        centre = (word["x0"] + word["x1"]) / 2
        distances = sorted((max(left - centre, 0, centre - right), i)
                           for i, (left, right, _) in enumerate(columns))
        if not distances:
            continue
        if len(distances) > 1 and distances[1][0] - distances[0][0] < 15:
            ambiguous.update(i for _, i in distances[:2])
            continue
        if distances[0][0] <= 45:
            header_groups[distances[0][1]].append(word)
    assignments = {}
    for i, (_, _, items) in enumerate(columns):
        header = label(header_groups[i]) if i not in ambiguous else None
        for _, word in items:
            assignments[id(word)] = (header, len(header_groups[i]) > 1)
    for _, word in tokens:
        header, review = assignments.get(id(word), (None, False))
        yield word, header, review


def extract_page(page, method):
    words = page.extract_words(return_chars=True, expand_ligatures=False)
    lines = [list(group) for _, group in groupby(words, lambda w: round(w["top"]))]
    if len(lines) < 2:
        return
    assign = {"baseline": baseline, "geometry": geometry, "geometry_v2": geometry_v2}[method]
    for word, header, uncertain in assign(page, lines[0], lines[1:]):
        status = "abstain" if not header else "review" if uncertain else "assigned"
        box = tuple(word[k] for k in ("x0", "top", "x1", "bottom"))
        yield Cell(page.page_number, box, word["text"], header, status)


def extract(path, method="geometry"):
    if method not in ("baseline", "geometry", "geometry_v2"):
        raise ValueError(method)
    with pdfplumber.open(path) as pdf:
        return [cell for page in pdf.pages for cell in extract_page(page, method)]


if __name__ == "__main__":
    print(json.dumps([asdict(c) for c in extract(*sys.argv[1:])],
                     ensure_ascii=False, indent=2))
