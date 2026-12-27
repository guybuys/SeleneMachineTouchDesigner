"""Show logic for the Selene Machine screen.

Pure Python so the playlist and OSC rules can be checked without TouchDesigner.
The TouchDesigner runtime imports this file from the project folder.
"""

from __future__ import annotations

import json
from typing import Any


MODES = ("terminal", "scope", "heartbeat")
AUDIO_SOURCES = ("test", "device")

DEFAULT_PLAYLIST = {
    "show": "Selene",
    "songs": [
        {
            "id": "opstart",
            "title": "Opstart",
            "mode": "terminal",
            "barrel": False,
            "roll": False,
        },
        {
            "id": "scoop",
            "title": "Scoop",
            "mode": "scope",
            "barrel": True,
            "roll": False,
        },
        {
            "id": "hartslag",
            "title": "Hartslag",
            "mode": "heartbeat",
            "barrel": False,
            "roll": False,
        },
    ],
}


class ShowError(ValueError):
    """Raised when a playlist file cannot be used."""


def _as_bool(value: Any, default: bool = False) -> bool:
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)) and value in (0, 1):
        return bool(value)
    if isinstance(value, str):
        lowered = value.strip().lower()
        if lowered in ("1", "true", "yes", "on"):
            return True
        if lowered in ("0", "false", "no", "off", ""):
            return False
    return default


def normalize_song(raw: Any, index: int) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ShowError("Song %d is geen object." % (index + 1))
    mode = str(raw.get("mode", "")).strip().lower()
    if mode not in MODES:
        raise ShowError(
            "Song %d heeft een onbekende mode %r. Gebruik: %s."
            % (index + 1, raw.get("mode"), ", ".join(MODES))
        )
    song_id = str(raw.get("id") or "song-%d" % (index + 1)).strip()
    title = str(raw.get("title") or song_id).strip()
    if not song_id:
        raise ShowError("Song %d heeft geen id." % (index + 1))
    return {
        "id": song_id,
        "title": title,
        "mode": mode,
        "barrel": _as_bool(raw.get("barrel"), False),
        "roll": _as_bool(raw.get("roll"), False),
    }


def normalize_playlist(raw: Any) -> dict[str, Any]:
    if not isinstance(raw, dict):
        raise ShowError("De playlist moet een JSON-object zijn.")
    songs_raw = raw.get("songs")
    if not isinstance(songs_raw, list) or not songs_raw:
        raise ShowError("De playlist heeft minstens een song nodig.")
    songs = [normalize_song(song, index) for index, song in enumerate(songs_raw)]
    ids = [song["id"] for song in songs]
    if len(ids) != len(set(ids)):
        raise ShowError("Song-ids in de playlist moeten uniek zijn.")
    show = str(raw.get("show") or "Selene").strip() or "Selene"
    return {"show": show, "songs": songs}


def load_playlist(path: str) -> dict[str, Any]:
    with open(path, encoding="utf-8") as handle:
        raw = json.load(handle)
    return normalize_playlist(raw)


def default_playlist() -> dict[str, Any]:
    return normalize_playlist(DEFAULT_PLAYLIST)


def find_song(playlist: dict[str, Any], token: Any) -> dict[str, Any] | None:
    songs = playlist["songs"]
    if isinstance(token, bool):
        return None
    if isinstance(token, (int, float)) and float(token).is_integer():
        index = int(token)
        if 0 <= index < len(songs):
            return songs[index]
        return None
    text = str(token).strip()
    if not text:
        return None
    if text.isdigit():
        return find_song(playlist, int(text))
    lowered = text.lower()
    for song in songs:
        if song["id"].lower() == lowered or song["title"].lower() == lowered:
            return song
    return None


def step_song(playlist: dict[str, Any], current_id: str, direction: int) -> dict[str, Any]:
    songs = playlist["songs"]
    ids = [song["id"] for song in songs]
    try:
        index = ids.index(current_id)
    except ValueError:
        index = 0
    return songs[(index + direction) % len(songs)]


def _first_arg(args: list[Any]) -> Any:
    if not args:
        return None
    return args[0]


def _truthy_trigger(args: list[Any]) -> bool:
    if not args:
        return True
    value = args[0]
    if isinstance(value, bool):
        return value
    if isinstance(value, (int, float)):
        return float(value) != 0.0
    if isinstance(value, str):
        return value.strip().lower() not in ("", "0", "false", "off", "no")
    return True


def parse_osc(address: str, args: list[Any] | None = None) -> dict[str, Any] | None:
    """Turn one OSC message into a show command.

    Unknown addresses return None so the runtime can ignore them and keep playing.
    """
    args = list(args or [])
    path = (address or "").strip()
    if not path.startswith("/"):
        path = "/" + path
    path = path.rstrip("/") or "/"

    if path in ("/selene/kick", "/kick"):
        return {"type": "kick"} if _truthy_trigger(args) else None
    if path in ("/selene/snare", "/snare"):
        return {"type": "snare"} if _truthy_trigger(args) else None
    if path in ("/selene/next", "/next"):
        return {"type": "next"}
    if path in ("/selene/prev", "/prev"):
        return {"type": "prev"}

    if path in ("/selene/mode", "/mode"):
        mode = str(_first_arg(args) or "").strip().lower()
        if mode in MODES:
            return {"type": "mode", "mode": mode}
        return None

    if path in ("/selene/song", "/song"):
        token = _first_arg(args)
        if token is None:
            return None
        return {"type": "song", "token": token}

    if path in ("/selene/audio", "/audio"):
        source = str(_first_arg(args) or "").strip().lower()
        if source in ("device", "live", "in"):
            return {"type": "audio", "source": "device"}
        if source in ("test", "osc", "internal"):
            return {"type": "audio", "source": "test"}
        return None

    if path in ("/selene/power", "/power"):
        if not args:
            return {"type": "power", "on": None}
        return {"type": "power", "on": _truthy_trigger(args)}

    if path in ("/selene/fx/barrel", "/barrel"):
        if not args:
            return {"type": "barrel", "on": None}
        return {"type": "barrel", "on": _truthy_trigger(args)}

    if path in ("/selene/fx/roll", "/roll"):
        if not args:
            return {"type": "roll", "on": None}
        return {"type": "roll", "on": _truthy_trigger(args)}

    return None


def parse_key(key: str) -> dict[str, Any] | None:
    name = (key or "").strip().lower()
    mapping = {
        "1": {"type": "mode", "mode": "terminal"},
        "2": {"type": "mode", "mode": "scope"},
        "3": {"type": "mode", "mode": "heartbeat"},
        "b": {"type": "barrel", "on": None},
        "r": {"type": "roll", "on": None},
        "p": {"type": "power", "on": None},
        "k": {"type": "kick"},
        "n": {"type": "snare"},
        "a": {"type": "audio_toggle"},
        "[": {"type": "prev"},
        "]": {"type": "next"},
        "left": {"type": "prev"},
        "right": {"type": "next"},
        "o": {"type": "screen"},
    }
    return mapping.get(name)
