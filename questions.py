"""Christmas question bank for Jingle Flap.

Six questions per level, getting harder from level 1 to level 5.
Three are drawn at random each time a level is finished, and the answer
order is shuffled so the right answer is never always in the same slot.
"""
from __future__ import annotations

import random
from dataclasses import dataclass


@dataclass(frozen=True)
class Question:
    text: str
    options: tuple  # exactly 3 strings
    answer: int  # index into options
    fact: str  # shown after answering (right or wrong)
    tc: bool = False  # True for TeamCity questions


def _q(text: str, correct: str, wrong1: str, wrong2: str, fact: str) -> Question:
    """Write the correct answer first; it is shuffled at quiz time."""
    return Question(text, (correct, wrong1, wrong2), 0, fact)


def _t(text: str, correct: str, wrong1: str, wrong2: str, fact: str) -> Question:
    """A TeamCity question (same format as _q)."""
    return Question(text, (correct, wrong1, wrong2), 0, fact, tc=True)


POOLS = [
    # Level 1 - Snowy Village (easy)
    [
        _q("Which animals pull Santa's sleigh?", "Reindeer", "Horses", "Polar bears",
           "Reindeer are the only deer where both males and females grow antlers."),
        _q("What color is Santa's famous suit?", "Red", "Blue", "Purple",
           "Illustrator Thomas Nast helped shape Santa's look back in the 1800s."),
        _q("On which date do most people celebrate Christmas Day?", "December 25", "December 31", "January 1",
           "Some Orthodox churches celebrate Christmas on January 7 instead."),
        _q("What do we hang on a Christmas tree?", "Ornaments", "Fishing nets", "Door keys",
           "The first glass tree ornaments were made in Lauscha, Germany."),
        _q("What treat do many children leave out for Santa?", "Milk and cookies", "Spaghetti", "Pickles",
           "In some places children also leave carrots for the reindeer."),
        _q("Which red and white striped sweet looks like a hook?", "Candy cane", "Gumdrop", "Jelly bean",
           "The hook shape is often said to resemble a shepherd's staff."),
    ],
    # Level 2 - Frozen Forest
    [
        _q("Which reindeer has a glowing red nose?", "Rudolph", "Dasher", "Comet",
           "Rudolph first appeared in a 1939 story written for a department store."),
        _q("Which spiky green plant with red berries is a Christmas classic?", "Holly", "Cactus", "Bamboo",
           "Evergreen holly was used in winter festivals long before Christmas."),
        _q("What are you supposed to kiss under at Christmas?", "Mistletoe", "A snowman", "A candle",
           "Mistletoe grows on trees, and the kissing custom is very old and English."),
        _q("In the carol, how many days of Christmas are there?", "12", "7", "24",
           "The Twelve Days run from December 25 to January 5."),
        _q("Where do children hang stockings for presents?", "By the fireplace", "In the garden", "On the car",
           "Legend says St. Nicholas dropped gold coins into stockings left to dry."),
        _q("What is the name of the Grinch's loyal dog?", "Max", "Rex", "Buddy",
           "Max appears in Dr. Seuss's 'How the Grinch Stole Christmas!'"),
    ],
    # Level 3 - Gingerbread Lane
    [
        _q("Santa Claus is based on which saint?", "St. Nicholas", "St. George", "St. Patrick",
           "Nicholas was a 4th-century bishop in what is now Turkey."),
        _q("Where does Santa live, according to tradition?", "The North Pole", "The South Pole", "The Sahara",
           "Rovaniemi in Finland also calls itself Santa's official hometown."),
        _q("Who is the grumpy miser in 'A Christmas Carol'?", "Ebenezer Scrooge", "Bob Cratchit", "Mr. Fezziwig",
           "Charles Dickens published the story in 1843."),
        _q("Who composed the ballet 'The Nutcracker'?", "Tchaikovsky", "Mozart", "Bach",
           "The Nutcracker premiered in St. Petersburg in 1892."),
        _q("Which gifts did the Three Wise Men bring?", "Gold, frankincense and myrrh", "Gold, silver and pearls",
           "Bread, wine and honey", "The gifts are named in the Gospel of Matthew."),
        _q("Which spice gives gingerbread its name?", "Ginger", "Cinnamon", "Nutmeg",
           "Gingerbread has been baked in Europe for centuries."),
    ],
    # Level 4 - North Pole
    [
        _q("Which country is the poinsettia plant originally from?", "Mexico", "Norway", "Egypt",
           "Its bright red 'petals' are actually colored leaves called bracts."),
        _q("In which country was 'Silent Night' first performed?", "Austria", "Canada", "Spain",
           "It was first sung in a church on December 24, 1818."),
        _q("Which is NOT one of Santa's original eight reindeer?", "Rudolph", "Comet", "Vixen",
           "Rudolph joined the team later, in a story from 1939."),
        _q("What was the name of Scrooge's late business partner?", "Jacob Marley", "Tiny Tim", "Fred",
           "Marley's ghost visits Scrooge on Christmas Eve."),
        _q("In which city is the famous Rockefeller Center Christmas tree?", "New York City", "London", "Chicago",
           "The tradition there began in the early 1930s."),
        _q("In Japan, which food is a popular Christmas meal?", "Fried chicken", "Tacos", "Hot dogs",
           "A 1970s ad campaign made it a national holiday tradition."),
    ],
    # Level 5 - Aurora Night (hard)
    [
        _q("What is the name of Bob Cratchit's youngest son?", "Tiny Tim", "Little Tom", "Baby Bob",
           "Tiny Tim's famous line is 'God bless us, every one!'"),
        _q("In 'Twas the Night Before Christmas', which animal wasn't stirring?", "A mouse", "A cat", "An owl",
           "The poem dates from 1823 and is also called 'A Visit from St. Nicholas'."),
        _q("Which country celebrates St. Lucia's Day with candle crowns?", "Sweden", "Brazil", "Greece",
           "Lucia processions on December 13 feature white robes and candle crowns."),
        _q("Who is La Befana, the Italian gift-bringer?", "A friendly witch", "A snow queen", "A dancing bear",
           "She visits children on the eve of Epiphany, January 5."),
        _q("In which year was the first commercial Christmas card printed?", "1843", "1743", "1943",
           "Sir Henry Cole commissioned it in London."),
        _q("During which war did the famous 1914 Christmas truce happen?", "World War I", "World War II",
           "The Napoleonic Wars", "Soldiers on both sides sang carols across no-man's-land."),
        _q("How many Yule Lads visit children in Icelandic folklore?", "13", "7", "24",
           "They arrive one by one during the 13 nights before Christmas."),
    ],
]


# TeamCity questions per level (facts checked against JetBrains docs and blog).
TC_QUESTIONS = [
    [  # level 1
        _t("Which company makes TeamCity?", "JetBrains", "Google", "Spotify",
           "JetBrains also makes IntelliJ IDEA and created the Kotlin language."),
        _t("What does the CI in CI/CD stand for?", "Continuous Integration", "Computer Intelligence",
           "Christmas Itinerary", "CI means merging and testing code changes often and automatically."),
        _t("In CI, what does a green build mean?", "Everything passed", "The build is still waiting",
           "The build was cancelled", "Red means something failed, so the team can fix it fast."),
    ],
    [  # level 2
        _t("In TeamCity, which part actually runs your builds?", "A build agent", "The VCS root",
           "The web browser", "Agents are installed separately from the TeamCity server."),
        _t("What does a TeamCity VCS root define?", "The connection to your code repository",
           "The color of the UI", "The agent's operating system",
           "TeamCity watches it for new changes and can start builds from them."),
        _t("How can you run TeamCity?", "Self-hosted or in the Cloud", "Only on a sleigh", "Only on a phone",
           "JetBrains offers TeamCity On-Premises and TeamCity Cloud."),
    ],
    [  # level 3
        _t("Which language does TeamCity's configuration-as-code DSL use?", "Kotlin", "Fortran", "Perl",
           "Kotlin is also made by JetBrains."),
        _t("When was TeamCity first released?", "2006", "1996", "2016",
           "TeamCity 1.0 came out on October 2, 2006, together with IntelliJ IDEA 6.0."),
    ],
    [  # level 4
        _t("What is a TeamCity build chain?", "Builds linked by dependencies", "A necklace of Christmas lights",
           "A backup of the server", "All chain members run on one shared snapshot of the sources."),
        _t("Tests that pass and fail on the same code are called...", "Flaky tests", "Jolly tests", "Frozen tests",
           "TeamCity spots them with signs like a high flip rate between pass and fail."),
        _t("How can you set up TeamCity Pipelines?", "Visual editor or YAML", "Only by phone", "Only with sticky notes",
           "The visual editor and the YAML stay in sync, so you can switch freely."),
    ],
    [  # level 5
        _t("What does a TeamCity pre-tested commit do?", "Commits only if the build passes", "Delays Christmas",
           "Deletes failing tests", "If a build fails, the change is not committed and you are told."),
        _t("What do snapshot dependencies guarantee in a build chain?", "Builds use the same sources",
           "Builds run in alphabetical order", "Builds never fail",
           "That keeps every build in the chain consistent with the others."),
    ],
]
for _pool, _extra in zip(POOLS, TC_QUESTIONS):
    _pool.extend(_extra)

# How many TeamCity questions each level's quiz gets (the rest are general Christmas questions).
TC_PER_LEVEL = [1, 1, 1, 2, 2]


def shuffled(q: Question, rng: random.Random) -> Question:
    """Return a copy of q with its options in random order."""
    options = list(q.options)
    correct_text = options[q.answer]
    rng.shuffle(options)
    return Question(q.text, tuple(options), options.index(correct_text), q.fact, q.tc)


def pick(level_index: int, rng: random.Random, n: int = 3) -> list:
    """Pick n questions for a level: some TeamCity, the rest general, in random order."""
    idx = min(level_index, len(POOLS) - 1)
    pool = POOLS[idx]
    n_tc = min(TC_PER_LEVEL[min(idx, len(TC_PER_LEVEL) - 1)], n)
    chosen = rng.sample([q for q in pool if q.tc], n_tc) + rng.sample([q for q in pool if not q.tc], n - n_tc)
    rng.shuffle(chosen)
    return [shuffled(q, rng) for q in chosen]
