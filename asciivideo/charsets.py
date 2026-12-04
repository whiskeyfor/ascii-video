"""Наборы символов (charsets) для ASCII-рендера.

Символы в наборе идут от самого "тёмного" (мало пикселей) к самому
"светлому" (много пикселей). Рендер считает яркость ячейки кадра и берёт
символ по её значению.
"""

from __future__ import annotations

CHARSETS: dict[str, str] = {
    # Классический набор — работает почти с любым шрифтом.
    "standard": " .:-=+*#%@",
    # Более плотный градиент, больше полутонов.
    "dense": " .'`^\",:;Il!i><~+_-?][}{1)(|\\/tfjrxnuvczXYUJCLQ0OZmwqpdbkhao*#MW&8%B@$",
    # Только цифры — стиль "матрицы".
    "binary": " 01",
    # Блочные элементы: заливка вместо штриховки.
    "blocks": " \u2591\u2592\u2593\u2588",
    # Полублоки: сглаженные края, хорошая плотность заливки.
    "halfblocks": " \u2581\u2582\u2583\u2584\u2585\u2586\u2587\u2588",
    # "Матрица": катакан-символы + латиница.
    "matrix": (
        " \u30a2\u30a4\u30a6\u30a8\u30aa\u30ab\u30ad\u30af\u30b1\u30b3\u30b5"
        "\u30b7\u30b9\u30bb\u30bd\u30bf\u30c1\u30c4\u30c6\u30c8\u30ca\u30cb\u30cc\u30cd\u30ce"
        "0123456789"
    ),
    # Пунктир/штриховка — минималистично.
    "dots": " .\u00b7\u2022\u00b0\u25e6\u25cf",
    # Очень контрастный минимализм.
    "minimal": " .:*#",
    # Набор для "светлого" фона (тёмные символы на белом).
    "light": " .,:;irsXA253hMHGS#9B&@",
}

# Короткие алиасы, чтобы было удобно в CLI.
ALIASES: dict[str, str] = {
    "default": "standard",
    "classic": "standard",
    "ascii": "standard",
    "block": "blocks",
    "katakana": "matrix",
    "japan": "matrix",
}


def charset_names() -> list[str]:
    return sorted(CHARSETS)


def resolve_charset(name: str | None) -> str:
    """Вернуть строку символов по имени набора или по самой строке символов.

    Если ``name`` не совпадает с известным набором, он используется как есть —
    так можно передать свой набор прямо в командной строке: ``--charset " .oO@"``.
    """
    if not name:
        return CHARSETS["standard"]
    key = name.strip().lower()
    if key in CHARSETS:
        return CHARSETS[key]
    if key in ALIASES:
        return CHARSETS[ALIASES[key]]
    # Пользователь передал собственный набор символов.
    return name
