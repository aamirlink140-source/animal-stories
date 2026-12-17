#!/usr/bin/env python3
"""ONE command, fully automatic: write today's new story -> render the video.
    python scripts/daily.py                     # today's episode
    python scripts/daily.py --date 2026-12-20   # a specific day
    python scripts/daily.py --story-only        # just write the story JSON
Any other options (--scale, --render-fps, --tts, ...) are passed to make_episode.py."""
import datetime, json, sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(HERE))
import make_episode, story_gen  # noqa: E402


def main():
    argv = sys.argv[1:]
    day = datetime.date.today()
    if "--date" in argv:
        i = argv.index("--date")
        day = datetime.date.fromisoformat(argv[i + 1])
        del argv[i:i + 2]
    story_only = "--story-only" in argv
    argv = [a for a in argv if a != "--story-only"]

    cfg = json.load(open(ROOT / "config.json"))
    path = story_gen.generate(day, ROOT, cfg)
    print(f"Story: {path.name}")
    if story_only:
        return
    make_episode.list_stories = lambda: [path]     # make_episode now picks this story
    sys.argv = [sys.argv[0], "--story", path.stem] + argv
    make_episode.main()


if __name__ == "__main__":
    main()