"""Photobooth Theme Configuration.

Defines themes for different party events. Each theme has:
- Logo path
- Event name and dates
- Color scheme
- Ticker text
- AI prompt variations

Switch themes by setting PHOTOBOOTH_THEME environment variable:
- "boilingroom"
- "tripvenice"
- "loveintheair"
- "malchishnik"
- "fiesta"
- "feyphoria"
- "brainrot"
- "wedding"
- "whatsapp"
- "fiesta" (default)
"""

import os
from dataclasses import dataclass
from typing import Optional, Tuple, List


@dataclass(frozen=True)
class PhotoboothMenuVariant:
    """Selector metadata for one menu slot under a single active theme."""

    display_name: str
    description: str
    color: Optional[Tuple[int, int, int]] = None
    prompt_variation_index: Optional[int] = None


@dataclass
class PhotoboothTheme:
    """Configuration for a photobooth theme."""

    # Identity
    id: str
    event_name: str  # e.g., "BOILING ROOM", "TRIP:VENICE"
    event_date: str  # e.g., "31.01", "06.02-07.02"

    # Visual
    logo_filename: str  # In assets/images/
    theme_chrome: Tuple[int, int, int]  # Primary accent color
    theme_red: Tuple[int, int, int]  # Secondary color
    theme_black: Tuple[int, int, int]  # Background

    # Text
    ticker_idle: str  # Shown on ticker when idle
    lcd_prefix: str  # Shown on LCD during countdown
    description: str  # Mode description

    # AI style identifier (maps to prompt variations)
    ai_style_key: str  # e.g., "boilingroom", "tripvenice"
    party_date_rollover_hour: Optional[int] = None  # Use previous date before this Moscow hour
    footer_date_mode: str = "date"  # "date" or "weekday_ru"
    reference_image_filenames: Tuple[str, ...] = ()
    required_reference_sha256: Optional[str] = None  # Exact canonical reference integrity pin
    reference_sha256_by_filename: Optional[dict[str, str]] = None
    menu_display_name: Optional[str] = None  # Optional selector label override
    menu_description: Optional[str] = None  # Optional selector ticker description
    menu_color: Optional[Tuple[int, int, int]] = None  # Optional selector accent color
    ticker_color: Optional[Tuple[int, int, int]] = None  # Physical 48x8 ticker override
    ticker_compact_static: bool = False  # Fit only overlong labels without reducing glyph height
    ticker_x_offset: int = 0  # Optional seam correction for one static idle label
    ticker_safe_left: int = 0  # Avoid a cabinet-specific unreadable left seam
    ticker_idle_cycle: Tuple[str, ...] = ()  # Optional hard-cut idle labels
    ticker_idle_cycle_ms: int = 2200
    menu_variants: Tuple[PhotoboothMenuVariant, ...] = ()
    idle_video_filename: Optional[str] = None  # Theme-owned, adapted 128x128 idle master
    idle_video_required: bool = False  # Activation must fail closed while this asset is absent

    def ticker_idle_text_at(self, time_ms: float) -> str:
        """Return a deterministic static idle label for the physical ticker."""
        labels = self.ticker_idle_cycle or (self.ticker_idle,)
        slot = max(0, int(time_ms)) // max(1, self.ticker_idle_cycle_ms)
        return labels[slot % len(labels)]


# =============================================================================
# THEME: BOILING ROOM — evergreen weekend edition
# =============================================================================
BOILINGROOM_THEME = PhotoboothTheme(
    id="boilingroom",
    event_name="BOILING ROOM",
    event_date="",
    logo_filename="boilingroom.png",
    theme_chrome=(192, 192, 192),  # Chrome silver
    theme_red=(139, 0, 0),  # Deep red
    theme_black=(0, 0, 0),  # Black
    ticker_idle="BOILING",
    lcd_prefix="BOILING",
    description="АНДЕГРАУНД-КЛАБ",
    menu_display_name="BOILING\nROOM",
    menu_description="АНДЕГРАУНД-КЛАБ",
    menu_color=(192, 192, 192),
    ticker_idle_cycle=("BOILING", "ROOM"),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="boilingroom",
    # The model renders this exact chrome-ring emblem inside the poster.
    # The app never pastes it over the generated people afterward.
    reference_image_filenames=("boilingroom.png",),
    required_reference_sha256=(
        "d0e7cfe95790cfa0d8dd31d5b58be04d192528f772e87aa84662c3da963ea3ea"
    ),
)


# =============================================================================
# THEME: TRIP:VENICE (February 6-7, 2025)
# =============================================================================
TRIPVENICE_THEME = PhotoboothTheme(
    id="tripvenice",
    event_name="TRIP:VENICE",
    event_date="06.02-07.02",
    logo_filename="tripvenice.png",
    theme_chrome=(218, 165, 32),  # Gold - Venetian carnival gold
    theme_red=(128, 0, 32),  # Burgundy - deep carnival red
    theme_black=(20, 10, 30),  # Deep purple-black - mysterious carnival night
    ticker_idle="VENICE",
    lcd_prefix="VENICE",
    description="TRIP:VENICE",
    ai_style_key="tripvenice",
)


# =============================================================================
# THEME: LOVE IN THE AIR (February 13-14, 2026)
# =============================================================================
LOVEINTHEAIR_THEME = PhotoboothTheme(
    id="loveintheair",
    event_name="LOVE IN THE AIR",
    event_date="13.02-14.02",
    logo_filename="loveintheair.png",
    theme_chrome=(219, 112, 147),  # Pink - romantic rose pink
    theme_red=(178, 34, 34),  # Deep rose red
    theme_black=(60, 20, 40),  # Dark burgundy-purple
    ticker_idle="LOVE",
    lcd_prefix="LOVE",
    description="LOVE IN THE AIR",
    ai_style_key="loveintheair",
)


# =============================================================================
# THEME: МАЛЬЧИШНИК (February 20-22, 2026)
# =============================================================================
MALCHISHNIK_THEME = PhotoboothTheme(
    id="malchishnik",
    event_name="МАЛЬЧИШНИК",
    event_date="20.02-22.02",
    logo_filename="malchishnik.png",
    theme_chrome=(210, 170, 60),  # Dirty amber gold — old film, disposable camera
    theme_red=(180, 35, 35),  # Blood red — Hangover chaos
    theme_black=(12, 8, 5),  # Near-black — nightclub darkness
    ticker_idle="BACHELOR",
    lcd_prefix="МАЛЬЧИ",  # 6 Cyrillic chars — fits LCD countdown
    description="МАЛЬЧИШНИК",
    ai_style_key="malchishnik",
)


# =============================================================================
# THEME: ФЕЙФОРИЯ (March 6-8, 2026)
# =============================================================================
FEYPHORIA_THEME = PhotoboothTheme(
    id="feyphoria",
    event_name="ФЕЙФОРИЯ",
    event_date="06-08.03",
    logo_filename="feyphoria.png",
    theme_chrome=(207, 155, 120),  # Rose gold — enchanted fairy metallic
    theme_red=(120, 30, 50),  # Burgundy rose — deep botanical accent
    theme_black=(10, 46, 26),  # Deep emerald green — enchanted forest night
    ticker_idle="FEY",
    lcd_prefix="ФЕЙФОР",  # 6 Cyrillic chars — fits LCD countdown
    description="ФЕЙФОРИЯ",
    ai_style_key="feyphoria",
)


# =============================================================================
# THEME: FIESTA (March 13-14, 2026)
# =============================================================================
FIESTA_THEME = PhotoboothTheme(
    id="fiesta",
    event_name="ФИЕСТА",
    event_date="13.03-14.03",
    logo_filename="fiesta.png",
    theme_chrome=(255, 140, 90),  # Warm peach-orange, party accent
    theme_red=(180, 30, 40),  # Saturated fiesta red
    theme_black=(8, 14, 20),  # Deep charcoal-night backdrop
    ticker_idle="ФИЕСТА",
    lcd_prefix="ФИЕСТА",
    description="ФИЕСТА",
    ai_style_key="fiesta",
)


# =============================================================================
# THEME: НОЧЬ В БОЛЬШОМ ГОРОДЕ (March 20-21, 2026)
# =============================================================================
BIGCITYLIFE_THEME = PhotoboothTheme(
    id="bigcitylife",
    event_name="НОЧЬ В БОЛЬШОМ ГОРОДЕ",
    event_date="20.03-21.03",
    logo_filename="bigcitylife.png",
    theme_chrome=(255, 220, 50),  # NYC yellow cab / street neon
    theme_red=(200, 30, 30),  # Graffiti red
    theme_black=(8, 8, 12),  # Deep night city
    ticker_idle="BIGCITY",  # 7 Latin chars
    lcd_prefix="NYC",  # 3 chars for LCD
    description="НОЧЬ В БОЛЬШОМ ГОРОДЕ",
    ai_style_key="bigcitylife",
)


# =============================================================================
# THEME: ITALIAN BRAINROT (Cringe Party, April 4, 2026)
# =============================================================================
BRAINROT_THEME = PhotoboothTheme(
    id="brainrot",
    event_name="КРИНЖ ПАТИ",
    event_date="",
    logo_filename="brainrot.png",
    theme_chrome=(255, 232, 72),  # Acid yellow headline glow
    theme_red=(255, 70, 166),  # Candy-magenta outer glow
    theme_black=(40, 8, 62),  # Deep violet meme-night background
    ticker_idle="КРИНЖ",
    lcd_prefix="BRAINR",
    description="ИТАЛЬЯНСКИЙ БРЕЙНРОТ",
    menu_display_name="BRAINROT",
    menu_description="КРИНЖ ПАТИ",
    menu_color=(255, 232, 72),
    party_date_rollover_hour=12,
    ai_style_key="brainrot",
)


# =============================================================================
# THEME: СВАДЬБА 2004 (Cringe Party, April 4, 2026)
# =============================================================================
WEDDING_THEME = PhotoboothTheme(
    id="wedding",
    event_name="ФАВТФАА ПЭПЭ",
    event_date="",
    logo_filename="brainrot.png",
    theme_chrome=(255, 214, 232),  # Pink wedding chrome
    theme_red=(219, 72, 140),  # Satin-magenta accent
    theme_black=(58, 26, 54),  # Plum VHS shadow
    ticker_idle="ГОЛУБИ",
    lcd_prefix="СВАД04",
    description="СЕЛЬСКИЙ ГЛАМУР",
    menu_display_name="ЛЮБОВЬ\nИ ГОЛУБИ",
    menu_description="СЕЛЬСКАЯ СВАДЬБА",
    menu_color=(255, 214, 232),
    party_date_rollover_hour=12,
    ai_style_key="wedding",
)


# =============================================================================
# THEME: WHATSAPP ОТКРЫТКИ (Cringe Party, April 4, 2026)
# =============================================================================
WHATSAPP_THEME = PhotoboothTheme(
    id="whatsapp",
    event_name="ПЭПЭШНЕЙШЕ",
    event_date="",
    logo_filename="brainrot.png",
    theme_chrome=(255, 218, 84),  # Gold postcard lettering
    theme_red=(255, 96, 152),  # Rose-pink sparkle accent
    theme_black=(8, 86, 56),  # WhatsApp green shadow
    ticker_idle="ПЭПЭ",
    lcd_prefix="WAPP",
    description="БАБУШКИН ЧАТ",
    menu_display_name="WA\nОТКРЫТКИ",
    menu_description="ОТКРЫТКА В ЧАТ",
    menu_color=(80, 215, 120),
    party_date_rollover_hour=12,
    ai_style_key="whatsapp",
)


# =============================================================================
# THEME: SLAVIC CORE - СЛАВЯНСКАЯ ДУША (April 18, 2026)
# =============================================================================
SLAVIC_SOUL_THEME = PhotoboothTheme(
    id="slavic_soul",
    event_name="СЛАВЯНСКАЯ ДУША",
    event_date="18.04",
    logo_filename="slaviccore-emblem.png",
    theme_chrome=(255, 208, 126),
    theme_red=(158, 42, 36),
    theme_black=(6, 3, 2),
    ticker_idle="ДУША",
    lcd_prefix="ДУША",
    description="СЛАВЯНСКАЯ ДУША",
    menu_display_name="HAPPY B'DAY\nVNVNC",
    menu_description="LUXURY BIRTHDAY POSTER",
    menu_color=(255, 210, 126),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="slavic_soul",
    reference_image_filenames=("slaviccore-vnvnc.png",),
)


# =============================================================================
# THEME: SLAVIC CORE - СЛАВЯНСКИЕ СКАЗКИ (April 18, 2026)
# =============================================================================
SLAVIC_TALES_THEME = PhotoboothTheme(
    id="slavic_tales",
    event_name="СЛАВЯНСКИЕ СКАЗКИ",
    event_date="18.04",
    logo_filename="slaviccore-emblem.png",
    theme_chrome=(238, 196, 120),
    theme_red=(132, 34, 48),
    theme_black=(9, 5, 6),
    ticker_idle="СКАЗКИ",
    lcd_prefix="СКАЗК",
    description="СЛАВЯНСКИЕ СКАЗКИ",
    menu_display_name="ПОСТОЯННИК\nВИНОВНИЦЫ",
    menu_description="VIP LICENSE POSTER",
    menu_color=(214, 92, 106),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="slavic_tales",
    reference_image_filenames=("slaviccore-vnvnc.png",),
)


# =============================================================================
# THEME: SLAVIC CORE - БАННЫЙ ШИК (April 18, 2026)
# =============================================================================
BANYA_CHIC_THEME = PhotoboothTheme(
    id="banya_chic",
    event_name="БАННЫЙ ШИК",
    event_date="18.04",
    logo_filename="slaviccore-emblem.png",
    theme_chrome=(248, 221, 144),
    theme_red=(180, 96, 44),
    theme_black=(7, 4, 2),
    ticker_idle="БАНЯ",
    lcd_prefix="БАНЯ",
    description="БАННЫЙ ШИК",
    menu_display_name="RAP\nGOD",
    menu_description="HYPER-LUXURY HIP-HOP POSTER",
    menu_color=(255, 226, 150),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="banya_chic",
    reference_image_filenames=("slaviccore-vnvnc.png",),
)


# =============================================================================
# THEME: VNVNC B'DAY (9 years)
# =============================================================================
VNVNC_BDAY_THEME = PhotoboothTheme(
    id="vnvnc-bday",
    event_name="VNVNC B'DAY",
    event_date="9 YEARS",
    logo_filename="vnvnc-bday.png",
    theme_chrome=(214, 216, 221),
    theme_red=(179, 19, 23),
    theme_black=(11, 11, 13),
    ticker_idle="BDAYVNV",
    lcd_prefix="B'DAY",
    description="VNVNC B'DAY",
    menu_display_name="B'DAY\nMODE",
    menu_description="VNVNC B'DAY",
    menu_color=(214, 216, 221),
    menu_variants=(
        PhotoboothMenuVariant(
            display_name="B'DAY\nMODE",
            description="LUXURY BIRTHDAY POSTER",
            color=(255, 210, 126),
            prompt_variation_index=0,
        ),
        PhotoboothMenuVariant(
            display_name="КАРТА\nVNVNC",
            description="VIP LICENSE POSTER",
            color=(214, 92, 106),
            prompt_variation_index=1,
        ),
    ),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="vnvnc_bday",
    reference_image_filenames=("emblem-v1-chrome-oval.png",),
    idle_video_filename="vnvnc-bday-fans.mp4",
    idle_video_required=True,
)


# =============================================================================
# THEME: MTV NIGHT — glossy 90s MTV club poster
# =============================================================================
MTV_NIGHT_THEME = PhotoboothTheme(
    id="mtv-night",
    event_name="MTV NIGHT",
    event_date="",
    logo_filename="mtv-night.png",
    theme_chrome=(233, 236, 255),
    theme_red=(255, 41, 143),
    theme_black=(8, 6, 18),
    ticker_idle="MTVNIGHT",
    lcd_prefix="MTVNT",
    description="MTV NIGHT",
    menu_display_name="MTV\nNIGHT",
    menu_description="GLOSSY 90S POSTER",
    menu_color=(233, 236, 255),
    menu_variants=(
        PhotoboothMenuVariant(
            display_name="MTV\nNIGHT",
            description="GLOSSY 90S POSTER",
            color=(233, 236, 255),
            prompt_variation_index=0,
        ),
        PhotoboothMenuVariant(
            display_name="LOGO\nFEVER",
            description="HYPER-BRANDED MTV COLLAGE",
            color=(255, 41, 143),
            prompt_variation_index=1,
        ),
    ),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="mtv_night",
    reference_image_filenames=(),
)


# =============================================================================
# THEME: КОРОЛЕВСТВО ТЕНЕЙ — gothic chrome castle poster
# =============================================================================
SHADOW_KINGDOM_THEME = PhotoboothTheme(
    id="shadow-kingdom",
    event_name="КОРОЛЕВСТВО ТЕНЕЙ",
    event_date="",
    logo_filename="shadow-kingdom.png",
    theme_chrome=(224, 232, 242),
    theme_red=(164, 18, 42),
    theme_black=(3, 6, 10),
    ticker_idle="SHADOW",
    lcd_prefix="SHADOW",
    description="КОРОЛЕВСТВО ТЕНЕЙ",
    menu_display_name="SHADOW\nKINGDOM",
    menu_description="GOTHIC CASTLE POSTER",
    menu_color=(224, 232, 242),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="shadow_kingdom",
    reference_image_filenames=("shadow-kingdom.png",),
)


# =============================================================================
# THEME: CIRCUS MAXIMUS — Octane 3D Creepy Circus
# =============================================================================
CIRCUS_MAXIMUS_THEME = PhotoboothTheme(
    id="circus-maximus",
    event_name="CIRCUS MAXIMUS",
    event_date="",
    logo_filename="circus-maximus.png",
    theme_chrome=(255, 40, 40),
    theme_red=(180, 20, 20),
    theme_black=(0, 0, 0),
    ticker_idle="MAXIMUS",
    lcd_prefix="MAXIMUS",
    description="CIRCUS MAXIMUS — Creepy Circus",
    menu_display_name="CIRCUS\nMAXIMUS",
    menu_description="CREEPY CIRCUS",
    menu_color=(255, 40, 40),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="circus_maximus",
)


# =============================================================================
# THEME: CANDY SHOP — Pure white pink candy boutique
# =============================================================================
CANDY_SHOP_THEME = PhotoboothTheme(
    id="candy-shop",
    event_name="CANDY SHOP",
    event_date="22.05",
    logo_filename="candy-shop.png",
    theme_chrome=(255, 68, 126),
    theme_red=(192, 24, 48),
    theme_black=(255, 255, 255),
    ticker_idle="CANDY",
    lcd_prefix="CANDY",
    description="CANDY SHOP",
    menu_display_name="CANDY\nSHOP",
    menu_description="WHITE CANDY BOUTIQUE",
    menu_color=(255, 68, 126),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="candy_shop",
    reference_image_filenames=("candy-shop.png",),
)


# =============================================================================
# THEME: STREET HEAT — west coast polaroid luxury
# =============================================================================
STREET_HEAT_THEME = PhotoboothTheme(
    id="street-heat",
    event_name="STREET HEAT",
    event_date="",
    logo_filename="street-heat.png",
    theme_chrome=(205, 167, 106),
    theme_red=(160, 48, 32),
    theme_black=(255, 255, 255),
    ticker_idle="STHEAT",
    lcd_prefix="HEAT",
    description="WEST COAST POLAROID",
    menu_display_name="STREET\nHEAT",
    menu_description="WEST COAST POLAROID",
    menu_color=(205, 167, 106),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="street_heat",
    reference_image_filenames=("street-heat.png", "street-heat-scene-reference.jpg"),
)


# =============================================================================
# THEME: OFFICE CORE — pixel office equipment on pure white
# =============================================================================
OFFICE_CORE_THEME = PhotoboothTheme(
    id="office-core",
    event_name="OFFICE CORE",
    event_date="",
    logo_filename="office-core.png",
    theme_chrome=(28, 84, 196),
    theme_red=(216, 38, 38),
    theme_black=(255, 255, 255),
    ticker_idle="OFFICE",
    lcd_prefix="OFFICE",
    description="OFFICE CORE",
    menu_display_name="OFFICE\nCORE",
    menu_description="PIXEL OFFICE POSTER",
    menu_color=(28, 84, 196),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="office_core",
    reference_image_filenames=("office-core.png",),
)


# =============================================================================
# THEME: 2K17 — pixel street-style throwback
# =============================================================================
TWO_K17_THEME = PhotoboothTheme(
    id="2k17",
    event_name="2K17",
    event_date="19.06-20.06",
    logo_filename="2k17.png",
    theme_chrome=(178, 80, 255),
    theme_red=(255, 28, 0),
    theme_black=(0, 0, 0),
    ticker_idle="2K17",
    lcd_prefix="2K17",
    description="2K17",
    menu_display_name="2K17",
    menu_description="2K17 ФОТОБУДКА",
    menu_color=(178, 80, 255),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="2k17",
    reference_image_filenames=("2k17.png",),
)


# =============================================================================
# THEME: SUMMER CAMP — elite pixel sports camp on pure white
# =============================================================================
SUMMER_CAMP_THEME = PhotoboothTheme(
    id="summer-camp",
    event_name="SUMMER CAMP",
    event_date="",
    logo_filename="summer-camp.png",
    theme_chrome=(198, 236, 56),
    theme_red=(34, 92, 54),
    theme_black=(255, 255, 255),
    ticker_idle="SUMMER",
    lcd_prefix="CAMP",
    description="ELITE SPORTS CAMP",
    menu_display_name="SUMMER\nCAMP",
    menu_description="PIXEL SPORTS POSTER",
    menu_color=(198, 236, 56),
    ticker_color=(0, 255, 48),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="summer_camp",
    reference_image_filenames=("summer-camp.png",),
)


# =============================================================================
# THEME: АЛЫЕ ПАРУСА — clean flat Scarlet Sails 2D poster
# =============================================================================
ALYE_PARUSA_THEME = PhotoboothTheme(
    id="alye-parusa",
    event_name="Алые Паруса",
    event_date="27.06-28.06",
    logo_filename="alye-parusa.png",
    theme_chrome=(255, 255, 255),
    theme_red=(218, 34, 28),
    theme_black=(0, 0, 0),
    ticker_idle="АЛЫЕ",
    lcd_prefix="АЛЫЕ",
    description="Алые Паруса",
    menu_display_name="АЛЫЕ\nПАРУСА",
    menu_description="АЛЫЕ ПАРУСА ФОТОБУДКА",
    menu_color=(218, 34, 28),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="alye_parusa",
    reference_image_filenames=("alye-parusa.png", "alye-parusa-style-reference.png"),
)


# =============================================================================
# THEME: ЖАРА — tropical foam-and-pool party in polished flat 2D
# =============================================================================
JARA_THEME = PhotoboothTheme(
    id="jara",
    event_name="ЖАРА",
    event_date="17.07",
    logo_filename="jara.png",
    theme_chrome=(255, 54, 35),  # Inflatable-logo red; primary frame and text
    theme_red=(255, 86, 160),  # Flamingo pink; secondary selection accent
    theme_black=(4, 38, 82),  # Deep pool blue; high-contrast foundation
    ticker_idle="ЖАРА",
    lcd_prefix="ЖАРА",
    description="ПЕННАЯ ВЕЧЕРИНКА",
    menu_display_name="ЖАРА",
    menu_description="ПЕННАЯ ВЕЧЕРИНКА",
    menu_color=(255, 54, 35),
    ticker_color=(0, 220, 255),  # Electric pool cyan; legible on black LEDs
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="jara",
    reference_image_filenames=(
        "jara.png",
        "jara-style-reference.png",
    ),
)


# =============================================================================
# THEME: WORLD FINAL 2026 — Spain vs Argentina Sunday football final
# =============================================================================
WORLD_CUP_FINAL_THEME = PhotoboothTheme(
    id="world-cup-final",
    event_name="ЧЕМПИОНАТ МИРА 2026",
    event_date="19.07",
    logo_filename="world-cup-final-emblem.png",
    theme_chrome=(117, 200, 245),  # Argentina sky blue; frame and primary UI
    theme_red=(229, 41, 47),  # Spain red; selection and score accents
    theme_black=(7, 21, 47),  # Midnight stadium navy
    ticker_idle="ФИНАЛ",
    lcd_prefix="ФИНАЛ",
    description="ИСПАНИЯ × АРГЕНТИНА",
    menu_display_name="ЧЕМПИОНАТ\nМИРА",
    menu_description="ИСПАНИЯ × АРГЕНТИНА",
    menu_color=(244, 197, 66),  # Broadcast gold
    ticker_color=(244, 197, 66),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="world_cup_final",
    reference_image_filenames=("world-cup-final-emblem.png",),
)


# =============================================================================
# THEME: SUNSET PALMS — premium 3D sunset festival world
# =============================================================================
SUNSET_PALMS_THEME = PhotoboothTheme(
    id="sunset-palms",
    event_name="SUNSET PALMS",
    event_date="",
    logo_filename="sunset-palms-emblem.png",
    theme_chrome=(255, 177, 87),  # Apricot/amber sunset highlight
    theme_red=(242, 91, 117),  # Coral-pink secondary accent
    theme_black=(54, 27, 67),  # Twilight plum foundation
    ticker_idle="SUNSET",
    lcd_prefix="PALMS",
    description="ФЕСТИВАЛЬ ЗАКАТА",
    menu_display_name="SUNSET\nPALMS",
    menu_description="ФЕСТИВАЛЬ ЗАКАТА",
    menu_color=(255, 177, 87),
    # Exact onsite-verified WS2812B color from the July 11 ticker baseline.
    # Any red input still deforms this cabinet's physical ticker, even when
    # dimmed; keep red at zero. Main-screen sunset colors remain unchanged.
    ticker_color=(0, 255, 48),
    # Keep normal full-height 5x7 glyphs. Only the overlong nine-letter label
    # loses its 1px inter-character gaps; SUNSET gets a seam correction.
    ticker_compact_static=True,
    ticker_x_offset=2,
    ticker_safe_left=8,
    ticker_idle_cycle=("SUNSET", "PALMS", "ФОТОБУДКА"),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="sunset_palms",
    # This exact canonical emblem is passed as Image 2 to every generation.
    # The model renders it inside the scene; the app never overlays it afterward.
    reference_image_filenames=("sunset-palms-emblem.png",),
    required_reference_sha256=(
        "75da4849ac164cc099e1309933916fada4d718e3cd18a40edf204e6128f6a448"
    ),
    # Reserved for the accepted Sunset Palms fan master after local adaptation/QC.
    idle_video_filename="sunset-palms-fans.mp4",
    idle_video_required=True,
)


# =============================================================================
# THEME: SPIDERVERSE — dimensional graphic-novel multiverse
# =============================================================================
SPIDERVERSE_THEME = PhotoboothTheme(
    id="spiderverse",
    event_name="SPIDERVERSE",
    event_date="",
    logo_filename="spiderverse-emblem.png",
    theme_chrome=(245, 235, 213),
    theme_red=(235, 28, 48),
    theme_black=(12, 18, 38),
    ticker_idle="SPIDER",
    lcd_prefix="VERSE",
    description="3D COMIC MULTIVERSE",
    menu_display_name="SPIDER\nVERSE",
    menu_description="3D COMIC MULTIVERSE",
    menu_color=(235, 28, 48),
    # This cabinet's red ticker channel is electrically unreliable. Keep the
    # proven green baseline while the main display retains the event palette.
    ticker_color=(0, 255, 48),
    ticker_compact_static=True,
    ticker_safe_left=8,
    ticker_idle_cycle=("SPIDER", "VERSE", "ФОТОБУДКА"),
    party_date_rollover_hour=12,
    footer_date_mode="weekday_ru",
    ai_style_key="spiderverse",
    reference_image_filenames=("spiderverse-emblem.png",),
    required_reference_sha256=(
        "cc4cf327bd55891117a394eec9f380c1b3a7daf12caf02b5f9861b20d7f3c4d8"
    ),
    idle_video_filename="spiderverse-emo-dance.mp4",
    idle_video_required=True,
)


# =============================================================================
# THEME: ВСЕ СВОИ — Boiling Room visual language with exact VNVNC pendants
# =============================================================================
VSE_SVOI_THEME = PhotoboothTheme(
    id="vse-svoi",
    event_name="ВСЕ СВОИ",
    event_date="",
    logo_filename="vnvnc-pendant.png",
    theme_chrome=(192, 192, 192),
    theme_red=(139, 0, 0),
    theme_black=(0, 0, 0),
    ticker_idle="ВСЕ",
    lcd_prefix="ВСЕ СВОИ",
    description="СВОЯ КОМПАНИЯ",
    menu_display_name="ВСЕ\nСВОИ",
    menu_description="СВОЯ КОМПАНИЯ",
    menu_color=(192, 192, 192),
    # The installed ticker distorts any red component. Keep the proven green
    # electrical baseline while the main display retains the full party palette.
    ticker_color=(0, 255, 48),
    ticker_compact_static=True,
    ticker_safe_left=8,
    ticker_idle_cycle=("ВСЕ", "СВОИ", "ФОТОБУДКА"),
    party_date_rollover_hour=7,
    footer_date_mode="weekday_ru",
    ai_style_key="vse_svoi",
    reference_image_filenames=("vnvnc-pendant.png",),
    required_reference_sha256=(
        "d2b2bbf4047b834bfb3bf1132048cbd64d0e38a89d8a689bb3280b719d47342a"
    ),
)


# =============================================================================
# THEME REGISTRY
# =============================================================================
ZARYA_THEME = PhotoboothTheme(
    id="zarya", event_name="ZARYA", event_date="",
    logo_filename="zarya-emblem.png", theme_chrome=(173, 203, 185),
    theme_red=(73, 93, 83), theme_black=(4, 8, 8),
    ticker_idle="ZARYA", lcd_prefix="ZARYA", description="СЛАВЯНСКИЙ ХОРРОР",
    menu_display_name="ZARYA", menu_description="ФОТОБУДКА",
    menu_color=(173, 203, 185), ticker_color=(173, 203, 185),
    ticker_compact_static=True, ticker_idle_cycle=("ZARYA", "ФОТО"),
    party_date_rollover_hour=7, footer_date_mode="weekday_ru", ai_style_key="zarya",
    reference_image_filenames=("zarya-emblem.png",),
    required_reference_sha256="7770d65a50d0da83539588959aff9c9c05790ea621e3d4859e8921caebc59d12",
    idle_video_filename="zarya-fans.mp4", idle_video_required=True,
)

STEP_UP_THEME = PhotoboothTheme(
    id="step-up", event_name="STEP UP", event_date="",
    logo_filename="step-up-emblem.png",
    theme_chrome=(243, 38, 45), theme_red=(185, 190, 200),
    theme_black=(12, 4, 9),
    ticker_idle="STEP", lcd_prefix="STEP",
    description="ШАГ ВПЕРЁД", menu_display_name="STEP UP",
    menu_description="ФОТОБУДКА", menu_color=(243, 38, 45),
    ticker_color=(243, 38, 45), ticker_compact_static=True,
    ticker_idle_cycle=("STEP", "UP", "ФОТО"),
    party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    ai_style_key="step_up",
    reference_image_filenames=('step-up-emblem.png', 'step-up-style.png'),
    required_reference_sha256='34157673d9a50acdb48b51e04376afa6b0041edc12ac78dedccf8998a32ef574',
    reference_sha256_by_filename={'step-up-emblem.png': '34157673d9a50acdb48b51e04376afa6b0041edc12ac78dedccf8998a32ef574', 'step-up-style.png': '170b49562b6c56e8ffba82302c5ca87dbc62819ea1354807818952d86e020c66'},
    idle_video_filename="step-up-fans.mp4", idle_video_required=True,
)

MEAN_GIRLS_THEME = PhotoboothTheme(
    id="mean-girls", event_name="MEAN GIRLS", event_date="",
    logo_filename="mean-girls-emblem.png",
    theme_chrome=(245, 5, 246), theme_red=(185, 190, 200),
    theme_black=(12, 4, 9),
    ticker_idle="MEAN", lcd_prefix="MEAN",
    description="ДРЯННЫЕ ДЕВЧОНКИ", menu_display_name="MEAN GIRLS",
    menu_description="ФОТОБУДКА", menu_color=(245, 5, 246),
    ticker_color=(245, 5, 246), ticker_compact_static=True,
    ticker_idle_cycle=("MEAN", "GIRLS", "ФОТО"),
    party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    ai_style_key="mean_girls",
    reference_image_filenames=("mean-girls-emblem.png",),
    required_reference_sha256="e70d92da81432e3b957b1b6db30896d64d6a3e9a37a249c12bbb4bf5cea7497f",
    reference_sha256_by_filename={"mean-girls-emblem.png": "e70d92da81432e3b957b1b6db30896d64d6a3e9a37a249c12bbb4bf5cea7497f"},
    idle_video_filename="mean-girls-fans.mp4", idle_video_required=True,
)

MCDONALDS_THEME = PhotoboothTheme(
    id="mcdonalds", event_name="ВИНОВНИЦА И ТОЧКА", event_date="",
    logo_filename="mcdonalds-emblem.png",
    theme_chrome=(255, 199, 44), theme_red=(218, 41, 28),
    theme_black=(18, 4, 2),
    ticker_idle="ТОЧКА", lcd_prefix="TOCHKA",
    description="ВИНОВНИЦА И ТОЧКА", menu_display_name="ВИНОВНИЦА\nИ ТОЧКА",
    menu_description="ФОТОБУДКА", menu_color=(255, 199, 44),
    ticker_color=(255, 199, 44), ticker_compact_static=True,
    ticker_idle_cycle=("ТОЧКА", "VNVNC", "ФОТО"),
    party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    ai_style_key="mcdonalds",
    reference_image_filenames=("mcdonalds-emblem.png",),
    required_reference_sha256="5b395ce4761774cb431a2833925ba9a89995567e3d7bae27713823ea860c4ede",
    reference_sha256_by_filename={"mcdonalds-emblem.png": "5b395ce4761774cb431a2833925ba9a89995567e3d7bae27713823ea860c4ede"},
    idle_video_filename="mcdonalds-fans.mp4", idle_video_required=True,
)

SAINT_P_THEME = PhotoboothTheme(
    id="saint-p", event_name="SAINT P", event_date="",
    logo_filename="saint-p-emblem.png",
    theme_chrome=(255, 31, 143), theme_red=(232, 200, 212),
    theme_black=(8, 2, 6),
    ticker_idle="SAINT", lcd_prefix="SAINTP",
    description="TOO GLAM TO GIVE A DAMN", menu_display_name="SAINT P\nNEVER SLEEPS",
    menu_description="TOO GLAM", menu_color=(255, 31, 143),
    ticker_color=(255, 31, 143), ticker_compact_static=True,
    ticker_idle_cycle=("SAINT", "GLAM", "VNVNC", "ФОТО"),
    party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    ai_style_key="saint_p",
    reference_image_filenames=("saint-p-emblem.png",),
    required_reference_sha256="78529a80da759b267a26d5ba6e231c4a3a80b9583c5ad4c71bf304b6b7bf0f9e",
    reference_sha256_by_filename={"saint-p-emblem.png": "78529a80da759b267a26d5ba6e231c4a3a80b9583c5ad4c71bf304b6b7bf0f9e"},
    idle_video_filename="saint-p-fans.mp4", idle_video_required=True,
)

NIGHTMARE_THEME = PhotoboothTheme(
    id="nightmare", event_name="КОШМАР", event_date="",
    logo_filename="nightmare-emblem.png",
    theme_chrome=(232, 184, 76), theme_red=(214, 38, 42),
    theme_black=(8, 6, 12),
    ticker_idle="КОШМАР", lcd_prefix="NIGHTM",
    description="КОШМАР ПЕРЕД РОЖДЕСТВОМ", menu_display_name="КОШМАР\nРОЖДЕСТВА",
    menu_description="TIM BURTON AI", menu_color=(232, 184, 76),
    ticker_color=(232, 184, 76), ticker_compact_static=True,
    ticker_idle_cycle=("КОШМАР", "VNVNC", "ФОТО"),
    party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    ai_style_key="nightmare",
    reference_image_filenames=("nightmare-emblem.png",),
    required_reference_sha256="1679416a9f8b79f10c14627c6714251c47df1fc9a87397fb4a21fee2ba3d4003",
    reference_sha256_by_filename={"nightmare-emblem.png": "1679416a9f8b79f10c14627c6714251c47df1fc9a87397fb4a21fee2ba3d4003"},
    idle_video_filename="nightmare-fans.mp4", idle_video_required=True,
)

TWILIGHT_THEME = PhotoboothTheme(
    id="twilight", event_name="TWILIGHT", event_date="",
    logo_filename="twilight-emblem.png",
    theme_chrome=(171, 203, 205), theme_red=(52, 91, 90),
    theme_black=(10, 28, 31),
    ticker_idle="TWILIGHT", lcd_prefix="TWILIGHT",
    description="ТУМАН И РОМАНТИКА", menu_display_name="TWILIGHT",
    menu_description="ТУМАН И РОМАНТИКА", menu_color=(171, 203, 205),
    ticker_color=(0, 255, 48), ticker_compact_static=True,
    ticker_idle_cycle=("TWILIGHT", "ФОТОБУДКА"),
    party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    ai_style_key="twilight",
    reference_image_filenames=("twilight-emblem.png", "twilight-forest-reference.png"),
    required_reference_sha256="11f6129bc86587c7744691db21ad1ea728e59c4f5d8846b346f3ed5aa7be2d06",
    reference_sha256_by_filename={
        "twilight-emblem.png": "11f6129bc86587c7744691db21ad1ea728e59c4f5d8846b346f3ed5aa7be2d06",
        "twilight-forest-reference.png": "9e508b08e1f4152ef2ba4eb9e1a5ba8024d08dc559ca02a6a420fde4b92dc351",
    },
    idle_video_filename="twilight-fans.mp4", idle_video_required=True,
)

NIGHT_RIDERS_THEME = PhotoboothTheme(
    id="night-riders", event_name="NIGHT RIDERS", event_date="",
    logo_filename="night-riders-emblem.png",
    theme_chrome=(210, 216, 224), theme_red=(164, 49, 39),
    theme_black=(17, 20, 25),
    ticker_idle="NIGHT", lcd_prefix="NIGHT RIDERS",
    description="РОК И МОТОРЫ", menu_display_name="NIGHT\nRIDERS",
    menu_description="РОК И МОТОРЫ", menu_color=(210, 216, 224),
    ticker_color=(0, 255, 48), ticker_compact_static=True,
    ticker_idle_cycle=("NIGHT", "RIDERS", "ФОТОБУДКА"),
    party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    ai_style_key="night_riders",
    reference_image_filenames=("night-riders-emblem.png",),
    required_reference_sha256="3bd3bc9eb3a1c0b29abadb13425b0a7d6a805a3b4024beeb7d84484d1d314811",
    idle_video_filename="night-riders-fans.mp4", idle_video_required=True,
)


BANNAYA_THEME = PhotoboothTheme(
    id="bannaya", event_name="БАННАЯ", event_date="",
    logo_filename="bannaya-emblem.png",
    theme_chrome=(231, 184, 112), theme_red=(169, 57, 48),
    theme_black=(35, 19, 15),
    ticker_idle="БАННАЯ", lcd_prefix="БАННАЯ",
    description="С ЛЁГКИМ ПАРОМ", menu_display_name="БАННАЯ",
    menu_description="С ЛЁГКИМ ПАРОМ", menu_color=(231, 184, 112),
    ticker_color=(255, 137, 65), ticker_compact_static=True,
    ticker_idle_cycle=("БАННАЯ", "С ПАРОМ"),
    party_date_rollover_hour=12, footer_date_mode="weekday_ru",
    ai_style_key="bannaya",
    reference_image_filenames=("bannaya-emblem.png",),
    required_reference_sha256="72486f9f407bd33e66bfb027e86ebd26b023012437c3a106b05fb25c52a30684",
    idle_video_filename="bannaya-fans.mp4", idle_video_required=True,
)

TROPICAL_THAI_THEME = PhotoboothTheme(
    id="tropical-thai", event_name="TROPICAL THAI", event_date="",
    logo_filename="tropical-thai-emblem.png",
    theme_chrome=(166, 235, 222), theme_red=(249, 130, 111), theme_black=(28, 51, 92),
    ticker_idle="THAI", lcd_prefix="TROPICAL THAI",
    description="ТРОПИЧЕСКИЙ РАЙ", menu_display_name="TROPICAL\nTHAI",
    menu_description="ТРОПИЧЕСКИЙ РАЙ", menu_color=(166, 235, 222),
    ticker_color=(0, 255, 48), ticker_compact_static=True,
    ticker_x_offset=2, ticker_safe_left=8,
    ticker_idle_cycle=("THAI", "TROPIC", "ФОТОБУДКА"),
    party_date_rollover_hour=12, footer_date_mode="weekday_ru",
    ai_style_key="tropical_thai",
    reference_image_filenames=("tropical-thai-emblem.png",),
    required_reference_sha256="bc74dd8d9341e07463cf714c40b4daa6d4776d51c5641048a0d5e4c83ed9d6f9",
    idle_video_filename="tropical-thai-fans-10x.mp4", idle_video_required=True,
)


BLACK_FRIDAY_THEME = PhotoboothTheme(
    id="black-friday", event_name="BLACK FRIDAY", event_date="",
    logo_filename="black-friday-wordmark.png", theme_chrome=(255, 200, 0),
    theme_red=(35, 28, 5), theme_black=(10, 10, 10), ticker_idle="BLACK",
    lcd_prefix="BLACK FRIDAY", description="ЧЕРНАЯ ПЯТНИЦА", ai_style_key="black_friday",
    menu_display_name="BLACK\nFRIDAY", menu_description="ЧЕРНАЯ ПЯТНИЦА",
    ticker_color=(0, 255, 48), ticker_idle_cycle=("BLACK", "FRIDAY"), ticker_compact_static=True,
    party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    reference_image_filenames=("black-friday-wordmark.png",),
    required_reference_sha256="fbc54b8fda3962d02be3039090d8f62dfe06122cc68c2e0464e7afd67e8662b0",
    idle_video_filename="black-friday-fans.mp4", idle_video_required=True,
)

ISKAZHENIE_THEME = PhotoboothTheme(
    id="iskazhenie", event_name="ИСКАЖЕНИЕ", event_date="",
    logo_filename="iskazhenie-wordmark.png", theme_chrome=(153, 90, 255),
    theme_red=(230, 45, 80), theme_black=(12, 7, 25),
    ticker_idle="ГЛАЗ", lcd_prefix="ИСКАЖЕНИЕ", description="СБОЙ РЕАЛЬНОСТИ",
    menu_display_name="ИСКАЖЕНИЕ", menu_description="СБОЙ РЕАЛЬНОСТИ",
    ticker_color=(0, 255, 48), ticker_idle_cycle=("ГЛАЗ", "ФОТО"),
    ticker_compact_static=True, party_date_rollover_hour=7, footer_date_mode="weekday_ru",
    ai_style_key="iskazhenie", reference_image_filenames=("iskazhenie-wordmark.png",),
    required_reference_sha256="c7ac02c52e1a511079b6f77d7b385fa3d72d981b1bebb44d2a288a78b1b19499",
    idle_video_filename="iskazhenie-fans.mp4", idle_video_required=True,
)

PROJECT_X_THEME = PhotoboothTheme(
    id="project-x", event_name="PROJECT X", event_date="",
    idle_video_filename="project-x-fan-10x.mp4", idle_video_required=True,
    logo_filename="project-x-emblem.png",
    theme_chrome=(65, 145, 255), theme_red=(220, 55, 65), theme_black=(10, 24, 55),
    ticker_idle="PROJECT X", lcd_prefix="PROJECT X", description="КОЛЛЕДЖ БЕЗ ПРАВИЛ",
    menu_display_name="PROJECT X", menu_description="КОЛЛЕДЖ БЕЗ ПРАВИЛ",
    ticker_color=(0, 160, 255), party_date_rollover_hour=7,
    footer_date_mode="weekday_ru", ai_style_key="project_x",
    reference_image_filenames=("project-x-emblem.png",),
    required_reference_sha256="ddb2a31ce16f68116b152c682607c17617f08fe3e09c3cd9e4bf59edb9c13cae",
)

THEMES = {
    "night-riders": NIGHT_RIDERS_THEME,
    "zarya": ZARYA_THEME,
    "step-up": STEP_UP_THEME,
    "mean-girls": MEAN_GIRLS_THEME,
    "mcdonalds": MCDONALDS_THEME,
    "saint-p": SAINT_P_THEME,
    "nightmare": NIGHTMARE_THEME,
    "twilight": TWILIGHT_THEME,
    "bannaya": BANNAYA_THEME,
    "black-friday": BLACK_FRIDAY_THEME,
    "iskazhenie": ISKAZHENIE_THEME,
    "project-x": PROJECT_X_THEME,
    "tropical-thai": TROPICAL_THAI_THEME,
    "boilingroom": BOILINGROOM_THEME,
    "tripvenice": TRIPVENICE_THEME,
    "loveintheair": LOVEINTHEAIR_THEME,
    "malchishnik": MALCHISHNIK_THEME,
    "feyphoria": FEYPHORIA_THEME,
    "fiesta": FIESTA_THEME,
    "bigcitylife": BIGCITYLIFE_THEME,
    "brainrot": BRAINROT_THEME,
    "wedding": WEDDING_THEME,
    "whatsapp": WHATSAPP_THEME,
    "slavic_soul": SLAVIC_SOUL_THEME,
    "slavic_tales": SLAVIC_TALES_THEME,
    "banya_chic": BANYA_CHIC_THEME,
    "vnvnc-bday": VNVNC_BDAY_THEME,
    "mtv-night": MTV_NIGHT_THEME,
    "shadow-kingdom": SHADOW_KINGDOM_THEME,
    "circus-maximus": CIRCUS_MAXIMUS_THEME,
    "candy-shop": CANDY_SHOP_THEME,
    "street-heat": STREET_HEAT_THEME,
    "office-core": OFFICE_CORE_THEME,
    "2k17": TWO_K17_THEME,
    "summer-camp": SUMMER_CAMP_THEME,
    "alye-parusa": ALYE_PARUSA_THEME,
    "jara": JARA_THEME,
    "world-cup-final": WORLD_CUP_FINAL_THEME,
    "sunset-palms": SUNSET_PALMS_THEME,
    "spiderverse": SPIDERVERSE_THEME,
    "vse-svoi": VSE_SVOI_THEME,
}

# Default theme
DEFAULT_THEME = "brainrot"


def get_current_theme() -> PhotoboothTheme:
    """Get the currently active theme based on environment variable.

    Set PHOTOBOOTH_THEME environment variable to switch themes:
    - export PHOTOBOOTH_THEME=boilingroom
    - export PHOTOBOOTH_THEME=tripvenice
    - export PHOTOBOOTH_THEME=malchishnik
    - export PHOTOBOOTH_THEME=feyphoria
    - export PHOTOBOOTH_THEME=fiesta
    - export PHOTOBOOTH_THEME=vnvnc-bday

    Returns:
        PhotoboothTheme instance for the active theme
    """
    from artifact.modes.club_theme_schedule import scheduled_theme
    theme_id = scheduled_theme() or os.environ.get("PHOTOBOOTH_THEME", DEFAULT_THEME).lower()

    if theme_id not in THEMES:
        # Fallback to default if invalid theme specified
        theme_id = DEFAULT_THEME

    return THEMES[theme_id]


def get_theme_by_id(theme_id: str) -> PhotoboothTheme:
    """Get a specific theme by ID.

    Args:
        theme_id: Theme identifier (e.g., "boilingroom", "tripvenice")

    Returns:
        PhotoboothTheme instance
    """
    return THEMES.get(theme_id.lower(), THEMES[DEFAULT_THEME])


def list_available_themes() -> List[str]:
    """List all available theme IDs.

    Returns:
        List of theme identifiers
    """
    return list(THEMES.keys())
