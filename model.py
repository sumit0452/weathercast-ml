"""Leakage-safe direct multi-horizon weather regression."""
from pathlib import Path
import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestRegressor
from sklearn.metrics import mean_absolute_error, mean_squared_error, r2_score

COLS = ['temp_max', 'temp_min', 'precipitation']
HORIZON = 7
ROOT = Path(__file__).resolve().parent
DEFAULT_DATA = ROOT / 'data' / 'seattle_2012.csv'

def load_data(path):
    df = pd.read_csv(path)
    if not set(['date', *COLS]).issubset(df.columns):
        raise ValueError('CSV needs date, temp_max, temp_min, precipitation columns.')
    df = df[['date', *COLS]].copy()
    df['date'] = pd.to_datetime(df['date'], errors='raise').dt.normalize()
    for c in COLS:
        df[c] = pd.to_numeric(df[c], errors='raise')
    if df['date'].isna().any() or not np.isfinite(df[COLS].to_numpy()).all():
        raise ValueError('Dates and weather values must be complete and finite.')
    df = df.sort_values('date').reset_index(drop=True)
    if len(df) < 120:
        raise ValueError('At least 120 consecutive daily records are required.')
    if not df['date'].diff().iloc[1:].eq(pd.Timedelta(days=1)).all():
        raise ValueError('Dates must be unique and consecutive; fix missing or duplicate dates.')
    if (df.temp_max < df.temp_min).any() or (df.precipitation < 0).any():
        raise ValueError('Maximum temperature must be >= minimum; precipitation must be nonnegative.')
    return df

def features(df):
    """At origin t, only observations up to and including t are available."""
    x = pd.DataFrame(index=df.index)
    for c in COLS:
        for lag in (0, 1, 2, 3, 6):
            x[f'{c}_lag{lag}'] = df[c].shift(lag)
        for w in (3, 7):
            x[f'{c}_mean{w}'] = df[c].rolling(w).mean()
    phase = 2 * np.pi * (df.date.dt.dayofyear - 1) / 365.25
    x['season_sin'] = np.sin(phase)
    x['season_cos'] = np.cos(phase)
    return x

def make_models(x, targets):
    # One multi-output forest per variable; each predicts all seven horizons directly.
    models = {}
    for c in COLS:
        model = RandomForestRegressor(n_estimators=120, max_depth=12,
                                      min_samples_leaf=3, random_state=42, n_jobs=1)
        target = targets[c]
        model.fit(x, target.ravel() if target.ndim == 2 and target.shape[1] == 1 else target)
        models[c] = model
    return models

def predict(models, x):
    p = {c: np.asarray(models[c].predict(x)).reshape(len(x), -1) for c in COLS}
    high, low = p['temp_max'].copy(), p['temp_min'].copy()
    p['temp_max'], p['temp_min'] = np.maximum(high, low), np.minimum(high, low)
    p['precipitation'] = np.maximum(0, p['precipitation'])
    return p

def scores(actual, pred, base):
    return {'mae': float(mean_absolute_error(actual, pred)),
            'rmse': float(np.sqrt(mean_squared_error(actual, pred))),
            'r2': float(r2_score(actual, pred)) if np.var(actual) > 0 else None,
            'baseline_mae': float(mean_absolute_error(actual, base))}

def fit_forecast(df):
    x = features(df)
    y = {c: pd.concat([df[c].shift(-h) for h in range(1, HORIZON+1)], axis=1).to_numpy() for c in COLS}
    # The cutoff is the first unseen target date. All training labels precede it.
    cutoff = int(len(df)*0.8)
    idx = np.arange(len(df))
    valid = (idx >= 6) & (idx + HORIZON < len(df))
    train = np.flatnonzero(valid & (idx + HORIZON < cutoff))
    test = np.flatnonzero(valid & (idx + 1 >= cutoff))
    assert len(train) and len(test) and train[-1]+HORIZON < test[0]+1
    evaluation = make_models(x.iloc[train], {c:y[c][train] for c in COLS})
    predictions = predict(evaluation, x.iloc[test])
    metrics = []
    for c in COLS:
        baseline = df[c].to_numpy()[test]
        for h in range(HORIZON):
            metrics.append({'variable':c,'day':h+1, **scores(y[c][test,h], predictions[c][:,h], baseline)})
    backtest = [{'date':df.date.iloc[i+1].strftime('%Y-%m-%d'),
                 'actual':round(float(y['temp_max'][i,0]),2),
                 'predicted':round(float(predictions['temp_max'][j,0]),2),
                 'baseline':round(float(df.temp_max.iloc[i]),2)} for j,i in enumerate(test)]
    # Refit only after evaluation, using every complete historical training window.
    full = np.flatnonzero(valid)
    final = make_models(x.iloc[full], {c:y[c][full] for c in COLS})
    p = predict(final, x.iloc[[-1]])
    forecast = [{'date':(df.date.iloc[-1]+pd.Timedelta(days=h+1)).strftime('%Y-%m-%d'),
                 **{c:round(float(p[c][0,h]),2) for c in COLS}} for h in range(HORIZON)]
    importance = sorted([{'feature':name,'importance':float(v)} for name,v in zip(x.columns, evaluation['temp_max'].feature_importances_)],key=lambda z:z['importance'],reverse=True)[:8]
    history = [{'date':r.date.strftime('%Y-%m-%d'), **{c:float(getattr(r,c)) for c in COLS}} for r in df.tail(60).itertuples()]
    return {'records':len(df),'start':df.date.iloc[0].strftime('%Y-%m-%d'),'end':df.date.iloc[-1].strftime('%Y-%m-%d'),
            'cutoff':df.date.iloc[cutoff].strftime('%Y-%m-%d'),'train_windows':len(train),'test_windows':len(test),
            'feature_count':len(x.columns),'metrics':metrics,'forecast':forecast,'backtest':backtest,'importance':importance,'history':history}

# V2: dates are selected before fitting, and the direct horizon includes any archive gap.
MAX_DIRECT_HORIZON = 21

def predict_period(df, first, last):
    """Predict an inclusive date range from one origin strictly before its first date.

    Labels and features are built ONLY from the historical prefix. Actual values
    in the requested range are joined after prediction, never passed to training.
    """
    first, last = pd.Timestamp(first), pd.Timestamp(last)
    if last < first:
        raise ValueError('Invalid prediction period.')
    prefix = df.loc[df.date < first].reset_index(drop=True)
    if len(prefix) < 120:
        raise ValueError('Need at least 120 complete daily records before the first target date.')
    origin = prefix.date.iloc[-1]
    horizon = int((last-origin).days)
    if horizon > MAX_DIRECT_HORIZON:
        raise ValueError(f'Last required date is {horizon} days beyond the last usable observation. Maximum is {MAX_DIRECT_HORIZON}. Refresh historical data or choose Latest available period.')
    x = features(prefix)
    train = np.arange(6, len(prefix)-horizon)
    targets = {c: np.column_stack([prefix[c].shift(-h).to_numpy()[train] for h in range(1,horizon+1)]) for c in COLS}
    models = make_models(x.iloc[train], targets)
    p = predict(models, x.iloc[[-1]])
    actual = df.set_index('date')
    rows = []
    for target in pd.date_range(first,last):
        h = int((target-origin).days)
        row = {'date':target.strftime('%Y-%m-%d'),'lead':h}
        for c in COLS:
            row[c] = round(float(p[c][0,h-1]),2)
            row['actual_'+c] = float(actual.at[target,c]) if target in actual.index else None
            row['baseline_'+c] = float(prefix[c].iloc[-1])
        rows.append(row)
    metrics = []
    for c in COLS:
        matched = [r for r in rows if r['actual_'+c] is not None]
        if matched:
            a=np.array([r['actual_'+c] for r in matched]); pred=np.array([r[c] for r in matched]); base=np.array([r['baseline_'+c] for r in matched])
            metrics.append({'variable':c,'count':len(matched),'mae':float(np.mean(abs(a-pred))), 'rmse':float(np.sqrt(np.mean((a-pred)**2))), 'baseline_mae':float(np.mean(abs(a-base)))})
        else:
            metrics.append({'variable':c,'count':0,'mae':None,'rmse':None,'baseline_mae':None})
    importance=sorted([{'feature':name,'importance':float(v)} for name,v in zip(x.columns,models['temp_max'].feature_importances_)],key=lambda z:z['importance'],reverse=True)[:8]
    history=[{'date':r.date.strftime('%Y-%m-%d'), **{c:float(getattr(r,c)) for c in COLS}} for r in prefix.tail(60).itertuples()]
    return {'rows':rows,'metrics':metrics,'origin':origin.strftime('%Y-%m-%d'),'first':first.strftime('%Y-%m-%d'),'last':last.strftime('%Y-%m-%d'),'train_windows':len(train),'feature_count':len(x.columns),'model_horizon':horizon,'training_start':prefix.date.iloc[0].strftime('%Y-%m-%d'),'latest_training_label':origin.strftime('%Y-%m-%d'),'matched_days':sum(r['actual_temp_max'] is not None for r in rows),'importance':importance,'history':history}

def select_period(df, mode, days, basis, today):
    if mode not in ('past','future') or days not in (1,3,7) or basis not in ('calendar','latest'):
        raise ValueError('Invalid mode, duration or date basis.')
    today=pd.Timestamp(today).normalize()
    # Never use a partial current day or any future data even if CSV contains it.
    df=df.loc[df.date<today].reset_index(drop=True)
    if len(df)<120:
        raise ValueError('Insufficient complete historical data.')
    end=df.date.iloc[-1]
    day=pd.Timedelta(days=1)
    if basis=='calendar':
        first,last=(today-days*day,today-day) if mode=='past' else (today+day,today+days*day)
    else:
        first,last=(end-(days-1)*day,end) if mode=='past' else (end+day,end+days*day)
    result=predict_period(df,first,last)
    result.update({'mode':mode,'basis':basis,'days':days,'today':today.strftime('%Y-%m-%d'),'data_end':end.strftime('%Y-%m-%d'),'data_start':df.date.iloc[0].strftime('%Y-%m-%d'),'records':len(df),'archive_age':int((today-end).days)})
    return result
