"""Static gain curves from aggregate experiment CSV only; no client data needed."""
import argparse
import csv
import json
import os
from pathlib import Path


def normalize_svg(path):
    path.write_text('\n'.join(line.rstrip() for line in path.read_text(encoding='utf-8').splitlines())+'\n',encoding='utf-8',newline='\n')


def expanded_plot(panels, output, plt, np, FuncFormatter):
    """Six monthly gain curves plus a compact cumulative/monthly-difference overview."""
    blue,orange='#176b99','#df7b24'
    money=lambda value:f'{value:,.2f}'.replace(',','_').replace('.',',').replace('_','.')
    signed=lambda value:f'{value:+.1f}'.replace('.',',')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    monthly=panels[:-1];total=panels[-1]
    def curves(ax,panel):
        title,x,a,b=panel
        ax.plot(x,a/1e6,color=blue,linewidth=2,label='MAIN sin imputar')
        ax.plot(x,b/1e6,color=orange,linewidth=1.8,linestyle='--',label='MAIN reentrenado · Ridge + indicadores')
        ax.axvspan(3000,6000,color='#e8edf3',alpha=.45)
        ax.axvline(4500,color='#34465b',linestyle=':',linewidth=1)
        i=np.where(x==4500)[0].item()
        ax.scatter([4500,4500],[a[i]/1e6,b[i]/1e6],c=[blue,orange],s=28,zorder=5)
        ax.set_xlim(0,12000);ax.set_ylim(bottom=0)
        ax.xaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{int(v):,}'.replace(',','.')))
        ax.grid(axis='y',color='#e5e9ee',linewidth=.7)
        ax.set_xlabel('Contactos por mes');ax.set_ylabel('Ganancia (millones de ARS)')
        return i
    fig,axes=plt.subplots(1,2,figsize=(14,5.7),gridspec_kw={'width_ratios':[1.25,1]})
    i=curves(axes[0],total);_,x,a,b=total
    axes[0].set_title('Ganancia acumulada de los seis meses',fontweight='bold')
    axes[0].text(.97,.04,f'A 4.500 contactos/mes\nSin imputar: ${money(a[i]/1e6)} M\nRidge + indicadores: ${money(b[i]/1e6)} M',
        transform=axes[0].transAxes,ha='right',va='bottom',bbox={'facecolor':'white','edgecolor':'#dfe5eb','boxstyle':'round,pad=.5'})
    deltas=[]
    for title,x,a,b in monthly:
        j=np.where(x==4500)[0].item();deltas.append((b[j]-a[j])/1e6)
    ticks=np.arange(len(monthly));colors=['#2a8b73' if d>0 else '#c55e61' for d in deltas]
    axes[1].bar(ticks,deltas,color=colors,width=.62,zorder=3)
    axes[1].axhline(0,color='#697586',linewidth=1)
    axes[1].set_xticks(ticks,[p[0].split()[0] for p in monthly],rotation=20)
    axes[1].set_title('Diferencia por mes a 4.500 contactos',fontweight='bold')
    axes[1].set_ylabel('Ridge − MAIN nativo (millones de ARS)')
    axes[1].grid(axis='y',color='#e5e9ee',linewidth=.7,zorder=0)
    axes[1].set_ylim(min(deltas)-2.8,max(deltas)+2.8)
    for j,d in enumerate(deltas):
        axes[1].annotate(f'{d:+.1f} M'.replace('.',','),(j,d),xytext=(0,7 if d>=0 else -8),
            textcoords='offset points',ha='center',va='bottom' if d>=0 else 'top',fontweight='bold',color=colors[j])
    handles,labels=axes[0].get_legend_handles_labels()
    fig.suptitle('MAIN con BayesianRidge: mayo–octubre de 2019',fontsize=17,fontweight='bold',y=.98)
    fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,.925),ncol=2,frameon=False)
    fig.text(.5,.075,f'Diferencia acumulada a 4.500 por mes: {signed(sum(deltas))} M ARS',
        ha='center',fontsize=12,fontweight='bold',color='#8a3540')
    fig.text(.5,.025,'20 semillas por partición · Train hasta t−2 · Receta congelada · Evaluación exploratoria en 2019',ha='center',fontsize=10,color='#697586')
    fig.subplots_adjust(left=.07,right=.98,top=.80,bottom=.22,wspace=.30)
    output.parent.mkdir(parents=True,exist_ok=True)
    for suffix in ('.png','.svg'):fig.savefig(output.with_suffix(suffix),dpi=170,facecolor='white')
    normalize_svg(output.with_suffix('.svg'))
    plt.close(fig)
    fig,axes=plt.subplots(2,3,figsize=(15,8.1),sharex=True,sharey=True)
    common_max=max(max(np.max(p[2]),np.max(p[3])) for p in monthly)/1e6*1.07
    for ax,panel,d in zip(axes.flat,monthly,deltas):
        curves(ax,panel);ax.set_title(panel[0],fontweight='bold');ax.set_ylim(0,common_max)
        ax.text(.97,.05,f'Diferencia a 4.500: {signed(d)} M',transform=ax.transAxes,
            ha='right',color='#2a8b73' if d>0 else '#8a3540',fontsize=10,
            bbox={'facecolor':'white','edgecolor':'#e5e9ee','boxstyle':'round,pad=.3'})
    fig.suptitle('Curvas mensuales: MAIN nativo vs Ridge + indicadores',fontsize=17,fontweight='bold',y=.98)
    fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,.94),ncol=2,frameon=False)
    fig.text(.5,.025,'Línea vertical: 4.500 contactos/mes · Franja: 3.000–6.000 · Los primeros folds tienen menos meses de entrenamiento.',ha='center',fontsize=10,color='#697586')
    fig.subplots_adjust(left=.07,right=.98,top=.85,bottom=.11,hspace=.33,wspace=.16)
    monthly_output=output.with_name(output.name+'_mensual')
    for suffix in ('.png','.svg'):fig.savefig(monthly_output.with_suffix(suffix),dpi=170,facecolor='white')
    normalize_svg(monthly_output.with_suffix('.svg'))
    plt.close(fig)


def render(curves_path, verification_path, output):
    os.environ.setdefault('MPLCONFIGDIR',str(Path('runs/main_trained_ridge_20261208/mpl_config').resolve()))
    import matplotlib
    matplotlib.use('Agg')
    import matplotlib.pyplot as plt
    from matplotlib.ticker import FuncFormatter
    import numpy as np

    with curves_path.open(newline='') as stream:
        rows=[{k:int(v) for k,v in row.items()} for row in csv.DictReader(stream)]
    verification=json.loads(verification_path.read_text())
    panels=[]
    names={5:'Mayo',6:'Junio',7:'Julio',8:'Agosto',9:'Septiembre',10:'Octubre'}
    for month in sorted(m['month'] for m in verification['months']):
        title=f'{names[month%100]} {month//100}'
        part=sorted((r for r in rows if r['month']==month),key=lambda r:r['contacts'])
        x=np.array([r['contacts'] for r in part])
        a=np.array([r['native'] for r in part]);b=np.array([r['imputed'] for r in part])
        expected=next(m for m in verification['months'] if m['month']==month)
        index=np.where(x==4500)[0].item()
        assert a[index]==expected['ensembles']['native']['gain_at_4500']
        assert b[index]==expected['ensembles']['imputed']['gain_at_4500']
        panels.append((title,x,a,b))
    assert all(np.array_equal(panels[0][1],p[1]) for p in panels)
    count=len(panels)
    panels.append(('Suma de ambos meses' if count==2 else f'Suma de {count} meses',panels[0][1],
                   np.sum([p[2] for p in panels],axis=0),np.sum([p[3] for p in panels],axis=0)))
    if count==6:
        expanded_plot(panels,output,plt,np,FuncFormatter);return
    if count!=2:raise ValueError('Expected two or six evaluated months')
    plt.rcParams.update({'font.family':'DejaVu Sans','font.size':10,'axes.spines.top':False,'axes.spines.right':False})
    fig,axes=plt.subplots(2,3,figsize=(15,8.1),sharex=True,gridspec_kw={'height_ratios':[2.0,1.15]})
    fig.patch.set_facecolor('#ffffff')
    money=lambda v:f'{v:,.2f}'.replace(',','_').replace('.',',').replace('_','.')
    for col,(title,x,a,b) in enumerate(panels):
        top,bottom=axes[:,col]
        top.set_title(title,fontweight='bold',fontsize=13,pad=15)
        top.plot(x,a/1e6,color='#176b99',linewidth=2.0,label='MAIN sin imputar')
        top.plot(x,b/1e6,color='#df7b24',linewidth=1.8,linestyle='--',label='MAIN reentrenado · Ridge + indicadores')
        idx=np.where(x==4500)[0].item();delta=(b-a)/1e6
        top.scatter([4500,4500],[a[idx]/1e6,b[idx]/1e6],c=['#176b99','#df7b24'],s=28,zorder=6)
        text=f'A 4.500 contactos/mes\nSin imputar: ${money(a[idx]/1e6)} M\nRidge + marcas: ${money(b[idx]/1e6)} M'
        top.text(.97,.05,text,transform=top.transAxes,ha='right',va='bottom',fontsize=9,
                 bbox={'facecolor':'white','edgecolor':'#dfe5eb','alpha':.95,'boxstyle':'round,pad=.5'})
        bottom.axhline(0,color='#697586',linewidth=.9)
        bottom.plot(x,delta,color='#687788',linewidth=1)
        bottom.fill_between(x,0,delta,where=delta>=0,color='#2a8b73',alpha=.28,interpolate=True)
        bottom.fill_between(x,0,delta,where=delta<0,color='#c55e61',alpha=.28,interpolate=True)
        bottom.scatter([4500],[delta[idx]],color='#a33c49',s=30,zorder=6)
        bottom.annotate(f'{delta[idx]:+.1f} M'.replace('.',','),xy=(4500,delta[idx]),xytext=(9,-19),
                        textcoords='offset points',color='#8a3540',fontweight='bold',fontsize=10)
        for ax in (top,bottom):
            ax.axvspan(3000,6000,color='#e8edf3',alpha=.35,zorder=-5)
            ax.axvline(4500,color='#34465b',linestyle=':',linewidth=1)
            ax.grid(axis='y',color='#e5e9ee',linewidth=.7)
            ax.set_xlim(0,12000)
            ax.xaxis.set_major_formatter(FuncFormatter(lambda v,pos:f'{int(v):,}'.replace(',','.')))
        bottom.set_xlabel('Contactos por mes')
    axes[0,0].set_ylabel('Ganancia (millones de ARS)')
    axes[1,0].set_ylabel('Diferencia Ridge − nativo\n(millones de ARS)')
    handles,labels=axes[0,0].get_legend_handles_labels()
    fig.suptitle('MAIN: ganancia con y sin entrenamiento imputado',fontsize=18,fontweight='bold',y=.97)
    fig.legend(handles,labels,loc='upper center',bbox_to_anchor=(.5,.925),ncol=2,frameon=False,fontsize=11)
    fig.text(.5,.04,'Línea vertical: 4.500 contactos por mes · Franja: 3.000–6.000 · 20 semillas por partición',ha='center',fontsize=10,color='#4a5b6d')
    fig.text(.5,.012,'Validación exploratoria en 2019. El candidato agrega imputación e indicadores; no se eligió el corte mirando estas curvas.',ha='center',fontsize=9,color='#697586')
    fig.subplots_adjust(left=.075,right=.98,top=.83,bottom=.13,wspace=.23,hspace=.24)
    output.parent.mkdir(parents=True,exist_ok=True)
    fig.savefig(output.with_suffix('.png'),dpi=170,facecolor='white')
    fig.savefig(output.with_suffix('.svg'),facecolor='white')
    normalize_svg(output.with_suffix('.svg'))
    plt.close(fig)


if __name__=='__main__':
    parser=argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--curves',type=Path,required=True)
    parser.add_argument('--verification',type=Path,required=True)
    parser.add_argument('--output',type=Path,required=True)
    args=parser.parse_args();render(args.curves,args.verification,args.output)
