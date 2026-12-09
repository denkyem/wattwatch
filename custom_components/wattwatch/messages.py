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
from .solar import (
    DETECTOR_SHADE,
    DETECTOR_SOILING,
    DETECTOR_SOLAR_DROP,
    DETECTOR_SOLAR_STOPPED,
    DETECTOR_STRING_VOLTAGE,
)

MONTHS_PT = ["jan", "fev", "mar", "abr", "mai", "jun", "jul", "ago", "set", "out", "nov", "dez"]
MONTHS_EN = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]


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

    if finding.detector in (DETECTOR_SOILING, DETECTOR_SOLAR_DROP, DETECTOR_STRING_VOLTAGE, DETECTOR_SOLAR_STOPPED, DETECTOR_SHADE):
        return _solar_message(finding, language)

    return f"{monitor}: {finding.detector} {value} {finding.unit} ({pct})"


def _day(iso: str | None, language: str) -> str:
    if not iso:
        return "?"
    y, m, d = (int(x) for x in iso[:10].split("-"))
    return f"{d} {MONTHS_PT[m - 1]}" if _pt(language) else f"{MONTHS_EN[m - 1]} {d}"


def _money(value: float | None, currency: str | None, language: str) -> str | None:
    if value is None:
        return None
    symbol = {"EUR": "€", "USD": "$", "GBP": "£", "BRL": "R$"}.get(currency or "", currency or "")
    amount = _num(value, 2, language)
    return f"{amount} {symbol}" if _pt(language) or symbol == "€" else f"{symbol}{amount}"


def _solar_message(finding: Finding, language: str) -> str:
    pt = _pt(language)
    ctx = finding.context or {}

    if finding.detector == DETECTOR_SOILING:
        loss = _num(finding.value, 0, language)
        since = _day(ctx.get("since"), language)
        kwh = ctx.get("lost_kwh")
        money = _money(ctx.get("lost_money"), ctx.get("currency"), language)
        if pt:
            how = f"da última chuva forte ({since})" if ctx.get("by_rain") else f"da última limpeza ({since})"
            lost = ""
            if kwh:
                lost = f" Nos últimos 30 dias perderam-se cerca de {_num(kwh, 0, language)} kWh" + (f" ({money})." if money else ".")
            return (
                f"Os painéis estão a produzir {loss}% menos do que logo depois {how}.{lost} "
                f"Não há chuva forte prevista para os próximos 7 dias: vale a pena limpá-los."
            )
        how = f"the last heavy rain ({since})" if ctx.get("by_rain") else f"the last cleaning ({since})"
        lost = ""
        if kwh:
            lost = f" About {_num(kwh, 0, language)} kWh were lost in the last 30 days" + (f" ({money})." if money else ".")
        return (
            f"The panels produce {loss}% less than right after {how}.{lost} "
            f"No heavy rain is forecast for the next 7 days: they are worth cleaning."
        )

    if finding.detector == DETECTOR_SOLAR_DROP:
        cur, ref = _num(finding.value, 0, language), _num(finding.expected, 0, language)
        drop = _num(abs(finding.deviation_pct), 0, language)
        if pt:
            return (
                f"A produção caiu de repente {drop}%: nos últimos dias de sol os painéis renderam {cur}% do que a luz "
                f"permitia, quando o normal é {ref}%. Pode ser um painel avariado, uma sombra nova ou poeira trazida pelo vento."
            )
        return (
            f"Production suddenly dropped {drop}%: on the last sunny days the panels gave {cur}% of what the light allowed, "
            f"while {ref}% is normal. A panel may be faulty, there may be a new shade, or dust brought by the wind."
        )

    if finding.detector == DETECTOR_STRING_VOLTAGE:
        cur, ref = _num(finding.value, 0, language), _num(finding.expected, 0, language)
        drop = _num(abs(finding.deviation_pct), 0, language)
        diodes, panels = ctx.get("diodes"), ctx.get("panels")
        if pt:
            what = (
                f" Corresponde a cerca de {diodes} de {3 * panels} secções dos painéis (um díodo de bypass ou parte de um painel)."
                if diodes and panels
                else " Pode ser um díodo de bypass, um painel ou uma ligação."
            )
            return f"A tensão da string desceu {drop}%: {cur} V, quando o normal é {ref} V.{what} Vale a pena verificar."
        what = (
            f" That is about {diodes} of {3 * panels} panel sections (a bypass diode or part of a panel)."
            if diodes and panels
            else " A bypass diode, a panel or a connection may be faulty."
        )
        return f"The string voltage dropped {drop}%: {cur} V, while {ref} V is normal.{what} Worth checking."

    if finding.detector == DETECTOR_SOLAR_STOPPED:
        hours = finding.hours or 0
        exp = _num(finding.expected, 1, language)
        if pt:
            return (
                f"⚠️ Os painéis não produzem nada há {hours} h com o sol já alto (deviam ter dado ~{exp} kWh). "
                f"O inversor pode ter parado, pode haver uma falha de rede (o inversor desliga-se sem rede) "
                f"ou o sensor deixou de atualizar."
            )
        return (
            f"⚠️ The panels have produced nothing for {hours} h with the sun up (they should have made ~{exp} kWh). "
            f"The inverter may have stopped, there may be a power cut (it switches off without the grid), "
            f"or the sensor stopped updating."
        )

    if finding.detector == DETECTOR_SHADE:
        hours = ctx.get("hours") or []
        span = f"{hours[0]}h–{hours[-1] + 1}h" if hours else "?"
        loss = _num(finding.value, 0, language)
        if pt:
            return (
                f"Entre as {span} os painéis perdem muito mais do que na mesma altura do ano passado "
                f"(cerca de {loss}% da produção do dia). Pode ser uma sombra nova (uma árvore que cresceu, uma construção)."
            )
        return (
            f"Between {span} the panels lose much more than at the same time last year "
            f"(about {loss}% of the day's production). There may be a new shade (a tree that grew, a building)."
        )
    return f"{finding.detector}: {finding.value} {finding.unit}"
