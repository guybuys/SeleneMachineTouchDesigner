# Execute DAT callbacks.

def onStart():
	runtime = op("/project1/selene/runtime")
	if runtime is not None:
		runtime.module.start()
	return


def onCreate():
	return


def onExit():
	return


def onFrameStart(frame):
	runtime = op("/project1/selene/runtime")
	if runtime is not None:
		runtime.module.tick()
	return


def onFrameEnd(frame):
	return


def onPlayStateChange(state):
	return


def onDeviceChange():
	return
