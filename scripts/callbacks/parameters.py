# Parameter Execute DAT callbacks for the Selene control pulses.

def onValueChange(par, prev):
	return


def onPulse(par):
	runtime = op("/project1/selene/runtime")
	if runtime is None:
		return
	runtime.module.handle_pulse(par.name)
	return


def onExpressionChange(par, val, prev):
	return


def onExportChange(par, val, prev):
	return


def onEnableChange(par, val, prev):
	return


def onModeChange(par, val, prev):
	return
