# Keyboard In DAT callbacks. Absolute paths keep this working from any execute location.

def onKey(dat, key, character, alt, lAlt, rAlt, ctrl, lCtrl, rCtrl, shift, lShift, rShift, state, time):
	runtime = op("/project1/selene/runtime")
	if runtime is None:
		return
	runtime.module.handle_key(key, state)
	return


def onShortcut(dat, shortcutName, time):
	return
