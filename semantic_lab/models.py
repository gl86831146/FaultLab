"""Pinned upstream ONNX model files (no remote code or Python model deserialization)."""
from pathlib import Path
from hashlib import sha256
import json

ROOT=Path(__file__).resolve().parents[1]
ASSETS=ROOT/'private'/'semantic_assets'
RUNTIME=ASSETS/'runtime'
MODELS={
    'embed': {
        'repo':'intfloat/multilingual-e5-small',
        'revision':'4a4cddf9cf6d77a61cc1c73f824ec2127773db85',
        'license':'MIT',
        'files': {
            'model.onnx':('onnx/model.onnx','ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665',600_000_000),
            'tokenizer.json':('onnx/tokenizer.json','0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39',30_000_000)
        }
    },
    'rerank': {
        'repo':'cross-encoder/mmarco-mMiniLMv2-L12-H384-v1',
        'revision':'1427fd652930e4ba29e8149678df786c240d8825',
        'license':'Apache-2.0',
        'files': {
            'model.onnx':('onnx/model.onnx','3e9a03ed1e966f7c5288dd4230e3d6a9bf5e3a170a06f1f4241c5bca12c6487c',600_000_000),
            'tokenizer.json':('tokenizer.json','62c24cdc13d4c9952d63718d6c9fa4c287974249e16b7ade6d5a85e7bbb75626',30_000_000)
        }
    }
}
SIGNATURE=sha256(json.dumps(MODELS,sort_keys=True).encode()).hexdigest()
def file_hash(path):
    h=sha256()
    with Path(path).open('rb') as f:
        for block in iter(lambda:f.read(1024*1024),b''):
            h.update(block)
    return h.hexdigest()
def model_paths(name):
    return {n:ASSETS/name/n for n in MODELS[name]['files']}
def present():
    return all((ASSETS/k/n).is_file() for k,m in MODELS.items() for n in m['files'])
def verify(name):
    for n,p in model_paths(name).items():
        if not p.is_file() or file_hash(p)!=MODELS[name]['files'][n][1]:
            raise ValueError('模型文件未通过 SHA-256 校验，请运行 scripts/windows/SetupSemantic.cmd。')
