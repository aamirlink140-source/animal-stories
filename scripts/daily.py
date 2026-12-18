
#!/usr/bin/env python3
"""Daily animal-village episode controller.

Examples:
    python scripts/daily.py
    python scripts/daily.py --date 2026-12-20
    python scripts/daily.py --story-only
    python scripts/daily.py --render-fps 12

No paid APIs, no background music, no automatic YouTube publishing.
"""

import datetime
import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent

if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import make_episode
import story_gen


def load_config():
    """Load and validate the project configuration."""
    config_path = ROOT / "config.json"

    if not config_path.exists():
        raise FileNotFoundError(
            f"Configuration file not found: {config_path}"
        )

    try:
        with config_path.open("r", encoding="utf-8") as file:
            config = json.load(file)
    except json.JSONDecodeError as exc:
        raise ValueError(
            f"Invalid JSON in config.json: {exc}"
        ) from exc

    if not isinstance(config, dict):
        raise ValueError("config.json must contain a JSON object.")

    return config


def parse_arguments(arguments):
    """Read daily-controller options and preserve render options."""
    day = datetime.date.today()
    story_only = False
    remaining = []
    i = 0

    while i < len(arguments):
        arg = arguments[i]

        if arg == "--date":
            if i + 1 >= len(arguments):
                raise ValueError("--date requires YYYY-MM-DD.")

            try:
                day = datetime.date.fromisoformat(arguments[i + 1])
            except ValueError as exc:
                raise ValueError(
                    "Invalid date. Use YYYY-MM-DD, for example 2026-12-20."
                ) from exc

            i += 2
            continue

        if arg == "--story-only":
            story_only = True
            i += 1
            continue

        remaining.append(arg)
        i += 1

    return day, story_only, remaining


def main():
    """Generate today's story and optionally render its episode."""
    try:
        day, story_only, render_args = parse_arguments(sys.argv[1:])
        config = load_config()

        print("=" * 60)
        print("ANIMAL VILLAGE - DAILY EPISODE")
        print("=" * 60)
        print(f"Episode date: {day.isoformat()}")
        print("Story mode: Original animal-village adventure")
        print("Background music: Disabled")

        # Generate or reuse the story for this date.
        story_path = story_gen.generate(day, ROOT, config)

        if not story_path.exists():
            raise FileNotFoundError(
                f"Story generator did not create: {story_path}"
            )

        print(f"Story created: {story_path}")
        print(f"Story filename: {story_path.name}")

        if story_only:
            print("Story-only mode: video rendering skipped.")
            return 0

        # Verify the generated story is valid JSON.
        with story_path.open("r", encoding="utf-8") as file:
            story = json.load(file)

        if not story.get("scenes"):
            raise ValueError("Generated story contains no scenes.")

        print(f"Story title: {story.get('title', 'Untitled')}")
        print(f"Scene count: {len(story['scenes'])}")
        print("Starting episode production...")

        # Make the production controller render only today's story.
        make_episode.list_stories = lambda: [story_path]

        # Preserve options supplied to daily.py, such as --render-fps.
        sys.argv = [
            str(HERE / "make_episode.py"),
            "--story",
            story_path.stem,
            *render_args,
        ]

        make_episode.main()

        print("=" * 60)
        print("DAILY EPISODE PRODUCTION FINISHED")
        print("=" * 60)

        return 0

    except KeyboardInterrupt:
        print("Episode production interrupted.")
        return 130

    except Exception as exc:
        print(f"ERROR: {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
