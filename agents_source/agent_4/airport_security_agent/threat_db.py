"""Reference data the agent's tools consult: prohibited-item rules and escalation protocols.

These rules are a simplified, illustrative summary of common aviation-security
practice. Replace them with your authority's official list (TSA, ECAC, ICAO,
BCAS, etc.) before any real-world use.
"""

from __future__ import annotations

# Each entry: canonical name -> rule.
#   aliases      words that map to this entry
#   category     broad class
#   severity     NONE < LOW < MEDIUM < HIGH < CRITICAL
#   carry_on     what is allowed in the cabin
#   checked      what is allowed in the hold
#   action       what the screener should do on detection
PROHIBITED_ITEMS: dict[str, dict] = {
    "firearm": {
        "aliases": ["gun", "pistol", "revolver", "rifle", "handgun", "firearm", "shotgun"],
        "category": "Weapons",
        "severity": "CRITICAL",
        "carry_on": "Prohibited",
        "checked": "Only unloaded, in a locked hard case, declared to the airline",
        "action": "Do not touch. Isolate bag and passenger, call police / law enforcement immediately.",
    },
    "firearm_replica": {
        "aliases": ["replica gun", "toy gun", "imitation firearm", "airsoft", "bb gun", "cap gun"],
        "category": "Weapons",
        "severity": "HIGH",
        "carry_on": "Prohibited",
        "checked": "Allowed in most jurisdictions",
        "action": "Treat as real until physically verified. Supervisor review, then confiscate or redirect to hold.",
    },
    "ammunition": {
        "aliases": ["ammo", "bullet", "cartridge", "rounds", "shell casing"],
        "category": "Weapons",
        "severity": "HIGH",
        "carry_on": "Prohibited",
        "checked": "Small quantities, securely packed, declared",
        "action": "Supervisor review; notify law enforcement per local SOP.",
    },
    "explosive": {
        "aliases": ["explosive", "ied", "detonator", "blasting cap", "dynamite", "grenade", "c4",
                    "wires taped to", "pipe bomb", "fuse", "det cord"],
        "category": "Explosives",
        "severity": "CRITICAL",
        "carry_on": "Prohibited",
        "checked": "Prohibited",
        "action": "Do not touch or move. Evacuate the immediate area, call EOD / bomb squad and police.",
    },
    "fireworks": {
        "aliases": ["firework", "firecracker", "sparkler", "flare", "party popper"],
        "category": "Explosives",
        "severity": "HIGH",
        "carry_on": "Prohibited",
        "checked": "Prohibited",
        "action": "Confiscate; supervisor review.",
    },
    "knife": {
        "aliases": ["knife", "blade", "dagger", "machete", "box cutter", "boxcutter", "razor blade",
                    "switchblade", "pocket knife", "utility knife", "sword", "cleaver"],
        "category": "Sharp objects",
        "severity": "HIGH",
        "carry_on": "Prohibited (some jurisdictions allow blades under 6 cm; check local rules)",
        "checked": "Allowed if sheathed/wrapped",
        "action": "Bag search. Confiscate or offer to check in. Escalate if concealed or combined with other threats.",
    },
    "scissors": {
        "aliases": ["scissors", "shears"],
        "category": "Sharp objects",
        "severity": "LOW",
        "carry_on": "Allowed if blades under 6 cm from pivot",
        "checked": "Allowed",
        "action": "Measure blade length; confiscate if over the limit.",
    },
    "tools": {
        "aliases": ["hammer", "screwdriver", "wrench", "crowbar", "drill", "saw", "pliers", "spanner"],
        "category": "Tools / blunt objects",
        "severity": "MEDIUM",
        "carry_on": "Small tools under 7 cm usually allowed; hammers, crowbars, saws, drills prohibited",
        "checked": "Allowed",
        "action": "Bag search; confiscate or redirect to hold.",
    },
    "blunt_weapon": {
        "aliases": ["baseball bat", "bat", "club", "baton", "nunchaku", "knuckles", "brass knuckles",
                    "hockey stick", "golf club"],
        "category": "Tools / blunt objects",
        "severity": "MEDIUM",
        "carry_on": "Prohibited",
        "checked": "Allowed (brass knuckles may be illegal locally)",
        "action": "Confiscate or redirect to hold.",
    },
    "self_defense_spray": {
        "aliases": ["pepper spray", "mace", "tear gas", "bear spray"],
        "category": "Chemicals",
        "severity": "MEDIUM",
        "carry_on": "Prohibited",
        "checked": "Often allowed in small quantity with safety lock (varies)",
        "action": "Confiscate.",
    },
    "taser": {
        "aliases": ["taser", "stun gun", "electroshock"],
        "category": "Weapons",
        "severity": "HIGH",
        "carry_on": "Prohibited",
        "checked": "Varies by jurisdiction; often prohibited",
        "action": "Confiscate; supervisor review.",
    },
    "flammable": {
        "aliases": ["lighter fluid", "gasoline", "petrol", "fuel", "kerosene", "paint thinner",
                    "flammable", "butane", "propane", "camping gas", "torch lighter", "strike anywhere matches"],
        "category": "Flammables",
        "severity": "HIGH",
        "carry_on": "Prohibited (one standard lighter or book of matches on-person is usually OK)",
        "checked": "Prohibited",
        "action": "Confiscate.",
    },
    "toxic_corrosive": {
        "aliases": ["bleach", "acid", "chlorine", "drain cleaner", "poison", "pesticide", "corrosive",
                    "unknown powder", "white powder", "unknown liquid"],
        "category": "Chemicals",
        "severity": "HIGH",
        "carry_on": "Prohibited",
        "checked": "Prohibited",
        "action": "Do not open. Isolate; run trace detection (ETD); escalate to supervisor / hazmat per SOP.",
    },
    "liquids": {
        "aliases": ["water", "liquid", "shampoo", "lotion", "perfume", "gel", "aerosol", "drink",
                    "bottle", "toothpaste", "cream", "juice", "alcohol", "spray"],
        "category": "Liquids, aerosols, gels (LAGs)",
        "severity": "LOW",
        "carry_on": "Containers of 100 ml (3.4 oz) or less, in one clear 1 L bag. Medicines and baby food exempt with inspection.",
        "checked": "Allowed (non-hazardous)",
        "action": "Use check_quantity_limits for the volume; over-limit containers are discarded or checked in.",
    },
    "lithium_battery": {
        "aliases": ["power bank", "powerbank", "battery pack", "lithium battery", "spare battery",
                    "li-ion", "lipo", "e-cigarette", "vape"],
        "category": "Dangerous goods",
        "severity": "LOW",
        "carry_on": "Allowed. Up to 100 Wh freely; 100-160 Wh with airline approval (max 2 spares); over 160 Wh prohibited.",
        "checked": "Spare lithium batteries, power banks and e-cigarettes are PROHIBITED in checked bags",
        "action": "Use check_quantity_limits for the watt-hour rating. Remove from checked baggage.",
    },
    "electronics": {
        "aliases": ["laptop", "tablet", "phone", "camera", "headphones", "charger", "cable", "kindle"],
        "category": "Electronics",
        "severity": "NONE",
        "carry_on": "Allowed (larger than phone may need to be screened separately)",
        "checked": "Allowed, but devices should be switched off",
        "action": "Allowed. Rescreen separately if the image is obscured or the device looks modified.",
    },
    "everyday": {
        "aliases": ["clothes", "clothing", "shirt", "book", "shoes", "jacket", "wallet", "passport",
                    "keys", "glasses", "umbrella", "snacks", "sandwich", "toiletries bag", "pen",
                    "notebook", "toy", "medicine", "pills"],
        "category": "Everyday items",
        "severity": "NONE",
        "carry_on": "Allowed",
        "checked": "Allowed",
        "action": "No action.",
    },
}

SEVERITY_ORDER = ["NONE", "LOW", "MEDIUM", "HIGH", "CRITICAL"]

ESCALATION_PROTOCOLS: dict[str, dict] = {
    "CLEAR": {
        "summary": "No threat indicators. Release passenger and baggage.",
        "steps": ["Release bag", "Log screening as routine"],
        "notify": [],
        "max_response_minutes": None,
    },
    "LOW": {
        "summary": "Prohibited-but-not-dangerous item or minor rule violation.",
        "steps": ["Secondary bag search by screener", "Explain the rule to the passenger",
                  "Offer options: discard, check in, or return to landside"],
        "notify": [],
        "max_response_minutes": 10,
    },
    "MEDIUM": {
        "summary": "Item that could be used as a weapon, or an ambiguous image needing physical check.",
        "steps": ["Hold bag in the secondary lane", "Hand search with passenger present",
                  "Explosive trace detection (ETD) swab if the image is unclear",
                  "Supervisor sign-off before release"],
        "notify": ["Checkpoint supervisor"],
        "max_response_minutes": 5,
    },
    "HIGH": {
        "summary": "Weapon, dangerous chemical, or concealment attempt.",
        "steps": ["Stop the belt; keep the bag in the tunnel or isolate it",
                  "Keep the passenger at the checkpoint (do not alarm them)",
                  "Supervisor attends immediately", "Law enforcement notified per SOP",
                  "Document chain of custody for any confiscated item"],
        "notify": ["Checkpoint supervisor", "Airport police / law enforcement"],
        "max_response_minutes": 2,
    },
    "CRITICAL": {
        "summary": "Suspected explosive / IED or firearm. Life-safety event.",
        "steps": ["Do NOT touch, open or move the item", "Stop the belt and lane",
                  "Calmly clear the immediate area (cordon per SOP)",
                  "Keep the associated passenger under observation without confrontation",
                  "Call EOD / bomb squad and law enforcement immediately",
                  "Notify the airport operations centre"],
        "notify": ["Law enforcement", "EOD / bomb squad", "Airport operations centre", "Checkpoint supervisor"],
        "max_response_minutes": 0,
    },
}

# Behaviour indicators used when assessing written incident reports.
# Deliberately behaviour-only: no protected characteristics (race, religion,
# nationality, ethnicity, gender, clothing tied to faith, etc.).
BEHAVIOR_INDICATORS: dict[str, str] = {
    "attempted concealment": "HIGH",
    "tampering with bag after screening": "HIGH",
    "unattended bag": "MEDIUM",
    "refuses secondary screening": "MEDIUM",
    "verbal threat": "HIGH",
    "aggressive or violent behaviour": "HIGH",
    "attempts to bypass checkpoint": "HIGH",
    "inconsistent story about bag contents": "MEDIUM",
    "photographing security procedures": "LOW",
    "visible nervousness alone": "NONE (not an indicator on its own; many travellers are nervous)",
}
