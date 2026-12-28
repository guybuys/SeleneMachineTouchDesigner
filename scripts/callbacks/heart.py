# Script CHOP callback. The runtime owns the heartbeat trace.

def onCook(scriptOp):
	runtime = op("/project1/selene/runtime")
	samples = []
	if runtime is not None:
		try:
			samples = list(runtime.module.heart_samples())
		except Exception:
			samples = []
	if not samples:
		samples = [0.0] * 960
	scriptOp.clear()
	scriptOp.numSamples = len(samples)
	chan = scriptOp.appendChan("trace")
	chan.vals = samples
	return
