import sys, unittest, json
sys.path.insert(0, "tests")
import cdp
orig = cdp.Browser.click
def click(self, selector, attempts=20):
    if "open-references" in selector:
        print("BEFORE", self.eval("JSON.stringify({hash: location.hash, n: document.querySelectorAll('[data-testid=open-references]').length, box: (()=>{const r=document.querySelector('[data-testid=open-references]').getBoundingClientRect(); return [r.x,r.y,r.width,r.height, innerWidth, innerHeight]})()})"))
    orig(self, selector, attempts)
    if "open-references" in selector:
        self.pump(1.0)
        print("AFTER", self.eval("JSON.stringify({hash: location.hash, href: (document.querySelector('[data-testid=open-references]')||{}).href})"))
cdp.Browser.click = click
import test_w1b_browser as T
s = unittest.TestSuite([T.ClickThrough("test_a_b15_full_click_through")])
unittest.TextTestRunner().run(s)
