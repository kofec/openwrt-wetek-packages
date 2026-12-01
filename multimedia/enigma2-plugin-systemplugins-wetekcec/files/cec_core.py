# -*- coding: utf-8 -*-
#
# cec_core.py - logika wtyczki WeTek CEC bez zaleznosci od enigmy (Python 3).
# Testy na PC: tests/test_cec_core.py.
#
# Dwie warstwy (wzorowane na NBoxCEC/cec_core.py):
#   DisplayTracker - stan rzutnika/TV ('y' / 'n' / None), aktywne wejscie
#                    ('wetek' / 'inne' / None) i status audio AVR z eventow
#                    eHdmiCEC (addressChanged + messageReceived),
#   Policy         - decyzje "zdarzenie -> akcja" wg ustawien uzytkownika
#                    z ochrona przed walka z pilotem (wlasne akcje nie wracaja
#                    jako polecenia do rzutnika).

from collections import deque

# Opcody CEC
OP_FEATURE_ABORT = 0x00
OP_IMAGE_VIEW_ON = 0x04
OP_TEXT_VIEW_ON = 0x0D
OP_STANDBY = 0x36
OP_USER_CONTROL_PRESSED = 0x44
OP_USER_CONTROL_RELEASED = 0x45
OP_GIVE_OSD_NAME = 0x46
OP_SET_OSD_NAME = 0x47
OP_SYSTEM_AUDIO_REQUEST = 0x70
OP_SET_SYSTEM_AUDIO_MODE = 0x72
OP_GIVE_SYSTEM_AUDIO_STATUS = 0x7D
OP_SYSTEM_AUDIO_MODE_STATUS = 0x7E
OP_ROUTING_CHANGE = 0x80
OP_ROUTING_INFO = 0x81
OP_ACTIVE_SOURCE = 0x82
OP_GIVE_PA = 0x83
OP_REPORT_PA = 0x84
OP_REQUEST_ACTIVE_SOURCE = 0x85
OP_SET_STREAM_PATH = 0x86
OP_DEVICE_VENDOR_ID = 0x87
OP_MENU_REQUEST = 0x8D
OP_MENU_STATUS = 0x8E
OP_GIVE_POWER_STATUS = 0x8F
OP_REPORT_POWER_STATUS = 0x90
OP_INACTIVE_SOURCE = 0x9D
OP_CEC_VERSION = 0x9E
OP_GET_CEC_VERSION = 0x9F

# Adresy logiczne
TV = 0x0
AVR = 0x5
BROADCAST = 0xF

# Kody User Control Pressed (0x44)
CEC_KEY_POWER = 0x40
CEC_KEY_VOL_UP = 0x41
CEC_KEY_VOL_DOWN = 0x42
CEC_KEY_MUTE = 0x43
CEC_KEY_POWER_TOGGLE = 0x6B
CEC_KEY_POWER_OFF_FN = 0x6C
CEC_KEY_POWER_ON_FN = 0x6D
CEC_POWER_KEYS = (
    CEC_KEY_POWER,
    CEC_KEY_POWER_TOGGLE,
    CEC_KEY_POWER_OFF_FN,
    CEC_KEY_POWER_ON_FN,
)

PA_INVALID = 0xFFFF

ECHO_TRASY_S = 3.0       # Active Source 0.0.0.0 od TV tuz po Routing Change = echo
PO_STANDBY_S = 2.0       # krotkie wyciszenie po Standby od TV
HPD_OFF_DEBOUNCE_S = 10.0  # FFFF przez tyle s = rzutnik wylaczony (nie mrugniecie)
WLASNA_AKCJA_S = 30.0    # zmiana stanu boxa po naszej akcji = nasza

OP_NAZWY = {
    OP_FEATURE_ABORT: 'Feature Abort',
    OP_IMAGE_VIEW_ON: 'Image View On',
    OP_TEXT_VIEW_ON: 'Text View On',
    OP_STANDBY: 'Standby',
    OP_USER_CONTROL_PRESSED: 'User Control Pressed',
    OP_USER_CONTROL_RELEASED: 'User Control Released',
    OP_GIVE_OSD_NAME: 'Give OSD Name',
    OP_SET_OSD_NAME: 'Set OSD Name',
    OP_SYSTEM_AUDIO_REQUEST: 'System Audio Request',
    OP_SET_SYSTEM_AUDIO_MODE: 'Set System Audio Mode',
    OP_GIVE_SYSTEM_AUDIO_STATUS: 'Give System Audio Status',
    OP_SYSTEM_AUDIO_MODE_STATUS: 'System Audio Mode Status',
    OP_ROUTING_CHANGE: 'Routing Change',
    OP_ROUTING_INFO: 'Routing Info',
    OP_ACTIVE_SOURCE: 'Active Source',
    OP_GIVE_PA: 'Give Physical Address',
    OP_REPORT_PA: 'Report Physical Address',
    OP_REQUEST_ACTIVE_SOURCE: 'Request Active Source',
    OP_SET_STREAM_PATH: 'Set Stream Path',
    OP_DEVICE_VENDOR_ID: 'Device Vendor ID',
    OP_MENU_REQUEST: 'Menu Request',
    OP_MENU_STATUS: 'Menu Status',
    OP_GIVE_POWER_STATUS: 'Give Power Status',
    OP_REPORT_POWER_STATUS: 'Report Power Status',
    OP_INACTIVE_SOURCE: 'Inactive Source',
    OP_CEC_VERSION: 'CEC Version',
    OP_GET_CEC_VERSION: 'Get CEC Version',
}

UI_NAZWY = {
    CEC_KEY_POWER: 'Power',
    CEC_KEY_VOL_UP: 'Volume Up',
    CEC_KEY_VOL_DOWN: 'Volume Down',
    CEC_KEY_MUTE: 'Mute',
    CEC_KEY_POWER_TOGGLE: 'Power Toggle',
    CEC_KEY_POWER_OFF_FN: 'Power Off Function',
    CEC_KEY_POWER_ON_FN: 'Power On Function',
}


def pa_from_int(addr):
    """0x1000 -> (1, 0, 0, 0); 0xFFFF lub 0x0000 -> None."""
    if addr is None or addr < 0 or addr > 0xFFFF:
        return None
    if addr == PA_INVALID or addr == 0x0000:
        return None
    return ((addr >> 12) & 0xF, (addr >> 8) & 0xF, (addr >> 4) & 0xF, addr & 0xF)


def pa_to_int(pa):
    """(1, 0, 0, 0) -> 0x1000."""
    if pa is None or len(pa) != 4:
        return None
    return (pa[0] << 12) | (pa[1] << 8) | (pa[2] << 4) | pa[3]


def pa_to_bytes(pa):
    """(1, 0, 0, 0) -> b'\\x10\\x00'."""
    val = pa_to_int(pa)
    if val is None:
        return b''
    return bytes([(val >> 8) & 0xFF, val & 0xFF])


def pa_str(pa):
    """(1, 0, 0, 0) -> '1.0.0.0'."""
    if pa is None:
        return '?'
    return '%X.%X.%X.%X' % pa


def pa_bytes_str(hi, lo):
    """(0x10, 0x00) -> '1.0.0.0'."""
    return '%X.%X.%X.%X' % (hi >> 4, hi & 0xF, lo >> 4, lo & 0xF)


def pa_parse(s):
    """'1.0.0.0' -> (1, 0, 0, 0) albo None."""
    if not s:
        return None
    try:
        t = tuple(int(x, 16) for x in s.strip().split('.'))
    except (ValueError, AttributeError):
        return None
    if len(t) != 4 or any(x < 0 or x > 15 for x in t):
        return None
    return t


def pa_covers(path, own):
    """Czy wyswietlacz przelaczony na `path` pokazuje urzadzenie `own`
    (path rowne albo nad own, np. 1.0.0.0 nad 1.1.0.0). 0.0.0.0 = sam TV -> False."""
    if path is None or own is None or path == (0, 0, 0, 0):
        return False
    for a, b in zip(path, own):
        if a == 0:
            return True
        if a != b:
            return False
    return True


def format_cec_msg(direction, addr, cmd, args=()):
    """Czytelny opis komunikatu CEC do logu i ekranu stanu."""
    if cmd == OP_FEATURE_ABORT and not args:
        return '%s %X Polling' % (direction, addr)
    hex_bytes = ' '.join(['%02x' % cmd] + ['%02x' % b for b in args])
    nazwa = OP_NAZWY.get(cmd, '')
    if cmd == OP_USER_CONTROL_PRESSED and args:
        ui = UI_NAZWY.get(args[0])
        if ui:
            nazwa = ui
    elif cmd in (OP_ROUTING_INFO, OP_ACTIVE_SOURCE, OP_SET_STREAM_PATH) and len(args) >= 2:
        nazwa = '%s %s' % (nazwa, pa_bytes_str(args[0], args[1]))
    elif cmd == OP_ROUTING_CHANGE and len(args) >= 4:
        nazwa = '%s %s->%s' % (
            nazwa, pa_bytes_str(args[0], args[1]), pa_bytes_str(args[2], args[3]))
    elif cmd in (OP_SET_SYSTEM_AUDIO_MODE, OP_SYSTEM_AUDIO_MODE_STATUS) and args:
        nazwa = '%s %s' % (nazwa, 'ON' if args[0] else 'OFF')
    if nazwa:
        return '%s %X %s (%s)' % (direction, addr, hex_bytes, nazwa)
    return '%s %X %s' % (direction, addr, hex_bytes)


class HistoriaCEC:
    """Bufor kolowy ostatnich zdarzen CEC (RX, TX, zmiany adresu HDMI)."""

    def __init__(self, maxlen=25):
        self._wpisy = deque(maxlen=maxlen)

    def dodaj(self, czas_str, tekst):
        self._wpisy.append('%s %s' % (czas_str, tekst))

    def wyczysc(self):
        self._wpisy.clear()

    def linie(self, najnowsze_pierwsze=True):
        if najnowsze_pierwsze:
            return list(reversed(self._wpisy))
        return list(self._wpisy)


class DisplayTracker:
    """Stan rzutnika/TV, aktywnego wejscia i audio AVR z eventow eHdmiCEC.

    Zdarzenia zwracane przez address_changed(), message() i tick():
      ('tv', 'y'|'n', powod)           - zmiana stanu rzutnika ('hdmi'/'cec'/'standby')
      ('wejscie', 'wetek'|'inne', str) - zmiana aktywnego wejscia
      ('audio', True|False)            - zmiana System Audio Mode (Yamaha)
      ('power_key', ui_code)           - klawisz zasilania z pilota przez CEC
    """

    def __init__(self, own_pa=None, auto_pa=True, hpd_off_debounce_s=HPD_OFF_DEBOUNCE_S):
        self.own_pa = own_pa
        self.auto_pa = auto_pa
        self.hpd_off_debounce_s = hpd_off_debounce_s
        self.phys_addr = PA_INVALID
        self.stan = None
        self.wejscie = None
        self.sciezka = None
        self.audio_mode = None
        self.hpd_off_since = None
        self.t_wyl = 0.0
        self.t_trasa = 0.0

    def init_address(self, addr, teraz):
        """Stan poczatkowy po starcie wtyczki (bez falszywego 'tv y')."""
        self.phys_addr = addr
        pa = pa_from_int(addr)
        if pa is not None:
            if self.auto_pa:
                self.own_pa = pa
            self.stan = 'y'
            self.hpd_off_since = None
        elif addr == PA_INVALID:
            # Start przy wylaczonym rzutniku: po debounce zglosi ('tv', 'n', 'hdmi'),
            # dzieki czemu box po zaniku pradu moze sie uspic, jesli tak ustawiono.
            self.hpd_off_since = teraz

    def set_own_pa(self, pa, auto_pa):
        self.auto_pa = auto_pa
        if pa is not None:
            self.own_pa = pa

    def address_changed(self, addr, teraz):
        self.phys_addr = addr
        zd = []
        pa = pa_from_int(addr)
        if pa is not None:
            if self.auto_pa:
                self.own_pa = pa
            self.hpd_off_since = None
            if self.stan != 'y':
                self.stan = 'y'
                zd.append(('tv', 'y', 'hdmi'))
        elif addr == PA_INVALID:
            if self.stan != 'n' and self.hpd_off_since is None:
                self.hpd_off_since = teraz
        return zd

    def _ustaw_wejscie(self, hi, lo, zd):
        s = pa_bytes_str(hi, lo)
        w = 'wetek' if pa_covers(pa_parse(s), self.own_pa) else 'inne'
        if w != self.wejscie or s != self.sciezka:
            zmiana_w = (w != self.wejscie)
            self.wejscie = w
            self.sciezka = s
            if zmiana_w:
                zd.append(('wejscie', w, s))

    def message(self, src, cmd, args, teraz):
        zd = []
        if cmd == OP_STANDBY and src == TV:
            self.hpd_off_since = None
            self.t_wyl = max(self.t_wyl, teraz)
            self.wejscie = None
            self.sciezka = None
            if self.stan != 'n':
                self.stan = 'n'
                zd.append(('tv', 'n', 'standby'))
            return zd

        if src == TV and cmd in (
            OP_IMAGE_VIEW_ON, OP_TEXT_VIEW_ON, OP_REPORT_PA,
            OP_ROUTING_CHANGE, OP_SET_STREAM_PATH, OP_ACTIVE_SOURCE,
        ):
            if self.t_wyl == 0.0 or teraz > self.t_wyl + PO_STANDBY_S:
                self.hpd_off_since = None
                if self.stan != 'y':
                    self.stan = 'y'
                    zd.append(('tv', 'y', 'cec'))

        if cmd == OP_ROUTING_CHANGE and len(args) >= 4:
            if src == TV:
                self.t_trasa = teraz
            self._ustaw_wejscie(args[2], args[3], zd)
        elif cmd in (OP_SET_STREAM_PATH, OP_ACTIVE_SOURCE, OP_ROUTING_INFO) and len(args) >= 2:
            if (cmd == OP_ACTIVE_SOURCE and src == TV and args[0] == 0 and args[1] == 0
                    and self.t_trasa > 0.0 and teraz - self.t_trasa <= ECHO_TRASY_S):
                pass
            else:
                self._ustaw_wejscie(args[0], args[1], zd)
        elif cmd in (OP_SET_SYSTEM_AUDIO_MODE, OP_SYSTEM_AUDIO_MODE_STATUS) and len(args) >= 1:
            mode = bool(args[0])
            if mode != self.audio_mode:
                self.audio_mode = mode
                zd.append(('audio', mode))
        elif cmd == OP_USER_CONTROL_PRESSED and len(args) >= 1 and args[0] in CEC_POWER_KEYS:
            zd.append(('power_key', args[0]))

        return zd

    def tick(self, teraz):
        if (self.hpd_off_since is not None
                and teraz - self.hpd_off_since >= self.hpd_off_debounce_s):
            self.hpd_off_since = None
            if self.stan != 'n':
                self.stan = 'n'
                self.wejscie = None
                self.sciezka = None
                return [('tv', 'n', 'hdmi')]
        return []


# Ustawienia Policy (domyslnie wszystko "nic" / "ignoruj")
DOMYSLNE = {
    'tv_wl': 'nic',           # nic / obudz / obudz_wetek
    'tv_wyl': 'nic',          # nic / usypiaj
    'tv_wyl_po': 180,
    'tv_inne': 'nic',         # nic / usypiaj
    'tv_inne_po': 600,
    'pilot_power': 'ignoruj', # ignoruj / obudz / uspij / oba
    'box_wl': 'nic',          # nic / wlacz_tv / wlacz_tv_wejscie
    'box_wyl': 'nic',         # nic / wylacz_tv_wetek / wylacz_tv
}

# Akcje Policy
WAKE = 'obudz_box'
STANDBY = 'uspij_box'
TV_ON = 'wlacz_tv'
TV_ON_INPUT = 'wlacz_tv_wejscie'
TV_OFF = 'wylacz_tv'


class Policy:
    """Decyzje ze zdarzen rzutnika, pilota CEC i boxa.
    Kazda metoda zwraca liste (akcja, powod)."""

    def __init__(self, ust=None):
        self.ust = dict(DOMYSLNE)
        if ust:
            self.ust.update(ust)
        self.tv = None
        self.wejscie = None
        self.box_standby = None
        self.uspij_o = None
        self.uspij_powod = None
        self.nasze = {}

    def _plan(self, teraz, po, powod):
        if self.box_standby is False:
            if po <= 0:
                self._anuluj()
                return self._wyk(STANDBY, teraz, powod)
            self.uspij_o = teraz + po
            self.uspij_powod = powod
        return []

    def _anuluj(self):
        self.uspij_o = None
        self.uspij_powod = None

    def _nasza(self, akcja, teraz):
        t = self.nasze.pop(akcja, None)
        return t is not None and teraz - t <= WLASNA_AKCJA_S

    def _wyk(self, akcja, teraz, powod):
        self.nasze[akcja] = teraz
        return [(akcja, powod)]

    def zostalo_do_uspienia(self, teraz):
        if self.uspij_o is None:
            return None
        return max(0, int(round(self.uspij_o - teraz)))

    def tv_event(self, zd, teraz):
        u = self.ust
        out = []
        typ = zd[0]
        if typ == 'tv':
            poprz = self.tv
            self.tv = zd[1]
            if zd[1] == 'n':
                self.wejscie = None
                self._anuluj()
                if poprz != 'n' and u['tv_wyl'] == 'usypiaj':
                    out += self._plan(teraz, u['tv_wyl_po'], 'rzutnik wylaczony')
            elif zd[1] == 'y':
                self._anuluj()
                if poprz == 'n' and u['tv_wl'] == 'obudz' and self.box_standby:
                    out += self._wyk(WAKE, teraz, 'rzutnik wlaczony')
        elif typ == 'wejscie':
            self.wejscie = zd[1]
            if zd[1] == 'wetek':
                self._anuluj()
                if u['tv_wl'] == 'obudz_wetek' and self.box_standby:
                    out += self._wyk(WAKE, teraz, 'rzutnik przelaczony na WeTeka')
            elif zd[1] == 'inne' and u['tv_inne'] == 'usypiaj':
                out += self._plan(teraz, u['tv_inne_po'], 'rzutnik na innym wejsciu')
        elif typ == 'power_key':
            out += self._power_key(zd[1], teraz)
        return out

    def _power_key(self, kod, teraz):
        tryb = self.ust['pilot_power']
        if tryb == 'ignoruj':
            return []
        nazwa = UI_NAZWY.get(kod, '0x%02x' % kod)
        chce_obudz = (
            tryb in ('obudz', 'oba')
            and kod in (CEC_KEY_POWER_ON_FN, CEC_KEY_POWER, CEC_KEY_POWER_TOGGLE)
        )
        chce_uspij = (
            tryb in ('uspij', 'oba')
            and kod in (CEC_KEY_POWER_OFF_FN, CEC_KEY_POWER, CEC_KEY_POWER_TOGGLE)
        )
        if self.box_standby is True and chce_obudz:
            self._anuluj()
            return self._wyk(WAKE, teraz, 'pilot CEC: %s' % nazwa)
        if self.box_standby is False and chce_uspij:
            self._anuluj()
            return self._wyk(STANDBY, teraz, 'pilot CEC: %s' % nazwa)
        return []

    def box_event(self, standby, teraz):
        """Box wszedl w standby (True) albo z niego wyszedl (False)."""
        u = self.ust
        poprz = self.box_standby
        self.box_standby = standby
        out = []
        if poprz is None or poprz == standby:
            return out
        self._anuluj()
        if standby:
            if self._nasza(STANDBY, teraz):
                return out
            if u['box_wyl'] == 'wylacz_tv' and self.tv != 'n':
                out += self._wyk(TV_OFF, teraz, 'WeTek uspiony')
            elif (u['box_wyl'] == 'wylacz_tv_wetek'
                  and self.tv == 'y' and self.wejscie == 'wetek'):
                out += self._wyk(TV_OFF, teraz, 'WeTek uspiony, rzutnik pokazywal WeTeka')
        else:
            if self._nasza(WAKE, teraz):
                return out
            if u['box_wl'] == 'wlacz_tv':
                out += self._wyk(TV_ON, teraz, 'WeTek obudzony')
            elif u['box_wl'] == 'wlacz_tv_wejscie':
                out += self._wyk(TV_ON_INPUT, teraz, 'WeTek obudzony')
            if (self.wejscie == 'inne' and u['tv_inne'] == 'usypiaj'
                    and u['box_wl'] != 'wlacz_tv_wejscie'):
                out += self._plan(teraz, u['tv_inne_po'], 'rzutnik na innym wejsciu')
        return out

    def tick(self, teraz):
        if self.uspij_o is not None and teraz >= self.uspij_o:
            powod = self.uspij_powod
            self._anuluj()
            if self.box_standby is False:
                return self._wyk(STANDBY, teraz, powod)
        return []
