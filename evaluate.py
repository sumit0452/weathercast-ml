"""Original chronological held-out evaluation, retained as a CLI report."""
import argparse
from pathlib import Path
from model import DEFAULT_DATA,load_data,fit_forecast
if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__);parser.add_argument('--data',type=Path,default=DEFAULT_DATA);args=parser.parse_args()
    result=fit_forecast(load_data(args.data))
    print(f"First held-out target date: {result['cutoff']}; train windows: {result['train_windows']}; test windows: {result['test_windows']}")
    print(f"{'Target':17} {'Lead':>4} {'MAE':>8} {'RMSE':>8} {'R2':>8} {'Base MAE':>9}")
    for row in result['metrics']:
        r2=f"{row['r2']:.3f}" if row['r2'] is not None else 'N/A'
        print(f"{row['variable']:17} {row['day']:4} {row['mae']:8.3f} {row['rmse']:8.3f} {r2:>8} {row['baseline_mae']:9.3f}")
