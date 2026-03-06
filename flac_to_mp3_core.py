from __future__ import annotations

import io
import logging
import os
from dataclasses import dataclass
from pathlib import Path
from typing import Callable, Iterable, Optional

from mutagen.flac import FLAC
from mutagen.id3 import APIC, ID3, TALB, TCON, TDRC, TIT2, TPE1, TPE2, TRCK, TPOS, TYER, ID3NoHeaderError
from mutagen.mp3 import MP3
from pydub import AudioSegment
from PIL import Image

LOGGER = logging.getLogger("flac_to_mp3")

GENRE_MAP = {
    "Blues": 0, "Classic Rock": 1, "Country": 2, "Dance": 3, "Disco": 4,
    "Funk": 5, "Grunge": 6, "Hip-Hop": 7, "Jazz": 8, "Metal": 9,
    "New Age": 10, "Oldies": 11, "Other": 12, "Pop": 13, "R&B": 14,
    "Rap": 15, "Reggae": 16, "Rock": 17, "Techno": 18, "Industrial": 19,
    "Alternative": 20, "Ska": 21, "Death Metal": 22, "Pranks": 23,
    "Soundtrack": 24, "Euro-Techno": 25, "Ambient": 26, "Trip-Hop": 27,
    "Vocal": 28, "Jazz+Funk": 29, "Fusion": 30, "Trance": 31,
    "Classical": 32, "Instrumental": 33, "Acid": 34, "House": 35,
    "Game": 36, "Sound Clip": 37, "Gospel": 38, "Noise": 39, "AlternRock": 40,
}


class ConversionError(Exception):
    pass


@dataclass
class ConversionOptions:
    input_path: Path
    output_dir: Optional[Path] = None
    recursive: bool = True
    bitrate: str = "320k"
    overwrite: bool = False
    default_genre: str = "Other"
    default_year: str = ""


@dataclass
class ConversionResult:
    source: Path
    destination: Optional[Path]
    status: str
    message: str


def resize_cover(image_data: bytes, max_size_kb: int = 200) -> bytes:
    img = Image.open(io.BytesIO(image_data)).convert("RGB")
    img.thumbnail((600, 600), Image.Resampling.LANCZOS)
    output = io.BytesIO()
    img.save(output, format="JPEG", quality=88)
    data = output.getvalue()
    limit = max_size_kb * 1024
    while len(data) > limit:
        quality = max(15, int(88 * (limit / len(data))))
        output = io.BytesIO()
        img.save(output, format="JPEG", quality=quality)
        data = output.getvalue()
    return data


def _safe_first(values: Iterable[str], default: str = "") -> str:
    for value in values:
        if value is None:
            continue
        text = str(value).strip()
        if text:
            return text
    return default


def set_id3v1_genre_number(mp3_path: Path, genre_number: int) -> None:
    audio = MP3(mp3_path)
    audio.save(v1=2, v2_version=3)
    with open(mp3_path, "r+b") as file_obj:
        file_obj.seek(-128, os.SEEK_END)
        tag_data = bytearray(file_obj.read(128))
        if tag_data[0:3] == b"TAG":
            tag_data[127] = genre_number
            file_obj.seek(-128, os.SEEK_END)
            file_obj.write(tag_data)


def _extract_year(audio: FLAC, default_year: str = "") -> str:
    date_value = _safe_first(audio.get("date", []), default_year)
    if len(date_value) >= 4 and date_value[:4].isdigit():
        return date_value[:4]
    return default_year


def _should_skip_file(path: Path) -> bool:
    name = path.name
    return (
        name.startswith("._")
        or name.startswith(".")
        or name.lower() in {"thumbs.db", "desktop.ini"}
    )


def _collect_flac_files(input_path: Path, recursive: bool = True) -> list[Path]:
    if input_path.is_file():
        if input_path.suffix.lower() != ".flac" or _should_skip_file(input_path):
            return []
        return [input_path]
    if not input_path.exists():
        raise FileNotFoundError(f"Path does not exist: {input_path}")
    pattern = "**/*.flac" if recursive else "*.flac"
    return sorted(
        path for path in input_path.glob(pattern)
        if path.is_file() and not _should_skip_file(path)
    )


def convert_file(flac_path: Path, options: ConversionOptions) -> ConversionResult:
    try:
        audio = FLAC(flac_path)
        output_root = options.output_dir or flac_path.parent / "Converted"
        output_root.mkdir(parents=True, exist_ok=True)
        mp3_path = output_root / f"{flac_path.stem}.mp3"

        if mp3_path.exists() and not options.overwrite:
            return ConversionResult(flac_path, mp3_path, "skipped", "Файл уже існує")

        genre_text = _safe_first(audio.get("genre", []), options.default_genre or "Other")
        genre_number = GENRE_MAP.get(genre_text, GENRE_MAP["Other"])
        year = _extract_year(audio, options.default_year)
        cover_data = resize_cover(audio.pictures[0].data) if audio.pictures else None

        sound = AudioSegment.from_file(flac_path, format="flac")
        sound.export(mp3_path, format="mp3", bitrate=options.bitrate)

        try:
            tags = ID3(mp3_path)
        except ID3NoHeaderError:
            tags = ID3()

        title = _safe_first(audio.get("title", []), flac_path.stem)
        artist = _safe_first(audio.get("artist", []), "Unknown Artist")
        album = _safe_first(audio.get("album", []), "")
        album_artist = _safe_first(audio.get("albumartist", []), "")
        track_number = _safe_first(audio.get("tracknumber", []), "")
        disc_number = _safe_first(audio.get("discnumber", []), "")

        tags["TIT2"] = TIT2(encoding=3, text=title)
        tags["TPE1"] = TPE1(encoding=3, text=artist)
        if album:
            tags["TALB"] = TALB(encoding=3, text=album)
        if album_artist:
            tags["TPE2"] = TPE2(encoding=3, text=album_artist)
        if track_number:
            tags["TRCK"] = TRCK(encoding=3, text=track_number)
        if disc_number:
            tags["TPOS"] = TPOS(encoding=3, text=disc_number)
        if year:
            tags["TYER"] = TYER(encoding=3, text=year)
            tags["TDRC"] = TDRC(encoding=3, text=year)
        tags["TCON"] = TCON(encoding=3, text=genre_text)

        if cover_data:
            tags["APIC"] = APIC(
                encoding=3,
                mime="image/jpeg",
                type=3,
                desc="Cover",
                data=cover_data,
            )

        tags.save(mp3_path, v1=2, v2_version=3)
        set_id3v1_genre_number(mp3_path, genre_number)
        return ConversionResult(flac_path, mp3_path, "ok", "Конвертацію завершено")
    except Exception as exc:  # noqa: BLE001
        LOGGER.exception("Помилка конвертації %s", flac_path)
        return ConversionResult(flac_path, None, "error", str(exc))


def convert_path(
    options: ConversionOptions,
    progress_callback: Optional[Callable[[int, int, ConversionResult], None]] = None,
) -> list[ConversionResult]:
    files = _collect_flac_files(options.input_path, recursive=options.recursive)
    if not files:
        raise ConversionError("FLAC-файли не знайдено")

    results: list[ConversionResult] = []
    total = len(files)
    for index, file_path in enumerate(files, start=1):
        result = convert_file(file_path, options)
        results.append(result)
        if progress_callback:
            progress_callback(index, total, result)
    return results
