import unittest
import numpy as np
import pandas as pd
from calidad import check,sequence,quality_features,limited_fill

SPEC={'raw_columns':['mcomisiones','ctrx_quarter','cliente_antiguedad'],'curated':['mcomisiones','ctrx_quarter'],'broken_masks':{}}
def frame(month):
    return pd.DataFrame({'numero_de_cliente':np.arange(100),'foto_mes':month,'mcomisiones':np.arange(1,101,dtype=float),'ctrx_quarter':np.arange(100,dtype=float),'cliente_antiguedad':np.arange(100,dtype=float)})

class QualityTests(unittest.TestCase):
    def test_original_preserved_and_zero_source_not_in_lag(self):
        first=check(frame(201901),201901,SPEC)
        bad=frame(201902);bad['mcomisiones']=0
        second=check(bad,201902,SPEC,[first])
        self.assertTrue(bad.mcomisiones.eq(0).all())
        self.assertTrue(second.clean.mcomisiones.isna().all())
        third=check(frame(201903),201903,SPEC,[first,second])
        _,x,names=quality_features([first,second,third],201903,SPEC)
        self.assertTrue((x[:,names.index('Q_valid_count6_mcomisiones')]==2).all())
        self.assertTrue(second.report['marked_columns'])
    def test_legitimate_sparse_zeros_preserved(self):
        a=frame(201901);a.loc[:89,'mcomisiones']=0
        first=check(a,201901,SPEC)
        b=frame(201902);b['mcomisiones']=0
        second=check(b,201902,SPEC,[first])
        self.assertTrue(second.clean.mcomisiones.eq(0).all())
    def test_missing_column_and_invalid_text_are_recoverable(self):
        a=frame(201901).drop(columns='ctrx_quarter');a['mcomisiones']=a['mcomisiones'].astype('object');a.loc[0,'mcomisiones']='bad'
        checked=check(a,201901,SPEC)
        self.assertTrue(checked.clean.ctrx_quarter.isna().all())
        self.assertTrue(pd.isna(checked.clean.mcomisiones.iloc[0]))
    def test_scale_is_not_saved_in_history_but_rank_view_preserves_order(self):
        first=check(frame(201901),201901,SPEC)
        changed=frame(201902);changed['mcomisiones']*=100
        second=check(changed,201902,SPEC,[first])
        self.assertEqual(second.report['scale_factors']['mcomisiones'],100)
        self.assertTrue(second.clean.mcomisiones.isna().all())
        np.testing.assert_array_equal(second.rank_view.mcomisiones.rank(),first.rank_view.mcomisiones.rank())
    def test_calendar_gap_and_fill_age_limit(self):
        jan=check(frame(201901),201901,SPEC)
        april=frame(201904);april['mcomisiones']=np.nan
        current=check(april,201904,SPEC,[jan])
        result,age=limited_fill([jan,current],201904,['mcomisiones'],2)
        self.assertTrue(result.mcomisiones.isna().all())
        self.assertTrue((age==0).all())
        feb=check(frame(201902),201902,SPEC,[jan])
        result,age=limited_fill([jan,feb,current],201904,['mcomisiones'],2)
        self.assertTrue(result.mcomisiones.notna().all());self.assertTrue((age==2).all())
    def test_duplicate_and_future_references(self):
        a=frame(201901);duplicated=pd.concat([a,a.iloc[:1]])
        self.assertEqual(len(check(duplicated,201901,SPEC).clean),100)
        conflicting=a.iloc[:1].copy();conflicting['ctrx_quarter']=999
        with self.assertRaisesRegex(ValueError,'CONFLICTING'):check(pd.concat([a,conflicting]),201901,SPEC)
        with self.assertRaisesRegex(ValueError,'FUTURE'):check(a,201901,SPEC,[check(frame(201902),201902,SPEC)])
    def test_stale_source_and_population_do_not_invent_clients(self):
        first=check(frame(201901),201901,SPEC)
        checked=check(frame(201902).iloc[:70],201902,SPEC,[first],{'source_months':{'rentabilidad_comisiones':201901}})
        self.assertEqual(len(checked.clean),70)
        self.assertTrue(checked.clean.mcomisiones.isna().all())
        self.assertTrue(checked.report['population_suspect'])
        self.assertFalse(checked.report['population_complete_verified'])
    def test_persistent_failure_does_not_become_valid(self):
        h=[check(frame(201901),201901,SPEC)]
        for month in [201902,201903,201904,201905]:
            b=frame(month);b['mcomisiones']=0
            h.append(check(b,month,SPEC,h))
            self.assertTrue(h[-1].clean.mcomisiones.isna().all())
    def test_new_clients_and_row_order(self):
        old=check(frame(201901),201901,SPEC)
        f=frame(201902);f['numero_de_cliente']+=1000
        current=check(f.sample(frac=1,random_state=1),201902,SPEC,[old])
        ids,x,names=quality_features([old,current],201902,SPEC)
        self.assertTrue(np.all(np.diff(ids)>0))
        self.assertTrue((x[:,names.index('Q_valid_count6_mcomisiones')]==1).all())
        self.assertTrue((x[:,names.index('Q_age_last_valid_mcomisiones')]==0).all())
    def test_critical_input_has_no_silent_repair(self):
        with self.assertRaisesRegex(ValueError,'EMPTY'):check(frame(201901).iloc[:0],201901,SPEC)
        f=frame(201901);f['clase_ternaria']='CONTINUA'
        with self.assertRaisesRegex(ValueError,'TARGET'):check(f,201901,SPEC)
        f=frame(201901);f.loc[0,'numero_de_cliente']=-1
        with self.assertRaisesRegex(ValueError,'ID_OUT'):check(f,201901,SPEC)
        with self.assertRaisesRegex(ValueError,'WRONG_MONTH'):check(frame(201901),201902,SPEC)

if __name__=='__main__':unittest.main()
