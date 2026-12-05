from functools import partial
import http.client
from http.server import ThreadingHTTPServer
import json
from pathlib import Path
import subprocess
import tempfile
import threading
import unittest
from unittest.mock import patch

from churn_pipeline.dashboard_publication import configure,publish_web,render_presentation
from churn_pipeline.dashboard_server import DashboardHandler
from churn_pipeline.releases import digest


class PublicationTests(unittest.TestCase):
    def bundle(self,root,month):
        folder=root/'artifacts/publications'/str(month);folder.mkdir(parents=True)
        artifacts={}
        for name in ('negocio','data_science','warnings'):
            path=folder/(name+'.html');path.write_text('<html>'+str(month)+name+'</html>')
            artifacts[name]=dict(path=str(path),sha256=digest(path))
        receipt=folder/'receipt.json';receipt.write_text(json.dumps(dict(month=month,artifacts=artifacts)))
        return receipt

    def test_pointer_does_not_regress_and_rejects_tampering(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);old=self.bundle(root,202001);new=self.bundle(root,202002)
            publish_web(root,new);before=(root/'web/current.json').read_bytes()
            publish_web(root,old);self.assertEqual((root/'web/current.json').read_bytes(),before)
            (old.parent/'negocio.html').write_text('altered')
            with self.assertRaises(ValueError):publish_web(root,old)
            self.assertEqual((root/'web/current.json').read_bytes(),before)

    def test_private_server_serves_only_verified_pages_and_refreshes_pointer(self):
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp)
            server=ThreadingHTTPServer(('127.0.0.1',0),partial(DashboardHandler,root=root))
            thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
            try:
                def get(path):
                    client=http.client.HTTPConnection(*server.server_address,timeout=5)
                    client.request('GET',path);response=client.getresponse()
                    result=response.status,response.getheader('Cache-Control'),response.read();client.close();return result
                self.assertEqual(get('/negocio.html')[0],503)
                receipt=self.bundle(root,202001);publish_web(root,receipt)
                status,cache,body=get('/negocio.html?month=202001')
                self.assertEqual((status,cache),(200,'no-store'));self.assertIn(b'202001',body)
                for path in ('/state/churn.duckdb','/../receipt.json','/web/current.json','/artifacts/'):
                    self.assertEqual(get(path)[0],404)
                publish_web(root,self.bundle(root,202002));self.assertIn(b'202002',get('/')[2])
                pointer=json.loads((root/'web/current.json').read_text())
                Path(pointer['receipt']).write_text('{}')
                self.assertEqual(get('/data_science.html')[0],503)
            finally:server.shutdown();server.server_close();thread.join(timeout=5)

    def test_quarto_failure_and_timeout_do_not_switch_pointer(self):
        project=Path(__file__).resolve().parents[1]
        settings=configure(dict(format='quarto',builder=str(project/'tools/build_quarto_dashboards.py'),
            template=str(project/'templates/quarto')),project)
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);receipt=self.bundle(root,202001);publish_web(root,receipt)
            before=(root/'web/current.json').read_bytes()
            with patch('churn_pipeline.dashboard_publication.shutil.which',return_value=None):
                with self.assertRaises(FileNotFoundError):render_presentation(root,root,settings,10)
            with patch('churn_pipeline.dashboard_publication.shutil.which',return_value='quarto'):
                with self.assertRaises(TimeoutError):render_presentation(root,root,settings,0)
            self.assertEqual((root/'web/current.json').read_bytes(),before)

    def test_resources_are_pinned_in_config_identity(self):
        project=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as tmp:
            root=Path(tmp);template=root/'template';template.mkdir()
            (template/'_quarto.yml').write_text('format: dashboard')
            (root/'builder.py').write_text('# builder')
            js=root/'quarto_maintenance.js';js.write_text('// v1')
            settings=dict(format='quarto',builder='builder.py',template='template')
            first=configure(settings,root)['resource_sha256'];js.write_text('// v2')
            self.assertNotEqual(first,configure(settings,root)['resource_sha256'])
