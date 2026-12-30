"""Shared labels for profile editing and template preview."""

BASIC_FIELDS = (
    ("name", "RP-Name"), ("race", "Volk"), ("character_class", "Klasse"),
    ("gender", "Geschlecht / Anrede"), ("specialization", "Spezialisierung"),
    ("professions", "Berufe"), ("companions", "Begleiter"),
)
LORE_FIELDS = (
    ("lore", "Hintergrundgeschichte"), ("personality", "Persönlichkeit, Stärken, Schwächen"),
    ("relationships", "Freunde, Familie, Rivalen"), ("speech", "Sprachstil, Lieblingsausdrücke"),
    ("music", "Musikalische Vorlieben"), ("avoid", "Unerwünschte Themen und Inhalte"),
)
STYLE_FIELDS = (
    ("humor", "Humor", "ernst", "humorvoll"),
    ("dialect", "Dialekt", "Hochsprache", "starker Dialekt"),
    ("epic", "Pathos / Epik", "nüchtern", "episch"),
    ("lore_reference", "Lore-Bezug", "allgemein", "sehr persönlich"),
    ("irony", "Ironie / Sarkasmus", "direkt", "ironisch"),
    ("emote_share", "Klassen-AddOns", "gesprochen (/say)", "Handlungen (/me)"),
)

