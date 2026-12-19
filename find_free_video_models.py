
#!/usr/bin/env python3
"""
Animal Stories - Free AI Video Model Discovery

Finds open-source AI video-generation models.
Uses the public Hugging Face API.
No paid APIs, no API keys, no background music.

Important:
Open-source model weights do not automatically mean
free cloud video generation. Models may need local GPU hardware.
"""

import json
import urllib.request
import urllib.parse
import urllib.error
from datetime import datetime, timezone
from pathlib import Path

OUTPUT_FILE = Path("free_video_models_report.json")

API_URL = "https://huggingface.co/api/models"

TASKS = [
    "text-to-video",
    "image-to-video"
]

def fetch_models(task):
    params = {
        "pipeline_tag": task,
        "sort": "downloads",
        "direction": "-1",
        "limit": 30
    }

    url = API_URL + "?" + urllib.parse.urlencode(params)

    request = urllib.request.Request(
        url,
        headers={"User-Agent": "Animal-Stories-Model-Discovery/1.0"}
    )

    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            return json.loads(response.read().decode("utf-8"))

    except Exception as error:
        print(f"Could not search {task}: {error}")
        return []


def classify_model(model):
    card = model.get("cardData") or {}

    license_name = card.get("license", "Not specified")

    gated = model.get("gated", False)

    return {
        "name": model.get("modelId", "Unknown"),
        "task": model.get("pipeline_tag", "Unknown"),
        "downloads": model.get("downloads", 0),
        "likes": model.get("likes", 0),
        "license": license_name,
        "license_verified": license_name != "Not specified",
        "gated": gated,
        "last_updated": model.get("lastModified"),
        "model_page": (
            "https://huggingface.co/" +
            model.get("modelId", "")
        ),
        "access": (
            "Access restricted or gated"
            if gated else
            "Public model listing"
        ),
        "cost": "No model download charge; local hardware required",
        "hardware": "Check the model card for GPU, VRAM and storage requirements",
        "cloud_generation": (
            "Not guaranteed free. Local model weights do not provide "
            "unlimited hosted video generation."
        )
    }


def main():
    print("=" * 60)
    print("ANIMAL STORIES - FREE AI VIDEO MODEL DISCOVERY")
    print("=" * 60)

    all_models = {}
    errors = []

    for task in TASKS:
        print(f"\nSearching Hugging Face: {task}")

        models = fetch_models(task)

        print(f"Models found: {len(models)}")

        for model in models:
            model_id = model.get("modelId")

            if model_id:
                all_models[model_id] = classify_model(model)

    results = list(all_models.values())

    results.sort(
        key=lambda item: item["downloads"],
        reverse=True
    )

    report = {
        "project": "Animal Stories",
        "report_created": datetime.now(
            timezone.utc
        ).isoformat(),
        "search_source": "Hugging Face public model API",
        "total_models_found": len(results),
        "important_notice": (
            "This report discovers public model listings. "
            "It does not guarantee that every model is free to use, "
            "commercially licensed, compatible with your hardware, "
            "or available through free cloud inference."
        ),
        "budget": "$0 target",
        "models": results,
        "search_errors": errors
    }

    OUTPUT_FILE.write_text(
        json.dumps(report, indent=2),
        encoding="utf-8"
    )

    print("\n" + "=" * 60)
    print(f"DISCOVERY COMPLETE: {len(results)} models found")
    print(f"Report saved: {OUTPUT_FILE}")
    print("=" * 60)

    for model in results[:10]:
        print(
            f"\nModel: {model['name']}"
            f"\nTask: {model['task']}"
            f"\nDownloads: {model['downloads']}"
            f"\nLicense: {model['license']}"
        )


if __name__ == "__main__":
    main()
