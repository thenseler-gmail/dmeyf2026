import contextlib
import io
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
import gcp
import operacion
import preparar


class CloudTests(unittest.TestCase):
    def test_project_cannot_inject_command(self):
        with self.assertRaises(ValueError): gcp.plan('project;whoami', 'us-central1-a')

    def test_restricted_ingress_and_persistent_disk(self):
        commands = gcp.plan('project-valid', 'us-central1-a', 'ubuntu-pinned')
        fw, vm = commands[2:]
        self.assertIn('--source-ranges=35.235.240.0/20', fw)
        self.assertIn('--no-boot-disk-auto-delete', vm)
        self.assertIn('--no-service-account', vm)
        self.assertIn('--image=ubuntu-pinned', vm)

    def test_plan_does_not_call_cloud(self):
        with patch('sys.argv', ['gcp.py', '--project', 'project-valid']), patch('subprocess.run') as run, patch('subprocess.check_output') as query, contextlib.redirect_stdout(io.StringIO()):
            gcp.main()
        run.assert_not_called(); query.assert_not_called()

    def test_concurrent_operation_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            with operacion.exclusive(Path(folder)):
                with self.assertRaises(RuntimeError):
                    with operacion.exclusive(Path(folder)): pass

    def test_changed_code_rejects_acceptance(self):
        record = {'status': 'PASS_DESTINATION_TECHNICAL', 'code': {'old': 'x'}}
        with patch.object(operacion, 'read', return_value=record), patch.object(operacion, 'identity', return_value={'new': 'y'}):
            with self.assertRaises(ValueError): operacion.accepted()

    def test_changed_environment_rejects_acceptance(self):
        record = {'status': 'PASS_DESTINATION_TECHNICAL', 'code': {}, 'environment': {'cpu_count': 8}}
        with patch.object(operacion, 'read', return_value=record), patch.object(operacion, 'identity', return_value={}), patch.object(operacion, 'environment', return_value={'cpu_count': 4}):
            with self.assertRaises(ValueError): operacion.accepted()

    def test_failed_acceptance_remains_failed(self):
        with tempfile.TemporaryDirectory() as folder, patch.object(operacion, 'ROOT', Path(folder)), patch.object(operacion, 'environment', return_value={}), patch.object(operacion, 'identity', return_value={}), patch.object(operacion, 'run', side_effect=RuntimeError('engine failed')):
            with self.assertRaises(RuntimeError): operacion.accept()
            record = json.loads((Path(folder)/'evidencia/aceptacion_destino.json').read_text())
            self.assertEqual(record['status'], 'FAIL')

    def test_missing_acceptance_blocks_production(self):
        with patch.object(operacion, 'accepted', side_effect=ValueError('No acceptance')), patch.object(operacion, 'run') as run:
            with self.assertRaises(ValueError): operacion.prepare_production()
            run.assert_not_called()

    def test_modified_model_rejected(self):
        with tempfile.TemporaryDirectory() as folder:
            repo = Path(folder); (repo/'codigo').mkdir(); (repo/'cloud').mkdir()
            (repo/'codigo/example.py').write_text('x=1')
            (repo/'cloud/modelo_manifest.json').write_text(json.dumps({'codigo/example.py': 'wrong'}))
            with patch.object(preparar, 'REPO', repo):
                with self.assertRaises(ValueError): preparar.verify_code()


if __name__ == '__main__': unittest.main()
