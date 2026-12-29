"""The packed goods and posters of the supermarket, all invented brands: shared by winkel_etiket.py (labels) and winkelpakken.py (models)."""
# name: kind, (w, d, h) in m (bottle and jar: w = diameter), brand, line under it, background top and bottom, brand colour, photo, (across, deep, high)
WAREN = {
    "granen_a": ("box", (0.19, 0.06, 0.28), "Knappert", "honing ontbijtgranen", "#f7b500", "#e67800", "#7a1500", "granen", (5, 4, 1)),
    "granen_b": ("box", (0.19, 0.06, 0.28), "Choco Bonk", "chocolade ontbijt", "#5b2a86", "#2b0f4a", "#ffd23c", "chocolade", (5, 4, 1)),
    "granen_c": ("box", (0.19, 0.06, 0.28), "Vroege Vogel", "muesli met fruit", "#1f8f6a", "#0c4f3c", "#ffffff", "granaatappels", (5, 4, 1)),
    "pasta": ("box", (0.12, 0.05, 0.20), "Nonna Rosa", "penne rigate", "#0f3f8c", "#07235a", "#ffffff", "pasta", (8, 6, 1)),
    "pasta_b": ("box", (0.12, 0.05, 0.20), "Nonna Rosa", "volkoren penne", "#8a1c1c", "#4d0b0b", "#ffe9b8", "pasta", (8, 6, 1)),
    "thee": ("box", (0.14, 0.07, 0.08), "Theetijd", "citroen, 20 zakjes", "#ffe14a", "#f0b400", "#1d5b2c", "citroenen", (7, 5, 3)),
    "thee_b": ("box", (0.14, 0.07, 0.08), "Theetijd", "groene thee limoen", "#b9dd5c", "#5f9a22", "#17401f", "limoenen", (7, 5, 3)),
    "koffie": ("box", (0.09, 0.065, 0.16), "Zwart Goud", "gemalen koffie", "#b3141b", "#5e060a", "#f7d98a", "koffie", (10, 5, 1)),
    "koffie_b": ("box", (0.09, 0.065, 0.16), "Zwart Goud", "decafe", "#1c5d9c", "#0a2c52", "#f7d98a", "koffie", (10, 5, 1)),
    "chocolade": ("box", (0.08, 0.014, 0.17), "De Reep", "puur 72%", "#3a1a10", "#150703", "#f2b84b", "chocolade", (11, 14, 1)),
    "chocolade_b": ("box", (0.08, 0.014, 0.17), "De Reep", "melk", "#d6322c", "#8d1210", "#ffffff", "chocolade", (11, 14, 1)),
    "taartmix": ("box", (0.15, 0.06, 0.21), "Oma Toos", "mix voor worteltaart", "#f6a5b8", "#e0607f", "#ffffff", "taart", (6, 5, 1)),
    "pizza": ("box", (0.27, 0.03, 0.27), "Da Beppe", "broodjes uit de oven", "#22262b", "#0a0c0e", "#ff5a36", "broodjes", (3, 8, 1)),
    "vriesfruit": ("bag", (0.20, 0.07, 0.27), "IJsvers", "appelpartjes", "#6cc5ec", "#1a6fb5", "#ffffff", "appels", (5, 4, 1)),
    "friet": ("bag", (0.20, 0.07, 0.27), "Knapfriet", "zoete aardappel", "#d9341f", "#8c1509", "#ffe14a", "aardappels", (5, 4, 1)),
    "chips_a": ("bag", (0.21, 0.08, 0.30), "Kraak", "naturel zout", "#f3cf1b", "#d99a00", "#b5121b", "chips", (4, 4, 1)),
    "chips_b": ("bag", (0.21, 0.08, 0.30), "Kraak", "paprika", "#e2331e", "#9d1208", "#ffffff", "chips", (4, 4, 1)),
    "chips_c": ("bag", (0.21, 0.08, 0.30), "Kraak", "ui en bieslook", "#3fa34d", "#176128", "#ffffff", "uien", (4, 4, 1)),
    "cola": ("bottle", (0.088, 0.088, 0.33), "Bruiskola", "met prik", "#c4161c", "#7c070b", "#ffffff", "cola", (10, 4, 1)),
    "sinas": ("bottle", (0.088, 0.088, 0.33), "Zonnig", "sinaasappel en citroen", "#ff9a1f", "#e85f00", "#ffffff", "citroenen", (10, 4, 1)),
    "limo": ("bottle", (0.088, 0.088, 0.33), "Limofris", "limoen", "#8fd04b", "#2f8f2a", "#ffffff", "limoenen", (10, 4, 1)),
    "water": ("bottle", (0.080, 0.080, 0.30), "Duinbron", "bronwater", "#d7efff", "#3a93d6", "#0a3f7a", None, (11, 4, 1)),
    "appelmoes": ("jar", (0.090, 0.090, 0.16), "Tante Greet", "appelmoes", "#fff3d1", "#f1d38a", "#a3151c", "appels", (10, 4, 1)),
    "jam": ("jar", (0.075, 0.075, 0.10), "Tante Greet", "granaatappeljam", "#fff3d1", "#f3b9c0", "#8c1230", "granaatappels", (12, 5, 2)),
    "zilveruitjes": ("jar", (0.080, 0.080, 0.13), "Zuur en Zo", "zoetzure uien", "#e9f2c8", "#b7cf6b", "#2c5318", "uien", (11, 4, 1)),
    "yoghurt": ("tub", (0.095, 0.095, 0.11), "Weidegroen", "yoghurt kiwi", "#ffffff", "#a9dc8c", "#1f7a3a", "kiwis", (9, 4, 2)),
    "yoghurt_b": ("tub", (0.095, 0.095, 0.11), "Weidegroen", "yoghurt banaan", "#ffffff", "#ffe27a", "#b06a00", "bananen", (9, 4, 2)),
    "wc_papier": ("box", (0.24, 0.12, 0.24), "Wolkje", "zacht toiletpapier", "#eaf4ff", "#7fb4e6", "#1b4f9c", None, (4, 3, 1)),
    "wasmiddel": ("box", (0.18, 0.09, 0.25), "Helder", "wasmiddel citroen", "#1fb6c9", "#0a5f9e", "#ffffff", "citroenen", (5, 3, 1)),
}
# wall photos (2.4 x 1.2 m): photos next to each other, text, background
FOTOWAND = {"groente": (("appels", "limoenen", "bananen"), "Elke dag vers", "#23391f"), "fruit": (("granaatappels", "citroenen", "kiwis"), "Sappig en rijp", "#5a1420"),
            "bakker": (("croissants", "broodjes", "taart"), "Warm uit de oven", "#4a2a12"), "kaas": (("kaas", "peren", "kaas"), "Kaas van de boer", "#5c3a08"),
            "koffie": (("koffie", "chocolade", "aardbeientaart"), "Tijd voor koffie", "#1d1310"), "drank": (("cola", "citroenen", "limoenen"), "IJskoud het lekkerst", "#0c2f4f")}
# price cards (0.6 x 0.8 m): photo, words, price
PRIJS = {"appels": ("appels", "Appels", "1,49"), "bananen": ("bananen", "Bananen", "0,99"), "kaas": ("kaas", "Jong belegen", "4,99"), "chips": ("chips", "Kraak chips", "1+1"),
         "cola": ("cola", "Bruiskola", "2,00"), "koffie": ("koffie", "Zwart Goud", "3,79"), "croissants": ("croissants", "Croissants", "4 voor 2,-"), "granen": ("granen", "Knappert", "1,89")}
