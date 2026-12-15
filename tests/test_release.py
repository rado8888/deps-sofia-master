from pathlib import Path
import math
import os
import threading
import unittest
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from playwright.sync_api import sync_playwright, expect


class Release(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.server = ThreadingHTTPServer(('127.0.0.1', 0), SimpleHTTPRequestHandler)
        threading.Thread(target=cls.server.serve_forever, daemon=True).start()
        cls.url = f'http://127.0.0.1:{cls.server.server_port}/'
        cls.pw = sync_playwright().start()
        cls.browser = cls.pw.chromium.launch(executable_path=os.getenv('CHROMIUM'))
        cls.addClassCleanup(cls.server.server_close)
        cls.addClassCleanup(cls.server.shutdown)
        cls.addClassCleanup(cls.pw.stop)
        cls.addClassCleanup(cls.browser.close)

    def page(self, width=1440, html=None):
        p = self.browser.new_page(viewport=dict(width=width, height=900),
                                  is_mobile=width<600, has_touch=width<600)
        self.addCleanup(p.context.close)
        errors = []
        p.on('pageerror', lambda e: errors.append(str(e)))
        self.addCleanup(self.assertEqual, errors, [])
        if html:
            p.context.set_offline(True)
            p.set_content(html)
        else:
            self.assertEqual(p.goto(self.url).status, 200)
            self.assertIn('MASTER v'+Path('VERSION').read_text().strip(), p.title())
        self.assertEqual(p.evaluate('document.documentElement.scrollWidth'), width)
        return p

    def test_mobile(self):
        p = self.page(375)
        p.locator('button[data-mode=night]').tap()
        expect(p.locator('#stage')).to_have_attribute('data-mode','night')
        p.locator('[data-flag=solar]').tap()
        expect(p.locator('#selectedPrice')).to_have_text('$144 000')
        p.locator('#full').tap()
        expect(p.locator('#selectedPrice')).to_have_text('$180 000')

    def check_money(self, p, usd, gross):
        r = p.evaluate('window.result')
        self.assertEqual(r['cost'], usd)
        rows = [m for g in r['groups'] for m in g['balance']]
        self.assertEqual(len(rows), 24)
        value = sum((m['pv']+m['bess']+m['ems']-m['charge'])*7.183283
                    + m['saveDiesel']*77.42 for m in rows)
        self.assertAlmostEqual(value, gross, places=4)
        self.assertAlmostEqual(r['saving'], value)
        cap = usd*45.5
        net = gross*.85-cap*.015
        self.assertAlmostEqual(r['net'], net)
        self.assertAlmostEqual(r['roi'], 100*net/cap)
        if net>0:
            self.assertAlmostEqual(r['payback'], cap/net)
        else:
            self.assertTrue(math.isnan(r['payback']))
        # Present values of a declining annuity and a level service charge.
        npv = gross*.85*(1-(.98/1.12)**10)/.14 - cap*.015*(1-1.12**-10)/.12-cap
        self.assertAlmostEqual(r['npv'], npv, places=5)
        return net

    def test_finance(self):
        p = self.page()
        full = self.check_money(p,180000,2648548.1020382)
        p.locator('[data-flag=solar]').click()
        base = self.check_money(p,144000,497724.5777777778)
        extra = 36000*45.5/(full-base)
        self.assertIn(f'{extra:.2f}'.replace('.',','), p.locator('#comparison b').last.inner_text())
        for flag in ['dg','ems']:
            p.locator(f'[data-flag={flag}]').click()
        self.check_money(p,136800,0)
        p.locator('[data-flag=solar]').click()
        self.check_money(p,172800,2191553.3260382)

    def test_live_and_export(self):
        p = self.page()
        p.locator('#viewStaff').click()
        p.locator('details.internal summary').click()
        field = p.get_by_label('BESS city', exact=True)
        field.fill('49123')
        field.press('Tab')
        expect(p.locator('#mainprice')).to_have_text('$180 494')
        self.check_money(p,180494,2648548.1020382)
        with p.expect_download() as download:
            p.locator('#publish').click()
        html = download.value.path().read_text()
        for marker in ['costrows','viewStaff','localStorage','client-template','const seed',
                       'pvRate','bessRate','drawCosts','costs[','shares=','49123','48629']:
            self.assertNotIn(marker,html,marker)
        client = self.page(390,html)
        expect(client.locator('#mainprice')).to_have_text('$180 494')
        self.check_money(client,180494,2648548.1020382)
        client.locator('[data-flag=solar]').tap()
        self.check_money(client,144494,497724.5777777778)
        p.reload()
        expect(p.locator('#mainprice')).to_have_text('$180 494')
        scenarios = """() => Array.from({length:16}, (_,i) => {
          if (!(i&3)) return null;
          const r=calculate({solar:!!(i&1),battery:!!(i&2),ems:!!(i&4),dg:!!(i&8)});
          return [r.cost,r.saving,r.net,r.payback,r.npv].map(x=>Number.isFinite(x)?x:null);
        })"""
        self.assertEqual(client.evaluate(scenarios), p.evaluate(scenarios))
