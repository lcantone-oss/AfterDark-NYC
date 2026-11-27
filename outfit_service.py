"""
AfterDark NYC — Personalized Outfit Recommendations Service (Phase 6C)
Generates editorial nightlife outfit inspiration grounded in venue category,
vibe, verified dress/atmosphere metadata, and user-selected styling preference.
"""

VALID_STYLING_PREFERENCES = ("gender_neutral", "masculine", "feminine")

OUTFIT_PROFILES = {
    "Nightclub / Dance Club": {
        "gender_neutral": {
            "top": ("The top", "Relaxed, breathable statement shirt or mesh layer"),
            "bottoms": ("The bottoms", "Wide-leg tailored trousers or dark relaxed denim"),
            "footwear": ("The shoes", "Cushioned chunky sneakers or low-profile boots for dancing"),
        },
        "masculine": {
            "top": ("The top", "Open-collar textured camp shirt or fitted dark tee"),
            "bottoms": ("The bottoms", "Straight-leg dark trousers or clean black denim"),
            "footwear": ("The shoes", "Cushioned leather sneakers or sleek lug-sole boots"),
        },
        "feminine": {
            "top": ("The top", "Draped halter, sleek bodysuit, or sheer cropped layer"),
            "bottoms": ("The bottoms", "Tailored wide-leg pants or structured mini skirt"),
            "footwear": ("The shoes", "Block-heel boots or cushioned platform sneakers for dancing"),
        },
        "tags": ["Effortlessly cool", "Dark tones", "Expressive", "Dance-ready"],
        "tip": "Go for an expressive, breathable look. Prioritize cushioned shoes you can stand and dance in all night.",
    },
    "Cocktail Bar / Lounge": {
        "gender_neutral": {
            "top": ("The top", "Sharp button-down, fine-knit polo, or structured blazer"),
            "bottoms": ("The bottoms", "Pressed pleated trousers or tailored dark chinos"),
            "footwear": ("The shoes", "Polished loafers or minimalist leather boots"),
        },
        "masculine": {
            "top": ("The top", "Tailored overshirt or crisp button-up over a clean tee"),
            "bottoms": ("The bottoms", "Slim or relaxed tailored wool-blend trousers"),
            "footwear": ("The shoes", "Suede loafers, Chelsea boots, or clean dress sneakers"),
        },
        "feminine": {
            "top": ("The top", "Silk camisole, wrap top, or tailored cropped jacket"),
            "bottoms": ("The bottoms", "High-waisted tailored trousers or sleek midi skirt"),
            "footwear": ("The shoes", "Pointed mules, kitten heels, or sleek ankle boots"),
        },
        "tags": ["Elevated", "Polished", "Moody palette", "Lounge-ready"],
        "tip": "Lean into clean tailoring and rich textures that match an intimate cocktail setting.",
    },
    "Casual Bar / Pub": {
        "gender_neutral": {
            "top": ("The top", "Relaxed flannel, vintage tee, or lightweight jacket"),
            "bottoms": ("The bottoms", "Everyday straight-leg jeans or comfortable chinos"),
            "footwear": ("The shoes", "Broken-in sneakers or durable everyday boots"),
        },
        "masculine": {
            "top": ("The top", "Heavyweight tee with an open overshirt or denim jacket"),
            "bottoms": ("The bottoms", "Classic dark or mid-wash jeans"),
            "footwear": ("The shoes", "Retro court sneakers or casual suede boots"),
        },
        "feminine": {
            "top": ("The top", "Ribbed knit tank or relaxed cropped cardigan"),
            "bottoms": ("The bottoms", "Straight-leg vintage denim or casual cargo pants"),
            "footwear": ("The shoes", "Classic low-top sneakers or comfortable flat boots"),
        },
        "tags": ["Laid-back", "Effortless", "Walk-friendly", "Casual"],
        "tip": "Keep it comfortable and unpretentious—ideal for bar-hopping and walking between neighborhood spots.",
    },
    "Live Music Venue": {
        "gender_neutral": {
            "top": ("The top", "Breathable graphic tee or lightweight leather/denim layer"),
            "bottoms": ("The bottoms", "Flexible dark jeans or relaxed utility trousers"),
            "footwear": ("The shoes", "Supportive sneakers or combat boots for standing"),
        },
        "masculine": {
            "top": ("The top", "Band or minimalist tee layered under a light work jacket"),
            "bottoms": ("The bottoms", "Comfortable straight-fit denim"),
            "footwear": ("The shoes", "Lace-up boots or cushioned everyday sneakers"),
        },
        "feminine": {
            "top": ("The top", "Edgy fitted top with an easy-to-carry moto or denim jacket"),
            "bottoms": ("The bottoms", "High-rise jeans or faux-leather pants"),
            "footwear": ("The shoes", "Flat ankle boots or supportive platform sneakers"),
        },
        "tags": ["Stage-ready", "Breathable", "Standing comfort", "Edgy"],
        "tip": "Expect warm crowds and standing room—wear breathable layers and supportive closed-toe shoes.",
    },
    "Rooftop Bar": {
        "gender_neutral": {
            "top": ("The top", "Crisp linen or silk-blend shirt with an evening layer"),
            "bottoms": ("The bottoms", "Tailored light-weight trousers or crisp dark denim"),
            "footwear": ("The shoes", "Smart loafers or clean minimal sneakers"),
        },
        "masculine": {
            "top": ("The top", "Lightweight knit polo or linen button-down with light blazer"),
            "bottoms": ("The bottoms", "Tailored chinos or sharp dark trousers"),
            "footwear": ("The shoes", "Suede loafers or minimalist leather sneakers"),
        },
        "feminine": {
            "top": ("The top", "Statement top with a tailored blazer or wrap for breezes"),
            "bottoms": ("The bottoms", "Flowy wide-leg trousers or elevated midi skirt"),
            "footwear": ("The shoes", "Strappy block heels or polished flat sandals/mules"),
        },
        "tags": ["Skyline-ready", "Layered", "Breeze-proof", "Smart casual"],
        "tip": "Rooftops get breezy after sunset—bring a light structured layer that elevates the look.",
    },
    "Entertainment / Activity": {
        "gender_neutral": {
            "top": ("The top", "Easy-moving knit polo, relaxed tee, or bomber jacket"),
            "bottoms": ("The bottoms", "Stretch chinos or relaxed-fit denim"),
            "footwear": ("The shoes", "Grip-friendly sneakers or comfortable low boots"),
        },
        "masculine": {
            "top": ("The top", "Casual short-sleeve button-down or clean crewneck"),
            "bottoms": ("The bottoms", "Comfortable stretch jeans or utility pants"),
            "footwear": ("The shoes", "Supportive athletic-inspired or court sneakers"),
        },
        "feminine": {
            "top": ("The top", "Playful fitted top or lightweight zip layer"),
            "bottoms": ("The bottoms", "High-waisted jeans or comfortable wide-leg pants"),
            "footwear": ("The shoes", "Sneakers or low-heel boots built for moving around"),
        },
        "tags": ["Active-friendly", "Comfortable", "Playful", "Walk-ready"],
        "tip": "Choose pieces that let you move freely and stay comfortable on your feet all evening.",
    },
}


def generate_outfit(venue_row, primary_vibe="dance_party", optional_prefs=None, styling_preference="gender_neutral"):
    """Generates personalized outfit inspiration without fabricating official dress codes."""
    pref = styling_preference if styling_preference in VALID_STYLING_PREFERENCES else "gender_neutral"
    category = str(venue_row.get("primary_category", "Casual Bar / Pub")).strip()
    profile = OUTFIT_PROFILES.get(category, OUTFIT_PROFILES["Casual Bar / Pub"])

    opt_set = set(optional_prefs or [])
    vibes_raw = str(venue_row.get("vibe_tags", "")).lower()

    # Check verified dress/atmosphere metadata
    has_dressy_signal = ("dressy" in opt_set) or ("dressy" in vibes_raw) or ("upscale" in vibes_raw) or (primary_vibe == "dress_up")
    if "dressy" in vibes_raw or "upscale" in vibes_raw:
        dress_note = "Verified venue profile notes a dressy or upscale atmosphere."
    elif "casual" in vibes_raw:
        dress_note = "Verified venue profile notes a casual atmosphere."
    else:
        dress_note = "Suggested outfit inspiration, not an official venue dress code."

    tags = list(profile["tags"])
    if has_dressy_signal and "Elevated" not in tags:
        tags = ["Elevated"] + tags[:3]

    sel = profile[pref]
    cards = [
        {"slot": "top", "title": sel["top"][0], "description": sel["top"][1], "icon": "outfit_top", "image_url": None},
        {"slot": "bottoms", "title": sel["bottoms"][0], "description": sel["bottoms"][1], "icon": "outfit_bottoms", "image_url": None},
        {"slot": "footwear", "title": sel["footwear"][0], "description": sel["footwear"][1], "icon": "outfit_shoes", "image_url": None},
    ]

    return {
        "styling_preference": pref,
        "neighborhood": str(venue_row.get("neighborhood", "NYC")),
        "cards": cards,
        "tags": tags,
        "tip": profile["tip"],
        "dress_note": dress_note,
    }
