"""Run the local MVP creator ingest flow.

Example:
  python apps/api/scripts/ingest_creator_video.py --platform youtube --creator-url https://youtube.com/@example
"""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.services.creator_ingest_service import CreatorIngestRequest, creator_ingest_service


def main() -> None:
    parser = argparse.ArgumentParser(description="Ingest a creator into local MIRA seed data.")
    parser.add_argument("--platform", required=True, choices=["youtube", "douyin", "xiaohongshu"])
    parser.add_argument("--creator-url", required=True)
    parser.add_argument("--max-videos", type=int, default=3)
    parser.add_argument("--display-name")
    parser.add_argument("--style-tags", default="", help="Comma-separated style tags.")
    parser.add_argument("--content-tags", default="", help="Comma-separated content tags.")
    parser.add_argument("--persist", action="store_true", help="Write/update creator_seed.json.")
    parser.add_argument("--include-vectors", action="store_true", help="Print full mock embedding vectors.")
    args = parser.parse_args()

    request = CreatorIngestRequest(
        platform=args.platform,
        creator_url=args.creator_url,
        max_videos=args.max_videos,
        display_name=args.display_name,
        style_tags=[tag.strip() for tag in args.style_tags.split(",") if tag.strip()],
        content_tags=[tag.strip() for tag in args.content_tags.split(",") if tag.strip()],
        dry_run=not args.persist,
    )
    result = creator_ingest_service.ingest(request)
    payload = result.model_dump(mode="json")
    if not args.include_vectors:
        payload["embedding"] = {
            "id": result.embedding.id,
            "creator_id": result.embedding.creator_id,
            "embedding_version": result.embedding.embedding_version,
            "aggregation_method": result.embedding.aggregation_method,
            "face_dim": len(result.embedding.face_embedding or []),
            "style_dim": len(result.embedding.style_embedding or []),
            "profile_dim": len(result.embedding.profile_embedding or []),
            "source_frame_ids": result.embedding.source_frame_ids,
        }
    print(json.dumps(payload, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
