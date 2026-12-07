"""El contenido de la exploración (config/exploracion.json) coincide con sus resultados."""
import importlib.util
import unittest
from pathlib import Path

RAIZ = Path(__file__).resolve().parents[1]
SCRIPT = RAIZ / 'experimentos/28_contenido_exploracion/verificar_exploracion.py'


class ExploracionTest(unittest.TestCase):
    def test_cada_numero_coincide_con_su_fuente(self):
        spec = importlib.util.spec_from_file_location('verificar_exploracion', SCRIPT)
        modulo = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(modulo)
        resultado = modulo.verificar(RAIZ)
        self.assertEqual(resultado['errores'], [])
        self.assertGreater(resultado['verificados'], 0)


if __name__ == '__main__':
    unittest.main()
