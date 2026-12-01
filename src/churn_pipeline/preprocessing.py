"""Explicit missing-data policy. Actual imputation remains a group decision."""
import hashlib
from .releases import canonical

POLICY=dict(policy_id='preserve-native-missing-trial-v1',mode='preserve',
            imputation_method=None,decision_status='PENDING_GROUP_DEFINITION')


def preserve_missing(policy=None):
    policy=POLICY if policy is None else policy
    if policy!=POLICY:
        raise ValueError('Imputación no definida: no modificar features de modelos existentes')
    return dict(status='VALID_WITH_WARNINGS',passed=True,policy=policy,
        policy_sha256=hashlib.sha256(canonical(policy).encode()).hexdigest(),
        changed_values=0,issues=[dict(code='IMPUTATION_NOT_DEFINED_PRESERVE_MISSING',severity='WARNING',count=1)])
