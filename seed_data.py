from datetime import date, timedelta
import random

from database import supabase


WATERLOGGING_TEMPLATES = [
    "Major burst pipeline causing waterlogging along the main road near Ward 14 market.",
    "Underground supply burst pipeline causing waterlogging in residential lanes of Ward 14.",
    "Severe burst pipeline causing waterlogging outside the community school in Ward 14.",
    "Continuous leak from a burst pipeline causing waterlogging near the Ward 14 bus stop.",
    "Main distribution burst pipeline causing waterlogging and traffic disruption in Ward 14.",
    "Morning supply pressure caused a burst pipeline causing waterlogging across Ward 14 Block B.",
    "Broken junction burst pipeline causing waterlogging inside Ward 14 housing colony.",
    "Old cast-iron burst pipeline causing waterlogging near the Ward 14 primary health center.",
    "Roadside burst pipeline causing waterlogging and stagnant puddles throughout Ward 14.",
    "Urgent repair needed for a burst pipeline causing waterlogging behind Ward 14 park.",
]

RANDOM_TEMPLATES = {
    "Water": [
        "Irregular morning water supply and low pressure for the past four days.",
        "Contaminated muddy tap water coming through household connections.",
        "Leaking overhead tank valve wasting clean drinking water every evening.",
    ],
    "Electricity": [
        "Frequent unscheduled power cuts lasting over three hours during peak afternoon.",
        "Sparking electric pole transformer creating a fire hazard near the crossing.",
        "Streetlights along the main avenue have been non-functional for a week.",
    ],
    "Roads": [
        "Deep potholes on the arterial road causing daily commuter accidents.",
        "Damaged speed breaker without reflective markings near the hospital gate.",
        "Unfinished road resurfacing leaving loose gravel across both lanes.",
    ],
    "Sanitation": [
        "Overflowing community garbage bins not cleared for five consecutive days.",
        "Blocked stormwater drain emitting foul odor near the vegetable market.",
        "Stray waste accumulation behind the commercial complex requiring cleanup.",
    ],
    "Public Health": [
        "Mosquito breeding in stagnant roadside puddles; fogging urgently needed.",
        "Shortage of essential fever testing kits at the local municipal dispensary.",
    ],
}

DISTRICTS_AND_LOCATIONS = [
    ("Indore", ["Vijay Nagar", "Palasia", "Rajwada", "Bhawarkua"]),
    ("Jabalpur", ["Napier Town", "Wright Town", "Civil Lines", "Gwarighat"]),
    ("Gwalior", ["Lashkar", "City Centre", "Morar", "Thatipur"]),
    ("Ujjain", ["Freeganj", "Nanakheda", "Madhav Nagar", "Rishi Nagar"]),
    ("Bhopal", ["Arera Colony", "MP Nagar", "Kolar Road", "TT Nagar"]),
]

STATUSES = ["Open", "In Progress", "Pending", "Resolved"]


def generate_mock_complaints(seed: int = 42) -> list[dict[str, str]]:
    """Generate 20 mock grievance complaints with 10 Bhopal Ward 14 Water cases."""
    rng = random.Random(seed)
    base_date = date(2026, 11, 30)
    complaints: list[dict[str, str]] = []

    for i in range(10):
        complaint_date = (base_date - timedelta(days=rng.randint(0, 14))).isoformat()
        complaints.append(
            {
                "complaint_id": "",
                "date": complaint_date,
                "district": "Bhopal",
                "department": "Water",
                "location": "Ward 14",
                "complaint_text": WATERLOGGING_TEMPLATES[i],
                "status": rng.choice(["Open", "In Progress", "Pending"]),
            }
        )

    departments = list(RANDOM_TEMPLATES.keys())
    for _ in range(10):
        district, locations = rng.choice(DISTRICTS_AND_LOCATIONS)
        department = rng.choice(departments)
        location = rng.choice(locations)
        complaint_text = rng.choice(RANDOM_TEMPLATES[department])
        complaint_date = (base_date - timedelta(days=rng.randint(0, 30))).isoformat()

        complaints.append(
            {
                "complaint_id": "",
                "date": complaint_date,
                "district": district,
                "department": department,
                "location": location,
                "complaint_text": complaint_text,
                "status": rng.choice(STATUSES),
            }
        )

    rng.shuffle(complaints)
    for idx, item in enumerate(complaints, start=1):
        item["complaint_id"] = f"CMP-2026-{idx:03d}"

    return complaints


def main() -> None:
    complaints = generate_mock_complaints()
    response = supabase.table("complaints").insert(complaints).execute()
    inserted_count = len(response.data) if response.data else len(complaints)
    print(f"Successfully inserted {inserted_count} complaints into Supabase.")


if __name__ == "__main__":
    main()
