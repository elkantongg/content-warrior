"""Issue #278, acceptance #199 G12: nothing the founder says in private reaches the public page or its history file through our code.

Criteria, fixed before the run:
1. The page (office/board) has no field that takes text, holds no address but today's, sends nothing but readings, and whatever is pressed on it opens
   no conversation but the nine of test_office_chats.
2. The history files that cw-board publishes are exactly what office/ledger.js makes of public records: a new key, or another value, fails.
3. control.py add writes one issue with exactly the given title, the stream line and the text, and nothing else.
All records here are made up, and nothing is asked of the network. Conversations in the founder's own Claude account are outside all of this.
"""
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "office"))
sys.path.insert(0, str(ROOT / "tests"))
import control as O  # noqa: E402
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)
import test_office_chats as chats  # noqa: E402

BOARD = ROOT / "office" / "board"
NODE = unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
NINE = {"https://claude.ai/code/" + x for x in chats.EXPECTED.values()}
PUBLIC = "https://github.com/%s/" % O.REPO
# The whole of every tag of index.html that holds an address or a rule for addresses, as it is today.
ADDRESSED = [
    """<meta http-equiv="Content-Security-Policy" content="default-src 'none'; script-src 'self'; style-src 'self'; img-src data:; connect-src 'self' https://api.github.com https://raw.githubusercontent.com; base-uri 'none'; form-action 'none'">""",
    '<link rel="icon" href="data:,">', '<link rel="stylesheet" href="board.css">', '<a id="code" target="_blank" rel="noopener noreferrer">',
    '<script src="model.js">', '<script src="scene.js">', '<script src="page.js">']
OPENER = 'window.open("https://claude.ai/code/" + CHATS[k], "_blank", "noopener,noreferrer")'
# What the page's scripts make today. A new kind of element, an image or a frame among them, fails.
MADE = {"a", "b", "button", "dd", "details", "div", "dl", "dt", "em", "h2", "h3", "i", "li", "option", "p", "section", "span", "strong", "summary", "time", "ul",
        "circle", "ellipse", "g", "path", "polygon", "polyline", "rect", "text"}


def read(path):
    return path.read_text(encoding="utf-8")


class Page(unittest.TestCase):
    ROOT, page = BOARD, T.Dashboard.page

    def scripts(self):
        found = re.findall(r'<script\b[^>]*?src="([^"]+)"', read(BOARD / "index.html"))
        self.assertEqual(found, ["model.js", "scene.js", "page.js"])
        return "".join(read(BOARD / f) for f in found)

    def test_there_is_no_field_for_the_founders_text(self):
        html = read(BOARD / "index.html")
        self.assertEqual(re.findall(r"<(?:input|textarea|form|select|iframe|object|embed)\b[^>]*>", html, re.I),
                         ['<input id="moment" type="range" min="0" max="0" value="0" aria-label="Moment in the records">', '<select id="who" aria-label="Agent">'])
        self.assertNotRegex(html, r"(?i)contenteditable|role=.textbox|<script(?![^>]*\ssrc=)|\son[a-z]+=")
        self.assertNotRegex(self.scripts(), r"""(?i)["'`](input|textarea|form|select|iframe|textbox)["'`]|contenteditable|designMode|\bprompt\(|innerHTML|outerHTML|insertAdjacentHTML|document\.write""")

    def test_the_page_holds_no_other_address(self):
        html, code = read(BOARD / "index.html"), self.scripts()
        self.assertEqual(re.findall(r"(?i)<(?:a|area|base|img|link|script)\b[^>]*>|<[^>]*\b(?:href|src|srcset|action|formaction|ping|data|poster|background|http-equiv)\s*=[^>]*>", html), ADDRESSED)
        # One opener, one maker of links (GitHub's only) and one address set later, the new-chat link.
        self.assertIn(OPENER, code)
        self.assertEqual([len(re.findall(x, code)) for x in (r"\bopen\b\s*\(", r"""\bel\(\s*["'`]a["'`]""", r"\bhref\s*:", r"\.href\s*=(?!=)")], [1, 1, 1, 1])
        self.assertEqual(set(re.findall(r"\bwindow\.(\w+)", code)), {"open", "matchMedia", "addEventListener", "ononline"})
        self.assertNotRegex(code, r"(?<!\bin )\bwindow\b(?!\.)")  # no other name for it, by which it could be opened
        self.assertNotRegex(code, r"""["'`](?:img|image|video|audio|picture|track|script|iframe|frameset|embed|area|base|meta)["'`]|\b(?:src|srcset|srcdoc|poster|ping|formAction)\b|\.click\b|\bparent\.|\btop\.|\bself\.""")

    def test_the_code_has_no_way_to_send_but_the_reading(self):
        code = self.scripts()
        self.assertEqual(len(re.findall(r"\bfetch\b", code)), 1)
        self.assertIn('fetch(url, { cache, credentials: "omit", signal: AbortSignal.timeout(20000) })', code)
        # The cache rule is passed in (#285): "no-cache" unless said otherwise, and "force-cache" for the settings file alone. These are all the uses of the reading.
        self.assertIn('CFG = "https://raw.githubusercontent.com/" + REPO + "/main/office/office.json";', code)
        self.assertEqual(sorted(re.findall(r"(?<![\w.$])get\b[^)\n]*\)?", code)),
                         sorted(['get(k, d)', 'get(url, cache = "no-cache")', 'get(CFG, ask ? "no-cache" : "force-cache")', 'get("ledger.json")', 'get("ledger-older.json")', 'get(API + x)']))
        self.assertEqual(len(re.findall(r"(?<![\w-])cache\b", code)), 2)  # the reading's own parameter and its one use, never set again
        self.assertEqual(sorted(re.findall(r"[\w-]+-cache\b|\bonly-if-cached\b|\bno-store\b|\breload\b", code)), ["force-cache", "no-cache", "no-cache"])
        self.assertNotRegex(code, r"XMLHttpRequest|sendBeacon|WebSocket|WebTransport|EventSource|RTCPeerConnection|serviceWorker|importScripts|\bimport\(|new Image\b|\.src\s*=|\.action\s*=|\.submit\(|\blocation\b")
        self.assertEqual(sorted(re.findall(r"session_\w+", code)), sorted(chats.EXPECTED.values()))
        self.assertIn(ADDRESSED[0], read(BOARD / "index.html"))

    @NODE
    def test_a_used_page_only_reads_and_opens_only_the_nine(self):
        # Every handler on the page is fired: each button, select and slider that was drawn, the keys, and what the page hangs on the document and window.
        r = self.page("""const vm=require('vm'),make=vm.createContext;let win;
          vm.createContext=o=>{win=o.window;o.Notification=win.Notification={permission:'default',requestPermission:async()=>'default'};return make(o)};
          const entry={n:3,what:'Done',why:'Why',about:'',who:['NEO'],at:z(90),url:'https://github.com/i/3',pulls:[]};
          const kept={ledger:{made:z(1),entries:[entry],more:1},older:{entries:[{...entry,n:2,at:z(60*24*40)}]}},p=open(d.now,github,kept);await p.settle();
          const who=p.ids.who,hrefs=new Set(),tags=new Set(),fired=new Set(),fixed=[];
          const nodes=()=>{const all=[],walk=n=>{if(!n||typeof n!=='object'||all.includes(n))return;all.push(n);(n.kids||[]).forEach(walk)};Object.values(p.ids).forEach(walk);return all};
          const look=()=>{for(const n of nodes()){if(n.href)hrefs.add(n.href);for(const x of n.kids)if(x&&typeof x==='object')tags.add(x.tag);if(n.attrs&&['src','href','xlink:href'].some(k=>k in n.attrs))hrefs.add('attribute')}};
          const event=key=>({key,target:who,preventDefault(){},stopPropagation(){}});
          const fire=async(at,name,f)=>{fired.add(at+' '+name);await f(event('Enter'));await p.settle();look()};
          const keys=async()=>{for(const key of ['Escape','Enter',' ','a'])for(const [name,f] of [...Object.entries(p.listeners),...[p.document,p.document.body,win].flatMap(t=>Object.keys(t).filter(k=>k.startsWith('on')).map(k=>[k,t[k]]))]){
            if(typeof f==='function'){fired.add('page '+name);await f(event(key));await p.settle();look()}}};
          const pick=k=>{const tag=p.ids.tags.kids.find(x=>x.value==='see-'+k);if(tag)tag.onclick()};
          for(const o of who.kids){who.value=o.value;who.onchange();p.ids.talk.onclick();fixed.push([o.value,p.ids.code.href]);pick(o.value);await keys();pick(o.value);look();
            for(const n of nodes())for(const name of Object.keys(n).filter(k=>k.startsWith('on')&&typeof n[k]==='function')){if(n!==who)who.value=o.value;await fire(Object.keys(p.ids).find(k=>p.ids[k]===n)||n.id||n.tag,name,n[name])}
            await keys()}
          await p.pass(40);p.ids.live.onclick();await p.settle();look();
          return {calls:p.calls,opened:p.opened,fixed,hrefs:[...hrefs],tags:[...tags],fired:[...fired]}""")
        for wanted in ("shut onclick", "alerts onclick", "talk onclick", "meet onclick", "play onclick", "live onclick", "older onclick", "span-month onclick", "page keydown"):
            self.assertIn(wanted, r["fired"])
        self.assertEqual({a[0] for a in r["opened"]}, NINE)
        self.assertEqual({tuple(a[1:]) for a in r["opened"]}, {("_blank", "noopener,noreferrer")})
        self.assertEqual({(c["method"], c["credentials"], tuple(c["headers"])) for c in r["calls"]}, {("GET", "omit", ())})
        api = "https://api.github.com/repos/%s/" % re.escape(O.REPO)
        reading = (r"%s(commits\?sha=%s&per_page=100|issues\?state=all&labels=cw:task&creator=%s&sort=updated&per_page=100|pulls\?state=all&sort=updated&direction=desc&per_page=50"
                   r"|issues/comments\?sort=updated&direction=desc&per_page=100|actions/workflows/cw-watch\.yml/runs\?per_page=30)"
                   r"|https://raw\.githubusercontent\.com/%s/main/office/office\.json") % (api, re.escape(O.C["lock_branch"].replace("/", "%2F")), re.escape(O.FOUNDER), re.escape(O.REPO))
        self.assertEqual([c["url"] for c in r["calls"] if not re.fullmatch(reading, c["url"])], [])
        self.assertEqual(len({c["url"] for c in r["calls"]}), 6)
        # The one link to claude.ai starts a new chat, for a conversation that was deleted: its words are the page's own, the same for every founder.
        words = self.page_chats([k for k, _ in r["fixed"]])
        self.assertEqual([h for _, h in r["fixed"]], words)
        self.assertEqual([h for h in r["hrefs"] if not h.startswith(("https://github.com/", "https://claude.ai/code?prompt="))], [])
        self.assertLessEqual({h for h in r["hrefs"] if h.startswith("https://claude.ai/")}, set(words))
        self.assertEqual(sorted(set(r["tags"]) - MADE), [])

    def page_chats(self, keys):
        code = "const B=require(process.argv[1]);console.log(JSON.stringify(JSON.parse(process.argv[2]).map(k=>B.chat(k,'',process.argv[3]))))"
        r = subprocess.run(["node", "-e", code, str(BOARD / "model.js"), json.dumps(keys), O.REPO], capture_output=True, text=True, check=True, timeout=60)
        return json.loads(r.stdout)


@NODE
class HistoryFile(unittest.TestCase):
    def published(self, records, grants):
        """office/ledger.js run as cw-board runs it, on a made-up GitHub: (the files it wrote beside the page, what it asked for)."""
        with tempfile.TemporaryDirectory() as d:
            for f in ("ledger.js", "office.json", "board/model.js"):
                (Path(d) / f).parent.mkdir(exist_ok=True)
                shutil.copy(ROOT / "office" / f, Path(d) / f)
            (Path(d) / "grants.json").write_text(json.dumps(grants))
            (Path(d) / "records.json").write_text(json.dumps(records))
            (Path(d) / "answer.js").write_text("""const fs=require('fs'),all=JSON.parse(fs.readFileSync(__dirname+'/records.json'));
              globalThis.fetch=async(url,o={})=>{fs.appendFileSync(__dirname+'/asked',JSON.stringify([url,o.method||'GET',o.body===undefined])+'\\n');
                const list=/\\/(issues\\/comments|commits|issues|pulls)\\?/.exec(url)[1];const page=+/&page=(\\d+)/.exec(url)[1];return {ok:true,json:async()=>all[list].slice((page-1)*100,page*100)}};""")
            before = {p.relative_to(d).as_posix() for p in Path(d).rglob("*")}
            r = subprocess.run(["node", "-r", d + "/answer.js", d + "/ledger.js"], cwd=d, capture_output=True, text=True, timeout=60)
            self.assertEqual(r.returncode, 0, r.stderr)
            new = {p.relative_to(d).as_posix() for p in Path(d).rglob("*")} - before - {"asked"}
            return {f: json.loads(read(Path(d) / f)) for f in new}, [json.loads(x) for x in read(Path(d) / "asked").splitlines()]

    def records(self, tasks=1):
        by, at = {"login": O.FOUNDER}, "2026-12-01T00:0%d:00Z"
        task = lambda n, state, labels, **k: {"number": n, "user": by, "state": state, "title": "Title %d" % n, "html_url": PUBLIC + "issues/%d" % n, "closed_at": at % 3 if state == "closed" else None,
                                             "updated_at": at % 4, "labels": [{"name": x} for x in ["cw:task", *labels]], "body": "**Goal.** Goal %d\n**For.** Purpose %d\nNot carried %d\n" % (n, n, n), **k}
        said = lambda n, c, body, who=by: {"user": who, "body": body, "created_at": at % 1, "updated_at": at % 2, "html_url": PUBLIC + "issues/%d#issuecomment-%d" % (n, c),
                                           "issue_url": "https://api.github.com/repos/%s/issues/%d" % (O.REPO, n)}
        note = lambda state: "OFFICE-WORK " + json.dumps({"agent": "developer", "state": state, "note": "Note " + state, "extra": "Not carried"}) + "\nNot carried"
        done = [task(100 + k, "closed", ["cw:done"]) for k in range(tasks)]
        return {"commits": [{"sha": "c" * 40, "html_url": PUBLIC + "commit/c", "commit": {"message": json.dumps({"state": "free", "at": at % 0, "note": "Not carried", "claims": []})}}],
                "issues": done + [task(5, "open", []), task(6, "closed", ["cw:done"], user={"login": "stranger"})],
                "pulls": [{"number": 7, "user": by, "state": "closed", "title": "Not carried", "html_url": PUBLIC + "pull/7", "head": {"ref": "claude/cw-task-100", "sha": "a" * 40},
                           "draft": False, "created_at": at % 1, "merged_at": at % 2, "body": "Not carried"},
                          {"number": 8, "user": by, "state": "closed", "title": "Office: title 8", "html_url": PUBLIC + "pull/8", "head": {"ref": "office/made-up", "sha": "b" * 40},
                           "draft": False, "created_at": at % 1, "merged_at": at % 1, "body": "The first long line of an office change is carried.\nNot carried"}],
                "issues/comments": [said(5, 1, note("testing")), said(5, 2, "Not carried"), said(5, 3, note("blocked"), {"login": "stranger"}), said(100, 4, "CW-REPORT ORION\nNot carried")]}

    GRANTS = {"1": ["a.py"]}

    def carried(self, tasks):
        """Every value the two files hold for records(tasks): the newest entries in the first file, the rest in the older one, and nothing else."""
        entry = lambda n, why, about, who, at, url, pull, sha: {"n": n, "what": "Title %d" % n, "why": why, "about": about, "who": who, "at": "2026-12-01T00:0%d:00Z" % at, "url": PUBLIC + url,
                                                               "pulls": [] if pull is None else [{"n": pull, "url": PUBLIC + "pull/%d" % pull, "sha": sha * 10}]}
        entries = [entry(100 + k, "Purpose %d" % (100 + k), "", ["ORION"] if not k else [], 3, "issues/%d" % (100 + k), None if k else 7, "a") for k in range(tasks)]
        entries.append(entry(8, "", "The first long line of an office change is carried.", [], 1, "pull/8", 8, "b"))
        files, asked = self.published(self.records(tasks), self.GRANTS)
        self.assertEqual(sorted(files), ["board/ledger-older.json", "board/ledger.json"])
        first, older = files["board/ledger.json"], files["board/ledger-older.json"]
        self.assertRegex(first.pop("made"), r"^\d{4}-\d\d-\d\dT[\d:.]+Z$")
        n = len(first["entries"])
        self.assertEqual(first, {"grants": self.GRANTS, "more": len(entries) - n, "left": 0, "entries": entries[:n],
                                 "work": [{"agent": "developer", "state": "testing", "note": "Note testing", "n": 5, "at": "2026-12-01T00:02:00Z", "since": "2026-12-01T00:01:00Z",
                                           "url": PUBLIC + "issues/5#issuecomment-1", "tn": 5}]})
        self.assertEqual(older, {"entries": entries[n:]})
        return older["entries"], asked

    def test_it_carries_todays_kinds_of_public_content_and_no_other(self):
        older, asked = self.carried(1)
        self.assertEqual(older, [])
        lists = "https://api.github.com/repos/%s/" % O.REPO
        self.assertEqual({(m, empty) for _, m, empty in asked}, {("GET", True)})
        self.assertEqual([u[len(lists):] if u.startswith(lists) else u for u, _, _ in asked],
                         ["commits?sha=%s&per_page=100&page=1" % O.C["lock_branch"].replace("/", "%2F"), "issues?state=all&per_page=100&page=1",
                          "pulls?state=all&per_page=100&page=1", "issues/comments?sort=created&direction=desc&per_page=100&page=1"])

    def test_the_older_file_carries_entries_and_nothing_else(self):
        older, _ = self.carried(99)
        self.assertGreater(len(older), 0)
        self.assertTrue(older[-1]["pulls"] and older[-1]["about"])  # an office change, with its pull request, is in the older file

    def unlike_permissions(self, grants):
        """What of office/grants.json, which is published whole, is not a task number with paths of the repository or the policy in today's form."""
        tops = {p.name for p in ROOT.iterdir() if p.is_dir()}

        def paths(x):
            return isinstance(x, list) and all(isinstance(p, str) and re.fullmatch(r"[\w.-]+(?:/[\w.-]+)*", p) and ".." not in p
                                               and ((ROOT / p).exists() or p.split("/")[0] in tops and re.search(r"/.*\.\w+$", p)) for p in x)
        forms = {"id": lambda x: re.fullmatch(r"office-\d+", str(x)), "stream": lambda x: x in O.C["streams"], "until": lambda x: re.fullmatch(r"\d{4}-\d\d-\d\d", str(x)),
                 "routine": paths, "approved": paths, **{k: lambda x: type(x) is int for k in O.CAPS}}
        bad = []
        for key, value in grants.items():
            if key == "standing":
                bad += ["standing"] if not isinstance(value, dict) else ["standing." + k for k, x in value.items() if k not in forms or not forms[k](x)]
            elif not re.fullmatch(r"[1-9]\d*", key) or not paths(value):
                bad.append(key)
        return bad

    def test_the_permissions_it_copies_hold_only_task_numbers_paths_and_the_policy(self):
        self.assertEqual(self.unlike_permissions(json.loads(read(ROOT / "office" / "grants.json"))), [])
        for bad in ({"private": "x"}, "Secretclientname", ["Secretclientname"], ["a private remark"], [{"p": "office/control.py"}]):
            self.assertEqual(self.unlike_permissions({"261": bad}), ["261"], bad)
        self.assertEqual(self.unlike_permissions({"standing": {"id": "Secretclientname", "note": "x"}}), ["standing.id", "standing.note"])

    def test_nothing_else_is_put_beside_the_page(self):
        flow = read(ROOT / ".github" / "workflows" / "cw-board.yml")
        self.assertEqual(re.findall(r"\brun: *(.*)", flow), ["node office/ledger.js"])
        self.assertEqual(re.findall(r"uses: ([^@\s]+)", flow), ["actions/checkout", "actions/upload-pages-artifact", "actions/deploy-pages"])
        self.assertIn("with: {path: office/board}", flow)
        self.assertEqual({p.name for p in BOARD.iterdir()} - {"ledger.json", "ledger-older.json"}, {"index.html", "board.css", "model.js", "scene.js", "page.js"})


class Queueing(unittest.TestCase):
    TITLE = "Made-up task: ünïcode & <b> \"quoted\""
    TEXT = ("**Goal.** Made up.\n**For.** A test.\n**Done when**\n1. It is done.\n\n**Lead:** NEO\nDepends on: none\nFiles: cw/made_up.py\n"
            "\n  Indented, é😀, kept as written.  \n")

    def add(self, *more):
        """control.py add against a made-up gh. (every command that was run, the answer, the files left in the folder)"""
        ran, made = [], []

        def run(args, *a, **k):
            ran.append((list(args), k.get("input")))
            path = args[2]
            if "--method" in args and args[args.index("--method") + 1] == "GET":
                if "/contents/office/grants.json?ref=main" in path:
                    out = {"content": "e30=", "encoding": "base64", "type": "file", "size": 2, "sha": "x"}
                else:
                    out = [[{"number": 9, **x} for x in made]] if "--slurp" in args else made
            else:
                made.append(json.loads(k["input"]))
                out = {"number": 9}
            return subprocess.CompletedProcess(args, 0, json.dumps(out), "")

        def no(*a, **k):
            raise AssertionError("another way out: %r" % (a,))

        here = os.getcwd()
        with tempfile.TemporaryDirectory() as d:
            (Path(d) / "body").write_text(self.TEXT, encoding="utf-8")
            os.chdir(d)
            try:
                with mock.patch.object(subprocess, "run", run), mock.patch.object(subprocess, "Popen", no), mock.patch.object(os, "system", no), \
                        mock.patch("socket.socket.connect", no), mock.patch.object(O, "content", wraps=O.content) as content, mock.patch("builtins.print") as said, \
                        mock.patch.object(sys, "argv", ["control.py", "add", "--stream", "office", "--title", self.TITLE, "--body-file", "body", *more]):
                    code = O.main()
                content.assert_called_once_with("office/grants.json", "main")
                return ran, (code, json.loads(said.call_args.args[0])), sorted(os.listdir(d))
            finally:
                os.chdir(here)

    def test_one_issue_with_the_title_the_stream_line_and_the_text(self):
        for more, labels in ([], ["cw:task", "cw:queued"]), (["--first"], ["cw:task", "cw:queued", "cw:first"]):
            with self.subTest(more):
                ran, answer, files = self.add(*more)
                self.assertEqual({tuple(a[:2]) for a, _ in ran}, {("gh", "api")})
                writes = [(a[2:], data) for a, data in ran if a[a.index("--method") + 1] != "GET" or data is not None]
                self.assertEqual([a for a, _ in writes], [["repos/%s/issues" % O.REPO, "--method", "POST", "--input", "-"]])
                self.assertEqual(json.loads(writes[0][1]), {"title": self.TITLE, "body": "Stream: office\n\n" + self.TEXT, "labels": labels})
                reads = {a[2] for a, _ in ran if a[a.index("--method") + 1] == "GET"}
                self.assertEqual(reads, {"repos/%s/issues?state=all&labels=cw:task&creator=%s&per_page=100" % (O.REPO, O.FOUNDER), "repos/%s/contents/office/grants.json?ref=main" % O.REPO})
                self.assertEqual((answer, files), ((0, {"issue": 9}), ["body"]))


if __name__ == "__main__":
    unittest.main()
