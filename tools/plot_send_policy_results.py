"""Plot aggregate monthly profits, cumulative profits and differences (no client data)."""
import argparse
import csv
import json
from pathlib import Path

import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
import numpy as np

POLICIES = {
    'control': ('4.500 fijos', '#536171'),
    'fixed_fraction': ('Porcentaje fijo', '#2676c4'),
    'adaptive_fraction': ('Porcentaje adaptativo', '#168456'),
    'monthly_regression': ('Regresión mensual', '#9259ac'),
    'platt17': ('Calibración · experimento 17', '#d4534c'),
}


def main():
    ap=argparse.ArgumentParser(description=__doc__)
    ap.add_argument('--result',type=Path,required=True)
    ap.add_argument('--output',type=Path,required=True)
    args=ap.parse_args()
    result=json.loads(args.result.read_text(encoding='utf-8'))
    args.output.mkdir(parents=True,exist_ok=True)
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':11,'axes.spines.top':False,
                         'axes.spines.right':False,'svg.fonttype':'none','savefig.facecolor':'white'})
    scenarios=[('clean','Reglas ajustadas con 2019 limpio'),('broken','Reglas ajustadas con 2019 con roturas')]
    rows=[]
    for scenario,_ in scenarios:
        data=result['scenarios'][scenario]['holdout_2020']
        if sorted(data)!=['202001','202002','202003','202004']:
            raise ValueError('Expected exactly January–April with mature labels')
        totals={p:0 for p in POLICIES}
        for month,entry in sorted(data.items()):
            for policy in POLICIES:
                values=entry['policies'][policy]
                if values['ganancia']!=1100000*values['baja2_estimulados']-27500*values['envios']:
                    raise ValueError('Profit mismatch')
                totals[policy]+=values['ganancia']
                rows.append(dict(historia_2019=scenario,mes=month,estrategia=policy,
                    envios=values['envios'],ganancia=values['ganancia'],
                    ganancia_acumulada=totals[policy],diferencia_vs_4500=values['difference']))
    with (args.output/'ganancias.csv').open('w',encoding='utf-8',newline='') as out:
        writer=csv.DictWriter(out,fieldnames=list(rows[0]));writer.writeheader();writer.writerows(rows)
    note='Mismos clientes y scores de 2020 en ambos paneles; cambia la historia usada para ajustar las reglas.\nMayo y junio no se incluyen: todavía no tienen etiquetas maduras.'
    for cumulative,name,title in [(False,'ganancia_mensual','Ganancia mensual · enero–abril de 2020'),
                                  (True,'ganancia_acumulada','Ganancia acumulada · enero–abril de 2020')]:
        fig,axes=plt.subplots(1,2,figsize=(14,6.4),sharey=True)
        for ax,(scenario,label) in zip(axes,scenarios):
            selected=[r for r in rows if r['historia_2019']==scenario]
            for policy,(caption,color) in POLICIES.items():
                vals=[r['ganancia_acumulada' if cumulative else 'ganancia']/1e6
                      for r in selected if r['estrategia']==policy]
                ax.plot(range(4),vals,label=caption,color=color,marker='o',markersize=5,
                        linewidth=2.8 if policy=='adaptive_fraction' else 1.8,
                        linestyle='--' if policy=='control' else '-',zorder=5 if policy=='control' else 3)
            ax.set_title(label,fontsize=12,pad=12)
            ax.set_xticks(range(4),['Enero','Febrero','Marzo','Abril'])
            ax.set_ylim(bottom=0);ax.grid(axis='y',alpha=.2)
        axes[0].set_ylabel('Ganancia ($ millones)')
        fig.suptitle(title,fontsize=17,fontweight='bold',y=.98)
        handles,labels=axes[0].get_legend_handles_labels()
        fig.legend(handles,labels,loc='lower center',bbox_to_anchor=(.5,.10),ncol=3,frameon=False)
        fig.text(.5,.025,note,ha='center',fontsize=9,color='#536171')
        fig.subplots_adjust(top=.85,bottom=.27,left=.07,right=.98,wspace=.13)
        for extension in ['png','svg']:fig.savefig(args.output/f'{name}.{extension}',dpi=170)
        plt.close(fig)
    fig,axes=plt.subplots(1,2,figsize=(14,6.4),sharex=True)
    for ax,(scenario,label) in zip(axes,scenarios):
        keys=list(POLICIES)
        values=[sum(r['diferencia_vs_4500'] for r in rows
                    if r['historia_2019']==scenario and r['estrategia']==p)/1e6 for p in keys]
        bars=ax.barh(range(len(keys)),values,color=[POLICIES[p][1] for p in keys],height=.58)
        ax.set_yticks(range(len(keys)),[POLICIES[p][0] for p in keys]);ax.invert_yaxis()
        for bar,value in zip(bars,values):
            ax.text(value+(1.2 if value>=0 else -1.2),bar.get_y()+bar.get_height()/2,
                    f'{value:+.2f}'.replace('.',','),ha='left' if value>=0 else 'right',va='center',fontsize=10)
        ax.axvline(0,color='#536171',linewidth=1)
        ax.set_title(label,fontsize=12,pad=12);ax.grid(axis='x',alpha=.2)
        ax.set_xlim(-102,22);ax.set_xlabel('Diferencia acumulada vs. 4.500 fijos ($ millones)')
    fig.suptitle('Ganancia adicional acumulada · cuatro meses',fontsize=17,fontweight='bold',y=.98)
    fig.text(.5,.035,'El porcentaje adaptativo mejora entre $6,66 M y $7,34 M en total.\nSus intervalos del 95% incluyen cero; la mejora no es concluyente.',ha='center',fontsize=10,parse_math=False)
    fig.subplots_adjust(top=.84,bottom=.20,left=.17,right=.98,wspace=.65)
    for extension in ['png','svg']:fig.savefig(args.output/f'diferencia_acumulada.{extension}',dpi=170)
    plt.close(fig)
    for path in args.output.glob('*.svg'):
        path.write_text('\n'.join(line.rstrip() for line in path.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8')
    print(args.output.resolve())


if __name__=='__main__':main()
