import unittest
from churn_pipeline.preprocessing import preserve_missing,POLICY
from churn_pipeline.dashboards import table,document,histogram

class PreprocessingTests(unittest.TestCase):
    def test_preserve_is_explicit_and_changes_nothing(self):
        report=preserve_missing()
        self.assertEqual(report['changed_values'],0)
        self.assertIsNone(report['policy']['imputation_method'])
        self.assertEqual(report['status'],'VALID_WITH_WARNINGS')

    def test_undefined_imputation_is_not_silently_accepted(self):
        with self.assertRaises(ValueError): preserve_missing(dict(POLICY,mode='median'))

    def test_html_escapes_dynamic_values(self):
        html=table(['<script>'],[('<img src=x>',)])
        self.assertNotIn('<script>',html); self.assertNotIn('<img ',html)
        self.assertIn('&lt;img',html)
        self.assertIn('role="img"',histogram([(0,3),(9,1)]))

if __name__=='__main__': unittest.main()
