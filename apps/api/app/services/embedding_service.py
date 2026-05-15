"""Embedding service: mock and real embedding extraction for MIMA MVP.

Mock mode produces deterministic vectors from image_id or creator_id hashes.
Real mode wraps ArcFace / OpenCLIP / DeepFace (future).
Never exposes age/gender/race/emotion.
"""

import hashlib
import struct
from uuid import uuid4

from app.core.config import get_settings


def _hash_to_vector(seed: str, dim: int) -> list[float]:
    """Deterministic mock vector from a seed string."""
    h = hashlib.sha256(seed.encode()).digest()
    vec: list[float] = []
    for i in range(dim):
        chunk = h[i % len(h)] ^ h[(i * 7 + 3) % len(h)]
        vec.append((chunk / 127.5) - 1.0)  # scale to roughly [-1, 1]
    # L2 normalize
    norm = sum(v * v for v in vec) ** 0.5
    if norm > 0:
        vec = [v / norm for v in vec]
    return vec


class EmbeddingService:
    FACE_DIM = 512
    STYLE_DIM = 512
    PROFILE_DIM = 1536

    def __init__(self) -> None:
        self.settings = get_settings()
        self._mode: str | None = None

    @property
    def mode(self) -> str:
        if self._mode is None:
            self._mode = "mock" if self.settings.llm_mode != "openai" else "mock"
        return self._mode

    async def extract_user_face_embedding(self, image_id: str) -> list[float]:
        """Extract face embedding from user uploaded image."""
        seed = f"user_face:{image_id}:v1"
        return _hash_to_vector(seed, self.FACE_DIM)

    async def extract_user_style_embedding(self, image_id: str) -> list[float]:
        """Extract style/visual embedding from user image."""
        seed = f"user_style:{image_id}:v1"
        return _hash_to_vector(seed, self.STYLE_DIM)

    async def extract_user_embeddings(self, image_id: str) -> dict:
        """Return both face and style embeddings for a user image."""
        return {
            "image_id": image_id,
            "face_embedding": await self.extract_user_face_embedding(image_id),
            "style_embedding": await self.extract_user_style_embedding(image_id),
            "embedding_mode": self.mode,
        }

    def compute_creator_face_embedding(self, creator_id: str, frame_ids: list[str]) -> list[float]:
        """Mock aggregated face embedding for a creator."""
        seed = f"creator_face:{creator_id}:{'|'.join(sorted(frame_ids))}"
        return _hash_to_vector(seed, self.FACE_DIM)

    def compute_creator_style_embedding(self, creator_id: str, frame_ids: list[str]) -> list[float]:
        """Mock aggregated style embedding for a creator."""
        seed = f"creator_style:{creator_id}:{'|'.join(sorted(frame_ids))}"
        return _hash_to_vector(seed, self.STYLE_DIM)

    def compute_creator_profile_embedding(self, creator_id: str, tags: list[str], summary: str) -> list[float]:
        """Mock text-based profile embedding."""
        seed = f"creator_profile:{creator_id}:{'|'.join(sorted(tags))}:{summary}"
        return _hash_to_vector(seed, self.PROFILE_DIM)

    @staticmethod
    def cosine_similarity(a: list[float], b: list[float]) -> float:
        """Compute cosine similarity between two vectors. Returns 0..1."""
        if len(a) != len(b):
            raise ValueError(f"Vector dimension mismatch: {len(a)} vs {len(b)}")
        dot = sum(x * y for x, y in zip(a, b, strict=True))
        norm_a = sum(x * x for x in a) ** 0.5
        norm_b = sum(x * x for x in b) ** 0.5
        if norm_a == 0 or norm_b == 0:
            return 0.0
        sim = dot / (norm_a * norm_b)
        return max(0.0, min(1.0, (sim + 1.0) / 2.0))


embedding_service = EmbeddingService()
