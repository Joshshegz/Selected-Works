SAMPLE_EXPERIENCE = {
    "workshops": {
        "title": "Workshop Assistant",
        "organization": "Eastside Neighborhood Center",
        "dates": "Sep 2023 to Present",
        "kind": "Volunteer",
        "text": "Set up seating, registration tables and handouts for monthly digital literacy workshops with 18 to 25 attendees.",
    },
    "newsletter": {
        "title": "Community Newsletter Writer",
        "organization": "Riverbend Residents Association",
        "dates": "Jan 2023 to Aug 2023",
        "kind": "Volunteer",
        "text": "Drafted and proofread a monthly newsletter covering local events, park updates and volunteer signups.",
    },
    "inventory": {
        "title": "Tool Library Inventory Project",
        "organization": "Portland Share Shed",
        "dates": "May 2022 to Nov 2022",
        "kind": "Project",
        "text": "Coordinated four volunteers to label 320 lending items and update the borrowing records.",
    },
}

ROLE_MATCHES = [
    {
        "key": "workshop",
        "title": "Workshop Coordinator",
        "short_title": "Workshops",
        "summary": "Workshop assistant with experience preparing sessions for adult learners and coordinating small volunteer teams.",
        "skills": ["Workshop setup", "Attendee registration", "Volunteer coordination"],
        "matches": [
            ("workshops", "Prepare workshop spaces and materials.", "Prepared registration tables, room layouts and handouts for monthly workshops serving 18 to 25 adults."),
            ("inventory", "Coordinate volunteers and track supplies.", "Coordinated four volunteers to label 320 lending items and update borrowing records."),
        ],
    },
    {
        "key": "communications",
        "title": "Communications Assistant",
        "short_title": "Newsletter",
        "summary": "Community newsletter writer with experience proofreading event announcements and preparing materials for local workshops.",
        "skills": ["Newsletter writing", "Proofreading", "Community outreach"],
        "matches": [
            ("newsletter", "Write and edit community announcements.", "Wrote and proofread monthly newsletters covering local events, park updates and requests for volunteers."),
            ("workshops", "Prepare materials for community programs.", "Prepared handouts for monthly digital literacy workshops with 18 to 25 attendees."),
        ],
    },
]

HOME_SAMPLE = {
    "sample_experience": SAMPLE_EXPERIENCE,
    "sample_roles": [
        {
            **role,
            "bullets": [
                {**SAMPLE_EXPERIENCE[source], "source": source, "requirement": requirement, "text": text}
                for source, requirement, text in role["matches"]
            ],
        }
        for role in ROLE_MATCHES
    ],
    "initial_sample_sources": [source for source, _, _ in ROLE_MATCHES[0]["matches"]],
}
