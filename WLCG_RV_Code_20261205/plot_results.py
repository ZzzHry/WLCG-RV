"""Portable numerical re-creation of the four data figures; no skill/runtime paths."""
import argparse
import csv
from pathlib import Path
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

ROOT=Path(__file__).resolve().parent
def read(path):
    with path.open(encoding='utf-8-sig',newline='') as f:return list(csv.DictReader(f))

def main():
    p=argparse.ArgumentParser();p.add_argument('--out',type=Path,default=ROOT/'outputs/plots');a=p.parse_args()
    a.out.mkdir(parents=True,exist_ok=False)
    plt.rcParams.update({'font.size':8,'pdf.fonttype':42,'svg.fonttype':'none'})
    def export(fig,name):
        for ext in ['pdf','png','svg']:fig.savefig(a.out/f'{name}.{ext}',dpi=300,bbox_inches='tight')
        plt.close(fig)
    labels={'cg':'WLCG','dp':'WLCG-DP','joint':'WLCG-RV'}
    rows=read(ROOT/'plot_data/profit_anytime.csv')
    fig,axes=plt.subplots(1,3,figsize=(7,2.4))
    for ax,n in zip(axes,[80,120,160]):
        for m in labels:
            points=sorted([r for r in rows if int(r['tasks'])==n and r['method']==m],key=lambda r:float(r['controller_seconds']))
            ax.step([float(r['controller_seconds']) for r in points],[float(r['mean_profit']) for r in points],where='post',label=labels[m])
        ax.set(title=f'{n} tasks',xlabel='Controller time (s)',xlim=(0,30))
    axes[0].set_ylabel('Mean verified profit');axes[-1].legend(fontsize=6);fig.tight_layout();export(fig,'profit_anytime')
    rows=read(ROOT/'plot_data/comparison_heatmap.csv');methods=['soa','dmshoa','eooa','ardo','zoa']
    values=np.array([[float(r[m+'_relative']) for m in methods] for r in rows])
    fig,ax=plt.subplots(figsize=(6,3));im=ax.imshow(values,aspect='auto',cmap='YlOrBr')
    ax.set_xticks(range(5),['SOA','dMShOA','EOOA','ARDO','ZOA-BTS'])
    ax.set_yticks(range(len(rows)),[f"{r['tasks']} tasks, s{r['task_seed']}" for r in rows])
    for i in range(len(rows)):
        for j in range(5):ax.text(j,i,f'{values[i,j]:+.2f}%',ha='center',va='center',fontsize=7)
    fig.colorbar(im,ax=ax,label='Relative mean-profit difference (%)');fig.tight_layout();export(fig,'comparison_heatmap')
    rows=read(ROOT/'plot_data/capacity.csv');fig,axes=plt.subplots(1,2,figsize=(6,2.6),sharey=True)
    for ax,direction,fixed in zip(axes,['human','robot'],['robot','human']):
        points=sorted([r for r in rows if int(r[fixed+'_limit'])==(11 if fixed=='robot' else 10)],key=lambda r:int(r[direction+'_limit']))
        for m in ['cg','joint']:
            ax.errorbar([int(r[direction+'_limit']) for r in points],[float(r[m+'_mean']) for r in points],
                        yerr=[float(r[m+'_sd']) for r in points],marker='o',label=labels[m],capsize=2)
        ax.set_xlabel(direction.capitalize()+' capacity')
    axes[0].set_ylabel('Mean verified profit');axes[1].legend(fontsize=7);fig.tight_layout();export(fig,'resource_count_profit')
    rows=read(ROOT/'plot_data/certification_events.csv');cases=list(dict.fromkeys(r['case'] for r in rows))
    fig,axes=plt.subplots(3,3,figsize=(9,6))
    for ax,case in zip(axes.flat,cases):
        points=sorted([r for r in rows if r['case']==case],key=lambda r:float(r['seconds']))
        for field,label in [('lower_bound','Feasible'),('upper_bound','Upper bound')]:
            valid=[r for r in points if r[field]!='']
            ax.step([float(r['seconds']) for r in valid],[float(r[field]) for r in valid],where='post',label=label)
        ax.set_title(case.replace('tasks','').replace('_conflict_candidate','').replace('_conflict',''),fontsize=7)
        ax.set_xlabel('Recorded time (s)')
    axes[0,0].legend(fontsize=6);fig.tight_layout();export(fig,'formal600_convergence')

if __name__=='__main__':main()
