import unittest, tempfile, json, threading
from datetime import date
from pathlib import Path
from urllib.request import urlopen
from urllib.error import HTTPError
from http.server import ThreadingHTTPServer
from unittest.mock import patch
import pandas as pd
from model import DEFAULT_DATA, load_data, select_period, predict_period, COLS
from fetch_data import parse_daily, refresh_city
from app import WeatherService, make_handler
class UpgradeTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.df=load_data(DEFAULT_DATA);cls.today=date(2013,1,7)
    def test_future_exact_dates_and_gap(self):
        r=select_period(self.df,'future',7,'calendar',self.today)
        self.assertEqual([x['date'] for x in r['rows']],pd.date_range('2013-01-08','2013-01-14').strftime('%Y-%m-%d').tolist());self.assertEqual([x['lead'] for x in r['rows']],list(range(8,15)));self.assertEqual(r['matched_days'],0)
        for row in r['rows']:self.assertGreaterEqual(row['temp_max'],row['temp_min']);self.assertGreaterEqual(row['precipitation'],0)
        json.dumps(r,allow_nan=False)
    def test_past_partial_actuals(self):
        r=select_period(self.df,'past',7,'calendar',self.today)
        self.assertEqual((r['first'],r['last'],r['origin'],r['matched_days']),('2012-12-31','2013-01-06','2012-12-30',1));self.assertIsNone(r['rows'][-1]['actual_temp_max']);self.assertEqual(r['metrics'][0]['count'],1);self.assertAlmostEqual(r['metrics'][0]['mae'],abs(r['rows'][0]['temp_max']-r['rows'][0]['actual_temp_max']))
    def test_no_target_leakage(self):
        a=predict_period(self.df,'2012-12-25','2012-12-31');changed=self.df.copy();changed.loc[changed.date>='2012-12-25','temp_max']+=100;b=predict_period(changed,'2012-12-25','2012-12-31')
        self.assertEqual([[r[c] for c in COLS] for r in a['rows']],[[r[c] for c in COLS] for r in b['rows']]);self.assertNotEqual(a['metrics'],b['metrics'])
    def test_all_durations_both_modes(self):
        for mode in ('past','future'):
            for days in (1,3,7):
                with self.subTest(mode=mode,days=days):
                    r=select_period(self.df,mode,days,'latest',date(2026,12,2));self.assertEqual(len(r['rows']),days);self.assertLess(r['latest_training_label'],r['first']);self.assertEqual(r['matched_days'],days if mode=='past' else 0)
    def test_excessive_staleness(self):
        with self.assertRaisesRegex(ValueError,'Maximum is 21'):select_period(self.df,'future',7,'calendar',date(2026,12,2))
    def test_no_current_day_data(self):
        r=select_period(self.df,'future',1,'calendar',date(2012,12,30));self.assertEqual(r['data_end'],'2012-12-29');self.assertIsNone(r['rows'][0]['actual_temp_max'])
    def test_archive_null_trimming(self):
        d={'daily':{'time':['2026-11-23','2026-11-24','2026-11-25'],'temperature_2m_max':[23,22,None],'temperature_2m_min':[10,11,None],'precipitation_sum':[0,1,None]}};self.assertEqual(len(parse_daily(d)),2)
    def test_archive_retry(self):
        with patch('fetch_data.download',side_effect=[RuntimeError('too recent'),Path('mock.csv')]) as mock:
            self.assertEqual(refresh_city('indore',today=date(2026,12,2)),Path('mock.csv'));self.assertEqual(mock.call_args_list[1].args[2],date(2026,11,27))
    def test_city_switch_cache_and_failure(self):
        with tempfile.TemporaryDirectory() as t:
            root=Path(t);(root/'data').mkdir();calls=[]
            def dl(city,path,today):calls.append(city);self.df.to_csv(path,index=False);return path
            svc=WeatherService(root=root,today=lambda:self.today,downloader=dl)
            for city in ('indore','delhi','mumbai','bengaluru'):
                r=svc.run(city,'future',1,'calendar');self.assertEqual(r['city'],city.title());self.assertEqual(r['first'],'2013-01-08')
            svc.run('indore','future',1,'calendar');self.assertEqual(len(calls),4);svc.downloader=lambda *a: (_ for _ in ()).throw(RuntimeError('offline'));r=svc.run('indore','future',1,'calendar',True);self.assertIn('using saved data',r['warning']);(root/'data'/'delhi.csv').unlink()
            with self.assertRaisesRegex(ValueError,'No saved data'):svc.run('delhi','past',7,'latest')
    def test_http_options_and_errors(self):
        with ThreadingHTTPServer(('127.0.0.1',0),make_handler(WeatherService(today=lambda:self.today))) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start();url=f'http://127.0.0.1:{server.server_port}'
            try:
                with urlopen(url+'/api/config') as r:self.assertEqual(len(json.load(r)['cities']),5)
                with urlopen(url+'/api/results?city=seattle&mode=past&days=3&basis=latest') as r:self.assertEqual(json.load(r)['matched_days'],3)
                with self.assertRaises(HTTPError) as err:urlopen(url+'/api/results?city=invalid')
                self.assertEqual(err.exception.code,400)
            finally:server.shutdown();thread.join()
if __name__=='__main__':unittest.main()
