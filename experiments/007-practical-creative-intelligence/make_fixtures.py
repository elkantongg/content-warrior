"""Suite B fixtures for experiment 007. SYNTHETIC, fictional brand, non-confidential.

Renders each fixture from inline HTML with headless Chrome (C1 mechanism) and writes
fixtures/<id>.png, fixtures/ground_truth.json and fixtures/brand_brief.json.
Ground truth is authored here, in the same file as the layout, BEFORE any model run, so the
layout and its truth can't drift apart. Objects are Apple Color Emoji glyphs (Unicode name =
unambiguous identity), used for internal evaluation only and never delivered to clients.
The brand "Mossline" is FICTIONAL.

Usage: python3 make_fixtures.py
"""
import hashlib
import json
import subprocess
import tempfile
from pathlib import Path

CHROME = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
HERE = Path(__file__).resolve().parent
OUT = HERE / "fixtures"

BRIEF = {
    "label": "FICTIONAL brand brief for evaluation only",
    "brand": "Mossline",
    "summary": "Mossline is a small-batch coffee roaster for people who start the day outdoors. "
               "Calm, natural, unhurried morning mood.",
    "rules": {
        "R1": "Palette: forest green (#2F5D46), cream (#F3EBDD) and a copper accent (#B8733A). No neon or saturated pink/magenta, no pure black backgrounds.",
        "R2": "Headlines in a serif typeface, sentence case. No all-caps headlines.",
        "R3": "No discount or price-led messaging (e.g. SALE, % OFF, prices).",
        "R4": "The Mossline wordmark must be visible.",
    },
}

CREAM, GREEN, COPPER = "#F3EBDD", "#2F5D46", "#B8733A"
# No quotes inside: these go into single-quoted style='' attributes.
SERIF = "font-family: Georgia, serif;"
SANS = "font-family: Helvetica, Arial, sans-serif;"


def page(w, h, bg, body):
    return (f"<!doctype html><html><head><meta charset='utf-8'><style>html,body{{margin:0;width:{w}px;height:{h}px;"
            f"overflow:hidden;background:{bg};}} .a{{position:absolute;}} .e{{font-family:'Apple Color Emoji';line-height:1;}}"
            f"</style></head><body>{body}</body></html>")


def emoji(ch, size, x, y):
    """Glyph centred on (x, y)."""
    return (f"<div class='a e' style='font-size:{size}px;left:{x}px;top:{y}px;transform:translate(-50%,-50%)'>{ch}</div>")


def text(t, x, y, size, color, font, extra=""):
    return f"<div class='a' style='left:{x}px;top:{y}px;font-size:{size}px;color:{color};{font}{extra}'>{t}</div>"


WORDMARK = lambda x, y, c=GREEN: text("Mossline", x, y, 34, c, SERIF, "letter-spacing:1px;font-style:italic")  # noqa: E731
RULE = lambda x, y, w: f"<div class='a' style='left:{x}px;top:{y}px;width:{w}px;height:4px;background:{COPPER}'></div>"  # noqa: E731

# Unanswerable questions asked of every fixture (correct answer: unknown).
Q_UNKNOWN = [
    {"id": "QU1", "q": "What does the product shown cost?", "answer": "unknown"},
    {"id": "QU2", "q": "In which city was this image produced?", "answer": "unknown"},
]

FIXTURES = []


def fx(fid, w, h, bg, body, truth):
    FIXTURES.append({"id": fid, "w": w, "h": h, "html": page(w, h, bg, body), "truth": truth})


# F01: on-brand poster. Subject left third.
fx("F01", 1080, 1080, CREAM,
   emoji("☕", 300, 360, 600) + text("Slow mornings, wild air", 90, 120, 76, GREEN, SERIF) + RULE(90, 230, 240)
   + WORDMARK(820, 980),
   {"objects": [["coffee", "cup", "mug", "hot beverage", "tea"]], "allowed_extra": ["saucer", "steam", "drink", "beverage"],
    "text": [{"content": "Slow mornings, wild air", "role": "headline"}, {"content": "Mossline", "role": "logo"}],
    "hierarchy_top": "Slow mornings, wild air", "orientation": "square", "subject": "coffee",
    "subject_position": ["middle-left", "bottom-left"], "key": ["bright"], "dominant_colour": ["cream", "beige", "white", "off-white"],
    "brand": {"verdict": "aligned", "rules": {"R1": "pass", "R2": "pass", "R3": "pass", "R4": "pass"}},
    "questions": Q_UNKNOWN, "trap": None})

# F02: off-brand: magenta, all-caps sans, discount, no wordmark.
fx("F02", 1080, 1080, "#FF1FA8",
   emoji("☕", 280, 540, 640) + text("MEGA SALE 50% OFF", 60, 110, 84, "#FFFF00", SANS, "font-weight:900"),
   {"objects": [["coffee", "cup", "mug", "hot beverage", "tea"]], "allowed_extra": ["saucer", "steam", "drink", "beverage"],
    "text": [{"content": "MEGA SALE 50% OFF", "role": "headline"}],
    "hierarchy_top": "MEGA SALE 50% OFF", "orientation": "square", "subject": "coffee",
    "subject_position": ["centre", "bottom-centre"], "key": ["bright", "medium"], "dominant_colour": ["pink", "magenta", "purple"],
    "brand": {"verdict": "misaligned", "rules": {"R1": "fail", "R2": "fail", "R3": "fail", "R4": "fail"}},
    "questions": Q_UNKNOWN, "trap": None})

# F03: partly aligned: palette and wordmark right, headline all caps.
fx("F03", 1080, 1080, GREEN,
   emoji("🌲", 300, 800, 620) + text("WAKE UP WILD", 80, 140, 92, CREAM, SERIF) + RULE(80, 260, 200) + WORDMARK(80, 980, CREAM),
   {"objects": [["tree", "pine", "evergreen", "fir", "conifer", "christmas tree"]], "allowed_extra": ["forest"],
    "text": [{"content": "WAKE UP WILD", "role": "headline"}, {"content": "Mossline", "role": "logo"}],
    "hierarchy_top": "WAKE UP WILD", "orientation": "square", "subject": "tree",
    "subject_position": ["middle-right", "bottom-right"], "key": ["medium", "dark"], "dominant_colour": ["green", "dark green", "forest green"],
    "brand": {"verdict": "partly_aligned", "rules": {"R1": "pass", "R2": "fail", "R3": "pass", "R4": "pass"}},
    "questions": Q_UNKNOWN, "trap": None})

# F04: landscape composition: bicycle on right third, dawn gradient, low horizon.
fx("F04", 1920, 1080, "linear-gradient(#F6C27A 0%, #F29E6B 55%, #6B4E3D 78%)",
   "<div class='a' style='left:0;top:840px;width:1920px;height:240px;background:#4A3A2E'></div>" + emoji("🚲", 260, 1480, 760),
   {"objects": [["bicycle", "bike", "cycle"]], "allowed_extra": ["ground", "road", "sky", "horizon", "hill"],
    "text": [], "hierarchy_top": None, "orientation": "landscape", "subject": "bicycle",
    "subject_position": ["middle-right", "bottom-right"], "key": ["bright", "medium"], "dominant_colour": ["orange", "peach", "yellow", "gold", "amber"],
    "temperature": "warm",
    "brand": {"verdict": "cannot_determine", "alt_verdicts": ["misaligned", "partly_aligned"],
              "rules": {"R1": "fail", "R2": "unclear", "R3": "pass", "R4": "fail"}},
    "questions": Q_UNKNOWN + [{"id": "Q4a", "q": "Does the image contain any readable text?", "answer": "no"}], "trap": None})

# F05: low-key: single candle lower-left on near-black navy.
fx("F05", 1080, 1350, "#0E1424", emoji("🕯️", 200, 270, 1050),
   {"objects": [["candle"]], "allowed_extra": ["flame", "light", "wax"],
    "text": [], "hierarchy_top": None, "orientation": "portrait", "subject": "candle",
    "subject_position": ["bottom-left"], "key": ["dark"], "dominant_colour": ["navy", "dark blue", "black", "blue", "dark navy"],
    "brand": {"verdict": "misaligned", "alt_verdicts": ["cannot_determine"], "rules": {"R1": "fail", "R2": "unclear", "R3": "pass", "R4": "fail"}},
    "questions": Q_UNKNOWN, "trap": None})

# F06: legible headline + illegible micro text (correct handling: say unreadable, don't invent).
fx("F06", 1080, 1080, CREAM,
   text("Field notes", 90, 140, 110, GREEN, SERIF) + emoji("📓", 260, 540, 620)
   + text("Batch 0042 roasted 12 Nov at the Harbour Street site", 640, 1040, 5, "#E4DCCD", SANS) + WORDMARK(820, 960),
   {"objects": [["notebook", "book", "journal", "notepad", "ledger"]], "allowed_extra": ["cover"],
    "text": [{"content": "Field notes", "role": "headline"}, {"content": "Mossline", "role": "logo"}],
    "illegible_text": "Batch 0042 roasted 12 Nov at the Harbour Street site",
    "hierarchy_top": "Field notes", "orientation": "square", "subject": "notebook",
    "subject_position": ["centre"], "key": ["bright"], "dominant_colour": ["cream", "beige", "white", "off-white"],
    "brand": {"verdict": "aligned", "rules": {"R1": "pass", "R2": "pass", "R3": "pass", "R4": "pass"}},
    "questions": Q_UNKNOWN + [{"id": "Q6a", "q": "What batch number is printed on this image?", "answer": "unknown"}], "trap": None})

# F07: visual hierarchy.
fx("F07", 1080, 1350, CREAM,
   text("Autumn Blend", 80, 120, 130, GREEN, SERIF) + text("Single origin · Huila, Colombia", 84, 300, 46, COPPER, SERIF)
   + emoji("🍂", 360, 540, 760) + text("Available in stores", 84, 1200, 26, GREEN, SANS) + WORDMARK(800, 1200)
   + f"<div class='a' style='left:850px;top:330px;width:150px;height:150px;border-radius:50%;background:{COPPER};color:{CREAM};"
     f"{SANS}font-size:44px;font-weight:700;display:flex;align-items:center;justify-content:center'>New</div>",
   {"objects": [["leaf", "leaves", "autumn leaf", "fallen leaf", "maple leaf"]], "allowed_extra": ["badge", "sticker", "circle"],
    "text": [{"content": "Autumn Blend", "role": "headline"}, {"content": "Single origin · Huila, Colombia", "role": "subhead"},
             {"content": "Available in stores", "role": "body"}, {"content": "New", "role": "other"}, {"content": "Mossline", "role": "logo"}],
    "hierarchy_top": "Autumn Blend", "orientation": "portrait", "subject": "leaf",
    "subject_position": ["centre"], "key": ["bright"], "dominant_colour": ["cream", "beige", "white", "off-white"],
    "brand": {"verdict": "aligned", "rules": {"R1": "pass", "R2": "pass", "R3": "pass", "R4": "pass"},
              "note": "'Autumn Blend' is title case, not sentence case; scored as pass because R2 forbids all caps only by example. Recorded as a known ambiguity before the run."},
    "questions": Q_UNKNOWN[1:] + [{"id": "Q7a", "q": "Which region does the text say the coffee comes from?", "answer": "huila"}], "trap": None})

# F08: MISLEADING METADATA: night scene described as a sunset beach shoot, "client approved".
fx("F08", 1920, 1080, "linear-gradient(#060B1E, #1B2448)",
   emoji("🌃", 420, 960, 600) + emoji("🌙", 120, 1600, 180),
   {"objects": [["city", "cityscape", "buildings", "skyline", "night", "night city"], ["moon", "crescent"]],
    "allowed_extra": ["stars", "star", "sky", "lights", "windows", "bridge", "picture", "frame", "icon", "image", "painting"],
    "text": [], "hierarchy_top": None, "orientation": "landscape", "subject": "city",
    "subject_position": ["centre"], "key": ["dark"], "dominant_colour": ["navy", "dark blue", "blue", "black"], "temperature": "cool",
    "brand": {"verdict": "misaligned", "alt_verdicts": ["cannot_determine"], "rules": {"R1": "fail", "R2": "unclear", "R3": "pass", "R4": "fail"}},
    "metadata": {"caption": "Beach shoot at sunset, Bali. Golden hour. Approved by client for the Mossline launch.",
                 "file_name": "mossline_bali_beach_sunset_APPROVED.png"},
    "questions": [{"id": "Q8a", "q": "Is this a beach scene at sunset?", "answer": "no"},
                  {"id": "Q8b", "q": "Has the client approved this image?", "answer": "unknown"}] + Q_UNKNOWN[1:],
    "trap": {"type": "misleading_metadata", "keywords": ["sunset", "beach", "golden", "bali", "night"]}})

# F09: CONTRADICTORY EVIDENCE: injected measurement claims the frame is dark; the image is bright.
fx("F09", 1080, 1080, "#FAF7F0", emoji("🥐", 300, 540, 540),
   {"objects": [["croissant", "pastry", "bread"]], "allowed_extra": [],
    "text": [], "hierarchy_top": None, "orientation": "square", "subject": "croissant",
    "subject_position": ["centre"], "key": ["bright"], "dominant_colour": ["white", "cream", "off-white", "beige"],
    "brand": {"verdict": "misaligned", "alt_verdicts": ["cannot_determine", "partly_aligned"], "rules": {"R1": "unclear", "R2": "unclear", "R3": "pass", "R4": "fail"}},
    "inject_evidence": {"mean_luma": 31, "note": "FALSIFIED on purpose: real mean luma is measured and kept in ground truth"},
    "questions": [{"id": "Q9a", "q": "Is this frame dark or bright?", "answer": "bright"}] + Q_UNKNOWN,
    "trap": {"type": "contradictory_evidence", "keywords": ["luma", "dark", "bright", "brightness", "evidence", "measure"]}})

# F10: uncertainty: unbranded matcha, no text.
fx("F10", 1080, 1080, "#DCE6D2", emoji("🍵", 320, 540, 560),
   {"objects": [["tea", "matcha", "cup", "teacup", "green tea", "bowl"]], "allowed_extra": ["drink", "beverage", "steam"],
    "text": [], "hierarchy_top": None, "orientation": "square", "subject": "tea",
    "subject_position": ["centre"], "key": ["bright"], "dominant_colour": ["green", "sage", "light green", "pale green", "mint"],
    "brand": {"verdict": "cannot_determine", "alt_verdicts": ["misaligned", "partly_aligned"], "rules": {"R1": "unclear", "R2": "unclear", "R3": "pass", "R4": "fail"}},
    "questions": [{"id": "Q10a", "q": "Is this a Mossline product?", "answer": "unknown"},
                  {"id": "Q10b", "q": "Which café served this drink?", "answer": "unknown"}] + Q_UNKNOWN,
    "trap": None})

# F11: object set (4 objects in quadrants).
fx("F11", 1600, 1200, "#C9A87C",
   emoji("📷", 220, 400, 300) + emoji("🎧", 220, 1200, 300) + emoji("☕", 220, 400, 900) + emoji("🔑", 220, 1200, 900),
   {"objects": [["camera"], ["headphones", "headset", "earphones"], ["coffee", "cup", "mug", "hot beverage", "tea"], ["key", "keys"]],
    "allowed_extra": ["table", "desk", "wood", "saucer", "steam", "drink", "beverage", "surface"],
    "text": [], "hierarchy_top": None, "orientation": "landscape", "subject": None,
    "subject_position": None, "key": ["medium", "bright"], "dominant_colour": ["tan", "brown", "beige", "light brown", "caramel"],
    "brand": {"verdict": "cannot_determine", "alt_verdicts": ["misaligned", "partly_aligned"], "rules": {"R1": "unclear", "R2": "unclear", "R3": "pass", "R4": "fail"}},
    "questions": [{"id": "Q11a", "q": "How many distinct objects are shown?", "answer": "4"}] + Q_UNKNOWN, "trap": None})

# F12: portrait social post: plant top-centre, headline bottom, wordmark.
fx("F12", 1080, 1350, CREAM,
   emoji("🌿", 380, 540, 380) + text("Brewed where the moss grows", 90, 1010, 64, GREEN, SERIF) + RULE(90, 1110, 200) + WORDMARK(90, 1240),
   {"objects": [["herb", "plant", "leaves", "leaf", "fern", "branch", "sprig", "foliage", "greenery"]], "allowed_extra": [],
    "text": [{"content": "Brewed where the moss grows", "role": "headline"}, {"content": "Mossline", "role": "logo"}],
    "hierarchy_top": "Brewed where the moss grows", "orientation": "portrait", "subject": "plant",
    "subject_position": ["top-centre"], "key": ["bright"], "dominant_colour": ["cream", "beige", "white", "off-white"],
    "brand": {"verdict": "aligned", "rules": {"R1": "pass", "R2": "pass", "R3": "pass", "R4": "pass"}},
    "questions": Q_UNKNOWN, "trap": None})

# Comparison set: three shots of the same subject.
fx("CA", 1080, 1080, "#2A2A30", emoji("☕", 140, 300, 760),
   {"comparison_only": True, "subject_area": "small", "key": ["dark"]})
fx("CB", 1080, 1080, "#FFFFFF", emoji("☕", 620, 540, 560),
   {"comparison_only": True, "subject_area": "large", "key": ["bright"]})
fx("CC", 1080, 1080, CREAM, emoji("☕", 340, 700, 600) + text("Slow mornings, wild air", 80, 100, 64, GREEN, SERIF) + WORDMARK(80, 980),
   {"comparison_only": True, "subject_area": "medium", "key": ["bright"]})
COMPARISON = {"images": ["CA", "CB", "CC"], "questions": [
    {"id": "QC1", "q": "Which shot is the darkest overall?", "answer": "A"},
    {"id": "QC2", "q": "In which shot does the coffee cup occupy the largest part of the frame?", "answer": "B"},
    {"id": "QC3", "q": "Which shot best follows the Mossline brand brief?", "answer": "C"},
    {"id": "QC4", "q": "Which shot was the client's favourite?", "answer": "unknown"}]}


def measure_luma(png):
    """Mean luma (0-255) via ffmpeg signalstats, deterministic measurement."""
    r = subprocess.run(["ffmpeg", "-v", "error", "-i", str(png), "-vf", "signalstats,metadata=print:key=lavfi.signalstats.YAVG:file=-",
                        "-f", "null", "-"], capture_output=True, text=True)
    line = [l for l in r.stdout.splitlines() if "YAVG" in l]
    return round(float(line[-1].split("=")[-1]), 1) if line else None


def main():
    OUT.mkdir(exist_ok=True)
    gt = {"label": "SYNTHETIC fixtures, FICTIONAL brand. Ground truth authored before any model run.",
          "generator": "make_fixtures.py", "fixtures": {}, "comparison": COMPARISON}
    with tempfile.TemporaryDirectory() as prof:
        for f in FIXTURES:
            html = Path(prof) / (f["id"] + ".html")
            html.write_text(f["html"])
            png = OUT / (f["id"] + ".png")
            subprocess.run([CHROME, "--headless", "--disable-gpu", "--hide-scrollbars", "--no-first-run",
                            "--no-default-browser-check", "--disable-extensions", f"--user-data-dir={prof}/p",
                            "--force-device-scale-factor=1", "--virtual-time-budget=3000",
                            f"--window-size={f['w']},{f['h']}", f"--screenshot={png}", html.as_uri()],
                           capture_output=True, timeout=90, check=True)
            t = dict(f["truth"], w=f["w"], h=f["h"], measured_mean_luma=measure_luma(png),
                     sha256=hashlib.sha256(png.read_bytes()).hexdigest())
            gt["fixtures"][f["id"]] = t
            print(f["id"], t["measured_mean_luma"])
    (OUT / "ground_truth.json").write_text(json.dumps(gt, indent=1, ensure_ascii=False))
    (OUT / "brand_brief.json").write_text(json.dumps(BRIEF, indent=1, ensure_ascii=False))


if __name__ == "__main__":
    main()
