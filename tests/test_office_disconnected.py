"""The office page says when only its own connection is lost (issue #247). The real office/board/page.js against the made-up GitHub of office/test_office.py. No browser and no screen reader."""
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

START = "This page has no connection to GitHub ("
UNKNOWN = "), so what the employees do now is not known from here; "
READ = r"GitHub was last read in full on \d{1,2} \w{3}, 8:00\sPM Singapore time\.$"
NEVER = "no earlier reading of GitHub is kept here."
# The page with one good reading behind it, and what is seen of the sentence.
GOOD = """const p=open(d.now,github);await p.settle();const line=()=>p.ids.now.kids[0],see=()=>[line().hidden,line().textContent,p.ids.say.textContent,p.text('fresh')];"""


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class Disconnected(unittest.TestCase):
    ROOT, page = T.Dashboard.ROOT, T.Dashboard.page

    def lost(self, seen, why):
        hidden, text, said, mark = seen
        self.assertEqual((hidden, mark, said), (False, "Disconnected", text))
        self.assertTrue(text.startswith(START + why + UNKNOWN), text)
        self.assertRegex(text, READ)

    def test_it_appears_with_the_true_reason_and_goes_with_the_next_good_reading(self):
        for fail, why in [("()=>'down'", "GitHub could not be reached"),
                          ("u=>u.startsWith('https://api.')?{status:429}:null", "GitHub's hourly limit for this connection is reached")]:
            with self.subTest(why):
                r = self.page(GOOD + """const a=see();hub.fail=%s;await p.pass(7);const b=see(),rows=p.text('parts');hub.fail=null;await p.pass(70);return [a,b,rows,see()]""" % fail)
                self.assertEqual(r[0][:2], [True, ""])
                self.lost(r[1], why)
                self.assertNotRegex(r[2], "working|reviewing|testing")  # nothing old is shown as present
                self.assertEqual((r[3][:2], r[3][3]), ([True, ""], "Live"))
                self.assertNotIn("connection", r[3][2])

    def test_the_pages_own_limit_is_named_as_its_own(self):
        r = self.page(GOOD + """const s={...p.store,'office.attempt':JSON.stringify({at:d.now,done:true,log:Array.from({length:58},(_,i)=>(d.now+60000)+'/other/'+i)})};
          const q=open(d.now+8*60000,github,s);await q.settle();const x=q.ids.now.kids[0];return [x.hidden,x.textContent,q.ids.say.textContent,q.text('fresh')]""")
        self.lost(r, "The page's own limit of 58 calls an hour is reached")

    def test_without_an_earlier_reading_it_says_so(self):
        r = self.page("""hub.fail=()=>'down';const p=open(d.now,github);await p.settle();const x=p.ids.now.kids[0];return [x.hidden,x.textContent,p.ids.say.textContent,p.text('parts')]""")
        text = START + "GitHub could not be reached" + UNKNOWN + NEVER
        self.assertEqual(r, [False, text, text, "Unknown"])

    def test_a_screen_reader_is_told_once(self):
        r = self.page(GOOD + """hub.fail=()=>'down';await p.pass(7);const told=p.ids.say.kids,text=p.ids.say.textContent;let again=0;
          await p.pass(30,async()=>{if(p.ids.say.kids!==told)again++});return [text,again,p.ids.say.textContent,line().getAttribute('aria-live')]""")
        self.assertTrue(r[0].startswith(START), r[0])
        self.assertEqual(r[1:], [0, r[0], None])  # the visible line is no second live region

    def test_a_replay_neither_shows_it_nor_says_it_again(self):
        # Hidden by the stylesheet, at once when the replay begins, whether or not the page is drawn again.
        self.assertIn(".past #offline { display: none; }", (self.ROOT / "board.css").read_text())
        r = self.page(GOOD + """const replay=()=>{p.ids.moment.value='0';p.ids.moment.oninput()};hub.fail=()=>'down';await p.pass(7);const told=p.ids.say.kids;
          replay();const cls=p.document.body.className;await p.pass(3);const during=p.ids.say.kids===told;p.ids.live.onclick();await p.settle();return [cls,during,p.ids.say.kids===told,p.document.body.className,line().hidden]""")
        self.assertEqual(r, ["past", True, True, "", False])

    def test_a_connection_lost_during_a_replay_is_said_on_return(self):
        r = self.page(GOOD + """p.ids.moment.value='0';p.ids.moment.oninput();hub.fail=()=>'down';await p.pass(7);const during=p.ids.say.textContent;p.ids.live.onclick();await p.settle();return [during,see()]""")
        self.assertNotIn("connection", r[0])
        self.lost(r[1], "GitHub could not be reached")


if __name__ == "__main__":
    unittest.main()
