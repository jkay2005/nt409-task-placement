import glob,pandas as pd
from scipy.stats import binomtest
b=pd.read_csv(glob.glob('data/reference_results/phase7_hard/n36_baselines/run_*/results.csv')[0])
q=pd.read_csv('data/reference_results/phase7_hard/n36_qaoa/results.csv')
q=q[q.instance_id.isin(b.instance_id)&(q.status=='done')]
def rate(df):return df.groupby('instance_id').optimal.mean()
Q=rate(q[(q.p==2)&(q.angle_mode=='cobyla')])
Q0=rate(q[(q.p==2)&(q.angle_mode=='cobyla')&(q.seed==0)])
ff=b[b.policy.isin(['FirstFit','BFD'])].groupby('instance_id').optimal.max().astype(float)
p0=b[(b.policy=='sample_valid_dw')&(b.K==1024)].set_index('instance_id').p_opt_decision
rl=b[b.policy.isin(['dqn','ppo'])].groupby(['instance_id','policy']).optimal.mean().groupby('instance_id').max()
meta=b.drop_duplicates('instance_id').set_index('instance_id')[['size','rho_target','correlation','trap']]
def st(a,c,alt):
    d=(a-c).dropna(); w=(d>1e-12).sum(); l=(d<-1e-12).sum()
    p=binomtest(w,w+l,0.5,alternative='greater' if alt=='g' else 'less').pvalue if w+l else float('nan')
    return f"n={len(d)} win={w} loss={l} tie={len(d)-w-l} meanQ={a[d.index].mean():.3f} meanC={c[d.index].mean():.3f} p={p:.2g}"
A=meta[(meta.rho_target>=0.9)&(meta.correlation=='anti')].index
P=meta[meta.correlation=='pos'].index
for nm,QQ in [('3seed',Q),('seed0',Q0)]:
  print(nm,'H1',st(QQ[A],ff[A],'g'));print(nm,'H2',st(QQ[A],p0[A],'g'));print(nm,'H3',st(QQ[P],ff[P],'l'));print(nm,'H4',st(QQ[A],rl[A],'g'))
t=meta.assign(Q=Q,ff=ff,p0=p0,rl=rl,mr=b[b.policy=='masked_random'].groupby('instance_id').optimal.mean(),lq=b[b.policy=='linear_q'].groupby('instance_id').optimal.mean())
print(t.groupby(['size','rho_target','correlation'])[['Q','ff','p0','rl','lq','mr','trap']].mean().round(2).to_string())
print('trap total',meta.trap.sum())
