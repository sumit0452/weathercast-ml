import unittest, tempfile, threading, json
from pathlib import Path
from urllib.request import urlopen
from http.server import ThreadingHTTPServer
import pandas as pd
import numpy as np
from model import DEFAULT_DATA, load_data, features, fit_forecast
from app import make_handler, WeatherService

class WeatherTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.df=load_data(DEFAULT_DATA)
        cls.result=fit_forecast(cls.df)

    def test_data(self):
        self.assertEqual(len(self.df),366)
        self.assertEqual(str(self.df.date.iloc[0].date()),'2012-01-01')
        self.assertEqual(str(self.df.date.iloc[-1].date()),'2012-12-31')

    def test_no_future_features(self):
        changed=self.df.copy();changed.loc[100:,'temp_max']+=100
        pd.testing.assert_frame_equal(features(self.df).iloc[:100],features(changed).iloc[:100])

    def test_predictions_and_metrics(self):
        r=self.result
        self.assertEqual(len(r['forecast']),7)
        self.assertEqual(len(r['metrics']),21)
        self.assertEqual(r['forecast'][0]['date'],'2013-01-01')
        self.assertEqual(r['forecast'][-1]['date'],'2013-01-07')
        self.assertTrue(all(x['temp_max']>=x['temp_min'] and x['precipitation']>=0 for x in r['forecast']))
        self.assertTrue(all(np.isfinite(x['mae']) and x['mae']>=0 for x in r['metrics']))
        self.assertTrue(all(x['date']>=r['cutoff'] for x in r['backtest']))
        json.dumps(r,allow_nan=False)

    def test_invalid_csv(self):
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'bad.csv';self.df.drop(index=100).to_csv(path,index=False)
            with self.assertRaises(ValueError):load_data(path)

    def test_http(self):
        with ThreadingHTTPServer(('127.0.0.1',0),make_handler(WeatherService())) as server:
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                url=f'http://127.0.0.1:{server.server_port}'
                with urlopen(url+'/') as response:self.assertIn(b'WeatherCast ML',response.read())
                with urlopen(url+'/api/results') as response:self.assertEqual(len(json.load(response)['rows']),7)
            finally:server.shutdown();thread.join()

if __name__=='__main__':unittest.main()
