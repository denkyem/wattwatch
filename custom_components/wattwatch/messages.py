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

    if finding.detector == DETECTOR_DAILY:
        until = f"{(finding.hour or 0) + 1:02d}h"
        if pt:
            return (
                f"Consumo de hoje acima do normal: {value} kWh até às {until}, "
                f"quando o normal até esta hora é {expected} kWh ({pct})."
            )
        return (
            f"Today's consumption is above normal: {value} kWh until {until}, "
            f"while {expected} kWh is normal by this time ({pct})."
        )

    if finding.detector == DETECTOR_DAILY_FINAL:
        if pt:
            return f"Ontem o consumo foi acima do normal: {value} kWh, quando o normal é {expected} kWh ({pct})."
        return f"Yesterday's consumption was above normal: {value} kWh, while {expected} kWh is normal ({pct})."

    if finding.detector == DETECTOR_BASE_LOAD:
        nights = finding.nights or 0
        if pt:
            return (
                f"O consumo de base (madrugada) subiu: {value} W nas últimas {nights} noites, "
                f"quando o normal é {expected} W ({pct}). Pode haver algo novo sempre ligado "
                f"ou um aparelho com problema."
            )
        return (
            f"The base load (night) went up: {value} W for the last {nights} nights, "
            f"while {expected} W is normal ({pct}). Something new may be always on, "
            f"or an appliance may be faulty."
        )

    if finding.detector == DETECTOR_HOUR:
        start = ((finding.hour or 0) - (finding.hours or 2) + 1) % 24
        end = ((finding.hour or 0) + 1) % 24
        if pt:
            return (
                f"Consumo fora do normal para esta hora: {value} kWh entre as {start:02d}h e as {end:02d}h, "
                f"quando o normal é {expected} kWh ({pct})."
            )
        return (
            f"Unusual consumption for this time of day: {value} kWh between {start:02d}h and {end:02d}h, "
            f"while {expected} kWh is normal ({pct})."
        )

    if finding.detector == DETECTOR_AWAY:
        if pt:
            return (
                f"Não está ninguém em casa e as últimas 2 h gastaram {value} kWh, quando com a casa vazia "
                f"costuma ser até {expected} kWh ({pct}). Ficou alguma coisa ligada?"
            )
        return (
            f"Nobody is home and the last 2 h used {value} kWh, while up to {expected} kWh is normal "
            f"with the home empty ({pct}). Was something left on?"
        )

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

    return f"{monitor}: {finding.detector} {value} {finding.unit} ({pct})"
