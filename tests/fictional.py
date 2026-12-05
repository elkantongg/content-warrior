"""FICTIONAL test brands. Not real clients; any resemblance to real businesses is unintended."""

HALDEN = {
    "name": "Halden Ceramics (fictional)",
    "description": "FICTIONAL test brand. A small-batch stoneware studio on a northern coast.",
    "story": "Founded by two potters who left product design to work with local clay. Every piece is "
             "thrown, trimmed and glazed in one studio, and each glaze is named after a stretch of shoreline.",
    "mission": "Make everyday tableware that lasts a lifetime and shows the hand that made it.",
    "values": ["Made slowly, used daily", "Honest materials", "Repair before replace"],
    "audience": "Home cooks aged 28–50 who buy fewer, better things and care how objects are made.",
    "positioning": "Studio-made stoneware at accessible prices: more personal than homeware chains, "
                   "less precious than gallery ceramics.",
    "palette": [
        {"name": "Kiln Black", "hex": "#1E1D1B", "role": "primary text"},
        {"name": "Salt Glaze", "hex": "#E9E4DA", "role": "background"},
        {"name": "Iron Oxide", "hex": "#8A3B22", "role": "accent"},
        {"name": "Tidewater", "hex": "#4F6B6A", "role": "secondary"},
        {"name": "Raw Clay", "hex": "#B8946C", "role": "support"},
    ],
    "typography": [
        {"role": "Headline", "family": "Iowan Old Style", "notes": "Sentence case, generous leading."},
        {"role": "Body", "family": "Helvetica Neue", "notes": "Regular weight only."},
    ],
    "tone_of_voice": "Calm, plain and specific. Talks about process and use, never luxury. No exclamation marks.",
    "creative_preferences": "Natural daylight, hands in frame, real kitchens. Slow pacing. Avoid flat-lay clichés "
                            "and stock lifestyle models.",
    "content_pillars": [
        {"title": "Inside the studio", "description": "Throwing, trimming, glazing and firing, shown honestly."},
        {"title": "Objects in use", "description": "Pieces in real kitchens and tables, months after purchase."},
        {"title": "Care and repair", "description": "How to look after stoneware; the repair service."},
    ],
}

NORTHBOUND = {
    "name": "Northbound Cycle Co. (fictional)",
    "description": "FICTIONAL test brand. Repairs and builds touring bicycles in a city workshop.",
    "story": "Started as a weekend repair stand under a railway arch; now a workshop building steel touring frames.",
    "mission": "Keep people riding further, for longer, on bikes they can fix themselves.",
    "values": ["Durability over novelty", "Teach, don't upsell"],
    "audience": "Commuters and weekend tourers, 25–60, who ride all year.",
    "positioning": "The independent workshop for riders who want reliability and straight advice.",
    "palette": [
        {"name": "Signal Orange", "hex": "#E2582B", "role": "accent"},
        {"name": "Asphalt", "hex": "#2B2E33", "role": "primary"},
        {"name": "Chalk", "hex": "#F2F0EB", "role": "background"},
    ],
    "typography": [{"role": "Headline", "family": "Futura", "notes": "Uppercase for short labels only."}],
    "tone_of_voice": "Direct, practical and good-humoured. Short sentences.",
    "creative_preferences": "Real rides in bad weather, workshop close-ups, maps.",
    "content_pillars": [{"title": "Workshop", "description": "Builds and repairs."},
                        {"title": "Routes", "description": "Rides from the shop door."}],
}

HALDEN_PROJECTS = [
    {"name": "Spring glaze launch", "summary": "Launch of three new coastal glazes.", "status": "active",
     "creative_direction": "Lead with the glaze tests and the shoreline that names each colour."},
    {"name": "Repair service explainer", "summary": "Short video explaining the repair service.", "status": "draft",
     "creative_direction": "Step-by-step, one repaired bowl from crack to table."},
]
NORTHBOUND_PROJECTS = [
    {"name": "Winter commuting series", "summary": "Three reels on riding through winter.", "status": "active",
     "creative_direction": "Rain, lights, mudguards. Early-morning blue hour."},
    {"name": "Frame build film", "summary": "One frame from tubes to first ride.", "status": "on_hold",
     "creative_direction": "Quiet, close, no music until the first ride."},
]

HALDEN_BRIEF = {
    "objective": "Announce three new glazes and drive pre-orders for the spring batch.",
    "audience": "Existing customers and newsletter subscribers first; then followers who have saved past posts.",
    "key_message": "Three new glazes, each named after a stretch of our coast. Small batch, made by hand.",
    "deliverables": "One 30 s 16:9 film for the website; three 9:16 reels (one per glaze); six stills.",
    "constraints": "No price claims in video. Studio is only available on weekdays.",
    "timeline": "Shoot week of 8 March; publish 22 March.",
    "notes": "Founder to shoot glaze tests in natural light. Use real customer kitchens if permission is given.",
}
