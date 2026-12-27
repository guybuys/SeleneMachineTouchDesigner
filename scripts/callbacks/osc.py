# OSC In DAT callbacks.

def onReceiveOSC(dat, rowIndex, message, bytes, timeStamp, address, args, peer):
	runtime = op("/project1/selene/runtime")
	if runtime is None:
		return
	runtime.module.handle_osc(address, args)
	return
