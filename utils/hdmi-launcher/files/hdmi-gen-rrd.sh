#!/bin/sh
# Generuje wykresy PNG z bazy collectd/rrdtool1 dla hdmi-launcher.
# Uzycie: hdmi-gen-rrd.sh [plik.png] [net|temp|cpu|cpufreq|mem|load] [-2h|-24h|-7d]
# Zgodny z rrdtool1 (1.0.50 w OpenWrt 25.12): --imgformat PNG, 6-cyfrowe kolory #RRGGBB,
# brak ':' w etykietach GPRINT.

OUT_PNG="${1:-/tmp/net.png}"
CHART="${2:-net}"
SPAN="${3:--2h}"
TMP_PNG="${OUT_PNG}.tmp"

if ! command -v rrdtool >/dev/null 2>&1; then
    echo "Brak rrdtool (zainstaluj pakiet rrdtool1 i collectd)" >&2
    exit 1
fi

case "$SPAN" in
    -2h)  SPAN_LABEL="ostatnie 2h" ;;
    -24h) SPAN_LABEL="ostatnie 24h" ;;
    -7d)  SPAN_LABEL="ostatnie 7 dni" ;;
    *)    SPAN="-2h"; SPAN_LABEL="ostatnie 2h" ;;
esac

# Znajdz katalog hosta w bazie RRD collectd
RRD_BASE=""
for dir in /tmp/rrd/* /var/lib/rrd/*; do
    if [ -d "$dir" ]; then
        RRD_BASE="$dir"
        break
    fi
done

if [ -z "$RRD_BASE" ]; then
    echo "Brak bazy RRD w /tmp/rrd lub /var/lib/rrd (sprawdz collectd)" >&2
    exit 1
fi

COMMON_OPTS="--imgformat PNG --start $SPAN --end now --width 840 --height 360 --color BACK#1E293B --color CANVAS#0F172A --color FONT#F1F5F9 --color GRID#334155 --color MGRID#475569 --color SHADEA#1E293B --color SHADEB#1E293B --color FRAME#334155"

case "$CHART" in
    net)
        WAN_IFACE="$(uci -q get network.wan.device)"
        LAN_IFACE="$(uci -q get network.lan.device)"
        RRD_FILE=""
        IFACE=""
        for cand in "$WAN_IFACE" "$LAN_IFACE" br-lan eth0 wlan0; do
            [ -z "$cand" ] && continue
            if [ -f "$RRD_BASE/interface-$cand/if_octets.rrd" ]; then
                RRD_FILE="$RRD_BASE/interface-$cand/if_octets.rrd"
                IFACE="$cand"
                break
            fi
        done
        if [ -z "$RRD_FILE" ]; then
            for f in "$RRD_BASE"/interface-*/if_octets.rrd; do
                if [ -f "$f" ]; then
                    RRD_FILE="$f"
                    IFACE="$(basename "$(dirname "$f")" | sed 's/^interface-//')"
                    break
                fi
            done
        fi
        if [ -z "$RRD_FILE" ]; then
            echo "Brak pliku if_octets.rrd (wlacz collectd-mod-interface)" >&2
            exit 1
        fi
        # shellcheck disable=SC2086
        rrdtool graph "$TMP_PNG" $COMMON_OPTS \
            --title "Ruch sieciowy ($IFACE) - $SPAN_LABEL" \
            --vertical-label "bits/s" \
            "DEF:rx_bytes=${RRD_FILE}:rx:AVERAGE" \
            "DEF:tx_bytes=${RRD_FILE}:tx:AVERAGE" \
            "CDEF:rx_bits=rx_bytes,8,*" \
            "CDEF:tx_bits=tx_bytes,8,*" \
            "AREA:rx_bits#166534:Pobieranie (RX)" \
            "LINE2:rx_bits#22C55E" \
            "GPRINT:rx_bits:LAST:Teraz %6.2lf %sbps" \
            "GPRINT:rx_bits:MAX:Maks %6.2lf %sbps\n" \
            "LINE2:tx_bits#38BDF8:Wysylanie (TX) " \
            "GPRINT:tx_bits:LAST:Teraz %6.2lf %sbps" \
            "GPRINT:tx_bits:MAX:Maks %6.2lf %sbps\n" >/dev/null || exit 1
        ;;

    temp)
        RRD_FILE=""
        for cand in \
            "$RRD_BASE/thermal-thermal_zone0/temperature.rrd" \
            "$RRD_BASE/sensors-cpu_thermal-virtual-0/temperature-temp1.rrd" \
            "$RRD_BASE/sensors-soc_thermal-virtual-0/temperature-temp1.rrd" \
            "$RRD_BASE/sensors-iio_hwmon-isa-0000/temperature-temp1.rrd"; do
            if [ -f "$cand" ]; then
                RRD_FILE="$cand"
                break
            fi
        done
        if [ -z "$RRD_FILE" ]; then
            echo "Brak pliku temperatury RRD (wlacz collectd-mod-thermal)" >&2
            exit 1
        fi
        # shellcheck disable=SC2086
        rrdtool graph "$TMP_PNG" $COMMON_OPTS \
            --lower-limit 35 --upper-limit 105 \
            --title "Temperatura SoC - $SPAN_LABEL" \
            --vertical-label "stopnie C" \
            "DEF:temp=${RRD_FILE}:value:AVERAGE" \
            "AREA:temp#7C2D12:Temperatura SoC" \
            "LINE2:temp#F97316" \
            "GPRINT:temp:LAST:Teraz %5.1lf C" \
            "GPRINT:temp:AVERAGE:Srednia %5.1lf C" \
            "GPRINT:temp:MAX:Maks %5.1lf C\n" \
            "HRULE:90#EF4444:Prog ostrzegawczy 90 C\n" >/dev/null || exit 1
        ;;

    cpu)
        C0="$RRD_BASE/cpu-0"
        C1="$RRD_BASE/cpu-1"
        if [ ! -f "$C0/percent-user.rrd" ]; then
            echo "Brak danych CPU RRD (wlacz collectd-mod-cpu)" >&2
            exit 1
        fi
        if [ -f "$C1/percent-user.rrd" ]; then
            # Srednia z 2 rdzeni (WeTek Play dual-core Cortex-A9)
            # shellcheck disable=SC2086
            rrdtool graph "$TMP_PNG" $COMMON_OPTS \
                --lower-limit 0 --upper-limit 100 --rigid \
                --title "Zuzycie CPU (2 rdzenie) - $SPAN_LABEL" \
                --vertical-label "procent %" \
                "DEF:u0=${C0}/percent-user.rrd:value:AVERAGE" \
                "DEF:u1=${C1}/percent-user.rrd:value:AVERAGE" \
                "DEF:s0=${C0}/percent-system.rrd:value:AVERAGE" \
                "DEF:s1=${C1}/percent-system.rrd:value:AVERAGE" \
                "DEF:w0=${C0}/percent-wait.rrd:value:AVERAGE" \
                "DEF:w1=${C1}/percent-wait.rrd:value:AVERAGE" \
                "DEF:q0=${C0}/percent-softirq.rrd:value:AVERAGE" \
                "DEF:q1=${C1}/percent-softirq.rrd:value:AVERAGE" \
                "CDEF:usr=u0,u1,+,2,/" \
                "CDEF:sys=s0,s1,+,2,/" \
                "CDEF:iow=w0,w1,+,2,/" \
                "CDEF:irq=q0,q1,+,2,/" \
                "AREA:usr#2563EB:User   " \
                "GPRINT:usr:LAST:Teraz %5.1lf%%" \
                "GPRINT:usr:MAX:Maks %5.1lf%%\n" \
                "STACK:sys#EF4444:System " \
                "GPRINT:sys:LAST:Teraz %5.1lf%%" \
                "GPRINT:sys:MAX:Maks %5.1lf%%\n" \
                "STACK:iow#F59E0B:IO Wait" \
                "GPRINT:iow:LAST:Teraz %5.1lf%%" \
                "GPRINT:iow:MAX:Maks %5.1lf%%\n" \
                "STACK:irq#A855F7:SoftIRQ" \
                "GPRINT:irq:LAST:Teraz %5.1lf%%" \
                "GPRINT:irq:MAX:Maks %5.1lf%%\n" >/dev/null || exit 1
        else
            # shellcheck disable=SC2086
            rrdtool graph "$TMP_PNG" $COMMON_OPTS \
                --lower-limit 0 --upper-limit 100 --rigid \
                --title "Zuzycie CPU - $SPAN_LABEL" \
                --vertical-label "procent %" \
                "DEF:usr=${C0}/percent-user.rrd:value:AVERAGE" \
                "DEF:sys=${C0}/percent-system.rrd:value:AVERAGE" \
                "DEF:iow=${C0}/percent-wait.rrd:value:AVERAGE" \
                "AREA:usr#2563EB:User   " \
                "GPRINT:usr:LAST:Teraz %5.1lf%%" \
                "GPRINT:usr:MAX:Maks %5.1lf%%\n" \
                "STACK:sys#EF4444:System " \
                "GPRINT:sys:LAST:Teraz %5.1lf%%" \
                "GPRINT:sys:MAX:Maks %5.1lf%%\n" \
                "STACK:iow#F59E0B:IO Wait" \
                "GPRINT:iow:LAST:Teraz %5.1lf%%" \
                "GPRINT:iow:MAX:Maks %5.1lf%%\n" >/dev/null || exit 1
        fi
        ;;

    cpufreq)
        F0="$RRD_BASE/cpufreq-0/cpufreq.rrd"
        if [ ! -f "$F0" ]; then
            echo "Brak danych cpufreq RRD (wlacz collectd-mod-cpufreq)" >&2
            exit 1
        fi
        # shellcheck disable=SC2086
        rrdtool graph "$TMP_PNG" $COMMON_OPTS \
            --lower-limit 0 \
            --title "Taktowanie CPU (cpufreq) - $SPAN_LABEL" \
            --vertical-label "MHz" \
            "DEF:hz0=${F0}:value:AVERAGE" \
            "CDEF:mhz0=hz0,1000000,/" \
            "AREA:mhz0#1E3A8A:CPU0 MHz" \
            "LINE2:mhz0#38BDF8" \
            "GPRINT:mhz0:LAST:Teraz %5.0lf MHz" \
            "GPRINT:mhz0:AVERAGE:Srednia %5.0lf MHz" \
            "GPRINT:mhz0:MAX:Maks %5.0lf MHz\n" >/dev/null || exit 1
        ;;

    mem)
        MD="$RRD_BASE/memory"
        if [ ! -f "$MD/memory-used.rrd" ]; then
            echo "Brak danych pamieci RAM RRD (wlacz collectd-mod-memory)" >&2
            exit 1
        fi
        # shellcheck disable=SC2086
        rrdtool graph "$TMP_PNG" $COMMON_OPTS \
            --lower-limit 0 \
            --title "Pamiec RAM - $SPAN_LABEL" \
            --vertical-label "MB" \
            "DEF:used_b=${MD}/memory-used.rrd:value:AVERAGE" \
            "DEF:buf_b=${MD}/memory-buffered.rrd:value:AVERAGE" \
            "DEF:cac_b=${MD}/memory-cached.rrd:value:AVERAGE" \
            "DEF:free_b=${MD}/memory-free.rrd:value:AVERAGE" \
            "CDEF:used=used_b,1048576,/" \
            "CDEF:buf=buf_b,1048576,/" \
            "CDEF:cac=cac_b,1048576,/" \
            "CDEF:free=free_b,1048576,/" \
            "AREA:used#DC2626:Uzyta  " \
            "GPRINT:used:LAST:Teraz %5.0lf MB" \
            "GPRINT:used:MAX:Maks %5.0lf MB\n" \
            "STACK:buf#F59E0B:Bufory " \
            "GPRINT:buf:LAST:Teraz %5.0lf MB\n" \
            "STACK:cac#22C55E:Cache  " \
            "GPRINT:cac:LAST:Teraz %5.0lf MB\n" \
            "STACK:free#334155:Wolna  " \
            "GPRINT:free:LAST:Teraz %5.0lf MB\n" >/dev/null || exit 1
        ;;

    load)
        LF="$RRD_BASE/load/load.rrd"
        if [ ! -f "$LF" ]; then
            echo "Brak danych Load RRD (wlacz collectd-mod-load)" >&2
            exit 1
        fi
        # shellcheck disable=SC2086
        rrdtool graph "$TMP_PNG" $COMMON_OPTS \
            --lower-limit 0 \
            --title "Obciazenie systemu (Load Average) - $SPAN_LABEL" \
            --vertical-label "load" \
            "DEF:l1=${LF}:shortterm:AVERAGE" \
            "DEF:l5=${LF}:midterm:AVERAGE" \
            "DEF:l15=${LF}:longterm:AVERAGE" \
            "AREA:l1#14532D:1 min " \
            "LINE2:l1#22C55E" \
            "GPRINT:l1:LAST:Teraz %5.2lf" \
            "GPRINT:l1:MAX:Maks %5.2lf\n" \
            "LINE2:l5#F59E0B:5 min " \
            "GPRINT:l5:LAST:Teraz %5.2lf" \
            "GPRINT:l5:MAX:Maks %5.2lf\n" \
            "LINE2:l15#38BDF8:15 min" \
            "GPRINT:l15:LAST:Teraz %5.2lf" \
            "GPRINT:l15:MAX:Maks %5.2lf\n" >/dev/null || exit 1
        ;;

    *)
        echo "Nieznany typ wykresu: $CHART" >&2
        exit 1
        ;;
esac

mv -f "$TMP_PNG" "$OUT_PNG"
