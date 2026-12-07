"""Human readable alert texts (English and European Portuguese)."""

from __future__ import annotations

from .engine import (
    DETECTOR_AWAY,
    DETECTOR_BASE_LOAD,
    DETECTOR_DAILY,
    DETECTOR_DAILY_FINAL,
    DETECTOR_HOUR,
    DETECTOR_CYCLE_LONG,
    DETECTOR_RUNNING_LONG,
    DETECTOR_STOPPED,
    Finding,
)
from .drift import DETECTOR_DRIFT


def _pt(language: str) -> bool:
    return (language or "").lower().startswith("pt")


def _num(value: float, decimals: int, language: str) -> str:
    text = f"{value:,.{decimals}f}"
    if _pt(language):
        text = text.replace(",", " ").replace(".", ",")
    return text


def format_title(monitor: str, language: str) -> str:
    return f"⚡ {monitor}"


def format_message(monitor: str, finding: Finding, language: str) -> str:
    pt = _pt(language)
    pct = f"+{finding.deviation_pct:.0f}%"
    value = _num(finding.value, 1 if finding.unit == "kWh" else 0, language)
    expected = _num(finding.expected, 1 if finding.unit == "kWh" else 0, language)
    # When the normal is next to nothing, a percentage says nothing (+75878%).
    nothing = finding.expected <= 0 or finding.deviation_pct >= 1000 or expected in ("0", "0,0", "0.0")
    nothing_pt = "quando normalmente quase não gasta nada"
    nothing_en = "while it normally uses next to nothing"

    if finding.detector == DETECTOR_DAILY:
        until = f"{(finding.hour or 0) + 1:02d}h"
        if pt:
            cmp = f"{nothing_pt} até esta hora" if nothing else f"quando o normal até esta hora é {expected} kWh ({pct})"
            return f"Consumo de hoje acima do normal: {value} kWh até às {until}, {cmp}."
        cmp = f"{nothing_en} by this time" if nothing else f"while {expected} kWh is normal by this time ({pct})"
        return f"Today's consumption is above normal: {value} kWh until {until}, {cmp}."

    if finding.detector == DETECTOR_DAILY_FINAL:
        if pt:
            cmp = nothing_pt if nothing else f"quando o normal é {expected} kWh ({pct})"
            return f"Ontem o consumo foi acima do normal: {value} kWh, {cmp}."
        cmp = nothing_en if nothing else f"while {expected} kWh is normal ({pct})"
        return f"Yesterday's consumption was above normal: {value} kWh, {cmp}."

    if finding.detector == DETECTOR_BASE_LOAD:
        nights = finding.nights or 0
        if pt:
            cmp = nothing_pt if nothing else f"quando o normal é {expected} W ({pct})"
            return (
                f"O consumo de base (madrugada) subiu: {value} W nas últimas {nights} noites, "
                f"{cmp}. Pode haver algo novo sempre ligado ou um aparelho com problema."
            )
        cmp = nothing_en if nothing else f"while {expected} W is normal ({pct})"
        return (
            f"The base load (night) went up: {value} W for the last {nights} nights, "
            f"{cmp}. Something new may be always on, or an appliance may be faulty."
        )

    if finding.detector == DETECTOR_HOUR:
        start = ((finding.hour or 0) - (finding.hours or 2) + 1) % 24
        end = ((finding.hour or 0) + 1) % 24
        if pt:
            cmp = f"{nothing_pt} a esta hora" if nothing else f"quando o normal é {expected} kWh ({pct})"
            return f"Consumo fora do normal para esta hora: {value} kWh entre as {start:02d}h e as {end:02d}h, {cmp}."
        cmp = f"{nothing_en} at this time" if nothing else f"while {expected} kWh is normal ({pct})"
        return f"Unusual consumption for this time of day: {value} kWh between {start:02d}h and {end:02d}h, {cmp}."

    if finding.detector == DETECTOR_AWAY:
        if pt:
            cmp = "quando com a casa vazia quase não se gasta nada" if nothing else (
                f"quando com a casa vazia costuma ser até {expected} kWh ({pct})"
            )
            return f"Não está ninguém em casa e as últimas 2 h gastaram {value} kWh, {cmp}. Ficou alguma coisa ligada?"
        cmp = "while next to nothing is used with the home empty" if nothing else (
            f"while up to {expected} kWh is normal with the home empty ({pct})"
        )
        return f"Nobody is home and the last 2 h used {value} kWh, {cmp}. Was something left on?"

    if finding.detector == DETECTOR_STOPPED:
        hours = finding.hours or 0
        if pt:
            return (
                f"⚠️ Sem consumo há {hours} h. Normalmente nunca para tanto tempo "
                f"(costuma gastar ~{expected} W). Verifica se está ligado e a funcionar."
            )
        return (
            f"⚠️ No consumption for {hours} h. It normally never stops this long "
            f"(usually ~{expected} W). Check that it is plugged in and working."
        )

    if finding.detector == DETECTOR_RUNNING_LONG:
        minutes = int(finding.value)
        dur = f"{minutes // 60} h {minutes % 60:02d} min" if minutes >= 60 else f"{minutes} min"
        if pt:
            return (
                f"Ligado há {dur} sem parar, quando um ciclo normal dura ~{int(finding.expected)} min. "
                f"Pode estar avariado (termóstato, resistência) ou ter ficado ligado."
            )
        return (
            f"Running for {dur} without stopping, while a normal cycle takes ~{int(finding.expected)} min. "
            f"It may be faulty (thermostat, element) or left on."
        )

    if finding.detector == DETECTOR_CYCLE_LONG:
        if pt:
            return (
                f"Ciclo muito mais longo do que o normal: {int(finding.value)} min, quando o normal é "
                f"~{int(finding.expected)} min ({pct})."
            )
        return f"Cycle much longer than normal: {int(finding.value)} min, while ~{int(finding.expected)} min is normal ({pct})."

    if finding.detector == DETECTOR_DRIFT:
        year = bool(finding.context.get("uses_year"))
        if finding.unit == "W":
            cur, ref = _num(finding.value, 0, language), _num(finding.expected, 0, language)
            if pt:
                when = "no mesmo mês do ano passado" if year else "nos meses anteriores"
                return (
                    f"Está a trabalhar cada vez mais: de noite gasta em média {cur} W; {when} eram {ref} W ({pct}). "
                    f"A vedação da porta, o isolamento ou a ventilação (condensador) podem estar a degradar-se."
                )
            when = "the same month last year" if year else "in the months before"
            return (
                f"It is working harder and harder: at night it uses {cur} W on average; {when} it was {ref} W ({pct}). "
                f"The door seal, the insulation or the ventilation (condenser) may be wearing out."
            )
        cur, ref = _num(finding.value, 1, language), _num(finding.expected, 1, language)
        hours_cur = _num(24 / finding.value, 1, language) if finding.value else "–"
        hours_ref = _num(24 / finding.expected, 1, language) if finding.expected else "–"
        if pt:
            when = "no mesmo mês do ano passado" if year else "nos meses anteriores"
            return (
                f"Reaquece cada vez mais vezes sem uso: ~{cur} vezes por dia (a cada {hours_cur} h); "
                f"{when} eram ~{ref} (a cada {hours_ref} h) ({pct}). O isolamento ou o termóstato podem estar a degradar-se."
            )
        when = "the same month last year" if year else "in the months before"
        return (
            f"It reheats more and more often with no use: ~{cur} times a day (every {hours_cur} h); "
            f"{when} it was ~{ref} (every {hours_ref} h) ({pct}). The insulation or the thermostat may be wearing out."
        )

    return f"{monitor}: {finding.detector} {value} {finding.unit} ({pct})"
