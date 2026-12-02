"""WeatherCast ML v2 local browser dashboard."""
import argparse,json,threading,webbrowser
from datetime import date
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlparse,parse_qs
from model import ROOT,DEFAULT_DATA,load_data,select_period
from fetch_data import CITIES,india_today,refresh_city

class WeatherService:
    def __init__(self,root=ROOT,default='seattle',custom=None,today=india_today,downloader=refresh_city):
        self.root=Path(root);self.default=default;self.custom=custom or {};self.today=today;self.downloader=downloader;self.cache={};self.lock=threading.Lock()
    def path(self,city):
        return Path(self.custom.get(city,self.root/'data'/('seattle_2012.csv' if city=='seattle' else f'{city}.csv')))
    def config(self):
        return {'default':self.default,'cities':[{'id':c,'name':c.title(),'cached':self.path(c).is_file()} for c in ['seattle',*CITIES]]}
    def run(self,city,mode,days,basis,refresh=False):
        if city not in ['seattle',*CITIES]: raise ValueError('Unsupported city.')
        if mode not in ('past','future') or days not in (1,3,7) or basis not in ('calendar','latest'): raise ValueError('Invalid prediction options.')
        if city=='seattle' and basis!='latest': raise ValueError('Seattle 2012 is an offline demonstration. Choose Latest available period.')
        path=self.path(city);warning=None;today=self.today()
        with self.lock:
            if city!='seattle' and (refresh or not path.exists()):
                try:
                    self.downloader(city,path,today);self.cache.clear()
                except Exception as exc:
                    if not path.exists(): raise ValueError(f'No saved data for {city.title()}. Connect to the internet and retry, or choose Seattle demo. {exc}') from exc
                    warning=f'Update failed; using saved data. {exc}'
            df=load_data(path)
            stat=path.stat();key=(city,mode,days,basis,today,stat.st_mtime_ns,stat.st_size)
            if key not in self.cache:
                result=select_period(df,mode,days,basis,today)
                result.update({'city':city.title(),'source':'NOAA / Vega Datasets — 2012 offline sample' if city=='seattle' else ('User-provided CSV' if city in self.custom else 'Local historical CSV; downloader uses Open-Meteo ERA5 reanalysis'),'demo':city=='seattle'})
                if len(self.cache)>=24:self.cache.clear()
                self.cache[key]=result
            return {**self.cache[key],'warning':warning}

def make_handler(service):
    html=(ROOT/'static/index.html').read_bytes()
    class Handler(BaseHTTPRequestHandler):
        def send_body(self,status,body,content_type):
            self.send_response(status);self.send_header('Content-Type',content_type);self.send_header('Content-Length',str(len(body)));self.send_header('Cache-Control','no-store');self.end_headers();self.wfile.write(body)
        def send_json(self,status,obj): self.send_body(status,json.dumps(obj,allow_nan=False).encode(),'application/json; charset=utf-8')
        def do_GET(self):
            route=urlparse(self.path);q=parse_qs(route.query)
            if route.path=='/':self.send_body(200,html,'text/html; charset=utf-8');return
            if route.path=='/api/config':self.send_json(200,service.config());return
            if route.path=='/api/results':
                def get(k,default):return q.get(k,[default])[0]
                try:
                    city=get('city',service.default);mode=get('mode','past');days=int(get('days','7'));basis=get('basis','latest' if city=='seattle' else 'calendar')
                    self.send_json(200,service.run(city,mode,days,basis,get('refresh','0')=='1'))
                except (ValueError,FileNotFoundError) as exc:self.send_json(400,{'error':str(exc)})
                except Exception as exc:self.send_json(500,{'error':f'Could not complete request: {exc}'})
                return
            self.send_error(404)
    return Handler

def main():
    p=argparse.ArgumentParser(description=__doc__);p.add_argument('--city',type=str.lower,choices=['seattle',*CITIES],default='seattle');p.add_argument('--data',type=Path);p.add_argument('--port',type=int,default=8501);p.add_argument('--no-browser',action='store_true');args=p.parse_args()
    service=WeatherService(default=args.city,custom={args.city:args.data} if args.data else None)
    with ThreadingHTTPServer(('127.0.0.1',args.port),make_handler(service)) as server:
        url=f'http://127.0.0.1:{args.port}';print(f'WeatherCast ML v2 ready: {url}\nChoose city and mode in the dashboard. Press Ctrl+C to stop.',flush=True)
        if not args.no_browser:threading.Timer(.5,lambda:webbrowser.open(url)).start()
        try:server.serve_forever()
        except KeyboardInterrupt:print('\nStopped.')
if __name__=='__main__':main()
