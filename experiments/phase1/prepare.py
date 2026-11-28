"""Strict hourly OPSD and normalized IT ingestion. Never fabricates missing observations."""
import argparse, hashlib, json
from pathlib import Path
import pandas as pd
import numpy as np
COLS=['DE_LU_price_day_ahead','DE_solar_profile','DE_load_actual_entsoe_transparency']

def sha(p):
    h=hashlib.sha256()
    with open(p,'rb') as f:
        for b in iter(lambda:f.read(1048576),b''): h.update(b)
    return h.hexdigest()

def read_grid(path):
    x=pd.read_csv(path,usecols=['utc_timestamp']+COLS)
    x['utc_timestamp']=pd.to_datetime(x.utc_timestamp,utc=True,errors='raise')
    x=x.set_index('utc_timestamp').sort_index()
    x=x.loc['2019-01-01':'2019-12-31']
    idx=pd.date_range('2019-01-01', '2020-01-01',freq='h',inclusive='left',tz='UTC')
    if not x.index.is_unique or not x.index.equals(idx): raise ValueError('Incomplete or duplicate hourly 2019 grid data')
    if not np.isfinite(x.to_numpy(float)).all(): raise ValueError('Missing or nonfinite grid values')
    if not x.DE_solar_profile.between(0,1).all() or (x[COLS[2]]<=0).any(): raise ValueError('Invalid physical grid inputs')
    # Hourly values are interval means: zero-order hold, never interpolate using future hours.
    y=x.loc[x.index.repeat(4)].copy(); y.index=pd.date_range(idx[0],periods=4*len(idx),freq='15min')
    y['price_EUR_kWh']=y[COLS[0]]/1000 # retain negative price, do not silently clip
    y['pv_proxy_kW']=1000*y.DE_solar_profile
    y['split']=np.where(y.index.month<=6,'train',np.where(y.index.month<=9,'validation','test'))
    return y

def read_it(path):
    x=pd.read_csv(path) # explicit normalized adapter contract, not original NLR schema
    need={'profile_id','source_group','split','interval_index','it_kW','provenance'}
    if not need.issubset(x.columns) or x[list(need)].isna().any().any(): raise ValueError('Invalid normalized IT schema')
    if not x.split.isin(['train','validation','test']).all() or set(x.split)!={'train','validation','test'}: raise ValueError('Three partitions required')
    if (x.groupby('source_group').split.nunique()>1).any() or (x.groupby('profile_id').split.nunique()>1).any(): raise ValueError('Workload group leakage')
    if not x.provenance.isin(['measured_node_scaled','modeled_IT']).all(): raise ValueError('Declare measured-node scaling or modeled IT')
    if not np.isfinite(x.it_kW).all() or (x.it_kW<0).any(): raise ValueError('Invalid IT power')
    for _,g in x.groupby('profile_id'):
        if not np.array_equal(np.sort(g.interval_index),np.arange(len(g))): raise ValueError('Missing/duplicate profile intervals')
        if g.source_group.nunique()!=1 or g.provenance.nunique()!=1: raise ValueError('Ambiguous profile provenance')
    return x

def prepare(grid,it,out):
    g=read_grid(grid); w=read_it(it); out=Path(out); out.mkdir(parents=True,exist_ok=True)
    scales={c:float(max(1e-9,g.loc[g.split=='train',c].abs().max())) for c in ['price_EUR_kWh','pv_proxy_kW']}
    scales['it_kW']=float(max(1e-9,w.loc[w.split=='train','it_kW'].max()))
    manifest={'status':'source_ingestion_only_not_site_validation','source_sha256':{'grid':sha(grid),'IT_normalized':sha(it)},'grid_rows':g.split.value_counts().to_dict(),'it_rows':w.split.value_counts().to_dict(),'training_only_scales':scales,'note':'IT adapter must be independently validated against original source metadata; no automatic joining or tiling.'}
    g.to_csv(out/'grid_15min.csv',index_label='utc_timestamp'); w.to_csv(out/'it_profiles.csv',index=False); (out/'manifest.json').write_text(json.dumps(manifest,indent=2))
    return manifest
if __name__=='__main__':
    p=argparse.ArgumentParser(); p.add_argument('--grid',required=True); p.add_argument('--it',required=True); p.add_argument('--out',required=True); a=p.parse_args(); print(json.dumps(prepare(a.grid,a.it,a.out),indent=2))
