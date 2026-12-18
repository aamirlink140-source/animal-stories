
"""Free offline animal-village story generator.
Creates original daily adventures with recurring characters and English dialogue.
No AI services, paid APIs, downloads, or background music.
"""

import datetime
import json
import random
from pathlib import Path


STORY_VERSION = 2

ORDER = [
    "fox", "elephant", "penguin", "frog",
    "duck", "lion", "rabbit", "bear"
]

# Permanent character identities: names and visual descriptions stay consistent.
CHARACTERS = {
    "fox": {
        "name": "Finn",
        "color": "orange-red fur, cream muzzle, white tail tip",
        "clothes": "green village jacket and brown boots",
        "personality": "curious, clever and adventurous",
        "voice": "fox",
    },
    "elephant": {
        "name": "Ellie",
        "color": "soft grey skin, large friendly ears",
        "clothes": "yellow dress and blue scarf",
        "personality": "kind, thoughtful and helpful",
        "voice": "elephant",
    },
    "penguin": {
        "name": "Pip",
        "color": "black and white feathers, orange beak",
        "clothes": "red winter vest and little blue cap",
        "personality": "cheerful, brave and funny",
        "voice": "penguin",
    },
    "frog": {
        "name": "Freddie",
        "color": "bright green skin and big friendly eyes",
        "clothes": "purple waistcoat and small satchel",
        "personality": "energetic, playful and imaginative",
        "voice": "frog",
    },
    "duck": {
        "name": "Daisy",
        "color": "golden yellow feathers and orange beak",
        "clothes": "pink scarf and tiny brown shoes",
        "personality": "friendly, gentle and optimistic",
        "voice": "duck",
    },
    "lion": {
        "name": "Leo",
        "color": "golden fur and a soft brown mane",
        "clothes": "blue vest and red neckerchief",
        "personality": "brave, patient and protective",
        "voice": "lion",
    },
    "rabbit": {
        "name": "Rosie",
        "color": "soft cream fur and long pink-lined ears",
        "clothes": "lavender dress and little green bag",
        "personality": "clever, caring and creative",
        "voice": "rabbit",
    },
    "bear": {
        "name": "Bruno",
        "color": "warm brown fur and round ears",
        "clothes": "orange sweater and green trousers",
        "personality": "gentle, strong and generous",
        "voice": "bear",
    },
}


# Every location is part of the original animal village world.
LOCATIONS = [
    "village_square",
    "marketplace",
    "bakery",
    "school",
    "restaurant",
    "village_park",
    "playground",
    "animal_houses",
    "farm",
    "forest",
    "river",
    "waterfall",
    "village_bridge",
]


ADVENTURES = [
    {
        "topic": "The Missing Village Bell",
        "problem": "The little bell that announces the village celebration has disappeared.",
        "solution": "The friends follow a trail of clues and discover that the bell has rolled behind the bakery.",
        "lesson": "Working together makes difficult problems easier.",
        "places": ["village_square", "marketplace", "bakery", "village_square"],
        "sounds": ["bell", "market_chatter", "knock", "sparkle"],
    },
    {
        "topic": "The Great Bakery Surprise",
        "problem": "The village bakery is preparing a special celebration, but its delivery basket is missing.",
        "solution": "The friends find the basket near the school and help deliver the treats.",
        "lesson": "Helping others makes a community stronger.",
        "places": ["bakery", "school", "village_park", "bakery"],
        "sounds": ["door_open", "footsteps_wood", "bell", "sparkle"],
    },
    {
        "topic": "A Bridge for Everyone",
        "problem": "A little wooden bridge needs repairing before the villagers can visit the riverside park.",
        "solution": "The friends gather safe materials and ask the village carpenter to help repair it.",
        "lesson": "Teamwork and asking for help are important.",
        "places": ["village_square", "village_bridge", "farm", "river"],
        "sounds": ["footsteps_stone", "knock", "river", "sparkle"],
    },
    {
        "topic": "The Forest Picnic Mystery",
        "problem": "The picnic blanket and food basket seem to have vanished.",
        "solution": "The friends discover that a gentle breeze carried the blanket into a nearby tree.",
        "lesson": "Stay calm and investigate before making assumptions.",
        "places": ["village_park", "forest", "forest", "village_park"],
        "sounds": ["birds", "wind", "footsteps_grass", "laugh_effect"],
    },
    {
        "topic": "The Rainy Day Rescue",
        "problem": "A sudden rain shower surprises the villagers while they are outside.",
        "solution": "The friends guide everyone safely to the community hall and share warm food.",
        "lesson": "Kindness means looking after one another.",
        "places": ["marketplace", "village_square", "restaurant", "village_square"],
        "sounds": ["rain", "footsteps_stone", "door_open", "sparkle"],
    },
    {
        "topic": "The Riverbank Garden",
        "problem": "The village garden is looking dry and the flowers need water.",
        "solution": "The friends organise a safe watering team using water from the village supply.",
        "lesson": "Taking care of nature is everyone's responsibility.",
        "places": ["village_park", "river", "farm", "village_park"],
        "sounds": ["birds", "river", "splash", "chirp"],
    },
    {
        "topic": "The School Talent Show",
        "problem": "The village school talent show is about to begin, but everyone feels nervous.",
        "solution": "The friends encourage one another and put on a wonderful show together.",
        "lesson": "Everyone has something special to share.",
        "places": ["school", "playground", "village_square", "school"],
        "sounds": ["door_open", "footsteps_wood", "bell", "laugh_effect"],
    },
    {
        "topic": "The Little Lost Duckling",
        "problem": "A young duckling cannot find its family near the river.",
        "solution": "The friends stay with the duckling and help reunite it with its family.",
        "lesson": "Be caring, patient and helpful when someone needs you.",
        "places": ["river", "village_bridge", "village_park", "river"],
        "sounds": ["quack", "river", "birds", "sparkle"],
    },
    {
        "topic": "The Village Clean-Up Day",
        "problem": "The village square is untidy after a busy market day.",
        "solution": "The friends organise a clean-up and invite everyone to join.",
        "lesson": "Keeping shared places clean is everyone's job.",
        "places": ["marketplace", "village_square", "bakery", "village_square"],
        "sounds": ["market_chatter", "footsteps_stone", "cart_wheels", "bell"],
    },
    {
        "topic": "The Waterfall Adventure",
        "problem": "The friends hear a strange sound coming from the waterfall.",
        "solution": "They explore the safe walking path and discover water bubbling over the rocks.",
        "lesson": "Curiosity is wonderful when we explore carefully and safely.",
        "places": ["village_square", "forest", "river", "waterfall"],
        "sounds": ["birds", "wind", "river", "waterfall"],
    },
    {
        "topic": "A Birthday for Bruno",
        "problem": "The friends want to prepare a surprise birthday party without Bruno finding out.",
        "solution": "Everyone contributes something special and Bruno receives a lovely surprise.",
        "lesson": "Friendship is about caring and sharing.",
        "places": ["animal_houses", "bakery", "village_park", "village_park"],
        "sounds": ["door_close", "footsteps_wood", "bell", "laugh_effect"],
    },
    {
        "topic": "The Farm Helpers",
        "problem": "The village farm needs help collecting vegetables before the afternoon rain.",
        "solution": "The friends work together and finish the harvest safely.",
        "lesson": "Every helpful job matters.",
        "places": ["farm", "animal_houses", "marketplace", "farm"],
        "sounds": ["birds", "footsteps_grass", "cart_wheels", "sparkle"],
    },
]


INTRO_LINES = [
    "Good morning, friends! A new adventure is beginning in our animal village.",
    "Welcome back to our animal village, where friends always help one another.",
    "The sun is shining over the village. What exciting things will happen today?",
]

END_LINES = [
    "The friends smile. Another wonderful day in their village is complete!",
    "Everyone celebrates together. What a lovely adventure!",
    "The village is peaceful again, and the friends have learned something important.",
]

REACTIONS = [
    "That is a wonderful idea!",
    "We can solve this together!",
    "I am happy to help!",
    "Let's work as a team!",
    "Our village is full of good friends!",
]


def _character(species):
    """Return the permanent identity for one recurring character."""
    profile = CHARACTERS[species]
    return {
        "species": species,
        "name": profile["name"],
        "appearance": profile["color"],
        "clothes": profile["clothes"],
        "personality": profile["personality"],
        "voice": profile["voice"],
    }


def _actor(species, x=0, action="idle", to=None):
    """Build a character entry compatible with the Blender scene builder."""
    actor = {
        "species": species,
        "name": CHARACTERS[species]["name"],
        "x": x,
        "action": action,
    }
    if to is not None:
        actor["to"] = to
    return actor


def _line(speaker, species, words):
    """Create dialogue data for later character-voice integration."""
    return {
        "speaker": speaker,
        "species": species,
        "text": words,
    }


def _scene(background, characters, narration, dialogue, sfx):
    return {
        "background": background,
        "characters": characters,
        "narration": narration,
        "dialogue": dialogue,
        "sfx": sfx,
    }


def _build_scenes(hero, friend, helper, adventure, rng):
    h = CHARACTERS[hero]["name"]
    f = CHARACTERS[friend]["name"]
    p = CHARACTERS[helper]["name"]

    places = adventure["places"]
    sounds = adventure["sounds"]

    scenes = []

    # Scene 1: introduce the village and its characters.
    scenes.append(_scene(
        places[0],
        [
            _actor(hero, -3, "walk", 0),
            _actor(friend, 3, "wave"),
        ],
        rng.choice(INTRO_LINES),
        [
            _line(h, hero, "Hello, everyone! It looks like something exciting is happening today."),
            _line(f, friend, "I am ready for an adventure!"),
        ],
        [sounds[0], "footsteps"],
    ))

    # Scene 2: discover the problem.
    scenes.append(_scene(
        places[1],
        [
            _actor(hero, -2, "idle"),
            _actor(friend, 2, "wave"),
            _actor(helper, 4, "idle"),
        ],
        adventure["problem"],
        [
            _line(f, friend, "Oh dear! What has happened here?"),
            _line(h, hero, "Let's take a closer look and find out."),
            _line(p, helper, rng.choice(REACTIONS)),
        ],
        [sounds[1], "chirp"],
    ))

    # Scene 3: investigate and work together.
    scenes.append(_scene(
        places[2],
        [
            _actor(hero, -3, "walk", 0),
            _actor(friend, 0, "hop"),
            _actor(helper, 3, "idle"),
        ],
        "The friends explore the village, share ideas and work together to solve the problem.",
        [
            _line(h, hero, "We should think carefully and help each other."),
            _line(f, friend, "I have an idea! Let's try working together."),
            _line(p, helper, "Yes! Every friend can help in a different way."),
        ],
        [sounds[2], "footsteps"],
    ))

    # Scene 4: solution.
    scenes.append(_scene(
        places[3],
        [
            _actor(hero, -2, "wave"),
            _actor(friend, 1, "dance"),
            _actor(helper, 3, "wave"),
        ],
        adventure["solution"],
        [
            _line(f, friend, "We did it! That was much easier together."),
            _line(h, hero, "Our village is a better place when we help one another."),
            _line(p, helper, "Hooray for friendship!"),
        ],
        [sounds[3], "sparkle"],
    ))

    # Scene 5: positive ending and lesson.
    scenes.append(_scene(
        "village_square",
        [
            _actor(hero, -3, "wave"),
            _actor(friend, 0, "wave"),
            _actor(helper, 3, "wave"),
        ],
        adventure["lesson"] + " " + rng.choice(END_LINES),
        [
            _line(h, hero, "What did we learn today?"),
            _line(f, friend, adventure["lesson"]),
            _line(p, helper, "See you on our next village adventure!"),
        ],
        ["bell", "laugh_effect", "sparkle"],
    ))

    return scenes


def _existing_story(path):
    try:
        with path.open("r", encoding="utf-8") as file:
            data = json.load(file)
        return data.get("story_version") == STORY_VERSION
    except (OSError, ValueError, TypeError):
        return False


def generate(day, root, cfg=None):
    """Create or reuse the daily animal-village adventure."""
    if isinstance(day, str):
        day = datetime.date.fromisoformat(day)

    root = Path(root)
    auto = root / "stories" / "auto"
    auto.mkdir(parents=True, exist_ok=True)

    cfg = cfg or {}
    start_text = cfg.get("start_date", day.isoformat())

    try:
        start = datetime.date.fromisoformat(start_text)
    except (ValueError, TypeError):
        start = day

    day_number = (day - start).days
    rng = random.Random(day.toordinal())

    # Rotate the hero and the adventure automatically each day.
    hero = ORDER[day_number % len(ORDER)]
    friend = ORDER[(day_number + 1) % len(ORDER)]
    helper = ORDER[(day_number + 3) % len(ORDER)]
    adventure = ADVENTURES[day.toordinal() % len(ADVENTURES)]

    path = auto / f"{day.isoformat()}-{hero}.json"

    # Reuse a completed new-format story, but replace an old-format story.
    if path.exists() and _existing_story(path):
        return path

    scenes = _build_scenes(hero, friend, helper, adventure, rng)

    hero_name = CHARACTERS[hero]["name"]
    friend_name = CHARACTERS[friend]["name"]

    story = {
        "story_version": STORY_VERSION,
        "title": f"{adventure['topic']} | {hero_name} and Friends",
        "date": day.isoformat(),
        "summary": (
            f"{hero_name} the {hero} and {friend_name} the {friend} "
            f"enjoy a new adventure in their animal village. "
            f"{adventure['lesson']}"
        ),
        "facts": [adventure["topic"]],
        "auto": True,
        "world": "original_animal_village",
        "language": "English",
        "background_music": False,
        "character_bible": {
            species: _character(species)
            for species in ORDER
        },
        "main_characters": [hero, friend, helper],
        "lesson": adventure["lesson"],
        "scenes": scenes,
    }

    with path.open("w", encoding="utf-8") as file:
        json.dump(story, file, indent=2, ensure_ascii=False)

    return path


if __name__ == "__main__":
    import sys

    date = (
        datetime.date.fromisoformat(sys.argv[1])
        if len(sys.argv) > 1
        else datetime.date.today()
    )

    root = Path(__file__).resolve().parent.parent
    config_path = root / "config.json"

    if config_path.exists():
        with config_path.open("r", encoding="utf-8") as file:
            config = json.load(file)
    else:
        config = {}

    print(generate(date, root, config))
