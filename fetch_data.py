"""Download daily historical ERA5 reanalysis, not third-party forecasts."""
import argparse, json, sys, tempfile
from datetime import datetime, timezone, date, timedelta
from urllib.parse import urlencode
from urllib.request import urlopen, Request
from pathlib import Path
import pandas as pd
from model import ROOT, load_data, COLS

CITIES={'indore':(22.7196,75.8577),'delhi':(28.6139,77.2090),'mumbai':(19.076,72.8777),'bengaluru':(12.9716,77.5946)}

def india_today():
    return datetime.now(timezone(timedelta(hours=5,minutes=30))).date()

def parse_daily(payload):
    daily=payload['daily']
    df=pd.DataFrame({'date':daily['time'],'temp_max':daily['temperature_2m_max'],'temp_min':daily['temperature_2m_min'],'precipitation':daily['precipitation_sum']})
    df['date']=pd.to_datetime(df['date'],errors='raise')
    # ERA5 can return null values for the most recent dates. Trim only trailing
    # incomplete rows; validation rejects any internal gaps or missing values.
    complete=df[COLS].notna().all(axis=1)
    if not complete.any(): raise ValueError('Archive returned no complete daily records.')
    return df.iloc[:int(complete.to_numpy().nonzero()[0][-1])+1].copy()

def download(city,start,end,path=None):
    lat,lon=CITIES[city]
    params={'latitude':lat,'longitude':lon,'start_date':str(start),'end_date':str(end),'daily':'temperature_2m_max,temperature_2m_min,precipitation_sum','timezone':'Asia/Kolkata','temperature_unit':'celsius','precipitation_unit':'mm','models':'era5'}
    url='https://archive-api.open-meteo.com/v1/archive?'+urlencode(params)
    with urlopen(Request(url,headers={'User-Agent':'WeatherCastML/2.0'}),timeout=25) as response:
        df=parse_daily(json.load(response))
    df=df.loc[(df.date>=pd.Timestamp(start)) & (df.date<=pd.Timestamp(end))]
    path=Path(path or ROOT/'data'/f'{city}.csv');path.parent.mkdir(parents=True,exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=path.parent,suffix='.tmp',delete=False) as f: tmp=Path(f.name)
    try:
        df.to_csv(tmp,index=False); checked=load_data(tmp)
        if path.exists():
            try: old=load_data(path)
            except (ValueError, OSError): old=None
            if old is not None and old.date.iloc[-1]>checked.date.iloc[-1]:
                raise ValueError('Downloaded archive is older than cached data; kept the newer cache.')
        tmp.replace(path)
    finally: tmp.unlink(missing_ok=True)
    return path

def refresh_city(city,path=None,today=None):
    today=today or india_today()
    # Try yesterday first (provider may trim unavailable rows); fall back to
    # known typical archive-delay dates if provider rejects the request.
    errors=[]
    for lag in (1,5,7):
        try: return download(city,'2020-01-01',today-timedelta(days=lag),path)
        except Exception as exc: errors.append(str(exc))
    raise RuntimeError('Historical download failed: '+errors[-1])

if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--city',choices=CITIES,default='indore');parser.add_argument('--start',default='2020-01-01');parser.add_argument('--end',default=None)
    args=parser.parse_args()
    try:
        if args.end or args.start!='2020-01-01':
            end=date.fromisoformat(args.end) if args.end else india_today()-timedelta(days=7)
            if end>=india_today(): raise ValueError('End must be before today.')
            if date.fromisoformat(args.start)>end-timedelta(days=119): raise ValueError('Choose at least 120 days.')
            path=download(args.city,args.start,end)
        else: path=refresh_city(args.city)
        print(f'Saved {path}. Last complete date: {load_data(path).date.iloc[-1].date()}')
    except Exception as exc:
        print(f'Download failed: {exc}. Cached data was not replaced by a failed download.',file=sys.stderr);sys.exit(1)
