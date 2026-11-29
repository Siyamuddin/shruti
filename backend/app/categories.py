import unicodedata
from typing import Literal

Category = Literal[
    "latest",
    "bangladesh",
    "politics",
    "international",
    "economy",
    "sports",
    "technology",
    "entertainment",
    "health",
    "education",
    "science",
    "opinion",
]
CATEGORIES = (
    ("latest", "সর্বশেষ", "Latest"),
    ("bangladesh", "বাংলাদেশ", "Bangladesh"),
    ("politics", "রাজনীতি", "Politics"),
    ("international", "আন্তর্জাতিক", "International"),
    ("economy", "অর্থনীতি", "Economy"),
    ("sports", "খেলাধুলা", "Sports"),
    ("technology", "প্রযুক্তি", "Technology"),
    ("entertainment", "বিনোদন", "Entertainment"),
    ("health", "স্বাস্থ্য", "Health"),
    ("education", "শিক্ষা", "Education"),
    ("science", "বিজ্ঞান", "Science"),
    ("opinion", "মতামত", "Opinion"),
)
ALIASES = {
    "bangladesh": (
        "জাতীয়",
        "জাতীয়",
        "সারাদেশ",
        "দেশজুড়ে",
        "দেশের খবর",
        "national",
        "country",
        "crime",
        "capital",
        "জেলা",
    ),
    "politics": ("রাজনৈতিক", "নির্বাচন", "election", "political"),
    "international": ("বিশ্ব", "বিদেশ", "world", "global", "asia", "middle east"),
    "economy": ("বাণিজ্য", "ব্যবসা", "অর্থ-বাণিজ্য", "business", "commerce", "finance", "economics"),
    "sports": ("খেলা", "ক্রিকেট", "ফুটবল", "sport", "cricket", "football"),
    "technology": ("আইটি", "তথ্যপ্রযুক্তি", "প্রযুক্তির খবর", "tech", "ict"),
    "entertainment": ("সিনেমা", "চলচ্চিত্র", "bollywood", "culture"),
    "health": ("চিকিৎসা", "healthcare", "medicine"),
    "education": ("ক্যাম্পাস", "ভর্তি", "campus"),
    "science": ("গবেষণা", "মহাকাশ", "space"),
    "opinion": ("সম্পাদকীয়", "সম্পাদকীয়", "কলাম", "editorial", "column", "analysis"),
}


def normalize(value: str) -> str:
    normalized = unicodedata.normalize("NFC", value)
    return " ".join(
        "".join(c for c in normalized if unicodedata.category(c) != "Cf" or c in "‌‍").split()
    )


def category_for(tags: list[str], path: str) -> str:
    mapping = {
        normalize(alias).casefold(): slug
        for slug, bn, en in CATEGORIES
        for alias in (slug, bn, en, *ALIASES.get(slug, ()))
    }
    for tag in [*tags, *path.split("/")[:4]]:
        if (mapped := mapping.get(normalize(tag).casefold())) and mapped != "latest":
            return mapped
    return "latest"
