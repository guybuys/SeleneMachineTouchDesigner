# Build the Selene Machine network inside TouchDesigner.
# Run from the Textport after saving the .toe inside this project folder:
#   exec(open(project.folder + '/scripts/build_selene.py', encoding='utf-8').read())

import os


WIDTH = 1024
HEIGHT = 768
ROOT_PATH = "/project1/selene"


def project_root():
    folder = project.folder
    marker = os.path.join(folder, "scripts", "selene_runtime.py")
    if os.path.isfile(marker):
        return folder
    raise RuntimeError(
        "Sla het TouchDesigner-project eerst op in de Selene Machine-map, "
        "zodat project.folder naar die map wijst."
    )


def read_text(root, *parts):
    path = os.path.join(root, *parts)
    with open(path, encoding="utf-8") as handle:
        return handle.read()


def set_par(node, name, value):
    par = getattr(node.par, name, None)
    if par is None:
        print("[selene] parameter ontbreekt: %s.%s" % (node.path, name))
        return False
    try:
        par.val = value
    except Exception as exc:
        print("[selene] parameter geweigerd: %s.%s = %r (%s)" % (node.path, name, value, exc))
        return False
    return True


def place(node, x, y):
    node.nodeX = x
    node.nodeY = y
    return node


def make(parent, optype, name, x, y):
    node = parent.create(optype, name)
    return place(node, x, y)


def wire(src, dst, index=0):
    if src.parent().path != dst.parent().path:
        raise RuntimeError(
            "Kan %s niet verbinden met %s: operators moeten in dezelfde COMP staan."
            % (src.path, dst.path)
        )
    connectors = dst.inputConnectors
    if index >= len(connectors):
        raise RuntimeError("%s heeft geen input %d." % (dst.path, index))
    src.outputConnectors[0].connect(connectors[index])
    inputs = list(dst.inputs)
    connected = inputs[index] if index < len(inputs) else None
    if connected is None or connected.path != src.path:
        raise RuntimeError(
            "Verbinding mislukt: %s -> %s input %d." % (src.path, dst.path, index)
        )


def set_resolution(node):
    set_par(node, "outputresolution", "custom")
    set_par(node, "resolutionw", WIDTH)
    set_par(node, "resolutionh", HEIGHT)


def write_dat(parent, name, text, x, y):
    dat = make(parent, textDAT, name, x, y)
    dat.text = text
    return dat


def setup_vectors(glsl, names):
    try:
        if int(glsl.seq.vec.numBlocks) < len(names):
            glsl.seq.vec.numBlocks = len(names)
    except Exception as exc:
        print("[selene] vector uniforms:", exc)
    try:
        glsl.par.loaduniformnames.pulse()
    except Exception as exc:
        print("[selene] loaduniformnames:", exc)
    used = set()
    for index in range(16):
        name_par = getattr(glsl.par, "vec%dname" % index, None)
        if name_par is None:
            break
        current = str(name_par.eval())
        if current:
            used.add(current)
    slot = 0
    for name in names:
        if name in used:
            continue
        while True:
            name_par = getattr(glsl.par, "vec%dname" % slot, None)
            if name_par is None:
                print("[selene] geen vrije uniform-slot voor", name)
                return
            if not str(name_par.eval()):
                name_par.val = name
                used.add(name)
                slot += 1
                break
            slot += 1


def add_controls(comp):
    page = comp.appendCustomPage("Selene")

    mode = page.appendMenu("Mode", label="Mode")[0]
    mode.menuNames = ["terminal", "scope", "heartbeat"]
    mode.menuLabels = ["Terminal", "Scope", "Heartbeat"]
    mode.default = "terminal"

    audio = page.appendMenu("Audiosource", label="Audio source")[0]
    audio.menuNames = ["test", "device"]
    audio.menuLabels = ["Test signal", "Audio device"]
    audio.default = "test"

    page.appendToggle("Barrel", label="Barrel glass")
    amount = page.appendFloat("Barrelamount", label="Barrel amount")[0]
    amount.default = 0.10
    amount.normMin = 0.0
    amount.normMax = 0.30
    amount.min = 0.0
    amount.max = 0.40
    amount.clampMin = True
    amount.clampMax = True
    page.appendToggle("Roll", label="Vertical hold")
    power = page.appendToggle("Power", label="Screen power")[0]
    power.default = True

    gain = page.appendFloat("Scopegain", label="Scope gain")[0]
    gain.default = 1.0
    gain.normMin = 0.1
    gain.normMax = 4.0
    gain.min = 0.05
    gain.max = 8.0
    gain.clampMin = True

    port = page.appendInt("Oscport", label="OSC port")[0]
    port.default = 9000
    port.min = 1
    port.max = 65535
    port.clampMin = True
    port.clampMax = True

    playlist = page.appendStr("Playlist", label="Playlist file")[0]
    playlist.default = "playlists/selene.json"

    page.appendPulse("Openscreen", label="Open screen")
    page.appendPulse("Reload", label="Reload playlist")
    page.appendPulse("Kick", label="Kick")
    page.appendPulse("Reboot", label="Reboot terminal")

    comp.par.Mode = "terminal"
    comp.par.Audiosource = "test"
    comp.par.Power = True
    comp.par.Barrelamount = 0.10
    comp.par.Scopegain = 1.0
    comp.par.Oscport = 9000
    comp.par.Playlist = "playlists/selene.json"


def build_audio(comp):
    audio = make(comp, baseCOMP, "audio", -600, 200)

    osc_a = make(audio, audiooscillatorCHOP, "tone_a", 0, 200)
    set_par(osc_a, "wavetype", "sin")
    set_par(osc_a, "frequency", 98.0)
    set_par(osc_a, "amp", 0.42)

    osc_b = make(audio, audiooscillatorCHOP, "tone_b", 0, 80)
    set_par(osc_b, "wavetype", "tri")
    set_par(osc_b, "frequency", 196.0)
    set_par(osc_b, "amp", 0.16)

    mix = make(audio, mathCHOP, "testmix", 200, 140)
    set_par(mix, "chopop", "add")
    wire(osc_a, mix, 0)
    wire(osc_b, mix, 1)

    device = make(audio, audiodeviceinCHOP, "device", 0, -80)
    set_par(device, "active", False)
    set_par(device, "driver", "default")
    set_par(device, "errormissing", False)
    set_par(device, "format", "stereo")

    mono = make(audio, mathCHOP, "mono", 200, -80)
    set_par(mono, "chanop", "avg")
    wire(device, mono, 0)

    source = make(audio, switchCHOP, "source", 420, 40)
    wire(mix, source, 0)
    wire(mono, source, 1)
    set_par(source, "index", 0)

    gain = make(audio, mathCHOP, "gain", 620, 40)
    set_par(gain, "gain", 1.0)
    wire(source, gain, 0)

    trail = make(audio, trailCHOP, "trail", 820, 40)
    set_par(trail, "wlength", 2048)
    set_par(trail, "wlengthunit", "samples")
    set_par(trail, "capture", "timeslice")
    set_par(trail, "resample", True)
    set_par(trail, "samples", 1024)
    wire(gain, trail, 0)
    return trail


def build_modes(comp, root):
    modes = make(comp, baseCOMP, "modes", -200, 200)

    banner = make(modes, textTOP, "terminal_banner", 0, 340)
    set_resolution(banner)
    set_par(banner, "font", "Courier New")
    set_par(banner, "fontsizex", 26)
    set_par(banner, "keepfontratio", True)
    set_par(banner, "alignx", "left")
    set_par(banner, "aligny", "top")
    set_par(banner, "positionunit", "pixels")
    set_par(banner, "position1", 36)
    # Grotere Y schuift de tekst omhoog. -36 laat de titel met marge staan.
    set_par(banner, "position2", -36)
    set_par(banner, "wordwrap", False)
    set_par(banner, "fontcolorr", 0.75)
    set_par(banner, "fontcolorg", 1.0)
    set_par(banner, "fontcolorb", 0.78)
    set_par(banner, "bgcolorr", 0.0)
    set_par(banner, "bgcolorg", 0.0)
    set_par(banner, "bgcolorb", 0.0)
    set_par(banner, "bgalpha", 1.0)
    banner.par.text = "SELENE\nMACHINE"

    text = make(modes, textTOP, "terminal_text", 0, 220)
    set_resolution(text)
    set_par(text, "font", "Courier New")
    set_par(text, "fontsizex", 18)
    set_par(text, "keepfontratio", True)
    set_par(text, "alignx", "left")
    set_par(text, "aligny", "top")
    set_par(text, "positionunit", "pixels")
    set_par(text, "position1", 56)
    # De boottekst begint onder de ASCII-titel. De runtime zet dit
    # bij zodra de titel zijn hoogte heeft.
    set_par(text, "position2", -270)
    set_par(text, "wordwrap", False)
    set_par(text, "fontcolorr", 0.75)
    set_par(text, "fontcolorg", 1.0)
    set_par(text, "fontcolorb", 0.78)
    set_par(text, "bgcolorr", 0.0)
    set_par(text, "bgcolorg", 0.0)
    set_par(text, "bgcolorb", 0.0)
    set_par(text, "bgalpha", 1.0)
    text.par.text = "BIOS 1.0"

    terminal = make(modes, compositeTOP, "terminal", 220, 280)
    set_par(terminal, "operand", "add")
    wire(banner, terminal, 0)
    wire(text, terminal, 1)

    wave = make(modes, choptoTOP, "wave", 0, 40)
    set_par(wave, "chop", comp.path + "/audio/trail")
    set_par(wave, "dataformat", "r")

    scope_shader = write_dat(modes, "scope_shader", read_text(root, "shaders", "scope.frag"), 0, -40)
    scope = make(modes, glslTOP, "scope_draw", 220, 40)
    set_par(scope, "pixeldat", scope_shader.name)
    set_resolution(scope)
    # The wave input is mono. Leaving the GLSL TOP on that format makes the
    # tube inherit one channel, so the scope turns gray instead of phosphor green.
    set_par(scope, "format", "rgba8fixed")
    wire(wave, scope, 0)
    setup_vectors(scope, ["uTrig", "uGain"])

    heart_callbacks = write_dat(modes, "heart_src_callbacks", read_text(root, "scripts", "callbacks", "heart.py"), 0, -220)
    heart_src = make(modes, scriptCHOP, "heart_src", 0, -120)
    set_par(heart_src, "callbacks", heart_callbacks.name)
    heart_wave = make(modes, choptoTOP, "heart_wave", 0, -180)
    set_par(heart_wave, "chop", heart_src.path)
    set_par(heart_wave, "dataformat", "r")

    heart_shader = write_dat(modes, "heart_shader", read_text(root, "shaders", "heartbeat.frag"), 0, -160)
    heart = make(modes, glslTOP, "heart_draw", 220, -120)
    set_par(heart, "pixeldat", heart_shader.name)
    set_resolution(heart)
    set_par(heart, "format", "rgba8fixed")
    wire(heart_wave, heart, 0)
    setup_vectors(heart, ["uHead", "uFlash", "uBpm"])

    switch = make(modes, switchTOP, "switch", 460, 40)
    wire(terminal, switch, 0)
    wire(scope, switch, 1)
    wire(heart, switch, 2)
    set_par(switch, "index", 0)
    return switch


def build_fx(comp, root, source):
    fx = make(comp, baseCOMP, "fx", 200, 200)

    # modes and fx are sibling COMPs, so a wire cannot cross that boundary.
    # Select TOP pulls the picture in by path, the same way chopto TOP reads audio.
    picture = make(fx, selectTOP, "picture", -180, 40)
    if not set_par(picture, "top", source.path):
        raise RuntimeError("Select TOP mist parameter top: %s" % picture.path)

    phosphor = make(fx, feedbackTOP, "phosphor", 0, 40)
    set_par(phosphor, "format", "rgba16float")
    wire(picture, phosphor, 0)

    soften = make(fx, blurTOP, "soften", 180, 40)
    if not set_par(soften, "size", 2.0):
        set_par(soften, "filtersize", 2.0)
    wire(phosphor, soften, 0)

    decay = make(fx, levelTOP, "decay", 360, 40)
    set_par(decay, "opacity", 1.0)
    set_par(decay, "brightness1", 0.74)
    wire(soften, decay, 0)

    hold = make(fx, compositeTOP, "hold", 540, 80)
    set_par(hold, "operand", "add")
    wire(decay, hold, 0)
    wire(picture, hold, 1)
    set_par(phosphor, "top", hold.path)

    glow = make(fx, blurTOP, "glow", 540, -40)
    if not set_par(glow, "size", 8.0):
        set_par(glow, "filtersize", 8.0)
    wire(hold, glow, 0)

    lit = make(fx, compositeTOP, "lit", 740, 40)
    set_par(lit, "operand", "add")
    wire(hold, lit, 0)
    wire(glow, lit, 1)

    tube_shader = write_dat(fx, "tube_shader", read_text(root, "shaders", "crt.frag"), 740, -80)
    tube = make(fx, glslTOP, "tube", 940, 40)
    set_par(tube, "pixeldat", tube_shader.name)
    set_resolution(tube)
    wire(lit, tube, 0)
    setup_vectors(tube, ["uTime", "uBarrel", "uRoll", "uPower", "uFlash"])

    out = make(fx, nullTOP, "out", 1140, 40)
    wire(tube, out, 0)

    # The tube stays 1024x768. The show screen is wider, so the picture
    # fills the height and sits against the left edge. The right strip stays free.
    fit = make(fx, fitTOP, "screenfit", 1320, 40)
    set_par(fit, "fit", "fitbest")
    set_par(fit, "justifyh", "left")
    set_par(fit, "justifyv", "center")
    set_par(fit, "outputresolution", "custom")
    set_par(fit, "resolutionw", 1920)
    set_par(fit, "resolutionh", 1080)
    set_par(fit, "resmult", False)
    set_par(fit, "bgcolorr", 0.0)
    set_par(fit, "bgcolorg", 0.0)
    set_par(fit, "bgcolorb", 0.0)
    set_par(fit, "bgcolora", 1.0)
    wire(out, fit, 0)
    fit.display = True
    fit.viewer = True
    return fit


def build_io(comp, root):
    io = make(comp, baseCOMP, "io", -600, -200)

    write_dat(
        io,
        "runtime_loader_note",
        "Runtime wordt geladen uit scripts/selene_runtime.py",
        0,
        160,
    )

    keyboard_cb = write_dat(io, "keyboard_callbacks", read_text(root, "scripts", "callbacks", "keyboard.py"), 0, 40)
    keyboard = make(io, keyboardinDAT, "keyboard", 220, 40)
    set_par(keyboard, "active", True)
    set_par(keyboard, "callbacks", keyboard_cb.name)

    osc_cb = write_dat(io, "osc_callbacks", read_text(root, "scripts", "callbacks", "osc.py"), 0, -60)
    osc = make(io, oscinDAT, "oscin", 220, -60)
    set_par(osc, "active", True)
    set_par(osc, "protocol", "msging")
    set_par(osc, "port", 9000)
    set_par(osc, "callbacks", osc_cb.name)

    execute = make(io, executeDAT, "execute", 220, -180)
    execute.text = read_text(root, "scripts", "callbacks", "execute.py")
    set_par(execute, "active", True)
    set_par(execute, "start", True)
    set_par(execute, "framestart", True)

    watch = make(io, parameterexecuteDAT, "parameters", 220, -300)
    watch.text = read_text(root, "scripts", "callbacks", "parameters.py")
    set_par(watch, "active", True)
    set_par(watch, "op", comp.path)
    set_par(watch, "pars", "Openscreen Reload Kick Reboot")
    set_par(watch, "onpulse", True)
    set_par(watch, "custom", True)


def build():
    root = project_root()
    project_comp = op("/project1")
    if project_comp is None:
        raise RuntimeError("/project1 ontbreekt. Open een nieuw TouchDesigner-project.")

    existing = op(ROOT_PATH)
    if existing is not None:
        existing.destroy()

    comp = make(project_comp, baseCOMP, "selene", 0, 0)
    add_controls(comp)

    loader = write_dat(comp, "runtime", read_text(root, "scripts", "runtime_loader.py"), -600, 360)
    loader.viewer = True

    status = write_dat(comp, "status", "Selene Machine wordt gebouwd.", -400, 360)

    build_audio(comp)
    modes = build_modes(comp, root)
    picture = build_fx(comp, root, modes)
    build_io(comp, root)

    screen = make(comp, windowCOMP, "screen", 520, 360)
    set_par(screen, "winop", picture.path)
    set_par(screen, "title", "Selene Machine")
    set_par(screen, "size", "fill")
    set_par(screen, "borders", False)
    set_par(screen, "ignoretaskbar", True)
    set_par(screen, "dpiscaling", "native")

    perform = op("/perform")
    if perform is not None:
        set_par(perform, "winop", picture.path)
        set_par(perform, "borders", False)
        set_par(perform, "size", "fill")
        set_par(perform, "ignoretaskbar", True)
        set_par(perform, "dpiscaling", "native")

    status.text = "Selene Machine gebouwd. Druk 1, 2 of 3 om een mode te kiezen."
    try:
        picture.cook(force=True)
    except Exception as exc:
        print("[selene] cook:", exc)
    errors = comp.errors(recurse=True)
    if errors:
        print("[selene] fouten na bouwen:")
        print(errors)
        raise RuntimeError("Het netwerk is gebouwd, maar er staan nog operatorfouten.")
    print("[selene] Netwerk staat in", comp.path)
    print("[selene] Open het scherm met de pulse Open screen, of toets O.")
    print("[selene] Sla het project opnieuw op.")
    return comp


try:
    project.folder
except NameError:
    pass
else:
    build()
