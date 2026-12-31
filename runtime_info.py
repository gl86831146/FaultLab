"""Compute the startup identity once, before serving any requests."""
from hashlib import sha256
from pathlib import Path

VERSION='2.0'
ROOT=Path(__file__).resolve().parent

def build_id():
    digest=sha256()
    for name in ('runtime_info.py','app.py','account_lab/router.py','adaptive_lab/router.py',
                 'adaptive_lab/policy.py','adaptive_lab/experience.py','adaptive_lab/dialog.py',
                 'adaptive_lab/function_calls.py','workflow_lab/router.py','training_lab/router.py',
                 'training_lab/core.py','signal_lab/core.py','routes.py','graph_lab/core.py','graph_lab/ontology.py','graph_lab/community.py','graph_lab/search_modes.py','graph_lab/auto.py','graph_lab/evaluate.py',
                 'answer_lab/generation.py','answer_lab/streaming.py','semantic_lab/models.py','semantic_lab/core.py',
                 'semantic_lab/router.py','semantic_lab/evaluate.py','index.html'):
        digest.update(name.encode())
        digest.update((ROOT/name).read_bytes())
    return VERSION+'-'+digest.hexdigest()[:16]

BUILD=build_id()
