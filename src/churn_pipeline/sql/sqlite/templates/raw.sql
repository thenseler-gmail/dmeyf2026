churn_f32(CASE WHEN $alias.foto_mes IN ($masked_months) THEN NULL ELSE $alias.$column END)
