# Loader placed in /project1/selene/runtime.
# The show keeps running from the last good code if this file is missing,
# but a missing script is reported on the status DAT.

_runtime_path = project.folder.replace("\\", "/") + "/scripts/selene_runtime.py"
try:
	with open(_runtime_path, encoding="utf-8") as _runtime_file:
		exec(compile(_runtime_file.read(), _runtime_path, "exec"), globals())
except Exception as _runtime_error:
	print("[selene] runtime ontbreekt:", _runtime_error)

	def start():
		return

	def tick():
		text = op("/project1/selene/modes/terminal_text")
		if text is not None:
			text.par.text = "RUNTIME FILE MISSING\nSAVE THE PROJECT IN THE SELENE FOLDER"
		banner = op("/project1/selene/modes/terminal_banner")
		if banner is not None:
			banner.par.text = "SELENE MACHINE"
		return

	def handle_key(key, state):
		return

	def handle_osc(address, args):
		return

	def handle_pulse(name):
		return
