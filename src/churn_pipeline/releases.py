"""Verify or install a native model release. Installation never activates a campaign."""
import argparse
import hashlib
import json
from pathlib import Path
import re
import shutil
import tempfile


def digest(path):
    h=hashlib.sha256()
    with Path(path).open('rb') as f:
        for part in iter(lambda:f.read(8*1024*1024),b''): h.update(part)
    return h.hexdigest()


def canonical(value):
    return json.dumps(value,sort_keys=True,separators=(',',':'),allow_nan=False)


def _verify(release, plan_path):
    release=Path(release)
    manifest_path=release/'manifest.json'
    if manifest_path.is_symlink(): raise ValueError('Manifest symlink forbidden')
    m=json.loads(manifest_path.read_text(encoding='utf-8'))
    plan=json.loads(Path(plan_path).read_text(encoding='utf-8'))
    if m.get('schema_version')!=1 or m.get('status')!='TRAINED_NOT_ACTIVATED':
        raise ValueError('Unsupported or incomplete release')
    if not re.fullmatch(r'[a-z0-9][a-z0-9-]{0,99}',m['release_id']):
        raise ValueError('Invalid release identifier')
    if m['feature_plan']!=plan or m['feature_plan_sha256']!=hashlib.sha256(canonical(plan).encode()).hexdigest():
        raise ValueError('Feature plan mismatch')
    refresh=m.get('refresh')
    if refresh is None:
        last_training,last_source=201911,201912
    else:
        # Refresco mensual: clase madura hasta t-2 del mes que puntúa (etapa 03).
        scores=refresh['scores_month']
        if type(scores) is not int or not 201901<=scores<=209912 or not 1<=scores%100<=12:
            raise ValueError('Invalid refresh month')
        year,index=divmod(scores//100*12+scores%100-1-2,12)
        last_training,last_source=year*100+index+1,scores
    if (not m['training_months'] or len(set(m['training_months']))!=len(m['training_months'])
            or any(type(x) is not int or not 201901<=x<=last_training for x in m['training_months'])
            or not m['source_months'] or any(type(x) is not int or not 201901<=x<=last_source for x in m['source_months'])
            or not set(m['training_months'])<=set(m['source_months'])):
        raise ValueError('Training period outside allowed labeled data')
    if (m['aggregation']!='arithmetic_mean' or m['campaign_policy'] is not None
            or m['environment']['lightgbm']!='4.7.0'):
        raise ValueError('Unsupported runtime or campaign policy')
    provenance={k:v for k,v in m.items() if k not in ('status','models','training_signature')}
    if hashlib.sha256(canonical(provenance).encode()).hexdigest()!=m['training_signature']:
        raise ValueError('Training metadata signature mismatch')
    entries=m['models']
    if (not entries or len(entries)!=len(m['seeds']) or
            len(set(m['seeds']))!=len(entries) or
            {e['seed'] for e in entries}!=set(m['seeds'])):
        raise ValueError('Missing or duplicate ensemble members')
    for e in entries:
        if (type(e['seed']) is not int or e['file']!=f"model_{e['seed']}.txt"
                or not re.fullmatch(r'[0-9a-f]{64}',e['sha256']) or e['roundtrip_exact'] is not True):
            raise ValueError('Invalid model member')
        path=release/e['file']
        if path.is_symlink() or digest(path)!=e['sha256']: raise ValueError('Model checksum mismatch')
        headers={}
        with path.open(encoding='utf-8') as f:
            for line in f:
                if line.startswith('Tree='): break
                if '=' in line:
                    key,value=line.rstrip('\n').split('=',1); headers[key]=value
        if (headers.get('feature_names','').split()!=plan['columns'] or
                headers.get('objective','').split(' ')[0]!='binary'):
            raise ValueError('Native model feature/objective mismatch')
    return m


def verify(release, plan_path):
    try:
        return _verify(release, plan_path)
    except (KeyError, TypeError, IndexError, AttributeError) as error:
        raise ValueError('Invalid or incomplete model manifest') from error


def install(release,root,plan):
    release=Path(release).resolve()
    m=verify(release,plan)
    parent=Path(root).resolve()/'artifacts/models/releases'
    parent.mkdir(parents=True,exist_ok=True)
    target=parent/m['release_id']
    if target.exists():
        verify(target,plan)
        if digest(target/'manifest.json')!=digest(release/'manifest.json'):
            raise ValueError('Release identifier already installed with different content')
        return target
    with tempfile.TemporaryDirectory(prefix='.install-',dir=parent) as temp:
        stage=Path(temp)/m['release_id']; stage.mkdir()
        for name in ['manifest.json']+[e['file'] for e in m['models']]:
            shutil.copyfile(release/name,stage/name)
        verify(stage,plan)
        # Rename within same filesystem; never overwrite an installed release.
        if target.exists(): raise ValueError('Concurrent installation; retry verification')
        stage.rename(target)
    return target


def main():
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument('command',choices=['verify','install'])
    p.add_argument('--release',type=Path,required=True)
    p.add_argument('--plan',type=Path,required=True)
    p.add_argument('--root',type=Path)
    a=p.parse_args()
    if a.command=='install':
        if a.root is None: p.error('install requires --root')
        target=install(a.release,a.root,a.plan)
    else: target=a.release
    m=verify(target,a.plan)
    print(json.dumps(dict(status='VERIFIED_NOT_ACTIVATED',release_id=m['release_id'],
        models=len(m['models']),path=str(target)),ensure_ascii=False))


if __name__=='__main__': main()
