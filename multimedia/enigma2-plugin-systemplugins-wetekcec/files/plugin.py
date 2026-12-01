# -*- coding: utf-8 -*-
#
# WeTek CEC - wtyczka enigmy (OpenPLi, Python 3) do sterowania wspolpraca
# WeTek Play 1 z rzutnikiem i amplitunerem przez /dev/cec0 (eHdmiCEC).
#
# Uklad "zdarzenie -> co zrobic" wzorowany na NBoxCEC:
#   - rzutnik wlaczony (zmiana adresu HDMI FFFF -> 1000 lub CEC),
#   - rzutnik wylaczony (Standby 0x36 lub HDMI -> FFFF z debounce),
#   - rzutnik na innym wejsciu (Routing Change / Set Stream Path / Active Source),
#   - klawisze zasilania z pilota przez CEC (0x40, 0x6b, 0x6c, 0x6d),
#   - WeTek budzi sie / zasypia -> sterowanie rzutnikiem,
#   - amplituner Yamaha (0x05) -> przekazywanie glosnosci Vol+/Vol-/Mute.
#
# Domyslnie wtyczka jest wylaczona i wszystkie reakcje sa ustawione na "nic" /
# "ignoruj", wiec sama instalacja niczego nie zmienia. Po wlaczeniu wycisza
# wbudowane reakcje Components/HdmiCec.py (zostawiajac config.hdmicec.enabled
# i report_active_menu, bo w C++ od nich zalezy odbior messageReceived i
# dzialanie zwyklych klawiszy pilota przez CEC).
#
# Zdalna zmiana ustawien przez OpenWebif:
#   /api/saveconfig?key=config.plugins.wetekcec.<nazwa>&value=...
# Log: /tmp/wetekcec.log.

import os
import sys
import time
import traceback

from enigma import eHdmiCEC, eTimer, eActionMap
from Plugins.Plugin import PluginDescriptor
from Screens.Screen import Screen
from Components.ActionMap import ActionMap
from Components.ConfigList import ConfigListScreen
from Components.Sources.StaticText import StaticText
from Components.config import (
    config, ConfigSubsection, ConfigYesNo, ConfigSelection, ConfigText,
    getConfigListEntry, configfile,
)
import Screens.Standby
from Tools.Notifications import AddNotification

from Plugins.SystemPlugins.WeTekCEC import cec_core

WERSJA = '1.0.0'
LOG = '/tmp/wetekcec.log'
LOG_MAX_B = 64 * 1024
KROK_MS = 1000
ODSTEP_TX_MS = 150
ODSTEP_VOL_MS = 50

# Klawisze glosnosci (linux/input-event-codes.h) -> CEC User Control
KLAWISZE_GLOSNOSCI = {
    115: cec_core.CEC_KEY_VOL_UP,
    114: cec_core.CEC_KEY_VOL_DOWN,
    113: cec_core.CEC_KEY_MUTE,
}

# Wbudowane reakcje Components/HdmiCec.py, ktore trzeba wyciszyc po wlaczeniu
# WeTek CEC, zeby dwa sterowniki nie dzialaly naraz.
WBUDOWANE_REAKCJE_OFF = (
    ('control_tv_standby', False),
    ('control_tv_wakeup', False),
    ('report_active_source', False),
    ('handle_tv_standby', False),
    ('handle_tv_wakeup', False),
    ('volume_forwarding', False),
    ('control_receiver_wakeup', False),
    ('control_receiver_standby', False),
    ('standby_running_boxes', False),
    ('handle_deepstandby_events', 'no'),
    ('repeat_wakeup_timer', '0'),
)


def sekundy(lista):
    return [(str(s), opis) for s, opis in lista]


config.plugins.wetekcec = ConfigSubsection()
ust = config.plugins.wetekcec
ust.enable = ConfigYesNo(default=False)
ust.tv_wl = ConfigSelection(default='nic', choices=[
    ('nic', 'nic'),
    ('obudz', 'obudź WeTeka'),
    ('obudz_wetek', 'obudź tylko, gdy rzutnik pokazuje wejście WeTeka'),
])
ust.tv_wyl = ConfigSelection(default='nic', choices=[
    ('nic', 'nic (gra dalej w tle)'),
    ('usypiaj', 'uśpij WeTeka'),
])
ust.tv_wyl_po = ConfigSelection(default='180', choices=sekundy([
    (0, 'od razu'), (15, '15 s'), (60, '1 min'), (180, '3 min'),
    (300, '5 min'), (600, '10 min'), (1800, '30 min'),
]))
ust.tv_inne = ConfigSelection(default='nic', choices=[
    ('nic', 'nic'),
    ('usypiaj', 'uśpij WeTeka'),
])
ust.tv_inne_po = ConfigSelection(default='600', choices=sekundy([
    (60, '1 min'), (300, '5 min'), (600, '10 min'), (1800, '30 min'), (3600, '1 h'),
]))
ust.pilot_power = ConfigSelection(default='ignoruj', choices=[
    ('ignoruj', 'ignoruj'),
    ('obudz', 'tylko obudź'),
    ('uspij', 'tylko uśpij'),
    ('oba', 'obudź i uśpij'),
])
ust.box_wl = ConfigSelection(default='nic', choices=[
    ('nic', 'nic'),
    ('wlacz_tv', 'włącz rzutnik'),
    ('wlacz_tv_wejscie', 'włącz rzutnik i przełącz na WeTeka'),
])
ust.box_wyl = ConfigSelection(default='nic', choices=[
    ('nic', 'nic'),
    ('wylacz_tv_wetek', 'wyłącz rzutnik, jeśli pokazuje WeTeka'),
    ('wylacz_tv', 'wyłącz rzutnik zawsze'),
])
ust.vol_avr = ConfigYesNo(default=False)
ust.vol_repeat = ConfigSelection(default='0', choices=[
    ('0', 'brak'), ('1', '1'), ('2', '2'), ('3', '3'),
])
ust.adres = ConfigSelection(default='auto', choices=[
    ('auto', 'automatycznie (z HDMI)'),
    ('1.0.0.0', 'HDMI 1 (1.0.0.0)'), ('2.0.0.0', 'HDMI 2 (2.0.0.0)'),
    ('3.0.0.0', 'HDMI 3 (3.0.0.0)'), ('4.0.0.0', 'HDMI 4 (4.0.0.0)'),
    ('1.1.0.0', 'AVR 1 / HDMI 1 (1.1.0.0)'), ('1.2.0.0', 'AVR 2 / HDMI 1 (1.2.0.0)'),
    ('1.3.0.0', 'AVR 3 / HDMI 1 (1.3.0.0)'), ('1.4.0.0', 'AVR 4 / HDMI 1 (1.4.0.0)'),
])
ust.adres_ost = ConfigText(default='')
ust.log = ConfigYesNo(default=True)

USTAWIENIA = (
    ust.enable, ust.tv_wl, ust.tv_wyl, ust.tv_wyl_po, ust.tv_inne, ust.tv_inne_po,
    ust.pilot_power, ust.box_wl, ust.box_wyl, ust.vol_avr, ust.vol_repeat,
    ust.adres, ust.log,
)

OPISY_TV = {'y': 'włączony', 'n': 'wyłączony', None: 'nie wiadomo'}
OPISY_WE = {'wetek': 'WeTek', 'inne': 'inne źródło', None: 'nie wiadomo'}
OPISY_AUDIO = {True: 'aktywny', False: 'wyłączony', None: 'nie wiadomo'}


def bezpiecznie(f):
    """Wywolanie z enigmy: wyjatek tylko do logu, nigdy do petli glownej."""
    def opak(self, *a, **kw):
        try:
            return f(self, *a, **kw)
        except Exception:
            self.log('blad (%s): %s' % (
                f.__name__, traceback.format_exc().replace('\n', ' | ')))
    opak.__name__ = f.__name__
    return opak


def _podlacz_timer(timer, fn):
    if hasattr(timer, 'callback'):
        timer.callback.append(fn)
    else:
        timer.timeout.get().append(fn)


def _wyciagnij_argumenty(message):
    """Wyciaga argumenty komunikatu iCECMessage bezpiecznie pod Pythonem 3
    (getControl0..3 zwracaja int bez polegania na mutowaniu str przez getData)."""
    buf = 16 * '\x00'
    length = message.getData(buf, len(buf))
    n_args = max(0, min(4, length - 1)) if length > 0 else 0
    if n_args == 0:
        return ()
    ctrls = (
        message.getControl0(),
        message.getControl1(),
        message.getControl2(),
        message.getControl3(),
    )
    return tuple(c & 0xFF for c in ctrls[:n_args])


def _pobierz_hdmicec_config():
    try:
        return config.hdmicec
    except (AttributeError, KeyError):
        return None


class Sterownik:
    def __init__(self, session):
        self.session = session
        self.historia = cec_core.HistoriaCEC(maxlen=25)
        self.kolejka = []
        self.vol_kolejka = []
        self.tracker = None
        self.policy = None
        self.vol_enabled = False
        self.w_menu = False

        self.timer = eTimer()
        _podlacz_timer(self.timer, self.krok)
        self.tx_timer = eTimer()
        _podlacz_timer(self.tx_timer, self.nadaj_kolejke)
        self.vol_timer = eTimer()
        _podlacz_timer(self.vol_timer, self.nadaj_vol_kolejke)
        self.ust_timer = eTimer()
        _podlacz_timer(self.ust_timer, self.konfiguruj)

        cec = eHdmiCEC.getInstance()
        if cec is not None:
            cec.messageReceived.get().append(self.on_cec_message)
            cec.addressChanged.get().append(self.on_address_changed)

        config.misc.standbyCounter.addNotifier(self.wszedl_w_standby, initial_call=False)
        eActionMap.getInstance().bindAction('', -sys.maxsize, self.on_key_event)

        for el in USTAWIENIA:
            el.addNotifier(self.zmiana_ust, initial_call=False)

        self.konfiguruj()

    @bezpiecznie
    def zmiana_ust(self, el):
        if self.w_menu:
            return
        self.ust_timer.start(500, True)

    # --- konfiguracja ---

    def _wylacz_wbudowane_reakcje(self):
        hc = _pobierz_hdmicec_config()
        if hc is None:
            return
        zmienione = []
        # C++ eHdmiCEC potrzebuje enabled=True i report_active_menu=True,
        # aby dostarczac messageReceived oraz zwykle klawisze pilota CEC.
        for nazwa in ('enabled', 'report_active_menu'):
            try:
                el = getattr(hc, nazwa)
                if not el.value:
                    el.value = True
                    el.save()
                    zmienione.append('%s=True' % nazwa)
            except (AttributeError, KeyError):
                pass
        for nazwa, wartosc in WBUDOWANE_REAKCJE_OFF:
            try:
                el = getattr(hc, nazwa)
                if el.value != wartosc:
                    el.value = wartosc
                    el.save()
                    zmienione.append('%s=%s' % (nazwa, wartosc))
            except (AttributeError, KeyError):
                pass
        if zmienione:
            configfile.save()
            self.log('wbudowany HdmiCec wyciszony: %s' % ', '.join(zmienione))

    def _wlasny_adres(self, phys_addr):
        if ust.adres.value != 'auto':
            return cec_core.pa_parse(ust.adres.value), False
        pa = cec_core.pa_from_int(phys_addr)
        if pa is not None:
            self._zapamietaj_adres(pa)
            return pa, True
        return cec_core.pa_parse(ust.adres_ost.value), True

    def _zapamietaj_adres(self, pa):
        if pa is None or ust.adres.value != 'auto':
            return
        s = cec_core.pa_str(pa)
        if ust.adres_ost.value != s:
            ust.adres_ost.value = s
            ust.adres_ost.save()
            configfile.save()

    @bezpiecznie
    def konfiguruj(self):
        self.timer.stop()
        self.tx_timer.stop()
        self.vol_timer.stop()
        self.kolejka = []
        self.vol_kolejka = []

        teraz = time.time()
        cec = eHdmiCEC.getInstance()
        phys_addr = cec.getPhysicalAddress() if cec is not None else cec_core.PA_INVALID
        own_pa, auto_pa = self._wlasny_adres(phys_addr)

        if self.tracker is None:
            self.tracker = cec_core.DisplayTracker(own_pa=own_pa, auto_pa=auto_pa)
            self.tracker.init_address(phys_addr, teraz)
        else:
            self.tracker.set_own_pa(own_pa, auto_pa)
            self.tracker.phys_addr = phys_addr

        self.policy = cec_core.Policy({
            'tv_wl': ust.tv_wl.value,
            'tv_wyl': ust.tv_wyl.value,
            'tv_wyl_po': int(ust.tv_wyl_po.value),
            'tv_inne': ust.tv_inne.value,
            'tv_inne_po': int(ust.tv_inne_po.value),
            'pilot_power': ust.pilot_power.value,
            'box_wl': ust.box_wl.value,
            'box_wyl': ust.box_wyl.value,
        })
        self.policy.tv = self.tracker.stan
        self.policy.wejscie = self.tracker.wejscie
        self.policy.box_event(Screens.Standby.inStandby is not None, teraz)
        self.vol_enabled = bool(ust.enable.value and ust.vol_avr.value)

        if not ust.enable.value:
            self.log('wylaczona (wersja %s, adres %04x)' % (WERSJA, phys_addr))
            return

        self._wylacz_wbudowane_reakcje()
        self.log(
            'start %s: tv_wl=%s tv_wyl=%s/%s tv_inne=%s/%s pilot_power=%s '
            'box_wl=%s box_wyl=%s vol_avr=%s/%s adres=%s (phys=%04x)' % (
                WERSJA, ust.tv_wl.value, ust.tv_wyl.value, ust.tv_wyl_po.value,
                ust.tv_inne.value, ust.tv_inne_po.value, ust.pilot_power.value,
                ust.box_wl.value, ust.box_wyl.value, ust.vol_avr.value,
                ust.vol_repeat.value, self.adres_tekst(), phys_addr,
            )
        )
        self.timer.start(KROK_MS)
        if self.vol_enabled:
            self._wyslij_natychmiast(cec_core.AVR, cec_core.OP_GIVE_SYSTEM_AUDIO_STATUS, b'')

    def adres_tekst(self):
        pa = self.tracker and self.tracker.own_pa
        return cec_core.pa_str(pa) if pa else '?'

    # --- zdarzenia z eHdmiCEC ---

    def _dodaj_historie(self, tekst):
        self.historia.dodaj(time.strftime('%H:%M:%S'), tekst)

    @bezpiecznie
    def on_address_changed(self, address):
        teraz = time.time()
        poprz = self.tracker.phys_addr if self.tracker else cec_core.PA_INVALID
        opis = 'HPD %04x -> %04x' % (poprz, address)
        self._dodaj_historie(opis)
        self.log(opis)
        if self.tracker is None:
            return
        pa = cec_core.pa_from_int(address)
        if pa is not None:
            self._zapamietaj_adres(pa)
        zd = self.tracker.address_changed(address, teraz)
        self._obsluz_zdarzenia(zd, teraz)

    @bezpiecznie
    def on_cec_message(self, message):
        teraz = time.time()
        src = message.getAddress()
        cmd = message.getCommand()
        args = _wyciagnij_argumenty(message)
        opis = cec_core.format_cec_msg('RX', src, cmd, args)
        self._dodaj_historie(opis)
        if cmd == cec_core.OP_FEATURE_ABORT and args and args[0] == cec_core.OP_USER_CONTROL_PRESSED:
            self.log('UWAGA: urzadzenie %X odrzucilo klawisz glosnosci (%s)' % (src, opis))
        if self.tracker is None:
            return
        zd = self.tracker.message(src, cmd, args, teraz)
        self._obsluz_zdarzenia(zd, teraz)

    def _obsluz_zdarzenia(self, zd, teraz):
        for z in zd:
            self.log('ZDARZENIE: %s' % (' '.join(str(x) for x in z),))
            if ust.enable.value and self.policy is not None:
                self.wykonaj(self.policy.tv_event(z, teraz))

    @bezpiecznie
    def krok(self):
        if not ust.enable.value or self.tracker is None or self.policy is None:
            return
        teraz = time.time()
        zd = self.tracker.tick(teraz)
        self._obsluz_zdarzenia(zd, teraz)
        self.wykonaj(self.policy.tick(teraz))

    # --- stan boxa ---

    @bezpiecznie
    def wszedl_w_standby(self, el):
        if Screens.Standby.inStandby is not None:
            Screens.Standby.inStandby.onClose.append(self.wyszedl_ze_standby)
        self.box(True)

    @bezpiecznie
    def wyszedl_ze_standby(self):
        self.box(False)

    def box(self, standby):
        if not ust.enable.value or self.policy is None:
            return
        self.log('box: %s' % ('standby' if standby else 'dziala'))
        self.wykonaj(self.policy.box_event(standby, time.time()))

    # --- glosnosc na amplituner Yamaha ---

    def on_key_event(self, key_code, key_event):
        if not self.vol_enabled:
            return 0
        cec_key = KLAWISZE_GLOSNOSCI.get(key_code)
        if cec_key is None:
            return 0
        try:
            if key_event in (0, 2):  # MAKE / REPEAT
                cmd = cec_core.OP_USER_CONTROL_PRESSED
                data = bytes([cec_key])
            elif key_event == 1:     # BREAK
                cmd = cec_core.OP_USER_CONTROL_RELEASED
                data = b''
            else:
                return 0
            self._wyslij_natychmiast(cec_core.AVR, cmd, data)
            repeat = int(ust.vol_repeat.value) if key_event in (0, 2) else 0
            if repeat > 0:
                for _ in range(repeat):
                    self.vol_kolejka.append((cec_core.AVR, cmd, data))
                if not self.vol_timer.isActive():
                    self.vol_timer.start(ODSTEP_VOL_MS, True)
            return 1
        except Exception:
            self.log('blad (on_key_event): %s' % (
                traceback.format_exc().replace('\n', ' | ')))
            return 0

    @bezpiecznie
    def nadaj_vol_kolejke(self):
        if not self.vol_kolejka:
            return
        dst, cmd, data = self.vol_kolejka.pop(0)
        self._wyslij_natychmiast(dst, cmd, data)
        if self.vol_kolejka:
            self.vol_timer.start(ODSTEP_VOL_MS, True)

    # --- akcje i nadawanie CEC ---

    def wykonaj(self, akcje):
        for akcja, powod in akcje:
            self.log('AKCJA %s (%s)' % (akcja, powod))
            if akcja == cec_core.WAKE:
                if Screens.Standby.inStandby is not None:
                    Screens.Standby.inStandby.Power()
            elif akcja == cec_core.STANDBY:
                if Screens.Standby.inStandby is None:
                    AddNotification(Screens.Standby.Standby)
            elif akcja == cec_core.TV_ON:
                self.nadaj([(cec_core.TV, cec_core.OP_IMAGE_VIEW_ON, b'')])
            elif akcja == cec_core.TV_ON_INPUT:
                ramki = [(cec_core.TV, cec_core.OP_IMAGE_VIEW_ON, b'')]
                pa = self.tracker and self.tracker.own_pa
                if pa is not None:
                    ramki.append((
                        cec_core.BROADCAST, cec_core.OP_ACTIVE_SOURCE,
                        cec_core.pa_to_bytes(pa),
                    ))
                self.nadaj(ramki)
            elif akcja == cec_core.TV_OFF:
                self.nadaj([(cec_core.TV, cec_core.OP_STANDBY, b'')])

    def nadaj(self, ramki):
        if self.kolejka:
            pom = ', '.join(
                cec_core.format_cec_msg('TX', d, c, a) for d, c, a in self.kolejka
            )
            self.log('CEC pominiete (nowa akcja): %s' % pom)
            self.kolejka = []
        self.kolejka.extend(ramki)
        if not self.tx_timer.isActive():
            self.nadaj_kolejke()

    def _wyslij_natychmiast(self, dst, cmd, data):
        cec = eHdmiCEC.getInstance()
        opis = cec_core.format_cec_msg('TX', dst, cmd, data)
        self._dodaj_historie(opis)
        if cec is None:
            self.log('%s (brak eHdmiCEC)' % opis)
            return
        payload = data.decode('ISO-8859-1')
        cec.sendMessage(dst, cmd, payload, len(payload))
        self.log(opis)

    @bezpiecznie
    def nadaj_kolejke(self):
        if not self.kolejka:
            return
        dst, cmd, data = self.kolejka.pop(0)
        self._wyslij_natychmiast(dst, cmd, data)
        if self.kolejka:
            self.tx_timer.start(ODSTEP_TX_MS, True)

    # --- log i status ---

    def log(self, tekst):
        if not ust.log.value:
            return
        try:
            with open(LOG, 'a', encoding='utf-8') as f:
                f.write('%s %s\n' % (time.strftime('%Y-%m-%d %H:%M:%S'), tekst))
            if os.path.getsize(LOG) > LOG_MAX_B:
                with open(LOG, 'rb') as f:
                    f.seek(-(LOG_MAX_B // 2), 2)
                    f.readline()
                    reszta = f.read()
                with open(LOG, 'wb') as f:
                    f.write(reszta)
        except OSError:
            pass

    def status_krotki(self):
        t = self.tracker
        if t is None:
            return 'Wtyczka nie wystartowała - patrz %s.' % LOG
        stan = 'WŁĄCZONA' if ust.enable.value else 'WYŁĄCZONA'
        we = OPISY_WE.get(t.wejscie, 'nie wiadomo')
        if t.sciezka:
            we += ' (%s)' % t.sciezka
        tekst = '%s | Rzutnik: %s | Wejście: %s | Adres: %s | Yamaha: %s' % (
            stan, OPISY_TV.get(t.stan, '?'), we, self.adres_tekst(),
            OPISY_AUDIO.get(t.audio_mode, '?'),
        )
        if ust.enable.value and self.policy is not None:
            zost = self.policy.zostalo_do_uspienia(time.time())
            if zost is not None:
                tekst += ' | Uśpienie za %d s' % zost
        return tekst

    def status_pelny(self):
        t = self.tracker
        cec = eHdmiCEC.getInstance()
        log_addr = cec.getLogicalAddress() if cec is not None else -1
        phys_str = '%04x' % t.phys_addr if t is not None else '----'
        we = OPISY_WE.get(t.wejscie if t else None, 'nie wiadomo')
        if t and t.sciezka:
            we += ' (%s)' % t.sciezka
        linie = [
            'Wtyczka: %s (wersja %s)' % ('włączona' if ust.enable.value else 'wyłączona', WERSJA),
            'Rzutnik: %s   |   Wejście: %s' % (OPISY_TV.get(t.stan if t else None, '?'), we),
            'WeTek HDMI: %s (bieżący: %s, logiczny: %s)' % (
                self.adres_tekst(), phys_str, log_addr if log_addr >= 0 else '?'),
            'Amplituner Yamaha: audio %s   |   głośność CEC: %s' % (
                OPISY_AUDIO.get(t.audio_mode if t else None, '?'),
                'tak' if self.vol_enabled else 'nie'),
        ]
        if ust.enable.value and self.policy is not None:
            zost = self.policy.zostalo_do_uspienia(time.time())
            if zost is not None:
                linie.append('Zaplanowane uśpienie: za %d s (%s)' % (
                    zost, self.policy.uspij_powod or ''))
        return '\n'.join(linie)


sterownik = None


class WeTekCECStatus(Screen):
    skin = """
    <screen position="center,center" size="1120,680" title="WeTek CEC - Stan i komunikaty">
        <widget source="summary" render="Label" position="20,15" size="1080,150" font="Regular;22" />
        <widget source="log_title" render="Label" position="20,175" size="1080,30" font="Regular;22" foregroundColor="#f0d060" />
        <widget source="messages" render="Label" position="20,210" size="1080,410" font="Regular;20" />
        <widget source="key_red" render="Label" position="20,635" size="240,32" font="Regular;22" foregroundColor="#ff4040" />
        <widget source="key_yellow" render="Label" position="280,635" size="300,32" font="Regular;22" foregroundColor="#f0d060" />
    </screen>"""

    def __init__(self, session):
        Screen.__init__(self, session)
        self.setTitle('WeTek CEC %s - Stan' % WERSJA)
        self['summary'] = StaticText('')
        self['log_title'] = StaticText('Ostatnie komunikaty CEC (najnowsze na górze):')
        self['messages'] = StaticText('')
        self['key_red'] = StaticText('Zamknij')
        self['key_yellow'] = StaticText('Wyczyść listę')
        self['actions'] = ActionMap(['SetupActions', 'ColorActions'], {
            'cancel': self.close,
            'ok': self.close,
            'red': self.close,
            'yellow': self.wyczysc,
        }, -2)
        self.status_timer = eTimer()
        _podlacz_timer(self.status_timer, self.odswiez)
        self.status_timer.start(1000)
        self.onClose.append(self.status_timer.stop)
        self.odswiez()

    def odswiez(self):
        try:
            if sterownik is None:
                self['summary'].text = 'Sterownik nie wystartował.'
                self['messages'].text = ''
                return
            self['summary'].text = sterownik.status_pelny()
            linie = sterownik.historia.linie(najnowsze_pierwsze=True)[:16]
            self['messages'].text = '\n'.join(linie) if linie else '(brak odebranych komunikatów CEC)'
        except Exception:
            pass

    def wyczysc(self):
        if sterownik is not None:
            sterownik.historia.wyczysc()
            self.odswiez()


class WeTekCECSetup(Screen, ConfigListScreen):
    skin = """
    <screen position="center,center" size="1120,680" title="WeTek CEC">
        <widget name="config" position="20,15" size="1080,520" scrollbarMode="showOnDemand" />
        <widget source="status" render="Label" position="20,545" size="1080,75" font="Regular;21" />
        <widget source="key_red" render="Label" position="20,635" size="220,32" font="Regular;22" foregroundColor="#ff4040" />
        <widget source="key_green" render="Label" position="260,635" size="220,32" font="Regular;22" foregroundColor="#40ff40" />
        <widget source="key_yellow" render="Label" position="500,635" size="280,32" font="Regular;22" foregroundColor="#f0d060" />
    </screen>"""

    def __init__(self, session):
        Screen.__init__(self, session)
        self['key_red'] = StaticText('Anuluj')
        self['key_green'] = StaticText('Zapisz')
        self['key_yellow'] = StaticText('Stan i CEC')
        self['status'] = StaticText('')
        self['actions'] = ActionMap(['SetupActions', 'ColorActions'], {
            'ok': self.zapisz,
            'save': self.zapisz,
            'green': self.zapisz,
            'cancel': self.anuluj,
            'red': self.anuluj,
            'yellow': self.otworz_stan,
        }, -2)
        ConfigListScreen.__init__(self, self.lista(), session=session)
        self.setTitle('WeTek CEC %s' % WERSJA)
        self.status_timer = eTimer()
        _podlacz_timer(self.status_timer, self.odswiez_status)
        self.status_timer.start(1000)
        if sterownik is not None:
            sterownik.w_menu = True
        self.onClose.append(self._po_zamknieciu)
        self.odswiez_status()

    def _po_zamknieciu(self):
        self.status_timer.stop()
        if sterownik is not None:
            sterownik.w_menu = False

    def lista(self):
        e = getConfigListEntry
        l = [e('Włączona', ust.enable)]
        if not ust.enable.value:
            return l
        l += [
            e('Rzutnik się włącza (HDMI / CEC)', ust.tv_wl),
            e('Rzutnik się wyłącza / standby', ust.tv_wyl),
        ]
        if ust.tv_wyl.value != 'nic':
            l.append(e('Rzutnik się wyłącza: uśpij po', ust.tv_wyl_po))
        l.append(e('Rzutnik na innym wejściu', ust.tv_inne))
        if ust.tv_inne.value != 'nic':
            l.append(e('Rzutnik na innym wejściu: uśpij po', ust.tv_inne_po))
        l += [
            e('Klawisze zasilania z pilota (CEC)', ust.pilot_power),
            e('WeTek się budzi (pilot, timer)', ust.box_wl),
            e('WeTek zasypia (pilot, timer)', ust.box_wyl),
            e('Amplituner Yamaha: głośność (CEC)', ust.vol_avr),
        ]
        if ust.vol_avr.value:
            l.append(e('Amplituner Yamaha: powtórzenie głośności', ust.vol_repeat))
        l += [
            e('Własny adres HDMI WeTeka', ust.adres),
            e('Log %s' % LOG, ust.log),
        ]
        return l

    def przebuduj(self):
        self['config'].list = self.lista()
        if hasattr(self['config'], 'l') and hasattr(self['config'].l, 'setList'):
            self['config'].l.setList(self['config'].list)

    def keyLeft(self):
        ConfigListScreen.keyLeft(self)
        self.przebuduj()

    def keyRight(self):
        ConfigListScreen.keyRight(self)
        self.przebuduj()

    def otworz_stan(self):
        if self.session is not None:
            self.session.open(WeTekCECStatus)

    def odswiez_status(self):
        try:
            self['status'].text = sterownik.status_krotki() if sterownik else ''
        except Exception:
            pass

    def zapisz(self):
        for el in USTAWIENIA:
            el.save()
        configfile.save()
        if sterownik is not None:
            sterownik.konfiguruj()
        self.close()

    def anuluj(self):
        for el in USTAWIENIA:
            el.cancel()
        self.close()


def autostart(reason, **kwargs):
    global sterownik
    if reason == 0 and 'session' in kwargs and sterownik is None:
        sterownik = Sterownik(kwargs['session'])


def main(session, **kwargs):
    session.open(WeTekCECSetup)


def menu(menuid, **kwargs):
    if menuid == 'system':
        return [('WeTek CEC', main, 'wetek_cec', 46)]
    return []


def Plugins(**kwargs):
    return [
        PluginDescriptor(where=PluginDescriptor.WHERE_SESSIONSTART, fnc=autostart),
        PluginDescriptor(
            name='WeTek CEC',
            description='WeTek Play, rzutnik i amplituner przez HDMI-CEC',
            where=PluginDescriptor.WHERE_MENU,
            fnc=menu,
        ),
        PluginDescriptor(
            name='WeTek CEC',
            description='WeTek Play, rzutnik i amplituner przez HDMI-CEC',
            where=PluginDescriptor.WHERE_PLUGINMENU,
            fnc=main,
        ),
    ]
