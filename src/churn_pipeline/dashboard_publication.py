"""Quarto presentation adapter and atomic pointer to verified web reports."""
import importlib.util
import hashlib
import json
import os
from pathlib import Path
import shutil

from .releases import digest

PAGES=('negocio','data_science','warnings')


def configure(settings,config_dir):
    if settings is None:return None
    if not isinstance(settings,dict) or settings.get('format')!='quarto':
        raise ValueError('Formato de presentación inválido')
    result=dict(settings)
    for field in ('builder','template'):
        value=result.get(field)
        if not isinstance(value,str) or not value:raise ValueError('Falta recurso de Quarto')
        result[field]=str((Path(config_dir)/value).resolve())
    if not Path(result['builder']).is_file() or not (Path(result['template'])/'_quarto.yml').is_file():
        raise ValueError('Recursos Quarto no instalados')
    timeout=result.get('timeout_seconds',60)
    if type(timeout) is not int or not 1<=timeout<=300:raise ValueError('Timeout Quarto inválido')
    result['timeout_seconds']=timeout
    executable=result.get('executable','quarto')
    if not isinstance(executable,str) or not executable:raise ValueError('Ejecutable Quarto inválido')
    result['executable']=executable
    assets=[Path(result['builder']),Path(result['builder']).with_name('quarto_maintenance.js')]
    assets+=sorted(p for p in Path(result['template']).rglob('*') if p.is_file())
    result['resource_sha256']=hashlib.sha256(json.dumps(
        [(str(p),digest(p)) for p in assets],sort_keys=True).encode()).hexdigest()
    return result


def render_presentation(source,bundle,settings,remaining_seconds):
    executable=shutil.which(settings['executable'])
    if executable is None:raise FileNotFoundError('Quarto CLI no instalado')
    timeout=min(settings['timeout_seconds'],remaining_seconds)
    if timeout<=0:raise TimeoutError('Presupuesto agotado antes de Quarto')
    spec=importlib.util.spec_from_file_location('churn_quarto_builder',settings['builder'])
    builder=importlib.util.module_from_spec(spec);spec.loader.exec_module(builder)
    output=Path(bundle)/'presentation'
    result=builder.build(source,output,settings['template'],quarto=executable,timeout_seconds=timeout)
    artifacts={}
    for name in PAGES:
        path=output/'_site'/(name+'.html')
        artifacts[name]=dict(path=str(path),sha256=digest(path))
    evidence=output/'BUILD_RESULT.json'
    artifacts['presentation_build']=dict(path=str(evidence),sha256=digest(evidence))
    return artifacts,result


def publish_web(root,receipt_path):
    """Switch all pages together; an older replay must not replace a newer month."""
    root=Path(root).resolve();receipt_path=Path(receipt_path).resolve()
    if not receipt_path.is_relative_to(root/'artifacts/publications'):raise ValueError('Recibo fuera de publicaciones')
    receipt=json.loads(receipt_path.read_text(encoding='utf-8'))
    for name in PAGES:
        entry=receipt['artifacts'][name]
        path=Path(entry['path']).resolve()
        if not path.is_relative_to(root/'artifacts/publications'):raise ValueError('Reporte fuera de publicaciones')
        if digest(path)!=entry['sha256']:raise ValueError('Reporte web alterado')
    directory=root/'web';directory.mkdir(exist_ok=True)
    target=directory/'current.json'
    if target.exists():
        current=json.loads(target.read_text(encoding='utf-8'))
        if current['month']>receipt['month']:return
    pointer=dict(month=receipt['month'],receipt=str(receipt_path),sha256=digest(receipt_path))
    temp=directory/'current.json.tmp'
    temp.write_text(json.dumps(pointer),encoding='utf-8');os.replace(temp,target)
