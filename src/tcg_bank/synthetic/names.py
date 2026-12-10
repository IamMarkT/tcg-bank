"""Product names in the TCGPlayer style the ledger uses.

Card numbers are illustrative; the generator needs believable names, not a
card database.
"""

from dataclasses import dataclass


@dataclass(frozen=True)
class CardSet:
    name: str  # as TCGPlayer writes it, e.g. "SV: Black Bolt"
    code: str
    size: str  # the "/086" part of a card number
    cards: tuple[tuple[str, str], ...]  # (card name, number)

    @property
    def short_name(self) -> str:
        """The set name without its series prefix, as names were typed by hand."""
        return self.name.split(": ", 1)[-1]


SETS = (
    CardSet(
        "SV: Prismatic Evolutions",
        "PRE",
        "131",
        (
            ("Umbreon ex", "161"),
            ("Sylveon ex", "156"),
            ("Espeon ex", "155"),
            ("Glaceon ex", "150"),
            ("Leafeon ex", "144"),
            ("Jolteon ex", "153"),
            ("Eevee ex", "167"),
            ("Flareon ex", "146"),
            ("Vaporeon ex", "149"),
        ),
    ),
    CardSet(
        "SV: Black Bolt",
        "BLK",
        "086",
        (
            ("Victini", "171"),
            ("Zekrom ex", "172"),
            ("Genesect ex", "169"),
            ("Emolga", "098"),
            ("Hilda", "174"),
            ("Kyurem ex", "170"),
        ),
    ),
    CardSet(
        "SV: White Flare",
        "WHT",
        "086",
        (
            ("Reshiram ex", "173"),
            ("Snivy", "097"),
            ("Hydreigon ex", "168"),
            ("Zorua", "101"),
            ("Hilbert", "174"),
            ("Volcarona ex", "170"),
        ),
    ),
    CardSet(
        "SV08: Surging Sparks",
        "SSP",
        "191",
        (
            ("Pikachu ex", "238"),
            ("Latias ex", "239"),
            ("Milotic ex", "237"),
            ("Alolan Exeggutor ex", "242"),
            ("Ceruledge ex", "245"),
            ("Hydrapple ex", "240"),
        ),
    ),
    CardSet(
        "SV07: Stellar Crown",
        "SCR",
        "142",
        (
            ("Terapagos ex", "170"),
            ("Squirtle", "148"),
            ("Lapras ex", "165"),
            ("Galvantula ex", "167"),
            ("Lacey", "172"),
            ("Sinistcha ex", "168"),
        ),
    ),
    CardSet(
        "SV06: Twilight Masquerade",
        "TWM",
        "167",
        (
            ("Greninja ex", "214"),
            ("Bloodmoon Ursaluna ex", "216"),
            ("Dragapult ex", "200"),
            ("Ogerpon ex", "211"),
            ("Carmine", "217"),
        ),
    ),
    CardSet(
        "SV03: Obsidian Flames",
        "OBF",
        "197",
        (
            ("Charizard ex", "223"),
            ("Tyranitar ex", "222"),
            ("Pidgeot ex", "221"),
            ("Charmander", "199"),
            ("Dragonite ex", "224"),
        ),
    ),
    CardSet(
        "SV: Scarlet & Violet 151",
        "MEW",
        "165",
        (
            ("Charizard ex", "199"),
            ("Mew ex", "205"),
            ("Alakazam ex", "201"),
            ("Erika's Invitation", "203"),
            ("Bulbasaur", "166"),
            ("Blastoise ex", "200"),
            ("Venusaur ex", "198"),
        ),
    ),
    CardSet(
        "SV10: Destined Rivals",
        "DRI",
        "182",
        (
            ("Team Rocket's Mewtwo ex", "231"),
            ("Ethan's Ho-Oh ex", "230"),
            ("Cynthia's Garchomp ex", "232"),
            ("Team Rocket's Moltres ex", "233"),
            ("Arven's Mabosstiff ex", "234"),
        ),
    ),
    CardSet(
        "ME01: Mega Evolution",
        "MEG",
        "132",
        (
            ("Mega Gardevoir ex", "178"),
            ("Mega Lucario ex", "179"),
            ("Mega Venusaur ex", "177"),
            ("Mega Kangaskhan ex", "180"),
            ("Lillie's Determination", "184"),
        ),
    ),
)

SEALED_PRODUCTS = ("Booster Box", "Elite Trainer Box", "Booster Bundle")

LOT_NAMES = (
    "Binder Collection Lot",
    "Bulk Holo Lot",
    "Card Show Buyout",
    "Vintage Binder Lot",
    "Japanese Singles Lot",
)

EXPENSES = {
    "Supplies": ("Penny Sleeves", "Toploaders", "Team Bags", "Shipping Supplies"),
    "Subscription": ("Price Tracker Subscription", "Storefront Subscription"),
    "Table Fees": ("Card Show Table", "Convention Table"),
}


def card_name(card_set: CardSet, card: tuple[str, str], hand_typed: bool) -> str:
    """'Victini - 171/086 - SV: Black Bolt (BLK)', or 'Victini - Black Bolt' by hand."""
    name, number = card
    if hand_typed:
        return f"{name} - {card_set.short_name}"
    return f"{name} - {number}/{card_set.size} - {card_set.name} ({card_set.code})"


def sealed_name(card_set: CardSet, product: str, hand_typed: bool) -> str:
    """'Booster Box - SV: Black Bolt (BLK)', or 'Black Bolt Booster Box' by hand."""
    if hand_typed:
        return f"{card_set.short_name} {product}"
    return f"{product} - {card_set.name} ({card_set.code})"
