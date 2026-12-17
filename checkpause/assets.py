PIECE_SETS = (
    "cburnett",
    "merida",
    "chessnut",
    "fantasy",
    "spatial",
    "celtic",
    "kiwen-suwi",
    "rhosgfx",
    "totoy",
    "mpchess",
)
DEFAULT_PIECE_SET = "kiwen-suwi"

BOARD_THEMES = {
    "green": ("#ebecd0", "#739552"),
    "brown": ("#f0d9b5", "#b58863"),
    "blue": ("#dee3e6", "#8ca2ad"),
    "gray": ("#e8e8e8", "#9e9e9e"),
    "purple": ("#e8e0f0", "#9e8cb8"),
    "coral": ("#fbe6d4", "#d08a5a"),
}
DEFAULT_BOARD_THEME = "blue"

SOUND_SETS = ("digital",)
DEFAULT_SOUND_SET = "digital"
SOUND_OFF = "off"
SOUND_CHOICES = (SOUND_OFF,) + SOUND_SETS

AVATARS = ("pawn", "fish")
DEFAULT_AVATAR = "pawn"
STOCKFISH_AVATAR = "fish"
