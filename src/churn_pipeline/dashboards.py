"""Self-contained cumulative HTML reports; all business figures come from DuckDB."""
from datetime import datetime,timezone
from html import escape
from pathlib import Path
import json

from .releases import digest


def table(headers,rows):
    def cell(x):
        if x is None: return 'Pendiente'
        if isinstance(x,float): return f'{x:,.4f}'
        return escape(str(x))
    return '<table><thead><tr>'+''.join('<th>'+cell(h)+'</th>' for h in headers)+'</tr></thead><tbody>'+''.join(
        '<tr>'+''.join('<td>'+cell(v)+'</td>' for v in row)+'</tr>' for row in rows)+'</tbody></table>'


def document(title,body):
    return '''<!doctype html><html lang="es"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>'''+escape(title)+'''</title><style>
body{font:16px system-ui;background:#f4f7fb;color:#152b46;max-width:1200px;margin:auto;padding:32px}
h1{font-size:32px}h2{margin-top:32px}table{background:white;border-collapse:collapse;width:100%;margin:16px 0}
td,th{padding:12px;border-bottom:1px solid #d6e0eb;text-align:left}th{background:#183b5b;color:white}
.note{padding:18px;background:#fff3cd;border-left:5px solid #d99c16;border-radius:4px}small{color:#526779}
svg{width:100%;max-height:250px;background:white}a{color:#1155aa}.card{background:white;padding:20px;border-radius:8px}
</style><h1>'''+escape(title)+'</h1>'+body+'</html>'


def histogram(rows):
    maximum=max((r[1] for r in rows),default=1) or 1
    bars=''
    for bin_id,count in rows:
        x=20+bin_id*70; height=180*count/maximum
        bars+=f'<rect x="{x}" y="{205-height}" width="50" height="{height}" fill="#147d92"><title>{count} clientes</title></rect><text x="{x}" y="230" font-size="12">{bin_id/10:.1f}</text>'
    return '<svg viewBox="0 0 740 250" role="img" aria-label="Distribución de scores">'+bars+'</svg>'



from .dashboard_interactive import render  # Public renderer; legacy HTML helpers stay compatible.
