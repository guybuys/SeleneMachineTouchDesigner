# Runtime for /project1/selene. Loaded by the runtime Text DAT.
# TouchDesigner provides op, project, absTime.

import importlib.util
import os
import traceback


ROOT = "/project1/selene"
# Zelfde logo als logo_ascii.txt. De figlet-C van MACHINE las op de buis als een O.
BANNER_LINES = [
    "  _____ _____ _     _____ _   _ _____",
    " / ____| ____| |   | ____| \\ | | ____|",
    " \\___ \\|  _| | |   |  _| |  \\| |  _|",
    "  ___) | |___| |___| |___| |\\  | |___",
    " |____/|_____|_____|_____|_| \\_|_____|",
    "",
    "           M A C H I N E",
]
TITLE_HOLD = 1.8
BOOT_LINES = [
    "BIOS 1.0",
    "PHOSPHOR TUBE ........ OK",
    "VECTOR MEMORY ........ 64K",
    "AUDIO BUS ............ OK",
    "OSC LISTENER ......... ARM",
    "SHOW LINK ............ STANDBY",
    "",
    "READY",
]

STATE = {
    "started": False,
    "song_id": "",
    "playlist": None,
    "playlist_mtime": None,
    "playlist_error": "",
    "boot_started": 0.0,
    "boot_done": False,
    "title_was_only": False,
    "power_was_on": True,
    "last_mode": "",
    "beat_time": -1000.0,
    "beat_period": 0.8,
    "flash": 0.0,
    "power": 1.0,
    "power_target": 1.0,
    "last_tick": 0.0,
    "trigger": 0.0,
    "audio_fallback": False,
    "showlib": None,
}


def _now():
    return float(absTime.seconds)


def _comp():
    return op(ROOT)


def _log(message):
    print("[selene] " + str(message))
    status = op(ROOT + "/status")
    if status is not None:
        status.text = str(message)


def _load_showlib():
    if STATE["showlib"] is not None:
        return STATE["showlib"]
    path = os.path.join(project.folder, "scripts", "selene_show.py")
    spec = importlib.util.spec_from_file_location("selene_show", path)
    if spec is None or spec.loader is None:
        raise RuntimeError("Kan scripts/selene_show.py niet laden.")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    STATE["showlib"] = module
    return module


def _playlist_path():
    comp = _comp()
    custom = ""
    if comp is not None and hasattr(comp.par, "Playlist"):
        custom = str(comp.par.Playlist.eval()).strip()
    if custom:
        if os.path.isabs(custom):
            return custom
        return os.path.join(project.folder, custom)
    return os.path.join(project.folder, "playlists", "selene.json")


def reload_playlist(force=False):
    lib = _load_showlib()
    path = _playlist_path()
    try:
        mtime = os.path.getmtime(path)
    except OSError:
        mtime = None
    if not force and mtime is not None and mtime == STATE["playlist_mtime"] and STATE["playlist"]:
        return STATE["playlist"]
    try:
        playlist = lib.load_playlist(path)
        STATE["playlist"] = playlist
        STATE["playlist_mtime"] = mtime
        STATE["playlist_error"] = ""
        _log("Playlist geladen: %s (%d songs)" % (playlist["show"], len(playlist["songs"])))
    except Exception as exc:
        STATE["playlist_error"] = str(exc)
        if STATE["playlist"] is None:
            STATE["playlist"] = lib.default_playlist()
            _log("Playlist onbruikbaar, interne lijst blijft actief: %s" % exc)
        else:
            _log("Playlist niet herladen, vorige lijst blijft actief: %s" % exc)
    return STATE["playlist"]


def _set_par(name, value):
    comp = _comp()
    if comp is None or not hasattr(comp.par, name):
        return
    getattr(comp.par, name).val = value


def _apply_song(song, restart_boot=True):
    STATE["song_id"] = song["id"]
    _set_par("Mode", song["mode"])
    _set_par("Barrel", song["barrel"])
    _set_par("Roll", song["roll"])
    if song["mode"] == "terminal" and restart_boot:
        _restart_boot()
    _reset_trails()


def _restart_boot():
    STATE["boot_started"] = _now()
    STATE["boot_done"] = False


def _reset_trails():
    feedback = op(ROOT + "/fx/phosphor")
    if feedback is not None and hasattr(feedback.par, "resetpulse"):
        feedback.par.resetpulse.pulse()


def current_song():
    playlist = STATE["playlist"] or reload_playlist()
    for song in playlist["songs"]:
        if song["id"] == STATE["song_id"]:
            return song
    return playlist["songs"][0]


def apply_command(command):
    if not command:
        return
    lib = _load_showlib()
    kind = command["type"]
    comp = _comp()
    if comp is None:
        return

    if kind == "mode":
        _set_par("Mode", command["mode"])
        if command["mode"] == "terminal":
            _restart_boot()
        _reset_trails()
        return

    if kind == "song":
        song = lib.find_song(reload_playlist(), command["token"])
        if song is None:
            _log("Onbekende song genegeerd: %s" % command["token"])
            return
        _apply_song(song)
        return

    if kind in ("next", "prev"):
        playlist = reload_playlist()
        direction = 1 if kind == "next" else -1
        song = lib.step_song(playlist, STATE["song_id"] or playlist["songs"][0]["id"], direction)
        _apply_song(song)
        return

    if kind == "kick":
        now = _now()
        previous = STATE["beat_time"]
        if previous > 0.0:
            gap = now - previous
            if 0.28 <= gap <= 1.6:
                STATE["beat_period"] = gap
        STATE["beat_time"] = now
        return

    if kind == "snare":
        STATE["flash"] = 1.0
        return

    if kind == "barrel":
        on = command["on"]
        if on is None:
            on = not bool(comp.par.Barrel.eval())
        _set_par("Barrel", bool(on))
        return

    if kind == "roll":
        on = command["on"]
        if on is None:
            on = not bool(comp.par.Roll.eval())
        _set_par("Roll", bool(on))
        return

    if kind == "power":
        on = command["on"]
        if on is None:
            on = STATE["power_target"] < 0.5
        STATE["power_target"] = 1.0 if on else 0.0
        _set_par("Power", bool(on))
        return

    if kind == "audio":
        _set_par("Audiosource", command["source"])
        return

    if kind == "audio_toggle":
        current = str(comp.par.Audiosource.eval())
        _set_par("Audiosource", "device" if current == "test" else "test")
        return

    if kind == "screen":
        open_screen()
        return


def handle_key(key, state):
    if not state:
        return
    try:
        lib = _load_showlib()
        apply_command(lib.parse_key(key))
    except Exception:
        _log(traceback.format_exc())


def handle_osc(address, args):
    try:
        lib = _load_showlib()
        command = lib.parse_osc(address, list(args or []))
        if command is None:
            return
        apply_command(command)
    except Exception:
        _log(traceback.format_exc())


def handle_pulse(name):
    try:
        if name == "Openscreen":
            open_screen()
        elif name == "Reload":
            reload_playlist(force=True)
            _apply_song(current_song())
        elif name == "Kick":
            apply_command({"type": "kick"})
        elif name == "Reboot":
            _restart_boot()
    except Exception:
        _log(traceback.format_exc())


def open_screen():
    window = op(ROOT + "/screen")
    if window is None:
        return
    window.par.winopen.pulse()


def _uniform(glsl, name, *values):
    if glsl is None:
        return
    blocks = 0
    try:
        blocks = int(glsl.seq.vec.numBlocks)
    except Exception:
        blocks = 8
    for index in range(max(blocks, 1)):
        name_par = getattr(glsl.par, "vec%dname" % index, None)
        if name_par is None:
            continue
        if str(name_par.eval()) != name:
            continue
        axes = "xyzw"
        for axis, value in zip(axes, values):
            value_par = getattr(glsl.par, "vec%dvalue%s" % (index, axis), None)
            if value_par is not None:
                value_par.val = float(value)
        return


def _update_trigger():
    trail = op(ROOT + "/audio/trail")
    if trail is None or trail.numSamples < 4 or trail.numChans < 1:
        return
    try:
        values = trail.chan(0).vals
    except Exception:
        return
    previous = values[0]
    for index in range(1, len(values)):
        current = values[index]
        if previous < 0.0 and current >= 0.0:
            STATE["trigger"] = index / float(len(values))
            return
        previous = current


def _banner_text():
    # De titel staat meteen leesbaar. De bootregels volgen pas na TITLE_HOLD.
    return "\n".join(BANNER_LINES)


def _title_only():
    return (_now() - STATE["boot_started"]) < TITLE_HOLD


def _place_banner(banner, intro):
    if banner is None:
        return
    # Deze Text TOP gebruikt linksboven als anker. Centreer daarom zelf,
    # anders schuift de titel links van het beeld.
    banner.par.alignx = "left"
    banner.par.aligny = "top"
    banner.par.fontsizex = 32 if intro else 26
    if not intro:
        banner.par.position1 = 36
        banner.par.position2 = -36
        return
    try:
        banner.cook(force=True)
        width = float(banner.textWidth)
        height = float(banner.textHeight)
    except Exception:
        width = 920.0
        height = 220.0
    banner.par.position1 = max(12.0, (1024.0 - width) * 0.5)
    # Grotere Y schuift omhoog. Een negatieve waarde laat de titel zakken.
    banner.par.position2 = -max(24.0, (768.0 - height) * 0.42)


def _terminal_text():
    elapsed = max(0.0, _now() - STATE["boot_started"] - TITLE_HOLD)
    if elapsed <= 0.0:
        return ""
    chars_per_second = 42.0
    budget = int(elapsed * chars_per_second)
    lines = []
    used = 0
    finished = True
    for line in BOOT_LINES:
        if used >= budget:
            finished = False
            break
        remain = budget - used
        if remain >= len(line) + 1:
            lines.append(line)
            used += len(line) + 1
        else:
            lines.append(line[:remain])
            finished = False
            break
    if finished:
        STATE["boot_done"] = True
        song = current_song()
        comp = _comp()
        mode = str(comp.par.Mode.eval()) if comp is not None else "terminal"
        audio = str(comp.par.Audiosource.eval()) if comp is not None else "test"
        if STATE["audio_fallback"]:
            audio = "test (ingang viel weg)"
        port = int(comp.par.Oscport.eval()) if comp is not None else 9000
        lines = list(BOOT_LINES)
        lines.extend(
            [
                "",
                "SHOW   %s" % (STATE["playlist"] or {}).get("show", "Selene"),
                "SONG   %s" % song["title"],
                "MODE   %s" % mode.upper(),
                "AUDIO  %s" % audio.upper(),
                "OSC    UDP %d" % port,
                "KICK   %s" % ("SYNC" if _now() - STATE["beat_time"] < 2.0 else "WAIT"),
            ]
        )
        if STATE["playlist_error"]:
            lines.append("PLAYLIST  CHECK FILE")
        if int(_now() * 2.0) % 2 == 0:
            lines.append(">")
        else:
            lines.append("> _")
    return "\n".join(lines)


def _update_audio(comp):
    source = str(comp.par.Audiosource.eval())
    device = op(ROOT + "/audio/device")
    switch = op(ROOT + "/audio/source")
    gain = op(ROOT + "/audio/gain")
    want_device = source == "device"
    if device is not None:
        device.par.active = want_device
    fallback = False
    if want_device and device is not None:
        try:
            error_text = device.errors()
        except Exception:
            error_text = ""
        if error_text:
            fallback = True
            want_device = False
    STATE["audio_fallback"] = fallback
    if switch is not None:
        switch.par.index = 1 if want_device else 0
    if gain is not None and hasattr(comp.par, "Scopegain"):
        gain.par.gain = float(comp.par.Scopegain.eval())


def _update_look(comp, dt):
    mode = str(comp.par.Mode.eval())
    if mode != STATE["last_mode"]:
        if mode == "terminal":
            _restart_boot()
        _reset_trails()
        STATE["last_mode"] = mode

    modes = {"terminal": 0, "scope": 1, "heartbeat": 2}
    switch = op(ROOT + "/modes/switch")
    if switch is not None:
        switch.par.index = modes.get(mode, 0)

    decay = op(ROOT + "/fx/decay")
    if decay is not None:
        # Terminal stays readable. Scope and heartbeat keep a short phosphor tail.
        # Brightness fades the previous frame. Opacity alone would not dim an Add composite.
        decay.par.brightness1 = 0.22 if mode == "terminal" else 0.78

    target = 1.0 if bool(comp.par.Power.eval()) else 0.0
    if target > 0.5 and not STATE["power_was_on"] and mode == "terminal":
        _restart_boot()
    STATE["power_was_on"] = target > 0.5
    STATE["power_target"] = target
    if STATE["power"] < target:
        STATE["power"] = min(target, STATE["power"] + dt / 0.55)
    elif STATE["power"] > target:
        STATE["power"] = max(target, STATE["power"] - dt / 0.7)

    STATE["flash"] = max(0.0, STATE["flash"] - dt * 3.5)

    scope = op(ROOT + "/modes/scope_draw")
    heart = op(ROOT + "/modes/heart_draw")
    tube = op(ROOT + "/fx/tube")
    _uniform(scope, "uTrig", STATE["trigger"])
    _uniform(scope, "uGain", 1.0)
    beat_age = _now() - STATE["beat_time"]
    _uniform(heart, "uTime", _now())
    _uniform(heart, "uBeatAge", beat_age)
    _uniform(heart, "uPeriod", STATE["beat_period"])
    _uniform(heart, "uFlash", STATE["flash"])
    _uniform(tube, "uTime", _now())
    barrel_amount = 0.0
    if bool(comp.par.Barrel.eval()):
        barrel_amount = 0.10
        if hasattr(comp.par, "Barrelamount"):
            barrel_amount = float(comp.par.Barrelamount.eval())
    _uniform(tube, "uBarrel", barrel_amount)
    _uniform(tube, "uRoll", 1.0 if bool(comp.par.Roll.eval()) else 0.0)
    _uniform(tube, "uPower", STATE["power"])
    _uniform(tube, "uFlash", STATE["flash"])

    banner = op(ROOT + "/modes/terminal_banner")
    text = op(ROOT + "/modes/terminal_text")
    if mode == "terminal":
        intro = _title_only()
        if STATE["title_was_only"] and not intro:
            _reset_trails()
        STATE["title_was_only"] = intro
        if banner is not None:
            banner.par.text = _banner_text()
            _place_banner(banner, intro)
        if text is not None:
            text.par.text = _terminal_text()
            if banner is not None and not intro:
                try:
                    text.par.position2 = float(banner.par.position2.eval()) - float(banner.textHeight) - 28.0
                except Exception:
                    text.par.position2 = -250

    osc = op(ROOT + "/io/oscin")
    if osc is not None and hasattr(comp.par, "Oscport"):
        port = int(comp.par.Oscport.eval())
        if int(osc.par.port.eval()) != port:
            osc.par.port = port


def start():
    try:
        STATE["started"] = True
        STATE["last_tick"] = _now()
        STATE["beat_time"] = -1000.0
        reload_playlist(force=True)
        song = current_song()
        _apply_song(song)
        _set_par("Power", True)
        STATE["power"] = 1.0
        STATE["power_target"] = 1.0
        _log("Selene Machine klaar. Toetsen: 1 2 3, B, R, P, K, [ ]")
    except Exception:
        _log(traceback.format_exc())


def tick():
    comp = _comp()
    if comp is None:
        return
    if not STATE["started"]:
        start()
    now = _now()
    dt = max(0.0, min(0.1, now - STATE["last_tick"]))
    STATE["last_tick"] = now
    try:
        reload_playlist(force=False)
        _update_audio(comp)
        if str(comp.par.Mode.eval()) == "scope":
            _update_trigger()
        _update_look(comp, dt)
    except Exception:
        _log(traceback.format_exc())
