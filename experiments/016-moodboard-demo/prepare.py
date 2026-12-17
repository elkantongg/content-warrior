"""Makes a small fictional workspace for the moodboard demonstration (README.md next to this file). Run by the founder, once:

  python3 experiments/016-moodboard-demo/prepare.py <new folder>

Writes only into that new folder. It starts no app, browser or model. ffmpeg makes the small copies of three generated pictures, as in the app."""
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO))


def main(folder):
    root = Path(folder).expanduser().absolute()
    if root.exists() or root.is_symlink():
        sys.exit(f"{root} already exists. Nothing was changed. Name a new folder.")
    if any(p.resolve() == (Path.home() / "Movies" / n).resolve() for p in (root, *root.parents) for n in ("CW-WORKSPACE", "CW-W3B")):
        sys.exit("This is a folder of the real workspace. Nothing was changed. Name a new folder somewhere else.")
    from cw import moodlinks, planning, resources  # after the checks
    from tests import test_f4c1 as T
    root.mkdir(parents=True, mode=0o700)
    a = T.App(root, read=lambda: resources.readings(root)).seed()
    stripes = lambda p, q, n: T.png(480, 300, lambda x, y: p if (x // n + y // n) % 2 else q)  # noqa: E731
    pics = [a.pics.add(a.A, a.pA, stripes(*s), f"clay {i + 1}.png")[0] for i, s in enumerate((((181, 83, 60), (233, 228, 218), 60), ((79, 107, 106), (200, 210, 208), 30), ((30, 29, 27), (184, 148, 108), 75)))]
    text = lambda n, t: T.item(n, "text", text=t)  # noqa: E731
    base = {"title": "Spring glazes (fictional)", "intent": "Made-up board for trying things out"}
    m = a.boards.create(a.A, a.pA, {"content": {**base, "items": [T.item(1, image_id=pics[0]["id"]), text(2, "Quiet window light")], "language": {"lighting": {"text": "One window, soft"}}}})
    d = a.plan(a.A, a.pA, [{"kind": "none"}])
    ct = d["content"]
    ct["shot_list"]["shots"] = [{"id": "sh_hands1", "scene_id": None, "framing": "Close", "movement": "Static", "subject": "Hands on clay", "duration_s": 3, "assets": "", "notes": "", "origin": "founder"}]
    ct["treatment"]["fields"]["visual_direction"] = {"text": "Calm, close to the hands", "source": None}
    rev, dv, ct = planning.save_request({"revision": d["revision"], "deliverables": [{"key": k} for k in ("treatment", "storyboard", "shot_list")], "content": ct})
    d = a.plans.save_draft(a.A, a.pA, d["id"], rev, dv, ct)
    moodlinks.Links(a.store).create(a.A, a.pA, {"board": m["id"], "revision": 1, "target": {"kind": "shot", "id": d["id"], "item": "sh_hands1"}, "note": "light on the hands"})
    items = [*m["content"]["items"], T.item(3, image_id=pics[1]["id"]), T.item(4, image_id=pics[2]["id"])]
    m = a.boards.save(a.A, a.pA, m["id"], {"revision": 1, "content": {**m["content"], "items": items, "language": {"lighting": {"text": "Two windows, harder"}}}})
    a.boards.decide(a.A, a.pA, m["id"], {"kind": "approved", "revision": 2})
    print(f"Ready: {root}\nWorkspace “Halden Clay (fictional)”, project “Spring”. The shot “Hands on clay” is linked to revision 1 of the board; revision 2 is approved.")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
