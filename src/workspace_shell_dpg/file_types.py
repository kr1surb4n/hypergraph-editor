# Says by its name what type a file is: in a word or two, and with a colour. The file itself is not opened.

from __future__ import annotations

from dataclasses import dataclass

Color = tuple[int, int, int, int]

# An ending with more letters than this is part of the name.
LONGEST_ENDING = 8


@dataclass(frozen=True)
class FileType:
    words: str
    color: Color


# The types: words, colour, and the endings that mean them.
_TYPES = (
    ("Python", "#4b8bd0", "py pyw pyi"), ("Notebook", "#e08a3c", "ipynb"), ("C", "#7a8fd6", "c"), ("C header", "#9aa6d8", "h"),
    ("C++", "#5f7fe0", "cc cpp cxx c++"), ("C++ header", "#8c9ee6", "hh hpp hxx h++ inl ipp tpp"), ("Java", "#d8794a", "java"), ("Rust", "#c98a68", "rs"),
    ("Go", "#4fc0dc", "go"), ("PHP", "#8f8fd0", "php phtml"), ("Ruby", "#d05050", "rb"), ("C#", "#6fb05a", "cs"), ("Kotlin", "#b07be0", "kt kts"), ("Swift", "#f07848", "swift"),
    ("JavaScript", "#e6cf4a", "js mjs cjs jsx"), ("TypeScript", "#4a90d8", "ts tsx mts"), ("Shell script", "#7fcf6a", "sh bash zsh fish ksh"), ("Assembly", "#9a8a6a", "asm s"),
    ("HTML", "#e8703c", "html htm xhtml"), ("CSS", "#9a6fd8", "css scss sass less"), ("XML", "#d8a050", "xml xsd xsl xslt rss atom ui"), ("JSON", "#c8b85a", "json jsonl geojson"),
    ("YAML", "#d06a8a", "yaml yml"), ("TOML", "#b08070", "toml"), ("Settings", "#9a9aa6", "ini cfg conf env properties desktop"), ("Markdown", "#6ab0c8", "md markdown mdown mkd"),
    ("Text", "#b8bcc6", "txt text rst log"), ("Table", "#58b888", "csv tsv"), ("Database", "#58a8a0", "db sqlite sqlite3 db3"), ("SQL", "#70a8b8", "sql"),
    ("Picture", "#c87ad0", "png jpg jpeg gif bmp webp tif tiff ico avif heic"), ("Drawing", "#d89ad8", "svg eps"), ("Video", "#e05a70", "mp4 mkv webm avi mov m4v mpg mpeg ogv wmv flv"),
    ("Sound", "#e09a50", "mp3 wav ogg oga flac m4a aac opus wma mid midi"), ("PDF", "#e05048", "pdf"), ("Document", "#5a88d8", "doc docx odt rtf epub"),
    ("Spreadsheet", "#4fae70", "xls xlsx ods"), ("Slides", "#e08850", "ppt pptx odp"), ("Archive", "#a89060", "zip tar gz tgz bz2 tbz2 xz txz 7z rar zst jar whl"),
    ("Font", "#a0a0c0", "ttf otf woff woff2"), ("Compiled", "#80808c", "o so a pyc class dll exe bin"), ("Difference", "#88b070", "diff patch"),
)  # fmt: skip
# Files that are known by their whole name.
_NAMES = {"makefile": ("Makefile", "#c8a878"), "gnumakefile": ("Makefile", "#c8a878"), "dockerfile": ("Dockerfile", "#58a8e0"), "cmakelists.txt": ("CMake", "#70b0a0"), "license": ("License", "#a0a4b0"), "copying": ("License", "#a0a4b0")}
_PLAIN = "#8a90a0"


# Read a colour that is written as #rrggbb.
def _color(code: str) -> Color:
    return (*bytes.fromhex(code[1:]), 255)


_BY_NAME = {name: FileType(words, _color(code)) for name, (words, code) in _NAMES.items()}
_BY_ENDING = {ending: FileType(words, _color(code)) for words, code, endings in _TYPES for ending in endings.split()}


# Say what type a file with this name is.
def type_of(name: str) -> FileType:
    name = name.rstrip("/").rpartition("/")[2].lower()
    if name in _BY_NAME:
        return _BY_NAME[name]
    stem, _dot, ending = name.rpartition(".")
    if not stem or not ending:
        return FileType("file", _color(_PLAIN))
    known = _BY_ENDING.get(ending)
    if known is not None:
        return known
    says_something = ending.isalnum() and len(ending) <= LONGEST_ENDING
    return FileType(f"{ending.upper()} file" if says_something else "file", _color(_PLAIN))
