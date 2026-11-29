#!/usr/bin/env python3
"""Local tests for news-image-20261128 v4 (pure stdlib, no network).

Run:  python3 test_main.py
Checks: story structure, atlas coverage, layout fit at 1024px,
determinism, stdlib-only imports, and a clean-directory run.
"""
import ast
import hashlib
import os
import shutil
import struct
import subprocess
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import main as M

FAILURES = []


def check(name, ok, detail=""):
    print(("PASS " if ok else "FAIL ") + name + (f" — {detail}" if detail else ""))
    if not ok:
        FAILURES.append(name)


def all_text():
    texts = []
    texts.append(HERO_TEXT())
    for c in M.CARDS:
        texts += [c[2], c[3], c[4], c[5]]
    for b in M.BRIEFS:
        texts += [b[1], b[2]]
    texts += [t for _, t in M.NUMBERS]
    texts += [t for _, t in M.TIMELINE]
    texts += [M.DATE_CHECK, M.SOURCES_LINE]
    return texts


def HERO_TEXT():
    return " ".join([M.HERO["kicker"], M.HERO["region"], M.HERO["headline"],
                     M.HERO["body"], M.HERO["source"],
                     M.HERO["results_note"]])


def test_structure():
    nums = [1] + [c[0] for c in M.CARDS] + [b[0] for b in M.BRIEFS]
    check("37 stories, numbers 1..37 unique",
          len(nums) == 37 and sorted(nums) == list(range(1, 38)),
          f"got {len(nums)} stories")
    check("12 cards", len(M.CARDS) == 12)
    check("24 briefs", len(M.BRIEFS) == 24)
    check("13 scenes incl. hero", len(M.SCENES) == 13)
    check("every card scene exists",
          all(c[6] in M.SCENES for c in M.CARDS))
    check("every tag known",
          all(c[1] in M.TAG_COLOR for c in M.CARDS) and
          M.HERO["tag"] in M.TAG_COLOR)
    regions = set(c[2].split(" · ")[0] for c in M.CARDS)
    check("cards span 10+ regions", len(regions) >= 10,
          f"{len(regions)} regions: {sorted(regions)}")


def test_date_traps():
    body = " ".join([c[3] + " " + c[4] for c in M.CARDS] +
                    [b[1] for b in M.BRIEFS] + [M.HERO["headline"]])
    check("no Saturday story is a Hanoi blast",
          "Hanoi" not in body)
    check("no Saturday story is the Solomon treaty",
          "Solomon" not in body)
    check("DATE CHECK holds Hanoi (Tue 24)",
          "Hanoi" in M.DATE_CHECK and "Tue 24" in M.DATE_CHECK)
    check("DATE CHECK holds Solomon treaty (Wed 25)",
          "Solomon" in M.DATE_CHECK and "Wed 25" in M.DATE_CHECK)
    check("DATE CHECK holds NOT YET Sunday items",
          "Spain votes (Sun 29)" in M.DATE_CHECK)
    check("Kunar toll is the Saturday-reported 10 / 110",
          "kills 10" in M.CARDS[0][3] and "110 hurt" in M.CARDS[0][4])


def test_atlas_coverage():
    M.load_atlas()
    used = set()
    for t in all_text():
        for ch in t:
            if ord(ch) >= 0x20:  # skip control chars (explicit newlines)
                used.add(ch)
    used.add("·")
    missing = []
    for fid, size in [(0, 64), (1, 64), (1, 30), (1, 26), (1, 15),
                      (2, 15), (3, 11), (3, 10), (3, 9), (3, 8),
                      (4, 12), (4, 11), (4, 10), (4, 9), (4, 8)]:
        for ch in used:
            if (fid, size, ord(ch)) not in M.ATLAS.glyphs:
                missing.append((fid, size, ch))
    check("atlas covers every used char in every used size",
          not missing, f"missing {missing[:5]}" if missing else "")


def test_layout_fit():
    M.load_atlas()
    A = M.ATLAS
    deck = ("Taiwan and Victoria vote, a school blast kills 10, "
            "Black Friday hits $13.1bn")
    check("masthead deck fits one line",
          A.width(M.F_SERIF_I, 15, deck) <= 592,
          f"width {A.width(M.F_SERIF_I, 15, deck)}")
    check("date fits masthead",
          A.width(M.F_SERIF_B, 64, "28 November 2026") <= 592,
          f"width {A.width(M.F_SERIF_B, 64, '28 November 2026')}")
    x = A.width(M.F_SANS_B, 10, "SATURDAY IN UTC", tracking=1) + 12
    for i, (t, label) in enumerate(M.TIMELINE):
        if i:
            x += A.width(M.F_SANS, 10, "·") + 6
        x += A.width(M.F_SANS_B, 10, t) + 4
        x += A.width(M.F_SANS, 10, label) + 10
    check("timeline fits 1008px", x <= 1008, f"ends at {x}")
    hl = M.wrap_text(M.HERO["headline"], M.F_SERIF_B, 30, 640)
    check("hero headline wraps to 2 lines", len(hl) == 2, str(hl))
    hb = M.wrap_text(M.HERO["body"], M.F_SANS, 11, 640)
    check("hero body fits 3 lines", len(hb) <= 3, f"{len(hb)} lines")
    worst_head, worst_body = 0, 0
    for c in M.CARDS:
        hl = M.wrap_text(c[3], M.F_SERIF_B, 15, 320)
        worst_head = max(worst_head, len(hl))
        bl = M.wrap_text(c[4], M.F_SANS, 10, 320)
        worst_body = max(worst_body, len(bl))
    check("card headlines fit 2 lines", worst_head <= 2,
          f"worst {worst_head}")
    check("card bodies fit 2 lines", worst_body <= 2, f"worst {worst_body}")
    colw = (1008 - 12) // 2
    worst_brief = 0
    for n, text, source in M.BRIEFS:
        nw = A.width(M.F_SANS_B, 10, str(n))
        sw = A.width(M.F_SANS, 8, source)
        avail = colw - nw - 8 - sw - 8
        lines = M.wrap_text(text, M.F_SANS, 10, avail)
        worst_brief = max(worst_brief, len(lines))
    check("every brief fits one ALSO line", worst_brief == 1,
          f"worst {worst_brief} lines")
    dc = M.wrap_text(M.DATE_CHECK, M.F_SANS, 9, 436 - 16)
    check("DATE CHECK fits band (<=7 lines)", len(dc) <= 7,
          f"{len(dc)} lines")
    check("numbers box labels fit",
          all(A.width(M.F_SERIF_B, 26, n) + 10 +
              A.width(M.F_SANS, 10, l) <= 376
              for n, l in M.NUMBERS))
    top_right = ("37 STORIES · 13 REGIONS · 13 DRAWN SCENES · ALL HAPPENED OR "
                 "FIRST REPORTED ON SAT 28 NOV 2026")
    left = A.width(M.F_SANS_B, 12, "THE WORLD IN ONE DAY", tracking=1) + 10
    check("top strip fits",
          left + A.width(M.F_SANS_B, 10, top_right) + 10 <= 1008)


def test_render():
    out1 = os.path.join(HERE, "out", "entry.png")
    out2 = os.path.join(HERE, "out", "entry2.png")
    M.main(["main.py", out1])
    M.main(["main.py", out2])
    b1 = open(out1, "rb").read()
    b2 = open(out2, "rb").read()
    check("render deterministic (identical bytes)", b1 == b2)
    check("PNG under 1 MiB", len(b1) <= 1048576, f"{len(b1)} bytes")
    w, h = struct.unpack_from(">II", b1, 16)
    check("PNG is 1024x1024", (w, h) == (1024, 1024), f"{w}x{h}")
    check("PNG signature + IHDR ok", b1[:8] == b"\x89PNG\r\n\x1a\n")
    os.remove(out2)


def test_stdlib_only():
    tree = ast.parse(open(os.path.join(HERE, "main.py")).read())
    mods = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            mods.update(a.name.split(".")[0] for a in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            mods.add(node.module.split(".")[0])
    stdlib = set(sys.stdlib_module_names)
    check("main.py imports stdlib only", mods <= stdlib,
          f"imports: {sorted(mods)}")


def test_clean_dir():
    with tempfile.TemporaryDirectory() as td:
        shutil.copy(os.path.join(HERE, "main.py"), td)
        shutil.copy(os.path.join(HERE, "fonts.bin"), td)
        r = subprocess.run([sys.executable, "main.py",
                            os.path.join(td, "entry.png")],
                           cwd=td, capture_output=True, text=True,
                           timeout=120)
        check("clean-dir run exits 0", r.returncode == 0, r.stderr[-300:])
        check("clean-dir writes entry.png",
              os.path.exists(os.path.join(td, "entry.png")))
        check("clean-dir writes nothing else",
              sorted(os.listdir(td)) == ["entry.png", "fonts.bin",
                                         "main.py"],
              str(sorted(os.listdir(td))))


if __name__ == "__main__":
    test_structure()
    test_date_traps()
    test_atlas_coverage()
    test_layout_fit()
    test_render()
    test_stdlib_only()
    test_clean_dir()
    print()
    if FAILURES:
        print(f"{len(FAILURES)} FAILURES: {FAILURES}")
        sys.exit(1)
    print("ALL TESTS PASSED")
