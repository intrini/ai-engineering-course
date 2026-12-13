"""Локальный прогон поиска по материалам модуля 3 без платных API."""

import sys
from contextlib import closing
import os
from pathlib import Path
from tempfile import TemporaryDirectory

os.environ["HF_HUB_DISABLE_IMPLICIT_TOKEN"] = "1"
sys.path.insert(0, str(Path(__file__).parent))
import ingestion as i
import vector_store as v
from qdrant_client import QdrantClient
from sentence_transformers import SentenceTransformer
import torch

torch.set_num_threads(min(4, torch.get_num_threads()))
model = SentenceTransformer(i.MODEL_NAME, device="cpu")
if "--compare" in sys.argv:
    print("Baseline", v.baseline_whole_documents(model))
    combos = [(1000, 200), (600, 0)]
else:
    combos = [(600, 150)]
for i.CHUNK_SIZE, i.OVERLAP in combos:
    print("Combo", i.CHUNK_SIZE, i.OVERLAP)
    with TemporaryDirectory() as d, closing(QdrantClient(":memory:")) as client:
        i.MANIFEST_PATH = Path(d) / "manifest.json"
        manifest, _ = i.build_index(client, model)
        print("Index", manifest["chunks"])
        print("Quality", v.check_questions(client, model, i.ALIAS))
        hits = v.search(client, model, "Срок ремонта", i.ALIAS, doc_type="регламент")
        assert hits and all(h.payload["type"] == "регламент" for h in hits)
        print("Filter OK")
        v.threshold_report(client, model, i.ALIAS)
