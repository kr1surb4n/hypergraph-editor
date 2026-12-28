# Ready-made commands that show how the computer is doing. They read what Linux tells everybody and change nothing.

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True)
class Monitor:
    # A command with a name and the look that suits it. One that does not go on by itself runs every so many seconds.
    name: str
    command: str
    look: str
    every: float | None = None


MONITORS = (
    # The share of time in which the processor was not idle, over two seconds each.
    Monitor(
        "Processor",
        "t=0; while read -r _ a b c d e f g _ < /proc/stat; do "
        "n=$((a+b+c+d+e+f+g)) m=$((d+e)); "
        '[ $t -gt 0 ] && echo "$((100-100*(m-i)/(n-t)))%"; '
        "t=$n i=$m; sleep 2; done",
        "curve",
    ),
    # What programs cannot get any more, of all there is.
    Monitor(
        "Memory",
        "while awk '/^MemTotal/{t=$2} /^MemAvailable/{a=$2} "
        'END{printf "%.1f/%.1f GB\\n",(t-a)/1048576,t/1048576}\' /proc/meminfo; do sleep 2; done',
        "number",
    ),
    # How full every real disk is.
    Monitor("Disks", "df -x tmpfs -x devtmpfs -x squashfs -x efivarfs --output=target,pcent | tail -n +2", "bars", 60.0),
    # What all network cards but the inner one received, over two seconds each.
    Monitor(
        "Network",
        "t=; while n=$(awk 'NR>2 && !/^ *lo:/{sub(/.*:/,\"\"); s+=$1} END{printf \"%.0f\",s}' /proc/net/dev); do "
        '[ -n "$t" ] && echo "$(((n-t)/2048)) kB/s"; '
        "t=$n; sleep 2; done",
        "curve",
    ),
    # The programs with the biggest share of the memory. Those with the same name count together,
    # and memory that they share counts for each of them, so this is a comparison and no exact sum.
    Monitor(
        "Biggest programs",
        "ps -eo pmem=,comm= | awk '{m=$1; $1=\"\"; s[$0]+=m} END{for (n in s) printf \"%.1f%%%s\\n\",s[n],n}' | sort -rn | head -n 5",
        "bars",
        10.0,
    ),
)
