"""Human readable alert texts (English and European Portuguese)."""

from __future__ import annotations

from .engine import DETECTOR_BASE_LOAD, DETECTOR_DAILY, DETECTOR_DAILY_FINAL, Finding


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

    return f"{monitor}: {finding.detector} {value} {finding.unit} ({pct})"
