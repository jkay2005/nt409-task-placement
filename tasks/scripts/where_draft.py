import pandas as pd, glob
c=pd.read_csv(glob.glob('data/reference_results/phase7_hard/comparison/run_*/combined.csv')[0],low_memory=False)
s=pd.read_csv(glob.glob('data/reference_results/phase7_hard/n33c_sampling_baseline/run_*/results.csv')[0])
c=c[c.level.isin(['L0','L1','L2'])]
q=c[(c.policy=='qaoa_valid_dw')&(c.p==2)].groupby('instance_id').optimal.mean().rename('qaoa')
ff=c[c.policy=='FirstFit'].groupby('instance_id').optimal.mean().rename('ff')
bfd=c[c.policy=='BFD'].groupby('instance_id').optimal.mean().rename('bfd')
ppo=c[c.policy.isin(['dqn','ppo'])].groupby(['instance_id','policy']).optimal.mean().unstack().max(axis=1).rename('rl')
p0=s[(s.policy=='sample_valid_dw')&(s.K==1024)].set_index('instance_id').p_opt_decision.rename('p0')
meta=s[s.K==1024].drop_duplicates('instance_id').set_index('instance_id')[['level','rho_target','correlation','trap']]
d=meta.join([q,ff,bfd,ppo,p0])
d['best_classic']=d[['ff','bfd']].max(axis=1)
d['vs_classic']=d.qaoa-d.best_classic; d['vs_p0']=d.qaoa-d.p0
for keys in (['level'],['level','trap'],['rho_target'],['correlation'],['level','rho_target']):
    g=d.groupby(keys).agg(n=('qaoa','size'),qaoa=('qaoa','mean'),ffbfd=('best_classic','mean'),rl=('rl','mean'),p0=('p0','mean'),vs_classic=('vs_classic','mean'),vs_p0=('vs_p0','mean'))
    print((g*[1,100,100,100,100,100,100]).round(1).to_string(),'\n')
