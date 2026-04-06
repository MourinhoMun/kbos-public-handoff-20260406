from __future__ import annotations

from pathlib import Path
from typing import Any

import yaml
from pydantic import BaseModel, Field


class HNSWConfig(BaseModel):
    space: str = "cosine"
    M: int = 16
    ef_construction: int = 200
    ef_search: int = 80


class ChunkConfig(BaseModel):
    max_chars: int = 1200
    overlap_chars: int = 150


class IndexingConfig(BaseModel):
    chunk: ChunkConfig = Field(default_factory=ChunkConfig)


class EmbeddingsConfig(BaseModel):
    provider: str = "fastembed"
    # fastembed model name; keep it in sync with TextEmbedding.list_supported_models().
    model: str = "sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"
    device: str = "cpu"
    batch_size: int = 32


class VectorConfig(BaseModel):
    enabled: bool = True
    hnsw: HNSWConfig = Field(default_factory=HNSWConfig)


class FTSConfig(BaseModel):
    enabled: bool = True


class HybridWeights(BaseModel):
    weight_fts: float = 0.45
    weight_vector: float = 0.55


class SearchConfig(BaseModel):
    mode_default: str = "hybrid"
    top_k_default: int = 10
    hybrid: HybridWeights = Field(default_factory=HybridWeights)


class WebPubmedConfig(BaseModel):
    max_results_default: int = 20
    years_default: int = 5
    tool_name: str = "kboscli"
    email: str = ""
    rate_limit_qps: float = 2.0


class WebConfig(BaseModel):
    enabled: bool = False
    require_confirm: bool = True
    allowlist: list[str] = [
        "pubmed.ncbi.nlm.nih.gov",
        "eutils.ncbi.nlm.nih.gov",
    ]
    pubmed: WebPubmedConfig = Field(default_factory=WebPubmedConfig)


class OutputConfig(BaseModel):
    out_dir: str = "out"
    runs_dir: str = "runs"


class PrivacyConfig(BaseModel):
    cloud_send_policy: str = "snippets_only"


class AgentConfig(BaseModel):
    workspace_version: int = 1
    models_embeddings: EmbeddingsConfig = Field(default_factory=EmbeddingsConfig)
    search: SearchConfig = Field(default_factory=SearchConfig)
    indexing: IndexingConfig = Field(default_factory=IndexingConfig)
    fts: FTSConfig = Field(default_factory=FTSConfig)
    vector: VectorConfig = Field(default_factory=VectorConfig)
    web: WebConfig = Field(default_factory=WebConfig)
    output: OutputConfig = Field(default_factory=OutputConfig)
    privacy: PrivacyConfig = Field(default_factory=PrivacyConfig)


DEFAULT_YAML = """\
workspace:
  version: 1

models:
  embeddings:
    provider: fastembed
    model: sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2
    device: cpu
    batch_size: 32
  llm:
    enabled: false
    provider: openai_chat
    model: ""
    base_url_env: KBOS_LLM_BASE_URL
    api_key_env: KBOS_LLM_API_KEY
    timeout_seconds: 120

search:
  mode_default: hybrid
  top_k_default: 10
  hybrid:
    weight_fts: 0.45
    weight_vector: 0.55

indexing:
  chunk:
    max_chars: 1200
    overlap_chars: 150

fts:
  enabled: true

vector:
  enabled: true
  hnsw:
    space: cosine
    M: 16
    ef_construction: 200
    ef_search: 80

web:
  enabled: false
  require_confirm: true
  allowlist:
    - pubmed.ncbi.nlm.nih.gov
    - eutils.ncbi.nlm.nih.gov
  pubmed:
    max_results_default: 20
    years_default: 5
    tool_name: kboscli
    email: ""
    rate_limit_qps: 2

output:
  out_dir: out
  runs_dir: runs

privacy:
  cloud_send_policy: snippets_only
"""


def load_config(agent_yml: Path) -> dict[str, Any]:
    data = yaml.safe_load(agent_yml.read_text(encoding="utf-8")) or {}
    return data
