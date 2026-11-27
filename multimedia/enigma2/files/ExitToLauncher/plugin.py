from Components.config import configfile
from Plugins.Plugin import PluginDescriptor
from enigma import quitMainloop


def exit_to_launcher(session, **kwargs):
	configfile.save()
	quitMainloop(0)


def menu_entry(menuid, **kwargs):
	if menuid in ("mainmenu", "shutdown"):
		return [("Wyjdź do HDMI Launcher", exit_to_launcher, "exit_to_launcher", 99)]
	return []


def Plugins(**kwargs):
	return [
		PluginDescriptor(
			name="HDMI Launcher",
			description="Zamknij Enigma2 i wróć do HDMI Launcher",
			where=PluginDescriptor.WHERE_MENU,
			fnc=menu_entry,
		),
	]
