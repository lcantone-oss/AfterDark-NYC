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



_base_outfit = generate_outfit
LOOKS = {'Nightclub / Dance Club': {'masculine': [('After Hours', 'camp-shirt', 'dark-trousers', 'lug-boots'), ('Industrial Edit', 'mesh', 'dark-jeans', 'black-sneakers'), ('Blackout', 'tee', 'leather-pants', 'combat'), ('Warehouse Classic', 'graphic-tee', 'cargo', 'high-tops')], 'feminine': [('Velvet Hour', 'corset', 'leather-pants', 'heeled-ankle-boots'), ('After Midnight', 'halter', 'mini-skirt', 'heeled-ankle-boots'), ('Dark Romance', 'sheer', 'tailored', 'kitten-heels'), ('Dance Floor', 'tank', 'cargo', 'black-sneakers')], 'gender_neutral': [('Underground Uniform', 'mesh', 'trousers', 'black-sneakers'), ('Utility Mode', 'tee', 'cargo', 'combat'), ('Night Shift', 'moto', 'dark-jeans', 'lug-boots'), ('Dark Lines', 'camp-shirt', 'leather-pants', 'black-sneakers')]}, 'Cocktail Bar / Lounge': {'masculine': [('Midnight Tailoring', 'white-shirt', 'tailored', 'loafers'), ('Espresso Hour', 'blazer', 'gray-trousers', 'loafers'), ('Quiet Luxury', 'polo', 'dark-trousers', 'loafers'), ('Modern Classic', 'camp-shirt', 'gray-trousers', 'chelsea')], 'feminine': [('Wine Hour', 'camisole', 'tailored', 'kitten-heels'), ('Satin Society', 'corset', 'satin-midi-skirt', 'strappy-heels'), ('Evening Muse', 'off-shoulder', 'gray-trousers', 'kitten-heels'), ('Soft Drama', 'sheer', 'mini-skirt', 'heeled-ankle-boots')], 'gender_neutral': [('Gallery Opening', 'polo', 'trousers', 'loafers'), ('Clean Lines', 'white-shirt', 'gray-trousers', 'chelsea'), ('Espresso Edit', 'blazer', 'dark-jeans', 'loafers'), ('Monochrome', 'mesh', 'tailored', 'chelsea')]}, 'Casual Bar / Pub': {'masculine': [('Downtown Casual', 'tee', 'dark-jeans', 'white-sneakers'), ('Weekend Denim', 'denim-jacket', 'dark-jeans', 'high-tops'), ('Neighborhood Classic', 'flannel', 'light-jeans', 'white-sneakers'), ('Coffee Run', 'polo', 'light-jeans', 'loafers')], 'feminine': [('Sunday Social', 'cardigan', 'light-jeans', 'white-sneakers'), ('Easy Chic', 'tank', 'dark-jeans', 'white-sneakers'), ('Downtown Muse', 'off-shoulder', 'light-jeans', 'heeled-ankle-boots'), ('Street Style', 'corset', 'cargo', 'high-tops')], 'gender_neutral': [('Local Favorite', 'flannel', 'dark-jeans', 'high-tops'), ('Offbeat', 'graphic-tee', 'cargo', 'combat'), ('Soft Utility', 'cardigan', 'cargo', 'white-sneakers'), ('Denim Days', 'denim-jacket', 'dark-trousers', 'white-sneakers')]}, 'Live Music Venue': {'masculine': [('Backstage Edit', 'graphic-tee', 'dark-jeans', 'combat'), ('Indie Night', 'denim-jacket', 'dark-jeans', 'high-tops'), ('Rock Revival', 'moto', 'gray-trousers', 'chelsea'), ('Soundcheck', 'flannel', 'cargo', 'black-sneakers')], 'feminine': [('Front Row', 'corset', 'leather-pants', 'combat'), ('Indie Darling', 'tank', 'mini-skirt', 'combat'), ('Encore', 'off-shoulder', 'dark-jeans', 'heeled-ankle-boots'), ('Rebel Romance', 'moto', 'satin-midi-skirt', 'combat')], 'gender_neutral': [('Amplified', 'graphic-tee', 'cargo', 'high-tops'), ('Vinyl Club', 'moto', 'dark-jeans', 'combat'), ('Alternative', 'mesh', 'gray-trousers', 'black-sneakers'), ('Festival Edit', 'flannel', 'light-jeans', 'western')]}, 'Rooftop Bar': {'masculine': [('Skyline Social', 'polo', 'gray-trousers', 'loafers'), ('Golden Hour', 'linen', 'tailored', 'loafers'), ('Terrace Classic', 'white-shirt', 'dark-jeans', 'white-sneakers'), ('City Sunset', 'blazer', 'dark-trousers', 'loafers')], 'feminine': [('Skyline Muse', 'camisole', 'satin-midi-skirt', 'strappy-heels'), ('Sunset Society', 'off-shoulder', 'tailored', 'kitten-heels'), ('Terrace Romance', 'corset', 'gray-trousers', 'strappy-heels'), ('City Glow', 'linen', 'mini-skirt', 'kitten-heels')], 'gender_neutral': [('Open Air', 'linen', 'gray-trousers', 'loafers'), ('Sunset Knit', 'polo', 'dark-jeans', 'white-sneakers'), ('Terrace Tailoring', 'blazer', 'trousers', 'loafers'), ('Fresh Perspective', 'white-shirt', 'light-jeans', 'white-sneakers')]}, 'Entertainment / Activity': {'masculine': [('Off Duty', 'camp-shirt', 'dark-jeans', 'white-sneakers'), ('City Sport', 'zip-jacket', 'cargo', 'black-sneakers'), ('Arcade Classic', 'graphic-tee', 'light-jeans', 'high-tops'), ('Weekend Mode', 'tee', 'gray-trousers', 'white-sneakers')], 'feminine': [('Play Date', 'tank', 'light-jeans', 'white-sneakers'), ('Sporty Chic', 'zip-jacket', 'dark-jeans', 'white-sneakers'), ('Utility Chic', 'tank', 'cargo', 'high-tops'), ('Soft Focus', 'cardigan', 'dark-jeans', 'white-sneakers')], 'gender_neutral': [('Easy Motion', 'zip-jacket', 'cargo', 'white-sneakers'), ('Retro Social', 'polo', 'light-jeans', 'high-tops'), ('Street Arcade', 'graphic-tee', 'dark-jeans', 'black-sneakers'), ('Everyday Edit', 'tee', 'cargo', 'white-sneakers')]}}
LABELS = {'camp-shirt': 'Black textured camp shirt', 'mesh': 'Black mesh shirt', 'tee': 'Black crewneck tee', 'graphic-tee': 'Vintage graphic tee', 'corset': 'Structured black corset top', 'halter': 'Draped halter top', 'sheer': 'Sheer black button-down', 'tank': 'Fitted tank top', 'moto': 'Leather moto jacket', 'white-shirt': 'White button-down', 'blazer': 'Brown blazer', 'polo': 'Cream knit polo', 'camisole': 'Burgundy satin camisole', 'off-shoulder': 'Burgundy off-shoulder top', 'denim-jacket': 'Blue denim jacket', 'flannel': 'Plaid flannel', 'cardigan': 'Sage cardigan', 'linen': 'Ivory linen shirt', 'zip-jacket': 'Navy zip jacket', 'dark-trousers': 'Relaxed dark trousers', 'dark-jeans': 'Dark indigo jeans', 'leather-pants': 'Black leather pants', 'cargo': 'Olive cargo trousers', 'mini-skirt': 'Tailored mini skirt', 'tailored': 'Tailored black trousers', 'trousers': 'Pleated black trousers', 'gray-trousers': 'Gray tailored trousers', 'satin-midi-skirt': 'Black satin midi skirt', 'light-jeans': 'Light-wash jeans', 'lug-boots': 'Lug-sole boots', 'black-sneakers': 'Black leather sneakers', 'combat': 'Black lace-up combat boots', 'high-tops': 'Canvas high-tops', 'heeled-ankle-boots': 'Heeled ankle boots', 'kitten-heels': 'Slingback kitten heels', 'loafers': 'Brown loafers', 'chelsea': 'Chelsea boots', 'strappy-heels': 'Strappy block heels', 'white-sneakers': 'White sneakers', 'western': 'Western boots'}

def generate_outfit(venue_row, primary_vibe="dance_party", optional_prefs=None, styling_preference="gender_neutral", variation=0):
    result = _base_outfit(venue_row, primary_vibe, optional_prefs, styling_preference)
    category = str(venue_row.get("primary_category", "")).strip()
    options = LOOKS.get(category, LOOKS["Casual Bar / Pub"])[result["styling_preference"]]
    v = int(variation or 0) % len(options)
    name, *pieces = options[v]
    result.update(look_name=name, variation=v)
    for card, folder, piece in zip(result["cards"], ("tops", "bottoms", "shoes"), pieces):
        card.update(description=LABELS[piece], image_url=f"/assets/outfits/{folder}/{piece}.webp")
    result["dress_note"] = "Styling inspiration only, not an official venue dress code. Clothing imagery is AI-generated where shown."
    result["tags"] = [x for x in result["tags"] if x not in ("Dark tones", "Moody palette", "Breeze-proof")]
    if category == "Nightclub / Dance Club" and result["styling_preference"] == "feminine":
        result["tip"] = "Balance statement pieces with comfortable footwear. Choose supportive shoes if you plan to dance for hours."
    return result
