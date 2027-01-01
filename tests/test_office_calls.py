"""At most 60 calls an hour reach GitHub, the settings included (issue #265). The real page.js in office/page_stub.js; synthetic data only.
The stub has no HTTP cache, so one is put before its GitHub, as a browser has: "force-cache" answers from what an earlier call received.
Only what reaches the stub's GitHub is counted. The ledger files lie beside the page on GitHub Pages, as the page's own files do: not counted."""
import os
import shutil
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "office"))
import test_office as T  # noqa: E402  (its classes are not imported by name, so that they do not run twice)

HELP = """const vm=require('vm'),make=vm.createContext,http={};
vm.createContext=c=>{const net=c.fetch;c.fetch=async(url,o)=>{if(o.cache==='force-cache'&&url in http)return http[url];const r=await net(url,o);if(url.startsWith('https://')&&r.ok){const b=JSON.stringify(await r.json().catch(()=>null));http[url]={...r,json:async()=>JSON.parse(b)};return http[url]}return r};return make(c)};
const most=calls=>Math.max(...calls.map(c=>calls.filter(x=>x.at>c.at-3600000&&x.at<=c.at).length));
const raw=ps=>ps.flatMap(p=>p.calls).filter(c=>c.url.startsWith('https://raw.')).map(c=>(c.at-d.now)/60000).sort((a,b)=>a-b);
const busy=()=>{let n=0;hub.lock=now=>[claim(new Date(now).toISOString(),{issue:4+(n%3),run:'r'+(n++)})]};
"""


@unittest.skipUnless(shutil.which("node") or os.environ.get("GITHUB_ACTIONS"), "node is not installed")
class Calls(unittest.TestCase):
    ROOT = T.Dashboard.ROOT
    page = T.Dashboard.page

    def js(self, code):
        return self.page(HELP + code)

    def test_no_hour_has_more_than_60_calls_of_any_kind(self):
        # two hours, a claim that changes at every reading, and every minute a return to the front and to the network
        for storage, box in (("kept", "{}"), ("refused", "{blocked:1}")):
            for how, tabs, reload in (("one tab", 1, 0), ("three tabs", 3, 0), ("reload every minute", 1, 1)):
                with self.subTest(storage=storage, how=how):
                    worst, asked, kinds = self.js("""busy();const box=%s;if(%d)box.tab={};let ps=[],gone=[];for(let i=0;i<%d;i++){ps.push(open(d.now,github,box));await ps[i].settle();}
                      for(let m=0;m<120;m++){await together(ps,1);for(const p of ps){p.document.visibilityState='visible';p.listeners.visibilitychange();await p.settle();}
                        if(%d){gone.push(...ps[0].calls);ps[0].close();ps=[open(ps[0].now(),github,box)];await ps[0].settle();}}
                      const all=[...gone,...ps.flatMap(p=>p.calls)];return [most(all),raw([{calls:all}]),[...new Set(all.map(c=>new URL(c.url).host))].sort()]""" % (box, reload, tabs, reload))
                    self.assertLessEqual(worst, 60)
                    self.assertEqual(kinds, ["api.github.com", "raw.githubusercontent.com"])
                    self.assertTrue(all(b - a <= 60 for a, b in zip([0] + asked, asked + [120])), asked)  # at least once an hour

    def test_a_changed_limit_reaches_the_page_within_the_hour(self):
        r = self.js("""const p=open(d.now,github);await p.settle();d.cfg.limits={...d.cfg.limits,changed:7};const kept=()=>JSON.parse(p.store['office.snap']).cfg.limits.changed||0;
          await p.pass(20);const a=[kept(),raw([p]).length];await p.pass(20);return [...a,kept(),raw([p]),p.text('fresh')]""")
        self.assertEqual(r[:3], [0, 1, 7])
        self.assertEqual(len(r[3]), 2, r)
        self.assertTrue(30 <= r[3][1] <= 37, r)
        self.assertEqual(r[4], "Live")

    def test_settings_that_cannot_be_read_are_asked_for_at_each_reading_as_before(self):
        for name, fail in (("no answer", "'down'"), ("refused", "{status:500}"), ("not the settings", "{body:{}}")):
            with self.subTest(name):
                r = self.js("""const p=open(d.now,github);await p.settle();hub.fail=u=>u.startsWith('https://raw.')?%s:null;await p.pass(45);const a=[p.text('fresh'),raw([p]).filter(t=>t>0).length];
                  hub.fail=null;await p.pass(10);const b=raw([p]).length;await p.pass(20);return [...a,p.text('fresh'),raw([p]).length-b,most(p.calls)]""" % fail)
                self.assertEqual(r[0], "Disconnected")
                self.assertGreaterEqual(r[1], 2)  # the due reading of them failed, and the next reading asked again
                self.assertEqual(r[2:4], ["Live", 0])  # read once more, then from the copy again
                self.assertLessEqual(r[4], 60)

    def test_settings_that_fail_every_other_time_stay_within_60(self):
        for tabs in (1, 3):
            with self.subTest(tabs=tabs):
                r = self.js("""busy();let n=0;hub.fail=u=>u.startsWith('https://raw.')&&n++%%2===0?{status:500}:null;const box={},ps=[];for(let i=0;i<%d;i++){ps.push(open(d.now,github,box));await ps[i].settle();}
                  await together(ps,180);return most(ps.flatMap(p=>p.calls))""" % tabs)
                self.assertLessEqual(r, 60)

    def test_a_stored_time_in_the_future_does_not_lower_the_limit(self):
        r = self.js("""const p=open(d.now,github);await p.settle();const a=JSON.parse(p.store['office.attempt']);a.asked=Array(60).fill(d.now+86400000);
          const q=open(d.now+7*60000,github,{'office.snap':p.store['office.snap'],'office.attempt':JSON.stringify(a)});await q.settle();return [api(q).length,q.text('fresh')]""")
        self.assertGreater(r[0], 0, r)
        self.assertEqual(r[1], "Live")

    def test_settings_calls_take_their_place_among_the_60(self):
        r = self.js("""const p=open(d.now,github);await p.settle();const a=JSON.parse(p.store['office.attempt']),t=d.now+6*60000;a.asked=Array(10).fill(t);a.log=Array.from({length:50},(_,i)=>t+'/x/'+i);
          const q=open(t+60000,github,{'office.snap':p.store['office.snap'],'office.attempt':JSON.stringify(a)});await q.settle();return api(q).length""")
        self.assertEqual(r, 0)


if __name__ == "__main__":
    unittest.main()
