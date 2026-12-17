"""Generate the synthetic 'experiences' demo data.

Writes three files to the repository root:
  sample_experiences.csv         reviews (positive and negative) for 25 invented merchants
  sample_experiences_labels.csv  the issue type each negative review was written for
  merchants.csv                  merchant, category, activity, city and monthly bookings

All merchants and reviews are invented. A few patterns are planted on purpose so the
demo has something to find:
  - Blue Reef Dive Center: meeting point / pickup complaints rise from September.
  - Canyon Rush Adventures: safety concerns appear in October and November.
  - Water activities in Okinawa and Taipei: weather cancellations spike in September (typhoon season).
  - Sakura Kimono Rental: language problems throughout.
  - Kyoto Home Cooking Class: 'not as described' complaints rise in November.

Run:  python tools/make_experience_data.py
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
rng = random.Random(7)

MONTHS = ["2026-06", "2026-07", "2026-08", "2026-09", "2026-10", "2026-11"]

# merchant, category, activity, city, monthly bookings
MERCHANTS = [
    ("Blue Reef Dive Center", "Water activities", "Scuba diving", "Okinawa", 320),
    ("Kerama Snorkel Tours", "Water activities", "Snorkeling", "Okinawa", 450),
    ("Okinawa Whale Watch", "Water activities", "Whale watching", "Okinawa", 380),
    ("Keelung Coast Kayak", "Water activities", "Kayaking", "Taipei", 210),
    ("Bali Surf Academy", "Water activities", "Surfing", "Bali", 400),
    ("Nusa Penida Boat Charter", "Water activities", "Boat charters", "Bali", 260),
    ("Canyon Rush Adventures", "Outdoor & sports", "Canyoning", "Cebu", 180),
    ("Cebu Zipline Park", "Outdoor & sports", "Ziplining", "Cebu", 350),
    ("Phuket ATV Trails", "Outdoor & sports", "ATV", "Phuket", 300),
    ("Phuket Muay Thai Camp", "Outdoor & sports", "Muay Thai experience", "Phuket", 220),
    ("Hokkaido Snow School", "Outdoor & sports", "Skiing & snowboarding", "Sapporo", 150),
    ("Yangmingshan Hiking Co.", "Tours", "Hiking", "Taipei", 240),
    ("Seoul Night Food Tour", "Tours", "Food tours", "Seoul", 500),
    ("Kyoto Day Trip Express", "Tours", "Day trips", "Kyoto", 620),
    ("Bangkok Hop-On Bus", "Tours", "Hop on hop off", "Bangkok", 700),
    ("Han River Cruise", "Cruises", "Sightseeing cruises", "Seoul", 550),
    ("Chao Phraya Dinner Cruise", "Cruises", "Sightseeing cruises", "Bangkok", 480),
    ("Kyoto Home Cooking Class", "Cultural experiences", "Cooking classes", "Kyoto", 200),
    ("Sakura Kimono Rental", "Cultural experiences", "Kimono experience", "Kyoto", 650),
    ("Uji Tea Ceremony House", "Cultural experiences", "Tea ceremony", "Kyoto", 180),
    ("Seoul Hanbok Studio", "Cultural experiences", "Hanbok experience", "Seoul", 420),
    ("Taipei Pottery Workshop", "Cultural experiences", "Workshops", "Taipei", 160),
    ("Beitou Hot Spring Spa", "Massages", "Onsens", "Taipei", 380),
    ("Bangkok Thai Massage House", "Massages", "Spas", "Bangkok", 520),
    ("Ubud Wellness Spa", "Massages", "Spas", "Bali", 340),
]

# Negative review templates by issue type. {a} = activity name.
NEG = {
    "Meeting point & pickup": [
        "We could not find the meeting point and nobody answered the phone.",
        "Hotel pickup was 45 minutes late and we lost half of the {a} time.",
        "The driver never showed up for the pickup. Had to take a taxi.",
        "Meeting point on the voucher was wrong, we walked around for 30 minutes.",
        "Pick up was late and the driver went to the wrong hotel first.",
        "No sign at the meeting point, the location pin on the map was off.",
    ],
    "Weather & cancellation": [
        "Cancelled because of the weather only one hour before. No alternative offered.",
        "They went out in heavy rain and strong wind, the {a} was miserable.",
        "Typhoon warning and they still did not cancel until we arrived.",
        "Trip was canceled due to waves and rescheduling was a nightmare.",
        "Choppy sea, half the group was sick, should have been rescheduled.",
    ],
    "Guide & instructor": [
        "The guide was on his phone the whole time and explained nothing.",
        "Instructor seemed bored and rushed us through the {a}.",
        "Our host barely spoke to us and left early.",
        "The guide was rude when we asked questions.",
        "Teacher was impatient with beginners.",
    ],
    "Safety concern": [
        "Felt unsafe. There was no safety briefing before the {a}.",
        "The life jacket was torn and the staff said it was fine. Dangerous.",
        "My friend got injured and there was no first aid kit.",
        "Harness looked old and worn, I do not think this is safe.",
        "Equipment broken and they still let people go. Serious safety issue.",
    ],
    "Time slot & capacity": [
        "Overbooked. Our slot had twice as many people as advertised.",
        "Group size was huge, could not hear or see anything.",
        "They moved our time slot without telling us.",
        "Fully booked on arrival even though we had a reservation for that slot.",
        "Too many people in one session, felt like a factory.",
    ],
    "Booking & redemption": [
        "Our names were not on the list even with the confirmation email.",
        "The QR code would not scan and staff could not find the booking.",
        "Voucher was rejected at the counter. Still waiting for a refund.",
        "Booking confirmation never arrived, had to call three times.",
        "Could not redeem the voucher, they said the booking was cancelled.",
    ],
    "Language": [
        "Staff spoke only Japanese, we could not understand the instructions.",
        "Advertised an English guide but everything was in the local language.",
        "No English at all, the translation card was useless.",
        "Language barrier was a big problem, nobody could explain the rules.",
    ],
    "Not as described": [
        "Not as described. The photos show a much nicer place.",
        "The {a} was only 30 minutes, not the 2 hours advertised.",
        "Misleading description, half of the stops were skipped.",
        "Much shorter than the description said and the menu was different.",
        "Nothing like the pictures on the listing.",
    ],
    "Price & value": [
        "Way too expensive for what you get.",
        "Hidden fee at the counter for equipment. Not worth it.",
        "Overpriced, you can find the same {a} for half the price.",
        "Extra charge for photos that were included in the listing price.",
    ],
}

# Harder reviews: no obvious keywords, or more than one problem in one review.
# About a quarter of negative reviews use these, so the keyword rules are not perfect.
HARD = {
    "Meeting point & pickup": [
        "Waited in the hotel lobby for ages and nobody came for us.",
        "The guide was lovely but the pickup was 40 minutes late.",
        "Spent the first hour of our holiday walking up and down the harbour looking for the boat.",
    ],
    "Weather & cancellation": [
        "Sea was rough all morning and they took us out anyway, most of us threw up.",
        "Got a message at 6am that the trip was off. That was the only day we had.",
    ],
    "Guide & instructor": [
        "He just pointed at things and walked off, we learned nothing.",
        "The person in charge was smoking and shouting at the group.",
    ],
    "Safety concern": [
        "The boat went way too fast near the rocks and my kid was terrified.",
        "Nobody checked if we could swim before throwing us in deep water.",
        "No helmets were given out for the jump, I was shocked.",
    ],
    "Time slot & capacity": [
        "There were forty of us crammed into a room meant for ten.",
        "They squeezed two groups together so we waited around for an hour.",
    ],
    "Booking & redemption": [
        "Showed my phone at the desk and they said they had no record of us.",
        "Typhoon came, they cancelled, and the refund still has not arrived after three weeks.",
    ],
    "Language": [
        "Nobody could explain anything to us, it was all gestures.",
        "We were the only foreigners and got left out of every explanation.",
    ],
    "Not as described": [
        "The beautiful beach from the ad turned out to be a muddy car park.",
        "Paid for a private class and ended up in a group of twelve.",
    ],
    "Price & value": [
        "For that money I expected at least a drink. Felt like a tourist trap.",
        "They charged us again at the door for the equipment.",
    ],
}

POS = [
    "Great {a}, the team was friendly and well organized.",
    "Loved it! Would book the {a} again.",
    "Smooth from start to finish, highly recommend.",
    "Good value and lots of fun.",
    "Excellent experience, everything as described.",
    "Fun afternoon, the staff were helpful.",
]

# Context added around each review so that reviews read differently from one another.
# These lines are chosen with their own random generator (text_rng), so the counts,
# issue types and planted patterns stay exactly as before. None of them contains a
# keyword the classifier uses (checked by check_context() below).
OPENERS_NEG = [
    "", "", "", "Chose this for our anniversary.", "Came here with two kids.",
    "Went with a group of friends.", "Our last day in {city}.", "First time trying {a}.",
    "Picked this one after a friend recommended it.", "Travelled all the way to {city} for this.",
    "Came on a {day} morning.", "Did this on a {day} afternoon.", "We were a family of {n}.",
    "My parents were visiting {city}.", "Second time with this company.",
]
CLOSERS_NEG = [
    "", "", "Really disappointing.", "Would not do it again.", "Ruined our day.",
    "Hope they fix this.", "Such a shame because the scenery was nice.", "Two stars for effort.",
    "Expected much better.", "Left very frustrated.", "We gave up and went back to the hotel early.",
    "Please sort this out.", "Not the experience we hoped for in {city}.",
]
OPENERS_POS = [
    "", "", "Chose this for our anniversary.", "Came here with two kids.", "Went with a group of friends.",
    "Our last day in {city}.", "First time trying {a}.", "Came on a {day} morning.",
]
CLOSERS_POS = [
    "", "", "Highlight of our trip to {city}.", "Already telling friends about it.",
    "Thank you to the whole team.", "Would come back next year.", "Worth every minute.",
]
DAYS = ["Monday", "Tuesday", "Wednesday", "Thursday", "Friday", "Saturday", "Sunday"]


def decorate(core: str, activity: str, city: str, rng_t: random.Random, positive: bool = False) -> str:
    """Add an opener and a closer, and vary the numbers in the core sentence."""
    import re
    core = re.sub(r"\b(30|40|45)\b", lambda m: str(int(m.group(1)) + rng_t.choice([-15, -10, -5, 0, 5, 10, 15])), core)
    fill = {"a": activity.lower(), "city": city, "day": rng_t.choice(DAYS), "n": rng_t.choice([3, 4, 5, 6])}
    opener = rng_t.choice(OPENERS_POS if positive else OPENERS_NEG).format(**fill)
    closer = rng_t.choice(CLOSERS_POS if positive else CLOSERS_NEG).format(**fill)
    return " ".join(x for x in (opener, core.format(**fill), closer) if x)


def check_context() -> None:
    """Make sure no added line would change how a review is classified."""
    import sys
    sys.path.insert(0, str(ROOT))
    import triage
    for line in OPENERS_NEG + CLOSERS_NEG + OPENERS_POS + CLOSERS_POS:
        text = line.format(a="kayaking", city="Kyoto", day="Monday", n=4)
        for tax in triage.TAXONOMIES.values():
            assert triage.classify_rule(text, tax)[0] == "Other", (line, triage.classify_rule(text, tax))


# Baseline mix of negative issue types by category (weights).
BASE_MIX = {
    "Water activities": {"Meeting point & pickup": 3, "Weather & cancellation": 3, "Guide & instructor": 2,
                         "Safety concern": 0.3, "Time slot & capacity": 2, "Booking & redemption": 2,
                         "Language": 1, "Not as described": 1, "Price & value": 2},
    "Outdoor & sports": {"Meeting point & pickup": 2, "Weather & cancellation": 1, "Guide & instructor": 3,
                         "Safety concern": 0.3, "Time slot & capacity": 2, "Booking & redemption": 2,
                         "Language": 1, "Not as described": 1, "Price & value": 2},
    "Tours": {"Meeting point & pickup": 4, "Weather & cancellation": 1, "Guide & instructor": 3,
              "Safety concern": 0, "Time slot & capacity": 2, "Booking & redemption": 2,
              "Language": 1, "Not as described": 2, "Price & value": 2},
    "Cruises": {"Meeting point & pickup": 2, "Weather & cancellation": 2, "Guide & instructor": 1,
                "Safety concern": 0, "Time slot & capacity": 3, "Booking & redemption": 2,
                "Language": 1, "Not as described": 2, "Price & value": 3},
    "Cultural experiences": {"Meeting point & pickup": 1, "Weather & cancellation": 0.3, "Guide & instructor": 2,
                             "Safety concern": 0, "Time slot & capacity": 3, "Booking & redemption": 3,
                             "Language": 2, "Not as described": 2, "Price & value": 3},
    "Massages": {"Meeting point & pickup": 1, "Weather & cancellation": 0, "Guide & instructor": 2,
                 "Safety concern": 0, "Time slot & capacity": 3, "Booking & redemption": 3,
                 "Language": 1, "Not as described": 2, "Price & value": 3},
}


def planted(merchant: str, category: str, city: str, month: str) -> list[tuple[str, int]]:
    """Extra (issue type, count) for the planted patterns."""
    i = MONTHS.index(month)
    out = []
    if merchant == "Blue Reef Dive Center" and i >= 3:
        out.append(("Meeting point & pickup", [0, 0, 0, 4, 6, 9][i]))
    if merchant == "Canyon Rush Adventures" and i >= 4:
        out.append(("Safety concern", [0, 0, 0, 0, 2, 3][i]))
    if category == "Water activities" and city in ("Okinawa", "Taipei") and month == "2026-09":
        out.append(("Weather & cancellation", 5))
    if merchant == "Sakura Kimono Rental":
        out.append(("Language", 2))
    if merchant == "Kyoto Home Cooking Class" and month == "2026-11":
        out.append(("Not as described", 4))
    return out


def main() -> None:
    check_context()
    rng_t = random.Random(11)
    reviews, labels, n = [], [], 0
    for merchant, category, activity, city, bookings in MERCHANTS:
        mix = BASE_MIX[category]
        types, weights = zip(*[(k, v) for k, v in mix.items() if v > 0])
        for month in MONTHS:
            # About 1 review per 25 bookings; about 12% of reviews are negative at baseline.
            n_reviews = max(3, int(bookings / 25 * rng.uniform(0.8, 1.2)))
            n_neg = sum(rng.random() < 0.12 for _ in range(n_reviews))
            negs = [rng.choices(types, weights)[0] for _ in range(n_neg)]
            for issue, count in planted(merchant, category, city, month):
                negs += [issue] * count
            for _ in range(n_reviews - n_neg):
                n += 1
                reviews.append({"Review_ID": f"E{n:04d}", "Rating": rng.choice([4, 5, 5]),
                                "Date": f"{month}-{rng.randint(1, 28):02d}", "Merchant": merchant,
                                "Category": category, "Activity": activity, "City": city,
                                "Review_Text": decorate(rng.choice(POS), activity, city, rng_t, positive=True)})
            for issue in negs:
                n += 1
                reviews.append({"Review_ID": f"E{n:04d}", "Rating": rng.choice([1, 1, 2]),
                                "Date": f"{month}-{rng.randint(1, 28):02d}", "Merchant": merchant,
                                "Category": category, "Activity": activity, "City": city,
                                "Review_Text": decorate(rng.choice(HARD[issue] if rng.random() < 0.25 else NEG[issue]),
                                                       activity, city, rng_t)})
                labels.append({"id": f"E{n:04d}", "label": issue})

    def write(name, rows):
        with open(ROOT / name, "w", newline="", encoding="utf-8") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)

    write("sample_experiences.csv", reviews)
    write("sample_experiences_labels.csv", labels)
    write("merchants.csv", [{"Merchant": m, "Category": c, "Activity": a, "City": ci, "Monthly_Bookings": b}
                            for m, c, a, ci, b in MERCHANTS])
    print(f"{len(reviews)} reviews, {len(labels)} negative, {len(MERCHANTS)} merchants")


if __name__ == "__main__":
    main()
