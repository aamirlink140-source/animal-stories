"""Free, offline story generator: builds a new kid-friendly animal fact story every day.
No AI service, no API keys. Facts rotate so the same fact is not reused until all are used."""
import datetime, json, random
from pathlib import Path

ORDER = ["fox", "elephant", "penguin", "frog", "duck", "lion", "rabbit", "bear"]

INFO = {
    "fox":      dict(sg="fox", pl="foxes", home="forest", sound="chirp", names=["Finn", "Rusty", "Ember", "Copper"]),
    "elephant": dict(sg="elephant", pl="elephants", home="savanna", sound="trumpet", names=["Ellie", "Ollie", "Peanut", "Tilly"]),
    "penguin":  dict(sg="penguin", pl="penguins", home="arctic", sound="chirp", names=["Pip", "Poppy", "Percy", "Pebble"]),
    "frog":     dict(sg="frog", pl="frogs", home="jungle", sound="ribbit", names=["Freddie", "Fiona", "Hopper", "Lily"]),
    "duck":     dict(sg="duck", pl="ducks", home="farm", sound="quack", names=["Dilly", "Daisy", "Donnie", "Puddles"]),
    "lion":     dict(sg="lion", pl="lions", home="savanna", sound="roar", names=["Leo", "Lola", "Leroy", "Sunny"]),
    "rabbit":   dict(sg="rabbit", pl="rabbits", home="farm", sound="boing", names=["Remy", "Rosie", "Benny", "Clover"]),
    "bear":     dict(sg="bear", pl="bears", home="forest", sound="growl", names=["Barney", "Bella", "Bruno", "Honey"]),
}

# (topic, fact, water)  - water=True moves the scene to the ocean and makes the animal swim
FACTS = {
 "fox": [
  ("Super Hearing", "A fox has big pointy ears that can hear a tiny mouse squeaking from far away.", False),
  ("A Fluffy Tail", "A fox uses its fluffy tail for balance, and wraps it around itself like a warm blanket when it sleeps.", False),
  ("Fox Kits", "A baby fox is called a kit, and a fox family lives together in a cozy home called a den.", False),
  ("Big Jumps", "Foxes can leap over a tall fence in one big bound.", False),
  ("Whisker Legs", "Foxes even have whiskers on their legs, which help them feel their way in the dark.", False),
  ("Fox Homes", "Foxes live in forests, deserts, snowy places, and even in busy cities.", False),
  ("Snow Pounce", "A fox can hear a mouse hiding under the snow, then pounce right on top of it.", False),
  ("Funny Sounds", "Foxes make more than twenty different sounds, from barks to giggly screams.", False),
  ("Night Eyes", "Foxes see very well at night, so they are great at sneaking around in the dark.", False),
  ("Playtime", "Baby foxes play and wrestle with each other to practice their hunting skills.", False)],
 "elephant": [
  ("The Amazing Trunk", "An elephant's trunk has thousands of tiny muscles, strong enough to lift a log and gentle enough to pick up a peanut.", False),
  ("Giants of the Land", "Elephants are the biggest animals that live on land.", False),
  ("Fan Ears", "Elephants flap their huge ears like fans to cool down on hot days.", False),
  ("Great Memory", "Elephants have amazing memories, and they remember their friends for many, many years.", False),
  ("The Herd", "Elephants live in families called herds, led by the oldest and wisest mother.", False),
  ("Baby Calves", "A baby elephant is called a calf, and the whole family helps to take care of it.", False),
  ("Trunk Drinking", "An elephant drinks by sucking water up its trunk, then squirting it into its mouth.", False),
  ("Secret Rumbles", "Elephants talk using deep rumbles that other elephants can feel through the ground, even from far away.", False),
  ("Mud Baths", "Elephants love mud baths, because the mud protects their skin from the hot sun.", False),
  ("Snorkel Trunk", "Elephants are good swimmers, and they use their trunks like snorkels.", True)],
 "penguin": [
  ("Birds That Swim", "Penguins are birds, but they cannot fly in the sky. They fly through the water instead!", True),
  ("Dad's Job", "Emperor penguin dads keep the egg warm on top of their feet for about two months.", False),
  ("Warm Feathers", "Penguins have thick, waterproof feathers and a layer of fat that keep them warm in the freezing cold.", False),
  ("Speedy Swimmers", "Penguins are fantastic swimmers, and they zoom through the water like little torpedoes.", True),
  ("Tummy Sliding", "Penguins love to slide on their tummies across the ice. This is called tobogganing.", False),
  ("Penguin Chicks", "A baby penguin is called a chick, and its parents bring it fresh fish to eat.", False),
  ("Big Huddles", "Penguins live in huge groups called colonies, and they huddle close together to stay warm.", False),
  ("Penguin Food", "Penguins eat fish, squid, and tiny shrimp-like animals called krill.", True),
  ("Special Calls", "Every penguin parent can find its own chick in a huge crowd by listening to its special call.", False),
  ("Black and White", "A penguin's black back and white tummy help it hide from hunters while it swims.", True)],
 "frog": [
  ("From Tadpole to Frog", "Frogs begin life as tiny tadpoles with wiggly tails, swimming in the water.", True),
  ("Sticky Tongue", "A frog catches bugs with a super sticky tongue that flicks out in a flash.", False),
  ("Skin Breathing", "Frogs can breathe through their skin, as well as through their lungs.", False),
  ("Super Jumps", "A frog has strong back legs that can leap many times the length of its body.", False),
  ("Skin Drinking", "A frog does not drink with its mouth. It soaks up water through its skin.", False),
  ("Frog Songs", "Frogs sing by croaking, and each kind of frog has its own special song.", False),
  ("Blinking Helps", "When a frog blinks, its eyes help to push food down its throat.", False),
  ("An Army of Frogs", "A group of frogs is called an army.", False),
  ("Frog Eggs", "Mother frogs lay their eggs in jelly-like clumps called frogspawn.", True),
  ("Bright Colors", "Some frogs are painted in very bright colors, which says to hunters: stay away!", False)],
 "duck": [
  ("Waterproof Feathers", "Ducks have special oil on their feathers, which keeps the water off so they stay nice and dry.", True),
  ("Paddle Feet", "A duck's webbed feet work just like paddles to push it through the water.", True),
  ("Ducklings", "A baby duck is called a duckling, and it can swim soon after it hatches.", True),
  ("Follow Mama", "Ducklings follow their mother in a line, so they never get lost.", False),
  ("One Eye Open", "Ducks can sleep with one eye open, so they can watch out for danger.", False),
  ("Duck Dinner", "Ducks eat plants, tiny bugs, and little fish.", False),
  ("Tail Up", "Ducks tip their tails up to the sky to reach yummy plants under the water.", True),
  ("Long Journeys", "Many ducks fly very far in a V shape to find warmer places for the winter.", False),
  ("A Raft of Ducks", "A group of ducks floating on the water is called a raft.", True),
  ("Feather Care", "Ducks spend lots of time spreading oil over their feathers with their beaks to keep them tidy.", False)],
 "lion": [
  ("The Mighty Roar", "A lion's roar is so loud that it can be heard from five miles away.", False),
  ("The Pride", "Lions live in big families called prides.", False),
  ("The Mane", "Only the boy lions grow a big fluffy mane.", False),
  ("Spotty Cubs", "Lion cubs are born with little spots on their fur, which fade away as they grow up.", False),
  ("Sleepy Lions", "Lions love naps, and they can sleep for up to twenty hours a day.", False),
  ("Team Hunters", "Lionesses are great at teamwork, and they hunt together to feed the whole pride.", False),
  ("The Savanna", "Most wild lions live in the golden grasslands of Africa called the savanna.", False),
  ("Tail Tuft", "A lion's tail has a fluffy tuft of fur on the end.", False),
  ("Head Rubs", "Lions say hello to their friends by rubbing their heads together.", False),
  ("Cub Games", "Lion cubs play by pouncing on each other's tails to practice for growing up.", False)],
 "rabbit": [
  ("Super Ears", "A rabbit's long ears can turn around like little dishes to catch even the tiniest sounds.", False),
  ("Growing Teeth", "A rabbit's front teeth never stop growing, so rabbits chew on crunchy things to keep them short.", False),
  ("The Warren", "Rabbits live together in groups, and their underground home is called a warren.", False),
  ("Happy Jumps", "When a rabbit is very happy, it jumps and twists in the air. This is called a binky.", False),
  ("Almost 360", "A rabbit has eyes on the sides of its head, so it can see almost all the way around.", False),
  ("Rabbit Food", "Rabbits love grass, hay, and leafy greens. Carrots are only a treat.", False),
  ("Thumping Feet", "A rabbit thumps its back foot on the ground to warn its friends about danger.", False),
  ("Rabbit Kits", "A baby rabbit is called a kit, and kits are born in a cozy nest lined with soft fur.", False),
  ("Clean Bunnies", "Rabbits keep themselves clean by licking their fur, just like cats.", False),
  ("Dawn and Dusk", "Rabbits are most awake in the early morning and in the evening.", False)],
 "bear": [
  ("A Super Nose", "A bear has an amazing nose that can smell food from very far away.", False),
  ("Winter Sleep", "Many bears sleep through the cold winter in a cozy den.", False),
  ("Berry Time", "Bears eat lots of berries, fish, and plants to get ready for winter.", False),
  ("Bear Cubs", "A baby bear is called a cub, and cubs stay close to their mom for a couple of years.", False),
  ("Swim and Climb", "Many bears are great swimmers, and some are excellent tree climbers too.", False),
  ("Fast Runners", "A bear can run much, much faster than you can.", False),
  ("Digging Claws", "Bears use their long claws to dig up tasty roots and bugs.", False),
  ("Standing Tall", "Bears stand up on their back legs to look around and sniff the air.", False),
  ("Thick Fur", "A bear's thick fur coat keeps it warm even in snowy weather.", False),
  ("Big Paws", "A big bear's paw can be as wide as a dinner plate.", False)],
}

INTRO = ["Meet {n} the {sg}! Today, {n} is going to show us some amazing things about {pl}.",
         "Hello, friends! This is {n} the {sg}. Are you ready to learn all about {pl}?",
         "Look who is here! It is {n} the {sg}, and {n} has some wonderful surprises about {pl} to share."]
CONNECT = ["Did you know?", "Here is something amazing!", "Guess what?", "Wow, listen to this!", "Here is a fun fact!"]
REACT = ["{n} thinks that is so cool!", "Isn't that amazing?", "{n} smiles a big happy smile.", "Wow, {n} loves that!"]
CLOSE = ["What a fun day! Now you know some amazing things about {pl}. Which fact was your favorite?",
         "{n} had a wonderful day with {f}. Now you know so much about {pl}!"]
AMBIENT = {"walk": "footsteps", "hop": "boing", "dance": "sparkle", "idle": "wind", "swim": "bubbles"}


def _used(auto_dir):
    used = set()
    for p in auto_dir.glob("*.json"):
        try:
            used.update(json.load(open(p)).get("facts", []))
        except Exception:
            pass
    return used


def generate(day, root, cfg=None):
    """Create (or reuse) the story for `day`. Returns the JSON file path."""
    auto = Path(root) / "stories" / "auto"
    auto.mkdir(parents=True, exist_ok=True)
    same_day = sorted(auto.glob(f"{day.isoformat()}-*.json"))
    if same_day:
        return same_day[0]
    start = datetime.date.fromisoformat(cfg["start_date"]) if cfg else day
    species = ORDER[(day - start).days % len(ORDER)]
    info, facts = INFO[species], FACTS[species]
    rng = random.Random(day.toordinal())
    n_facts = (cfg or {}).get("auto", {}).get("facts_per_story", 3)
    used = _used(auto)
    pool = [i for i in range(len(facts)) if f"{species}:{i}" not in used]
    if len(pool) < n_facts:
        pool = list(range(len(facts)))   # all facts used once -> start a new cycle
    picks = rng.sample(pool, n_facts)
    name = rng.choice(info["names"])
    fsp = rng.choice([s for s in ORDER if s != species])
    fname = rng.choice(INFO[fsp]["names"])
    hero = lambda **k: dict(species=species, name=name, **k)
    friend = lambda **k: dict(species=fsp, name=fname, **k)
    fmt = dict(n=name, sg=info["sg"], pl=info["pl"], f=fname)

    scenes = [dict(background=info["home"], characters=[hero(x=-4, action="walk", to=0)],
                   narration=rng.choice(INTRO).format(**fmt), sfx=[info["sound"], "footsteps"])]
    for k, i in enumerate(picks):
        topic, text, water = facts[i]
        bg = "ocean" if water else info["home"]
        act = "swim" if water else rng.choice(["idle", "walk", "hop", "dance"])
        if act in ("walk", "hop", "swim"):
            x0, x1 = (-4, 1) if k % 2 == 0 else (3, -2)
            ch = [hero(x=x0, action=act, to=x1)]
        else:
            ch = [hero(x=-2, action=act)]
        if k == 1:
            ch.append(friend(x=4, action="idle"))
        sfx = [info["sound"] if k % 2 == 0 else AMBIENT[act], AMBIENT[act]]
        scenes.append(dict(background=bg, characters=ch, sfx=sfx,
                           narration=f"{rng.choice(CONNECT)} {text} {rng.choice(REACT).format(**fmt)}"))
    scenes.append(dict(background=info["home"], characters=[hero(x=-2, action="idle"), friend(x=2, action="wave")],
                       narration=rng.choice(CLOSE).format(**fmt), sfx=["sparkle"]))

    topics = [facts[i][0] for i in picks]
    story = dict(title=f"{name} the {info['sg'].title()}: {topics[0]}", date=day.isoformat(),
                 summary=f"Learn about {info['pl']}: " + ", ".join(t.lower() for t in topics) + ".",
                 facts=[f"{species}:{i}" for i in picks], auto=True, scenes=scenes)
    path = auto / f"{day.isoformat()}-{species}.json"
    json.dump(story, open(path, "w"), indent=1)
    return path


if __name__ == "__main__":
    import sys
    d = datetime.date.fromisoformat(sys.argv[1]) if len(sys.argv) > 1 else datetime.date.today()
    root = Path(__file__).resolve().parent.parent
    print(generate(d, root, json.load(open(root / "config.json"))))