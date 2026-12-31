"""After a lost connection the office page tries again soon (issue #245). The real page.js in office/page_stub.js; synthetic data only."""
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

# `run` moves the clock of one browser's tabs by so many seconds; `reads` are the seconds at which a reading began; `win` is the window of the tab opened last.
HELP = """const vm=require('vm'),make=vm.createContext;let win;vm.createContext=c=>{win=c.window;return make(c)};
const run=async(ps,s)=>{const end=ps[0].now()+s*1000;for(let t;Number.isFinite(t=Math.min(...ps.map(p=>p.due(end))));){ps.forEach(p=>p.set(t));for(const p of ps)await p.run();}ps.forEach(p=>p.set(end));};
const reads=(...ps)=>ps.flatMap(p=>p.calls.filter(c=>c.url.startsWith('https://raw.')).map(c=>Math.round((c.at-d.now)/1000))).sort((a,b)=>a-b);
const gaps=(...ps)=>reads(...ps).map((t,i,a)=>t-a[i-1]).slice(1);
const online=async p=>{if(win.ononline)win.ononline();await p.settle();},front=async p=>{p.document.visibilityState='visible';p.listeners.visibilitychange();await p.settle();};
const good=()=>{hub.fail=null;hub.lock=now=>[claim(new Date(now).toISOString())]},down=()=>{hub.fail=()=>'down'};
"""


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class Retry(unittest.TestCase):
    ROOT = T.Dashboard.ROOT
    page = T.Dashboard.page

    def js(self, code):
        return self.page(HELP + code)

    def assertSoon(self, seconds):
        self.assertTrue(18 <= seconds <= 25, "%s seconds, not about 20" % seconds)

    def test_a_full_reading_without_an_answer_is_tried_again_after_about_20_seconds_once(self):
        r = self.js("down();const p=open(d.now,github);await p.settle();await run([p],800);return reads(p)")
        self.assertEqual(r[0], 0)
        self.assertSoon(r[1])
        self.assertEqual([b - a for a, b in zip(r[1:], r[2:])], [360, 360])  # then the ordinary time

    def test_a_claim_reading_without_an_answer_is_tried_again_after_about_20_seconds_once(self):
        r = self.js("good();const p=open(d.now,github);await p.settle();await run([p],170);down();await run([p],370);return [reads(p),p.text('fresh')]")
        at, fresh = r
        self.assertTrue(180 <= at[1] <= 200, at)  # the ordinary claim reading, which fails
        self.assertSoon(at[2] - at[1])
        self.assertEqual(at[3], 360)  # then the ordinary time: the full reading that was due
        self.assertEqual(fresh, "Disconnected")

    def test_a_call_that_gets_no_answer_in_time_counts_as_well(self):
        r = self.js("hub.fail=()=>({slow:30000});const p=open(d.now,github);await run([p],100);return reads(p)")
        self.assertSoon(r[1] - 20)  # the call itself gives up after 20 seconds

    def test_online_again_or_in_front_reads_at_once_one_time_until_a_reading_succeeds(self):
        for event in ("online", "front"):
            with self.subTest(event):
                r = self.js("""down();const p=open(d.now,github);await p.settle();await run([p],60);const n=()=>reads(p).length,out=[n()];await %s(p);out.push(n(),reads(p).at(-1),p.text('fresh'),p.text('parts'));
                  for(let i=0;i<5;i++){await run([p],5);await online(p);await front(p);}out.push(n());
                  good();await run([p],400);out.push(p.text('fresh'),p.state());const m=n();await online(p);await front(p);out.push(n()-m);
                  down();await run([p],400);const k=reads(p).filter(t=>t>(p.now()-d.now)/1000-400);out.push(k);const j=n();await run([p],1);await %s(p);out.push(n()-j);return out""" % (event, event))
                self.assertEqual(r[:3], [2, 3, 60])
                self.assertEqual(r[3:6], ["Disconnected", "Unknown", 3])  # nothing is shown as known, and the second time brings nothing
                self.assertEqual(r[6:9], ["Live", "working", 0])  # read again: live; with nothing lost the two events read nothing
                self.assertSoon(r[9][1] - r[9][0])  # the next outage has its own two tries
                self.assertEqual(r[10], 1)

    def test_an_early_return_does_not_take_the_try_after_20_seconds(self):
        r = self.js("down();const p=open(d.now,github);await p.settle();await run([p],5);await online(p);await run([p],60);return reads(p)")
        self.assertEqual(r[:2], [0, 5])
        self.assertSoon(r[2])
        self.assertEqual(len(r), 3)

    def test_a_return_on_the_same_tick_of_a_coarse_clock_is_not_lost(self):
        r = self.js("down();const p=open(d.now,github);await p.settle();await online(p);await run([p],2);return reads(p)")
        self.assertEqual(r, [0, 0])

    def test_online_again_reads_everything_a_full_reading_missed(self):
        r = self.js("""good();const p=open(d.now,github);await p.settle();await run([p],350);down();await run([p],280);
          hub.fail=null;const n=api(p).filter(c=>c.url.includes('/issues?')).length;await online(p);return [api(p).filter(c=>c.url.includes('/issues?')).length-n,p.text('fresh')]""")
        self.assertEqual(r, [1, "Live"])  # a claim reading failed after the full one: the whole of it is read, not the claim alone

    def test_any_answer_keeps_the_ordinary_times(self):
        api_ = "u.startsWith('https://api.')"
        limit = "{status:403,headers:{'x-ratelimit-remaining':'0','x-ratelimit-reset':String((now+60000)/1000)}}"
        for name, fail in [("500", "()=>({status:500})"), ("403", "()=>({status:403})"), ("429", "()=>({status:429})"), ("limit", "(u,now)=>(%s)" % limit), ("not JSON", "()=>({text:true})"), ("no settings", "()=>({body:{}})"),
                           ("an object for the claim", "u=>u.includes('/commits?')?{body:{message:'x'}}:null"), ("one silent, one refused", "u=>u.includes('/pulls?')?'down':u.includes('/issues?')?{status:500}:null"),
                           ("one refused, one silent", "u=>u.includes('/issues?')?'down':u.includes('/pulls?')?{status:500}:null"),
                           ("one silent, the limit used up", "(u,now)=>u.includes('/pulls?')?'down':%s?{body:[],headers:%s.headers}:null" % (api_, limit))]:
            with self.subTest(name):
                r = self.js("hub.fail=%s;const p=open(d.now,github);await p.settle();await run([p],10);await online(p);await front(p);await run([p],170);return reads(p)" % fail)
                self.assertEqual(r, [0])

    def test_an_answer_after_silence_ends_the_tries(self):
        r = self.js("""down();const p=open(d.now,github);await p.settle();hub.fail=()=>({status:500});await run([p],60);const n=reads(p).length;await online(p);await front(p);
          const m=reads(p).length;down();await run([p],800);return [n,m,gaps(p)]""")
        self.assertEqual(r[:2], [2, 2])
        self.assertEqual(r[2][1:], [360, 360])  # silent again, without a success between: no second try after 20 seconds
        # the return to the front before the 20 seconds is refused: the try that was still waiting is dropped
        r = self.js("down();const p=open(d.now,github);await p.settle();await run([p],5);hub.fail=()=>({status:500});await front(p);await run([p],200);return reads(p)")
        self.assertEqual(r, [0, 5])

    def test_one_hour_of_a_lost_connection_stays_within_the_cap_with_one_reading_tab(self):
        # the settings still arrive, so that every reading makes its calls to the API; "flapping" answers every other reading
        for tabs in (1, 2):
            with self.subTest(tabs=tabs):
                r = self.js("""good();const s={},ps=[];for(let i=0;i<%d;i++){ps.push(open(d.now,github,s));await ps[i].settle();}
                  hub.fail=u=>u.startsWith('https://api.')?'down':null;await run(ps,1);for(let m=0;m<60;m++){await run(ps,60);for(const p of ps){await front(p);await online(p);}}
                  return [busiest({calls:ps.flatMap(api)}),reads(...ps),ps.map(p=>p.text('fresh'))]""" % tabs)
                most, at, fresh = r
                self.assertLessEqual(most, 58)
                self.assertEqual(fresh, ["Disconnected"] * tabs)
                self.assertEqual(len([1 for a, b in zip(at, at[1:]) if b - a < 100]), 2, at)  # one try after 20 seconds and one at the return, whatever the number of tabs
                self.assertEqual(len(at), len(set(at)), at)
                r = self.js("""good();const s={},ps=[];for(let i=0;i<%d;i++){ps.push(open(d.now,github,s));await ps[i].settle();}
                  let on=false;hub.fail=u=>{if(u.startsWith('https://raw.'))on=!on;return on&&u.startsWith('https://api.')?'down':null};for(let i=0;i<360;i++){await run(ps,10);for(const p of ps){await front(p);await online(p);}}
                  return busiest({calls:ps.flatMap(api)})""" % tabs)
                self.assertLessEqual(r, 58)

    def test_a_kept_try_of_another_shape_is_discarded(self):
        for again in ("7", "{what:{toString:1,valueOf:1}}", "{what:'full',soon:{toString:1,valueOf:1}}", "{what:'full',woke:'x'}"):
            with self.subTest(again):
                r = self.js("""good();const s={'office.attempt':JSON.stringify({at:d.now-60000,done:true,again:%s})},p=open(d.now,github,s);await p.settle();await run([p],60);
                  return [p.state(),p.store['office.attempt'].includes('toString')||p.store['office.attempt'].includes('"x"')]""" % again)
                self.assertEqual(r, ["working", False])


if __name__ == "__main__":
    unittest.main()
