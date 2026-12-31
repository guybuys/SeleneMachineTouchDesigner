# Runtime for /project1/selene. Loaded by the runtime Text DAT.
# TouchDesigner provides op, project, absTime.

import importlib.util
import math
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
    "beat_amp": 0.0,
    "beat_strong": -1000.0,
    "bpm_valid": False,
    "heart_trace": None,
    "heart_pos": 0.0,
    "heart_written": 0,
    "heart_pulses": None,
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
        gap = now - previous if previous > 0.0 else 99.0
        # Two sixteenths at about 75 bpm: the pickup is softer, the second hit is the beat.
        amplitude = 1.0 if gap < 0.36 else 0.55
        # Tempo follows the loud hits. The 0.2 s pair and the shorter gap after it are not the beat.
        if amplitude >= 1.0:
            strong_gap = now - STATE["beat_strong"] if STATE["beat_strong"] > 0.0 else 99.0
            if 0.45 <= strong_gap <= 1.8:
                STATE["beat_period"] = strong_gap
                STATE["bpm_valid"] = True
            STATE["beat_strong"] = now
        elif STATE["beat_amp"] < 1.0 and 0.45 <= gap <= 1.8:
            # Spaced single kicks, with no pickup pair, still set the rate.
            STATE["beat_period"] = gap
            STATE["bpm_valid"] = True
        STATE["beat_amp"] = amplitude
        STATE["beat_time"] = now
        _heart_kick(amplitude)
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


def _monitors_dat():
    io = op(ROOT + "/io")
    if io is None:
        return None
    dat = io.op("monitors")
    if dat is None:
        dat = io.create(monitorsDAT, "monitors")
        dat.nodeX = 220
        dat.nodeY = -420
    if hasattr(dat.par, "units"):
        dat.par.units = "native"
    return dat


def _show_monitor():
    # Prefer the external screen. The laptop stays free for the editor.
    dat = _monitors_dat()
    if dat is None:
        return None
    try:
        dat.cook(force=True)
    except Exception:
        return None
    if dat.numRows < 2 or dat.numCols < 2:
        return None
    headers = [str(dat[0, col].val) for col in range(dat.numCols)]
    chosen = None
    fallback = None
    for row in range(1, dat.numRows):
        values = {headers[col]: str(dat[row, col].val) for col in range(dat.numCols)}
        if values.get("name", "").lower() == "bounds" or values.get("monitor", "").lower() == "bounds":
            continue
        try:
            index = int(float(values.get("index", values.get("monitor", row - 1))))
            width = int(float(values.get("width", 0)))
            height = int(float(values.get("height", 0)))
        except ValueError:
            continue
        if width < 640 or height < 480:
            continue
        item = {"index": index, "width": width, "height": height}
        primary = values.get("primary", "0") in ("1", "true", "True")
        if fallback is None or primary:
            fallback = item
        if not primary and chosen is None:
            chosen = item
    return chosen or fallback


def _ensure_screen_fit():
    fx = op(ROOT + "/fx")
    source = op(ROOT + "/fx/out")
    if fx is None or source is None:
        return None
    fit = fx.op("screenfit")
    if fit is None:
        fit = fx.create(fitTOP, "screenfit")
        fit.nodeX = 1320
        fit.nodeY = 40
    if not fit.inputs or fit.inputs[0] != source:
        source.outputConnectors[0].connect(fit.inputConnectors[0])
    if hasattr(fit.par, "fit"):
        fit.par.fit = "fitbest"
    if hasattr(fit.par, "justifyh"):
        fit.par.justifyh = "left"
    if hasattr(fit.par, "justifyv"):
        fit.par.justifyv = "center"
    if hasattr(fit.par, "bgcolorr"):
        fit.par.bgcolorr = 0.0
        fit.par.bgcolorg = 0.0
        fit.par.bgcolorb = 0.0
        fit.par.bgcolora = 1.0
    monitor = _show_monitor()
    width = 1920
    height = 1080
    if monitor is not None:
        width = monitor["width"]
        height = monitor["height"]
    if hasattr(fit.par, "outputresolution"):
        fit.par.outputresolution = "custom"
    if hasattr(fit.par, "resolutionw"):
        fit.par.resolutionw = width
        fit.par.resolutionh = height
    # The laptop preference can shrink every TOP. Ask for the monitor size;
    # a Non-Commercial key still caps the cook at 1280x1280.
    if hasattr(fit.par, "resmult"):
        fit.par.resmult = False
    return fit


def _place_window(window, monitor):
    if window is None:
        return
    fit = _ensure_screen_fit()
    if fit is not None and hasattr(window.par, "winop"):
        window.par.winop = fit.path
    if hasattr(window.par, "borders"):
        window.par.borders = False
    if hasattr(window.par, "ignoretaskbar"):
        window.par.ignoretaskbar = True
    if hasattr(window.par, "dpiscaling"):
        window.par.dpiscaling = "native"
    if hasattr(window.par, "size"):
        window.par.size = "fill"
    if monitor is None:
        return
    if hasattr(window.par, "justifyoffsetto"):
        window.par.justifyoffsetto = "specifydisplay"
    if hasattr(window.par, "display"):
        window.par.display = monitor["index"]
    elif hasattr(window.par, "monitor"):
        window.par.monitor = monitor["index"]
    if hasattr(window.par, "justifyh"):
        window.par.justifyh = "center"
    if hasattr(window.par, "justifyv"):
        window.par.justifyv = "center"


def open_screen():
    window = op(ROOT + "/screen")
    if window is None:
        return
    monitor = _show_monitor()
    _place_window(window, monitor)
    perform = op("/perform")
    if perform is not None:
        _place_window(perform, monitor)
    if hasattr(window.par, "winclose"):
        window.par.winclose.pulse()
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


HEART_SAMPLES = 960
HEART_SWEEP = 6.0
# Shorter than the 0.2 s gap between the two sixteenths, so the pair stays separate.
HEART_PULSE = 0.19


def heart_samples():
    _heart_ready()
    return STATE["heart_trace"]


def heart_head():
    _heart_ready()
    return (STATE["heart_pos"] % HEART_SAMPLES) / float(HEART_SAMPLES)


def heart_bpm():
    if not STATE["bpm_valid"]:
        return -1.0
    if _now() - STATE["beat_time"] > 3.0:
        return -1.0
    period = max(0.3, float(STATE["beat_period"]))
    return 60.0 / period


def _heart_ready():
    if STATE["heart_trace"] is None or len(STATE["heart_trace"]) != HEART_SAMPLES:
        STATE["heart_trace"] = [0.0] * HEART_SAMPLES
        STATE["heart_pos"] = 0.0
        STATE["heart_written"] = 0
        STATE["heart_pulses"] = []


def _heart_kick(amplitude):
    _heart_ready()
    STATE["heart_pulses"].append({"at": STATE["heart_pos"], "amp": float(amplitude)})


def _hump(age, start, duration):
    if duration <= 0.0:
        return 0.0
    phase = (age - start) / duration
    if phase < 0.0 or phase > 1.0:
        return 0.0
    return 0.5 - 0.5 * math.cos(2.0 * math.pi * phase)


def _pulse_value(age, amplitude):
    if age < 0.0 or age > HEART_PULSE:
        return 0.0
    # Compact monitor complex: small Q, R peak, S undershoot, then a short T bump.
    # Raised cosines stay rounded. A needle was unreadable on the slow sweep.
    q_wave = -0.12 * _hump(age, 0.000, 0.022)
    r_wave = 1.00 * _hump(age, 0.012, 0.046)
    s_wave = -0.40 * _hump(age, 0.050, 0.046)
    t_wave = 0.26 * _hump(age, 0.112, 0.072)
    return amplitude * (q_wave + r_wave + s_wave + t_wave)


def _advance_heart(dt):
    _heart_ready()
    STATE["heart_pos"] += max(0.0, dt) / HEART_SWEEP * HEART_SAMPLES
    target = int(STATE["heart_pos"])
    pulses = STATE["heart_pulses"]
    trace = STATE["heart_trace"]
    # Catch up sample by sample so a slow frame still draws a continuous line.
    steps = 0
    while STATE["heart_written"] < target and steps < HEART_SAMPLES:
        index = STATE["heart_written"]
        value = 0.0
        alive = []
        for pulse in pulses:
            age = (index - pulse["at"]) / float(HEART_SAMPLES) * HEART_SWEEP
            value += _pulse_value(age, pulse["amp"])
            if age <= HEART_PULSE + 0.02:
                alive.append(pulse)
        pulses = alive
        trace[index % HEART_SAMPLES] = value
        STATE["heart_written"] = index + 1
        steps += 1
    STATE["heart_pulses"] = pulses
    source = op(ROOT + "/modes/heart_src")
    if source is not None:
        source.cook(force=True)


def _ensure_heart_trace():
    modes = op(ROOT + "/modes")
    heart = op(ROOT + "/modes/heart_draw")
    if modes is None or heart is None:
        return
    callbacks = modes.op("heart_src_callbacks")
    if callbacks is None:
        callbacks = modes.create(textDAT, "heart_src_callbacks")
        callbacks.nodeX = 0
        callbacks.nodeY = -220
    path = os.path.join(project.folder, "scripts", "callbacks", "heart.py")
    try:
        with open(path, encoding="utf-8") as handle:
            text = handle.read()
        if callbacks.text != text:
            callbacks.text = text
    except OSError:
        return
    source = modes.op("heart_src")
    if source is None:
        source = modes.create(scriptCHOP, "heart_src")
        source.nodeX = 0
        source.nodeY = -120
    source.par.callbacks = callbacks.name
    wave = modes.op("heart_wave")
    if wave is None:
        wave = modes.create(choptoTOP, "heart_wave")
        wave.nodeX = 0
        wave.nodeY = -180
    wave.par.chop = source.path
    if hasattr(wave.par, "dataformat"):
        wave.par.dataformat = "r"
    if not heart.inputs or heart.inputs[0] != wave:
        wave.outputConnectors[0].connect(heart.inputConnectors[0])
    if hasattr(heart.par, "format"):
        heart.par.format = "rgba8fixed"
    # Sweep head and rate are the live uniforms. Older beat uniforms can stay unused.
    _ensure_uniform(heart, "uHead")
    _ensure_uniform(heart, "uBpm")


def _ensure_uniform(glsl, name):
    for index in range(16):
        name_par = getattr(glsl.par, "vec%dname" % index, None)
        if name_par is None:
            return
        if str(name_par.eval()) == name:
            return
    try:
        if int(glsl.seq.vec.numBlocks) < 6:
            glsl.seq.vec.numBlocks = 6
    except Exception:
        pass
    for index in range(16):
        name_par = getattr(glsl.par, "vec%dname" % index, None)
        if name_par is None:
            return
        if not str(name_par.eval()):
            name_par.val = name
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
        if mode == "heartbeat":
            STATE["heart_trace"] = None
        _reset_trails()
        STATE["last_mode"] = mode

    modes = {"terminal": 0, "scope": 1, "heartbeat": 2}
    switch = op(ROOT + "/modes/switch")
    if switch is not None:
        switch.par.index = modes.get(mode, 0)

    decay = op(ROOT + "/fx/decay")
    if decay is not None:
        # Terminal stays readable. The scope keeps a short tail. The heartbeat sweep
        # stays clean, so an old write head does not smear across the trace.
        # Brightness fades the previous frame. Opacity alone would not dim an Add composite.
        if mode == "terminal":
            decay.par.brightness1 = 0.22
        elif mode == "scope":
            decay.par.brightness1 = 0.52
        else:
            decay.par.brightness1 = 0.18

    glow = op(ROOT + "/fx/glow")
    if glow is not None:
        # The shared glow is wide enough for text. On the heartbeat even a
        # small blur fattened the baseline until the scanlines split it.
        glow_size = 1.0 if mode == "heartbeat" else 8.0
        if hasattr(glow.par, "size"):
            glow.par.size = glow_size
        elif hasattr(glow.par, "filtersize"):
            glow.par.filtersize = glow_size

    soften = op(ROOT + "/fx/soften")
    if soften is not None:
        # Phosphor soften is shared. A tighter blur keeps the heartbeat trail
        # from widening into the next scanline.
        soften_size = 1.0 if mode == "heartbeat" else 2.0
        if hasattr(soften.par, "size"):
            soften.par.size = soften_size
        elif hasattr(soften.par, "filtersize"):
            soften.par.filtersize = soften_size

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
    _ensure_heart_trace()
    _uniform(heart, "uHead", heart_head())
    _uniform(heart, "uBpm", heart_bpm())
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
        STATE["beat_amp"] = 0.0
        STATE["beat_strong"] = -1000.0
        STATE["bpm_valid"] = False
        STATE["heart_trace"] = None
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
        _advance_heart(dt)
        _update_look(comp, dt)
    except Exception:
        _log(traceback.format_exc())
