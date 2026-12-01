# -*- coding: utf-8 -*-
#
# Testy logiki wtyczki WeTek CEC (files/cec_core.py) pod Pythonem 3:
#   python tests/test_cec_core.py

import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'files'))
import cec_core as c  # noqa: E402


class Uklad:
    """DisplayTracker + Policy + symulowany box (stan boxa idzie za akcjami)."""

    def __init__(self, init_addr=0x1000, ust=None, box_standby=False,
                 own_pa=None, auto_pa=True, debounce_s=10.0):
        self.tr = c.DisplayTracker(own_pa=own_pa, auto_pa=auto_pa, hpd_off_debounce_s=debounce_s)
        self.tr.init_address(init_addr, 0.0)
        self.po = c.Policy(ust)
        self.po.tv = self.tr.stan
        self.po.box_event(box_standby, 0.0)
        self.box = box_standby
        self.log = []

    def _akcje(self, akcje, t):
        for a, powod in akcje:
            self.log.append((t, a))
            if a == c.WAKE:
                self.box_zmiana(False, t)
            elif a == c.STANDBY:
                self.box_zmiana(True, t)

    def _zd(self, zd, t):
        for z in zd:
            self.log.append((t, z))
            self._akcje(self.po.tv_event(z, t), t)

    def hpd(self, addr, t):
        self._zd(self.tr.address_changed(addr, t), t)
        self._akcje(self.po.tick(t), t)

    def msg(self, src, cmd, args, t):
        self._zd(self.tr.message(src, cmd, args, t), t)
        self._akcje(self.po.tick(t), t)

    def tick(self, t):
        self._zd(self.tr.tick(t), t)
        self._akcje(self.po.tick(t), t)

    def box_zmiana(self, standby, t):
        self.box = standby
        self._akcje(self.po.box_event(standby, t), t)

    def akcje(self):
        return [x[1] for x in self.log if isinstance(x[1], str)]


class AdresyIFormat(unittest.TestCase):
    def test_adresy(self):
        self.assertEqual(c.pa_from_int(0x1000), (1, 0, 0, 0))
        self.assertEqual(c.pa_from_int(0x1234), (1, 2, 3, 4))
        self.assertIsNone(c.pa_from_int(0xFFFF))
        self.assertIsNone(c.pa_from_int(0x0000))
        self.assertEqual(c.pa_to_int((1, 0, 0, 0)), 0x1000)
        self.assertEqual(c.pa_to_bytes((1, 1, 0, 0)), b'\x11\x00')
        self.assertEqual(c.pa_str((2, 1, 0, 0)), '2.1.0.0')
        self.assertEqual(c.pa_parse('1.0.0.0'), (1, 0, 0, 0))
        self.assertIsNone(c.pa_parse('zle'))

    def test_pa_covers(self):
        self.assertTrue(c.pa_covers((1, 0, 0, 0), (1, 0, 0, 0)))
        self.assertTrue(c.pa_covers((1, 0, 0, 0), (1, 1, 0, 0)))
        self.assertFalse(c.pa_covers((1, 2, 0, 0), (1, 1, 0, 0)))
        self.assertFalse(c.pa_covers((2, 0, 0, 0), (1, 0, 0, 0)))
        self.assertFalse(c.pa_covers((0, 0, 0, 0), (1, 0, 0, 0)))

    def test_format_i_historia(self):
        self.assertEqual(
            c.format_cec_msg('RX', 0, 0x44, (0x6D,)),
            'RX 0 44 6d (Power On Function)',
        )
        self.assertEqual(
            c.format_cec_msg('RX', 5, 0x72, (0x01,)),
            'RX 5 72 01 (Set System Audio Mode ON)',
        )
        self.assertEqual(
            c.format_cec_msg('RX', 0, 0x80, (0x00, 0x00, 0x10, 0x00)),
            'RX 0 80 00 00 10 00 (Routing Change 0.0.0.0->1.0.0.0)',
        )
        h = c.HistoriaCEC(maxlen=2)
        h.dodaj('21:24:01', 'A')
        h.dodaj('21:24:02', 'B')
        h.dodaj('21:24:03', 'C')
        self.assertEqual(h.linie(), ['21:24:03 C', '21:24:02 B'])
        h.wyczysc()
        self.assertEqual(h.linie(), [])


class RzutnikHpdICec(unittest.TestCase):
    def test_rzutnik_bez_cec_budzi_po_hpd(self):
        # Rzutnik FMX nie wysyla zadnego komunikatu CEC przy wlaczeniu - tylko FFFF -> 1000
        u = Uklad(init_addr=0xFFFF, ust={'tv_wl': 'obudz'}, box_standby=True)
        u.tick(15.0)
        self.assertEqual(u.tr.stan, 'n')
        self.assertTrue(u.box)
        u.hpd(0x1000, 100.0)
        self.assertEqual(u.tr.stan, 'y')
        self.assertEqual(u.tr.own_pa, (1, 0, 0, 0))
        self.assertFalse(u.box)
        self.assertEqual(u.akcje(), [c.WAKE])

    def test_mrugniecie_hpd_nie_usypia(self):
        u = Uklad(init_addr=0x1000, ust={'tv_wyl': 'usypiaj', 'tv_wyl_po': 15}, box_standby=False)
        u.hpd(0xFFFF, 10.0)
        u.tick(15.0)                     # 5 s < 10 s debounce
        self.assertEqual(u.tr.stan, 'y')
        u.hpd(0x1000, 16.0)              # wrocil
        u.tick(60.0)
        self.assertFalse(u.box)
        self.assertEqual(u.akcje(), [])

    def test_wylaczenie_hpd_usypia_po_opoznieniu_a_powrot_anuluje(self):
        u = Uklad(init_addr=0x1000, ust={'tv_wyl': 'usypiaj', 'tv_wyl_po': 60}, box_standby=False)
        u.hpd(0xFFFF, 10.0)
        u.tick(20.0)                     # po 10 s debounce -> tv 'n', plan na 80.0
        self.assertEqual(u.tr.stan, 'n')
        self.assertEqual(u.po.zostalo_do_uspienia(50.0), 30)
        u.hpd(0x1000, 50.0)              # rzutnik wlaczony z powrotem -> anuluje
        u.tick(120.0)
        self.assertFalse(u.box)
        self.assertEqual(u.akcje(), [])

    def test_standby_cec_usypia_od_razu_gdy_po_zero(self):
        u = Uklad(init_addr=0x1000, ust={'tv_wyl': 'usypiaj', 'tv_wyl_po': 0}, box_standby=False)
        u.msg(c.TV, c.OP_STANDBY, (), 30.0)
        self.assertTrue(u.box)
        self.assertEqual(u.akcje(), [c.STANDBY])

    def test_obudz_tylko_na_wejsciu_weteka(self):
        u = Uklad(init_addr=0xFFFF, own_pa=(1, 0, 0, 0), ust={'tv_wl': 'obudz_wetek'}, box_standby=True)
        u.tick(15.0)
        u.hpd(0x1000, 100.0)
        self.assertTrue(u.box)           # samo HPD nie budzi przy obudz_wetek
        u.msg(c.TV, c.OP_ROUTING_CHANGE, (0x00, 0x00, 0x20, 0x00), 101.0)
        self.assertEqual(u.tr.wejscie, 'inne')
        self.assertTrue(u.box)
        u.msg(c.TV, c.OP_SET_STREAM_PATH, (0x10, 0x00), 105.0)
        self.assertEqual(u.tr.wejscie, 'wetek')
        self.assertFalse(u.box)
        self.assertEqual(u.akcje(), [c.WAKE])

    def test_echo_active_source_po_routing_change(self):
        tr = c.DisplayTracker(own_pa=(1, 0, 0, 0))
        tr.init_address(0x1000, 0.0)
        zd1 = tr.message(c.TV, c.OP_ROUTING_CHANGE, (0x00, 0x00, 0x10, 0x00), 10.0)
        self.assertEqual(zd1, [('wejscie', 'wetek', '1.0.0.0')])
        zd2 = tr.message(c.TV, c.OP_ACTIVE_SOURCE, (0x00, 0x00), 10.5)
        self.assertEqual(zd2, [])        # echo 0.0.0.0 zignorowane
        self.assertEqual(tr.wejscie, 'wetek')

    def test_inne_wejscie_usypia_a_powrot_anuluje(self):
        u = Uklad(init_addr=0x1000, ust={'tv_inne': 'usypiaj', 'tv_inne_po': 300}, box_standby=False)
        u.msg(c.TV, c.OP_ROUTING_CHANGE, (0x10, 0x00, 0x20, 0x00), 10.0)
        u.tick(200.0)
        self.assertFalse(u.box)
        u.msg(c.TV, c.OP_ROUTING_CHANGE, (0x20, 0x00, 0x10, 0x00), 210.0)
        u.tick(400.0)
        self.assertFalse(u.box)
        # teraz zostaje na innym wejsciu przez 300 s
        u.msg(c.TV, c.OP_ACTIVE_SOURCE, (0x20, 0x00), 500.0)
        u.tick(799.0)
        self.assertFalse(u.box)
        u.tick(800.0)
        self.assertTrue(u.box)
        self.assertEqual(u.akcje(), [c.STANDBY])

    def test_yamaha_audio_mode(self):
        tr = c.DisplayTracker(own_pa=(1, 0, 0, 0))
        self.assertEqual(tr.message(c.AVR, c.OP_SET_SYSTEM_AUDIO_MODE, (0x01,), 1.0), [('audio', True)])
        self.assertEqual(tr.message(c.AVR, c.OP_SYSTEM_AUDIO_MODE_STATUS, (0x01,), 2.0), [])
        self.assertEqual(tr.message(c.AVR, c.OP_SET_SYSTEM_AUDIO_MODE, (0x00,), 3.0), [('audio', False)])


class PilotZasilanieCec(unittest.TestCase):
    def test_ignoruj(self):
        for standby in (True, False):
            for kod in c.CEC_POWER_KEYS:
                u = Uklad(init_addr=0x1000, ust={'pilot_power': 'ignoruj'}, box_standby=standby)
                u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (kod,), 10.0)
                self.assertEqual(u.akcje(), [])

    def test_tylko_obudz(self):
        # 44 6D (Power On Function) budzi ze standby, nie usypia dzialajacego
        u = Uklad(init_addr=0x1000, ust={'pilot_power': 'obudz'}, box_standby=True)
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_ON_FN,), 10.0)
        self.assertFalse(u.box)
        self.assertEqual(u.akcje(), [c.WAKE])
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_ON_FN,), 20.0)
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_OFF_FN,), 21.0)
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER,), 22.0)
        self.assertFalse(u.box)
        self.assertEqual(u.akcje(), [c.WAKE])
        # Power Off (0x6C) nie budzi w standby
        u2 = Uklad(init_addr=0x1000, ust={'pilot_power': 'obudz'}, box_standby=True)
        u2.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_OFF_FN,), 10.0)
        self.assertTrue(u2.box)
        self.assertEqual(u2.akcje(), [])

    def test_tylko_uspij(self):
        u = Uklad(init_addr=0x1000, ust={'pilot_power': 'uspij'}, box_standby=False)
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_ON_FN,), 10.0)
        self.assertFalse(u.box)          # Power On nie usypia
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_OFF_FN,), 11.0)
        self.assertTrue(u.box)
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER,), 12.0)
        self.assertTrue(u.box)           # nie budzi

    def test_oba(self):
        u = Uklad(init_addr=0x1000, ust={'pilot_power': 'oba'}, box_standby=True)
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_ON_FN,), 10.0)
        self.assertFalse(u.box)
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_ON_FN,), 11.0)
        self.assertFalse(u.box)          # 6D nie usypia
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_TOGGLE,), 12.0)
        self.assertTrue(u.box)           # 6B usypia dzialajacego
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER,), 13.0)
        self.assertFalse(u.box)          # 40 budzi spiacego
        u.msg(c.TV, c.OP_USER_CONTROL_PRESSED, (c.CEC_KEY_POWER_OFF_FN,), 14.0)
        self.assertTrue(u.box)           # 6C usypia


class BoxSterujeRzutnikiem(unittest.TestCase):
    def test_wlasne_uspienie_nie_wylacza_rzutnika(self):
        ust = {'tv_wl': 'obudz', 'tv_wyl': 'usypiaj', 'tv_wyl_po': 60,
               'box_wl': 'wlacz_tv_wejscie', 'box_wyl': 'wylacz_tv'}
        u = Uklad(init_addr=0xFFFF, ust=ust, box_standby=True)
        u.tick(15.0)
        u.hpd(0x1000, 100.0)             # obudzony przez wtyczke -> bez TV_ON_INPUT
        u.msg(c.TV, c.OP_STANDBY, (), 200.0)
        u.tick(265.0)                    # uspiony przez wtyczke -> bez TV_OFF
        self.assertEqual(u.akcje(), [c.WAKE, c.STANDBY])

    def test_reczne_budzenie_i_usypianie_weteka(self):
        ust = {'box_wl': 'wlacz_tv_wejscie', 'box_wyl': 'wylacz_tv_wetek'}
        u = Uklad(init_addr=0x1000, ust=ust, box_standby=True)
        u.box_zmiana(False, 10.0)
        self.assertEqual(u.akcje(), [c.TV_ON_INPUT])
        # Rzutnik pokazuje inne wejscie -> nie wylacza rzutnika
        u.msg(c.TV, c.OP_ACTIVE_SOURCE, (0x20, 0x00), 20.0)
        u.box_zmiana(True, 30.0)
        self.assertEqual(u.akcje(), [c.TV_ON_INPUT])
        # Rzutnik pokazuje WeTeka -> wylacza rzutnik
        u.box_zmiana(False, 40.0)
        u.msg(c.TV, c.OP_SET_STREAM_PATH, (0x10, 0x00), 45.0)
        u.box_zmiana(True, 50.0)
        self.assertEqual(u.akcje(), [c.TV_ON_INPUT, c.TV_ON_INPUT, c.TV_OFF])


if __name__ == '__main__':
    unittest.main()
