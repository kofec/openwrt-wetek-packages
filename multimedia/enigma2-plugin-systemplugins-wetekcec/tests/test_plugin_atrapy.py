# -*- coding: utf-8 -*-
#
# Test WeTekCEC/plugin.py na atrapach enigmy (PC, Python 3):
#   python tests/test_plugin_atrapy.py

import importlib.util
import os
import sys
import tempfile
import types
import unittest

TU = os.path.dirname(os.path.abspath(__file__))
PLIKI = os.path.abspath(os.path.join(TU, '..', 'files'))


class Element:
    def __init__(self, default=None, choices=None):
        self._value = default
        self.default = default
        self._saved = default
        self.notifiers = []

    @property
    def value(self):
        return self._value

    @value.setter
    def value(self, v):
        if v != self._value:
            self._value = v
            for n in list(self.notifiers):
                n(self)

    def addNotifier(self, f, initial_call=True, immediate_feedback=True):
        self.notifiers.append(f)
        if initial_call:
            f(self)

    def save(self):
        self._saved = self._value

    def cancel(self):
        self.value = self._saved


class Content:
    pass


class ConfigSubsection:
    def __init__(self):
        self.__dict__['content'] = Content()
        self.content.items = {}

    def __setattr__(self, name, value):
        self.content.items[name] = value

    def __getattr__(self, name):
        return self.content.items[name]     # KeyError jak w enigmie


class Sygnal:
    def __init__(self):
        self._list = []

    def get(self):
        return self._list

    def emit(self, *args):
        for fn in list(self._list):
            fn(*args)


class CECMessageAtrapa:
    def __init__(self, src, cmd, args=()):
        self._src = src
        self._cmd = cmd
        self._args = tuple(args)

    def getAddress(self):
        return self._src

    def getCommand(self):
        return self._cmd

    def getData(self, buf, length):
        # Jak w eHdmiCEC::eCECMessage: zwraca dlugosc (opcode + argumenty)
        return 0 if (self._cmd == 0 and not self._args) else 1 + len(self._args)

    def getControl0(self):
        return self._args[0] if len(self._args) > 0 else 0

    def getControl1(self):
        return self._args[1] if len(self._args) > 1 else 0

    def getControl2(self):
        return self._args[2] if len(self._args) > 2 else 0

    def getControl3(self):
        return self._args[3] if len(self._args) > 3 else 0


class HdmiCECAtrapa:
    inst = None

    def __init__(self, phys_addr=0x1000, logical_addr=1):
        self.phys_addr = phys_addr
        self.logical_addr = logical_addr
        self.messageReceived = Sygnal()
        self.addressChanged = Sygnal()
        self.sent = []
        HdmiCECAtrapa.inst = self

    @classmethod
    def getInstance(cls):
        return cls.inst

    def getPhysicalAddress(self):
        return self.phys_addr

    def getLogicalAddress(self):
        return self.logical_addr

    def sendMessage(self, address, cmd, data, length):
        self.sent.append((address, cmd, data.encode('ISO-8859-1')[:length]))

    def symuluj_hpd(self, addr):
        self.phys_addr = addr
        self.addressChanged.emit(addr)

    def symuluj_msg(self, src, cmd, args=()):
        self.messageReceived.emit(CECMessageAtrapa(src, cmd, args))


class ETimer:
    wszystkie = []

    def __init__(self):
        self.callback = []
        self.aktywny = False
        self.ms = None
        self.single = None
        ETimer.wszystkie.append(self)

    def start(self, ms, single=False):
        self.aktywny, self.ms, self.single = True, ms, single

    def stop(self):
        self.aktywny = False

    def isActive(self):
        return self.aktywny

    def odpal(self):
        if self.single:
            self.aktywny = False
        for f in list(self.callback):
            f()


class ActionMapAtrapa:
    bindings = []

    @classmethod
    def getInstance(cls):
        return cls

    @classmethod
    def bindAction(cls, device, prio, fn):
        cls.bindings.append((device, prio, fn))


class Ekran:
    def __init__(self, session):
        self.session = session
        self.pola = {}
        self.onClose = []
        self.zamkniety = False
        self.tytul = ''

    def __setitem__(self, k, v):
        self.pola[k] = v

    def __getitem__(self, k):
        return self.pola[k]

    def setTitle(self, t):
        self.tytul = t

    def close(self, *a):
        self.zamkniety = True
        for f in list(self.onClose):
            f()


class ListaUstawien:
    def __init__(self, lista, session=None):
        self['config'] = types.SimpleNamespace(
            list=lista, l=types.SimpleNamespace(setList=lambda l: None))
        self.wybrany = 0

    def keyLeft(self):
        pass

    def keyRight(self):
        el = self['config'].list[self.wybrany][1]
        if isinstance(el.value, bool):
            el.value = not el.value


def atrapy():
    m = {}

    def mod(nazwa, **attr):
        x = types.ModuleType(nazwa)
        x.__dict__.update(attr)
        m[nazwa] = x
        return x

    config = ConfigSubsection()
    config.plugins = ConfigSubsection()
    config.misc = ConfigSubsection()
    config.misc.standbyCounter = Element(0)
    config.hdmicec = ConfigSubsection()
    config.hdmicec.enabled = Element(True)
    config.hdmicec.report_active_menu = Element(True)
    config.hdmicec.control_tv_standby = Element(True)
    config.hdmicec.control_tv_wakeup = Element(True)
    config.hdmicec.report_active_source = Element(True)
    config.hdmicec.handle_tv_standby = Element(True)
    config.hdmicec.handle_tv_wakeup = Element(True)
    config.hdmicec.volume_forwarding = Element(True)
    config.hdmicec.control_receiver_wakeup = Element(False)
    config.hdmicec.control_receiver_standby = Element(False)
    config.hdmicec.standby_running_boxes = Element(False)
    config.hdmicec.handle_deepstandby_events = Element('yes')
    config.hdmicec.repeat_wakeup_timer = Element('3')

    powiadomienia = []
    mod('enigma', eHdmiCEC=HdmiCECAtrapa, eTimer=ETimer, eActionMap=ActionMapAtrapa)
    mod('Plugins')
    mod('Plugins.Plugin', PluginDescriptor=type('PluginDescriptor', (), {
        'WHERE_SESSIONSTART': 1, 'WHERE_MENU': 2, 'WHERE_PLUGINMENU': 3,
        '__init__': lambda self, **kw: None}))
    mod('Plugins.SystemPlugins')
    pakiet = mod('Plugins.SystemPlugins.WeTekCEC')
    pakiet.__path__ = [PLIKI]
    mod('Screens')
    mod('Screens.Screen', Screen=Ekran)
    sb = mod('Screens.Standby', inStandby=None, Standby=type('Standby', (), {}))
    m['Screens'].Standby = sb
    mod('Tools')
    mod('Tools.Notifications', AddNotification=lambda cls, *a, **k: powiadomienia.append(cls))
    mod('Components')
    mod('Components.ActionMap', ActionMap=lambda *a, **k: None)
    mod('Components.ConfigList', ConfigListScreen=ListaUstawien)
    mod('Components.Sources')
    mod('Components.Sources.StaticText', StaticText=lambda t='': types.SimpleNamespace(text=t))
    mod('Components.config', config=config, ConfigSubsection=ConfigSubsection,
        ConfigYesNo=Element, ConfigSelection=Element, ConfigText=Element,
        getConfigListEntry=lambda *a: a,
        configfile=types.SimpleNamespace(save=lambda: None))
    return m, config, powiadomienia


class PluginTest(unittest.TestCase):
    def setUp(self):
        ETimer.wszystkie = []
        ActionMapAtrapa.bindings = []
        self.cec = HdmiCECAtrapa(phys_addr=0x1000, logical_addr=1)
        self.moduly, self.config, self.powiadomienia = atrapy()
        self.stare = {k: sys.modules.get(k) for k in self.moduly}
        sys.modules.update(self.moduly)
        sys.modules.pop('Plugins.SystemPlugins.WeTekCEC.cec_core', None)
        spec = importlib.util.spec_from_file_location('wetekcec_plugin', os.path.join(PLIKI, 'plugin.py'))
        self.p = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(self.p)
        self.tmp = tempfile.mkdtemp()
        self.log = os.path.join(self.tmp, 'wetekcec.log')
        self.p.LOG = self.log
        self.otwarte_ekrany = []
        self.session = types.SimpleNamespace(open=lambda cls, *a: self.otwarte_ekrany.append(cls))
        self.p.autostart(0, session=self.session)
        self.s = self.p.sterownik
        self.u = self.p.ust

    def tearDown(self):
        for k, v in self.stare.items():
            if v is None:
                sys.modules.pop(k, None)
            else:
                sys.modules[k] = v
        for f in os.listdir(self.tmp):
            os.remove(os.path.join(self.tmp, f))
        os.rmdir(self.tmp)

    def tekst(self):
        with open(self.log, encoding='utf-8') as f:
            return f.read()

    def wlacz(self, **ust):
        for k, v in ust.items():
            getattr(self.u, k).value = v
        self.u.enable.value = True
        self.s.ust_timer.odpal()

    def test_domyslnie_wylaczona_nic_nie_zmienia(self):
        self.assertFalse(self.s.timer.isActive())
        self.assertTrue(self.config.hdmicec.control_tv_standby.value)
        self.assertTrue(self.config.hdmicec.handle_tv_standby.value)
        self.assertIn('wylaczona (wersja', self.tekst())
        self.assertEqual(self.cec.sent, [])

    def test_wlaczenie_wycisza_wbudowany_hdmicec(self):
        # Nawet gdy wbudowany hdmicec mial enabled=False, WeTekCEC go wlacza dla C++
        self.config.hdmicec.enabled.value = False
        self.wlacz()
        hc = self.config.hdmicec
        self.assertTrue(hc.enabled.value)
        self.assertTrue(hc.report_active_menu.value)
        self.assertFalse(hc.control_tv_standby.value)
        self.assertFalse(hc.control_tv_wakeup.value)
        self.assertFalse(hc.report_active_source.value)
        self.assertFalse(hc.handle_tv_standby.value)
        self.assertFalse(hc.handle_tv_wakeup.value)
        self.assertFalse(hc.volume_forwarding.value)
        self.assertEqual(hc.handle_deepstandby_events.value, 'no')
        self.assertEqual(hc.repeat_wakeup_timer.value, '0')
        self.assertTrue(self.s.timer.isActive())
        self.assertIn('wbudowany HdmiCec wyciszony', self.tekst())

    def test_anulowanie_w_menu_nie_rusza_wbudowanego_hdmicec(self):
        ekran = self.p.WeTekCECSetup(self.session)
        self.assertTrue(self.s.w_menu)
        ekran.keyRight()                 # podglad opcji (enable=True)
        self.assertFalse(self.s.ust_timer.isActive())
        self.assertTrue(self.config.hdmicec.handle_tv_standby.value)
        ekran.anuluj()
        self.assertFalse(self.s.w_menu)
        self.assertFalse(self.u.enable.value)
        self.assertTrue(self.config.hdmicec.handle_tv_standby.value)

    def test_scenariusz_rzutnik_yamaha_i_klawisz_44_6d(self):
        self.wlacz(tv_wl='obudz', pilot_power='obudz')
        # Rzutnik wylaczony (HPD -> FFFF + debounce)
        self.cec.symuluj_hpd(0xFFFF)
        self.s.tracker.hpd_off_since -= 15.0
        self.s.timer.odpal()
        # Box przechodzi w standby
        obudzenia = []
        sb = types.SimpleNamespace(onClose=[], Power=lambda: obudzenia.append('Power'))
        sys.modules['Screens.Standby'].inStandby = sb
        self.config.misc.standbyCounter.value = 1
        # Rzutnik wlaczony: HPD FFFF -> 1000 + Yamaha 72 01
        self.cec.symuluj_hpd(0x1000)
        self.cec.symuluj_msg(5, 0x72, (0x01,))
        self.assertEqual(obudzenia, ['Power'])
        self.assertTrue(self.s.tracker.audio_mode)
        # Box wyszedl ze standby -> zamykamy i usypiamy znowu, tym razem budzi 44 6D
        sys.modules['Screens.Standby'].inStandby = None
        for f in sb.onClose:
            f()
        sb2 = types.SimpleNamespace(onClose=[], Power=lambda: obudzenia.append('Power2'))
        sys.modules['Screens.Standby'].inStandby = sb2
        self.config.misc.standbyCounter.value = 2
        self.cec.symuluj_msg(0, 0x44, (0x6D,))
        self.assertEqual(obudzenia, ['Power', 'Power2'])
        self.assertNotIn('blad', self.tekst())

    def test_reczne_sterowanie_rzutnikiem_i_kasowanie_kolejki(self):
        self.wlacz(box_wl='wlacz_tv_wejscie', box_wyl='wylacz_tv')
        sb = types.SimpleNamespace(onClose=[], Power=lambda: None)
        sys.modules['Screens.Standby'].inStandby = sb
        self.config.misc.standbyCounter.value = 1       # box standby -> 0x36 do TV
        self.assertEqual(self.cec.sent, [(0, 0x36, b'')])
        sys.modules['Screens.Standby'].inStandby = None
        for f in sb.onClose:                            # box wakeup -> 0x04 + 0x82 10 00
            f()
        while self.s.tx_timer.isActive() or self.s.kolejka:
            self.s.tx_timer.odpal()
        self.assertEqual(self.cec.sent, [
            (0, 0x36, b''),
            (0, 0x04, b''),
            (0x0F, 0x82, b'\x10\x00'),
        ])

    def test_uspienie_boxa_przez_standby_rzutnika(self):
        self.wlacz(tv_wyl='usypiaj', tv_wyl_po='0')
        self.cec.symuluj_msg(0, 0x36, ())
        self.assertEqual(self.powiadomienia, [sys.modules['Screens.Standby'].Standby])
        self.assertIn('AKCJA uspij_box', self.tekst())

    def test_glosnosc_na_yamaha(self):
        self.wlacz(vol_avr=True, vol_repeat='1')
        # Na starcie zapytal AVR o status audio (0x7D)
        self.assertEqual(self.cec.sent, [(5, 0x7D, b'')])
        self.cec.sent.clear()
        self.assertEqual(self.s.on_key_event(103, 0), 0)  # strzalka w gore - nie ruszamy
        self.assertEqual(self.s.on_key_event(115, 0), 1)  # Vol+ MAKE
        while self.s.vol_timer.isActive() or self.s.vol_kolejka:
            self.s.vol_timer.odpal()
        self.assertEqual(self.s.on_key_event(115, 1), 1)  # Vol+ BREAK
        self.assertEqual(self.s.on_key_event(114, 0), 1)  # Vol- MAKE
        while self.s.vol_timer.isActive() or self.s.vol_kolejka:
            self.s.vol_timer.odpal()
        self.assertEqual(self.s.on_key_event(113, 0), 1)  # Mute MAKE
        while self.s.vol_timer.isActive() or self.s.vol_kolejka:
            self.s.vol_timer.odpal()
        self.assertEqual(self.cec.sent, [
            (5, 0x44, b'\x41'), (5, 0x44, b'\x41'),
            (5, 0x45, b''),
            (5, 0x44, b'\x42'), (5, 0x44, b'\x42'),
            (5, 0x44, b'\x43'), (5, 0x44, b'\x43'),
        ])
        # Po wylaczeniu vol_avr nie przejmuje klawiszy
        self.u.vol_avr.value = False
        self.s.ust_timer.odpal()
        self.assertEqual(self.s.on_key_event(115, 0), 0)

    def test_ekran_ustawien_i_stanu(self):
        self.cec.symuluj_msg(5, 0x72, (0x01,))
        ekran = self.p.WeTekCECSetup(self.session)
        self.assertEqual(len(ekran['config'].list), 1)
        ekran.keyRight()
        nazwy = [x[0] for x in ekran['config'].list]
        self.assertIn('Rzutnik się włącza (HDMI / CEC)', nazwy)
        self.assertIn('Klawisze zasilania z pilota (CEC)', nazwy)
        self.assertNotIn('Rzutnik się wyłącza: uśpij po', nazwy)
        self.assertNotIn('Amplituner Yamaha: powtórzenie głośności', nazwy)
        self.u.tv_wyl.value = 'usypiaj'
        self.u.vol_avr.value = True
        ekran.przebuduj()
        nazwy2 = [x[0] for x in ekran['config'].list]
        self.assertIn('Rzutnik się wyłącza: uśpij po', nazwy2)
        self.assertIn('Amplituner Yamaha: powtórzenie głośności', nazwy2)
        ekran.otworz_stan()
        self.assertEqual(self.otwarte_ekrany, [self.p.WeTekCECStatus])
        ekran.zapisz()
        self.assertTrue(ekran.zamkniety)

        stan = self.p.WeTekCECStatus(self.session)
        self.assertIn('Rzutnik: włączony', stan['summary'].text)
        self.assertIn('72 01', stan['messages'].text)
        stan.wyczysc()
        self.assertIn('brak odebranych', stan['messages'].text)
        stan.close()
        self.assertFalse(stan.status_timer.isActive())

    def test_wyjatek_w_callbacku_i_rotacja_logu(self):
        self.p.cec_core.Policy = None
        self.wlacz()
        self.assertIn('blad (konfiguruj)', self.tekst())

        self.p.LOG_MAX_B = 2000
        for i in range(150):
            self.s.log('linia %03d xxxxxxxxxxxxxxxxxxxx' % i)
        self.assertLess(os.path.getsize(self.log), 2100)
        t = self.tekst()
        self.assertIn('linia 149', t)
        self.assertTrue(t.split('\n')[0][:4].isdigit())


if __name__ == '__main__':
    unittest.main()
