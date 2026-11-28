import tempfile
from pathlib import Path
import numpy as np
import pandas as pd
from prepare import prepare, read_it, read_grid
from mpc import forecast, profile
with tempfile.TemporaryDirectory() as d:
    p=Path(d); idx=pd.date_range('2019-01-01','2020-01-01',freq='h',inclusive='left',tz='UTC'); n=len(idx)
    g=pd.DataFrame({'utc_timestamp':idx,'DE_LU_price_day_ahead':np.arange(n)-100,'DE_solar_profile':.3,'DE_load_actual_entsoe_transparency':50000})
    w=pd.DataFrame({'profile_id':['a','b','c'],'source_group':['A','B','C'],'split':['train','validation','test'],'interval_index':[0,0,0],'it_kW':[100,200,999],'provenance':['modeled_IT']*3})
    g.to_csv(p/'g.csv',index=False);w.to_csv(p/'w.csv',index=False)
    m=prepare(p/'g.csv',p/'w.csv',p/'out'); assert m['grid_rows']=={'train':17376,'validation':8832,'test':8832};assert m['training_only_scales']['it_kW']==100
    z=read_grid(p/'g.csv');assert z.price_EUR_kWh.iloc[0]==-.1 and z.price_EUR_kWh.iloc[3]==-.1 and z.price_EUR_kWh.iloc[4]==-.099
    w.loc[2,'source_group']='A';w.to_csv(p/'w.csv',index=False)
    try: read_it(p/'w.csv')
    except ValueError: pass
    else: raise AssertionError('leakage accepted')
    g.iloc[:-1].to_csv(p/'g.csv',index=False)
    try: read_grid(p/'g.csv')
    except ValueError: pass
    else: raise AssertionError('gap accepted')
    net=profile('reference')[0]; altered=net.copy();altered[121:]+=10000
    for mode in ['persistence','seasonal']:
        assert np.array_equal(forecast(net,120,48,mode),forecast(altered,120,48,mode))
print('PASS: chronological counts, train-only scales, negative prices, causal hold, group leakage rejection, missing hour rejection, forecast future-mutation invariance')
