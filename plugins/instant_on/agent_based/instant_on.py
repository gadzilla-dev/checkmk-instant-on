#!/usr/bin/env python3
"""Check plug-ins for the sections of the Instant On special agent."""

import json
import re
from collections import Counter
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from typing import Any

from cmk.agent_based.v2 import (
    AgentSection,
    Attributes,
    check_levels,
    CheckPlugin,
    CheckResult,
    DiscoveryResult,
    IgnoreResultsError,
    InventoryPlugin,
    InventoryResult,
    Metric,
    render,
    Result,
    Service,
    State,
    StringTable,
)

Section = Mapping[str, Any]

# ------------------------------------------------------------------- operator guidance

# For each problem: what it means, what the consequences are, and the steps to take.
HINTS: Mapping[str, tuple[str, str, Sequence[str]]] = {
    "site_down": (
        "Das Portal erreicht den ganzen Standort nicht.",
        "Meist ist die Internetverbindung ausgefallen. Das lokale Netz kann trotzdem laufen.",
        (
            "Am Standort anrufen: Funktionieren Internet und Telefon?",
            "Firewall und Router des Standorts prüfen, dann die Leitung beim Provider.",
            "Läuft das Internet, im Portal den Status des Standorts ansehen.",
        ),
    ),
    "health": (
        "Das Portal bewertet den Zustand schlechter als 'good'.",
        "Das Netz läuft in der Regel noch, aber es gibt mindestens eine Auffälligkeit.",
        (
            "Im Portal den Standort oder das Gerät öffnen, dort steht der Grund.",
            "Die Meldungen unter dem Glockensymbol ansehen.",
            "Prüfen, ob andere Services dieses Geräts oder Standorts ebenfalls warnen.",
        ),
    ),
    "alerts": (
        "Im Portal stehen offene Meldungen für diesen Standort.",
        "Die Auswirkung hängt von der Meldung ab. 'Major' sind die schwerwiegenden.",
        (
            "Unten nachsehen, welche Meldungen offen sind und welche Geräte sie betreffen.",
            "Die Ursache jeder Meldung beheben, erledigte verschwinden danach von selbst.",
            "Gibt es ein Gerät nicht mehr, es im Portal aus dem Standort entfernen.",
        ),
    ),
    "devices_offline": (
        "Mindestens ein Access Point oder Switch hat keine Verbindung zum Portal.",
        "Angeschlossene Geräte und WLAN-Nutzer dort können ohne Netz sein.",
        (
            "In der Geräteliste unten nachsehen, welche Geräte 'down' sind.",
            "Fehlen mehrere: zuerst den gemeinsamen Switch und dessen Uplink prüfen.",
            "Fehlt nur eines: den Service 'Instant On Status' dieses Geräts öffnen.",
        ),
    ),
    "incomplete": (
        "Das Portal hat eine Abfrage nicht beantwortet.",
        "Die Netzwerkgeräte sind davon nicht betroffen, nur die Überwachung ist lückenhaft.",
        (
            "Einige Minuten abwarten, meist behebt sich das beim nächsten Abruf.",
            "Bleibt der Fehler: portal.instant-on.hpe.com im Browser testen.",
            "Funktioniert das Portal dort, hat HPE vermutlich die Schnittstelle geändert. "
            "Dann den Verantwortlichen für das Plugin informieren.",
        ),
    ),
    "offline": (
        "Das Gerät meldet sich nicht mehr beim Portal.",
        "Access Point: Das WLAN fällt in diesem Bereich aus oder wird schwächer. "
        "Switch: Alles, was daran hängt, ist wahrscheinlich ohne Netz.",
        (
            "Prüfen, ob weitere Geräte am Standort fehlen. Wenn ja, zuerst den gemeinsamen "
            "Switch oder die Internetverbindung prüfen.",
            "Am übergeordneten Switch nachsehen, ob der Port Link und PoE hat.",
            "Vor Ort nachsehen lassen, ob die LED am Gerät leuchtet.",
            "Das Gerät neu starten: PoE am Port aus- und einschalten oder den Strom ziehen.",
            "Hilft das nicht: erst das Kabel tauschen, dann das Gerät. Modell und "
            "Seriennummer stehen im Service 'Instant On Hardware'.",
        ),
    ),
    "dependent": (
        "Das Gerät ist offline, weil ein übergeordnetes Gerät ausgefallen ist.",
        "Hier ist wahrscheinlich nichts defekt. Es kommt meist von selbst zurück.",
        (
            "Zuerst das oben genannte Gerät prüfen, dort liegt vermutlich die Ursache.",
            "Bleibt dieses Gerät danach offline, hat es ein eigenes Problem: "
            "Strom und Kabel prüfen.",
        ),
    ),
    "firmware": (
        "Für dieses Gerät gibt es eine neuere Firmware.",
        "Kein Ausfall. Es können aber Fehlerbehebungen und Sicherheitsupdates fehlen.",
        (
            "Im Portal nachsehen, ob das Update schon automatisch eingeplant ist.",
            "Sonst ein Wartungsfenster vereinbaren. Das Gerät startet beim Update neu.",
        ),
    ),
    "utilization": (
        "Der Funkkanal ist stark ausgelastet.",
        "WLAN-Nutzer merken langsame Verbindungen, Aussetzer oder schlechte Telefonie.",
        (
            "Prüfen, ob die Last dauerhaft ist: Verlauf im Graphen ansehen.",
            "Im Portal unter Funkmanagement Kanal und Kanalbreite prüfen.",
            "Geräte möglichst auf 5 GHz betreiben, 2,4 GHz ist oft überfüllt.",
            "Bleibt es so, einen weiteren Access Point einplanen.",
        ),
    ),
    "poe": (
        "Der Switch gibt fast so viel Strom über die Netzwerkkabel ab, wie er kann.",
        "Ist das Budget erschöpft, bekommen weitere Telefone, Kameras oder Access Points "
        "keinen Strom, oder vorhandene fallen aus.",
        (
            "Im Service 'Port Overview' die größten Verbraucher suchen.",
            "Verbraucher auf einen anderen Switch umstecken oder ein eigenes Netzteil nutzen.",
            "Vor dem Anschluss neuer PoE-Geräte das Budget prüfen.",
        ),
    ),
    "loop": (
        "An diesem Port wurde eine Netzwerkschleife erkannt.",
        "Eine Schleife kann das gesamte Netz am Standort lahmlegen. Sofort handeln.",
        (
            "Klären, ob dort gerade etwas umgesteckt wurde, und das rückgängig machen.",
            "Das Kabel an diesem Port abziehen.",
            "Nach doppelt gesteckten Patchkabeln und kleinen Tisch-Switches suchen.",
        ),
    ),
    "flapping": (
        "Die Verbindung an diesem Port bricht immer wieder kurz ab.",
        "Das angeschlossene Gerät hat Aussetzer, auch wenn es meist erreichbar wirkt.",
        (
            "Das Patchkabel an beiden Enden tauschen.",
            "Prüfen, ob das angeschlossene Gerät ständig neu startet.",
            "Einen anderen Switchport testen, danach die Dose durchmessen lassen.",
        ),
    ),
    "link_down": (
        "An diesem Port besteht keine Verbindung mehr, bei der Einrichtung gab es eine.",
        "Das dort angeschlossene Gerät ist nicht über dieses Kabel erreichbar.",
        (
            "Prüfen, ob das angeschlossene Gerät Strom hat und eingeschaltet ist.",
            "Kabel an beiden Enden prüfen und testweise tauschen.",
            "Einen anderen Switchport testen.",
            "Wurde das Gerät bewusst entfernt, die Service-Erkennung für diesen Host "
            "neu ausführen.",
        ),
    ),
    "speed_changed": (
        "Der Port läuft mit einer anderen Geschwindigkeit als bei der Einrichtung.",
        "Ist er langsamer geworden, bremst das alle Geräte dahinter.",
        (
            "Patchkabel tauschen. Fällt eine Ader aus, sinkt 1 Gbit/s oft auf 100 Mbit/s.",
            "Dose durchmessen lassen und einen anderen Switchport testen.",
            "War die Änderung gewollt, die Service-Erkennung für diesen Host neu ausführen.",
        ),
    ),
    "slow_uplink": (
        "Ein Access Point, Switch oder Uplink ist mit weniger als 1 Gbit/s angebunden.",
        "Kein Ausfall, aber alle Geräte dahinter teilen sich die langsame Verbindung.",
        (
            "Patchkabel an beiden Enden tauschen, es braucht mindestens Cat 5e mit acht Adern.",
            "Dose durchmessen lassen, oft ist eine Ader defekt oder nicht aufgelegt.",
            "Einen anderen Switchport testen.",
            "Ist die Gegenstelle bewusst langsam, den Zustand in der Regel "
            "'Instant On port' anpassen.",
        ),
    ),
}


def _link(url: str | None) -> str:
    """Checkmk shows addresses in the output as a clickable icon."""
    return f" {url}" if url else ""


@dataclass(frozen=True)
class _Guidance:
    """Placeholder in the output of a check, replaced by the text in _with_guidance."""

    key: str


_Raw = Iterable[Result | Metric | _Guidance]


def _hint(state: State, key: str) -> _Raw:
    if state is not State.OK:
        yield _Guidance(key)


def _checked(state: State, summary: str, hint: str) -> _Raw:
    """A result, followed by the guidance for the operator if it is a problem."""
    yield Result(state=state, summary=summary)
    yield from _hint(state, hint)


def _levels_with_hint(results: Iterable[Result | Metric], hint: str) -> _Raw:
    for result in results:
        yield result
        if isinstance(result, Result):
            yield from _hint(result.state, hint)


def _with_guidance(params: Mapping[str, Any], results: _Raw) -> CheckResult:
    """Put the guidance and the note from the rule after all measured values."""
    keys: list[str] = []
    problem = False
    for result in results:
        if isinstance(result, _Guidance):
            if result.key not in keys:
                keys.append(result.key)
            continue
        problem = problem or (isinstance(result, Result) and result.state is not State.OK)
        yield result

    lines: list[str] = []
    for key in keys:
        meaning, impact, steps = HINTS[key]
        lines += [f"Bedeutung: {meaning}", f"Auswirkung: {impact}", "Was tun:"]
        lines += [f"{number}. {step}" for number, step in enumerate(steps, 1)]
    if problem:
        note = str(params.get("operator_note") or "").splitlines()
        lines += [f"Hinweis: {line.strip()}" for line in note if line.strip()]
    for line in lines:
        yield Result(state=State.OK, notice=line)


# ------------------------------------------------------------------------------- sites


def parse_sites(string_table: StringTable) -> Mapping[str, Section]:
    sites = [json.loads(line[0]) for line in string_table]
    # Checkmk doesn't allow these characters in service names.
    names = [re.sub(r"[`;~!$%^&*|'\"<>?,=]", "", str(s["name"])).strip() for s in sites]
    return {
        name if name and names.count(name) == 1 else f"{name} {str(s['id'])[-6:]}".strip(): s
        for name, s in zip(names, sites)
    }


agent_section_instant_on_sites = AgentSection(name="instant_on_sites", parse_function=parse_sites)


def discover_sites(section: Mapping[str, Section]) -> DiscoveryResult:
    yield from (Service(item=item) for item in section)


_MAX_ALERTS = 30
_DEVICE_TYPES = {"accessPoint": "Access point", "switch": "Switch"}


def _device_line(device: Mapping[str, Any]) -> str:
    parts = [device["status"], device["model"], device["ip"]]
    if device["clients"] is not None:
        parts.append(f"clients: {device['clients']}")
    kind = _DEVICE_TYPES.get(device["type"], "Device")
    return f"{kind} {_device_name(device)}: {', '.join(str(p) for p in parts if p)}" + _link(
        device.get("url")
    )


def _device_name(device: Mapping[str, Any]) -> str:
    return str(device["name"] or device["mac"])


def _check_offline(devices: Sequence[Mapping[str, Any]], offline_state: State) -> _Raw:
    down = [d for d in devices if d["status"] != "up"]
    behind = Counter(d["cause_id"] for d in down if d.get("cause_id"))
    # Name only the devices where the operator has to look, not everything behind them.
    if offline := sorted(
        _device_name(d) + (f" (+{behind[d['id']]} behind it)" if d["id"] in behind else "")
        for d in down
        if not d.get("cause_id")
    ):
        more = f" and {len(offline) - 5} more" if len(offline) > 5 else ""
        yield from _checked(
            offline_state, f"Offline: {', '.join(offline[:5])}{more}", "devices_offline"
        )


_ALERT_TYPES = {
    "deviceDown": "device offline",
    "newSoftwareAvailable": "new firmware available",
}


def _alert_type(alert: Mapping[str, Any]) -> str:
    """Readable name, for types that are not known as well: 'someNewType' -> 'some new type'."""
    raw = str(alert["type"] or "unknown alert")
    return _ALERT_TYPES.get(raw) or re.sub(r"(?<=[a-z0-9])(?=[A-Z])", " ", raw).lower()


def _alert_line(alert: Mapping[str, Any]) -> str:
    text = _alert_type(alert)
    if what := alert["names"] or [alert["version"]] * bool(alert["version"]):
        text += f": {', '.join(what)}"
    raised, resolved = alert["raised"], alert["resolved"]
    if alert["active"]:
        prefix = f"Active {alert['severity']} alert"
        if raised is not None:
            text += f", for {render.timespan(raised)}"
    else:
        prefix = "Resolved alert"
        if raised is not None:
            text += f", lasted {render.timespan(max(raised - resolved, 0))}"
        text += f", ended {render.timespan(resolved)} ago"
    if alert["reboot"]:
        text += ", unexpected reboot"
    return f"{prefix}: {text}{_link(alert.get('url'))}"


def _alert_types(alerts: Sequence[Mapping[str, Any]], severity: str) -> str:
    types = Counter(_alert_type(a) for a in alerts if a["active"] and a["severity"] == severity)
    if len(types) < 2:
        return f" ({', '.join(types)})" if types else ""
    return f" ({', '.join(f'{count}x {name}' for name, count in types.most_common())})"


def _check_site(item: str, params: Mapping[str, Any], section: Mapping[str, Section]) -> _Raw:
    if (site := section.get(item)) is None:
        return

    status = site["status"]
    yield from _checked(
        State.OK if status == "up" else State.CRIT, f"Status: {status}", "site_down"
    )

    if health := site["health"]:
        reason = f" ({site['health_reason']})" if site["health_reason"] else ""
        yield from _checked(
            State.OK if health == "good" else State(params["health"]),
            f"Health: {health}{reason if health != 'good' else ''}",
            "health",
        )
    if site["score"] is not None:
        yield Metric("instant_on_health_score", site["score"])
        yield Result(state=State.OK, notice=f"Health score: {site['score']}")

    for severity, state in (
        ("major", State(params["alerts_major"])),
        ("minor", State(params["alerts_minor"])),
        ("info", State.OK),
    ):
        if (count := site[f"alerts_{severity}"]) is None:
            continue
        yield Metric(f"instant_on_alerts_{severity}", count)
        text = f"Active {severity} alerts: {count}{_alert_types(site.get('alerts', []), severity)}"
        if count and severity != "info":
            yield from _checked(state, text, "alerts")
        else:
            yield Result(state=State.OK, notice=text)
    if site["latest_alert"] and not site.get("alerts"):
        yield Result(state=State.OK, notice=f"Latest active alert: {site['latest_alert']}")

    if site["devices_total"] is not None:
        yield Result(
            state=State.OK,
            summary=f"Devices online: {site['devices_online']} of {site['devices_total']}",
        )
        yield Metric("instant_on_devices_online", site["devices_online"])
    if clients := site["clients"]:
        yield Result(
            state=State.OK,
            summary=f"Clients: {clients['wireless']} wireless, {clients['wired']} wired",
        )
        yield Metric("instant_on_clients_wireless", clients["wireless"])
        yield Metric("instant_on_clients_wired", clients["wired"])

    if site["maintenance"]:
        yield Result(state=State.OK, summary="Maintenance mode")
    if site["updating"]:
        yield Result(state=State.OK, summary="Update in progress")
    for error in site["errors"]:
        yield from _checked(State.WARN, f"Incomplete data: {error}", "incomplete")
    yield from _check_offline(site.get("devices", []), State(params["devices_offline"]))


def check_site(item: str, params: Mapping[str, Any], section: Mapping[str, Section]) -> CheckResult:
    yield from _with_guidance(params, _check_site(item, params, section))
    # Last, because the lists can be long.
    alerts = section[item].get("alerts", []) if item in section else []
    # Active ones first, then the most recent.
    alerts = sorted(alerts, key=lambda a: (not a["active"], a["resolved"] or a["raised"] or 0))
    for alert in alerts[:_MAX_ALERTS]:
        yield Result(state=State.OK, notice=_alert_line(alert))
    if len(alerts) > _MAX_ALERTS:
        yield Result(
            state=State.OK, notice=f"{len(alerts) - _MAX_ALERTS} more alerts in the portal"
        )
    devices = section[item].get("devices", []) if item in section else []
    for device in sorted(devices, key=lambda d: (str(d["type"]), _device_name(d))):
        yield Result(state=State.OK, notice=_device_line(device))


check_plugin_instant_on_sites = CheckPlugin(
    name="instant_on_sites",
    service_name="Instant On Site %s",
    discovery_function=discover_sites,
    check_function=check_site,
    check_ruleset_name="instant_on_site",
    check_default_parameters={
        "alerts_major": 2,
        "alerts_minor": 1,
        "health": 1,
        "devices_offline": 1,
    },
)

# ------------------------------------------------------------------------------ device


def parse_device(string_table: StringTable) -> Section | None:
    return json.loads(string_table[0][0]) if string_table else None


agent_section_instant_on_device = AgentSection(
    name="instant_on_device", parse_function=parse_device
)


def _require_online(section: Section) -> None:
    """Keep the last state of the detail services while the device itself is reported as down."""
    if section["status"] != "up":
        raise IgnoreResultsError("Device is not online")


def discover_device(section: Section) -> DiscoveryResult:
    yield Service()


def _uplink_text(section: Section) -> str:
    text = str(section["uplink"])
    if section.get("uplink_port") is not None:
        text += f" port {section['uplink_port']} ({_speed(section.get('uplink_speed'))})"
    return text + _link(section.get("uplink_url"))


def _check_device(params: Mapping[str, Any], section: Section) -> _Raw:
    online = section["status"] == "up"
    cause = None if online else section.get("cause")
    if cause:
        yield from _checked(
            State(params["offline_dependent"]),
            f"Status: {section['status']}, because {cause} is offline"
            + _link(section.get("cause_url")),
            "dependent",
        )
    else:
        yield from _checked(
            State.OK if online else State(params["offline"]),
            f"Status: {section['status']}",
            "offline",
        )
    if online:
        if health := section["health"]:
            yield from _checked(
                State.OK if health == "good" else State(params["health"]),
                f"Health: {health}",
                "health",
            )
        if (clients := section.get("clients")) is not None:
            yield Result(state=State.OK, summary=f"Clients: {clients}")
            yield Metric("instant_on_clients_wireless", clients)
    else:
        if affected := sorted(section.get("affected", [])):
            yield Result(
                state=State.OK,
                summary=f"Also offline behind it: {len(affected)}",
                details=f"Also offline behind it: {', '.join(affected)}",
            )
        if section["last_contact"] is not None:
            yield Result(
                state=State.OK,
                summary=f"Last contact: {render.timespan(section['last_contact'])} ago",
            )
        if section["uplink"]:  # where the operator has to look
            yield Result(state=State.OK, notice=f"Uplink: {_uplink_text(section)}")
    if section["partial"]:
        yield Result(state=State.OK, notice="The portal delivers only basic data for this device")


def check_device(params: Mapping[str, Any], section: Section) -> CheckResult:
    yield from _with_guidance(params, _check_device(params, section))


check_plugin_instant_on_device = CheckPlugin(
    name="instant_on_device",
    service_name="Instant On Status",
    discovery_function=discover_device,
    check_function=check_device,
    check_ruleset_name="instant_on_device",
    check_default_parameters={"offline": 2, "offline_dependent": 1, "health": 1},
)

# ------------------------------------------------------------ uptime, uplink, hardware


def discover_uptime(section: Section) -> DiscoveryResult:
    if section["uptime"] is not None:
        yield Service()


def check_uptime(section: Section) -> CheckResult:
    _require_online(section)
    if section["uptime"] is not None:
        yield Result(state=State.OK, summary=f"Up for {render.timespan(section['uptime'])}")
        yield Metric("uptime", section["uptime"])


check_plugin_instant_on_uptime = CheckPlugin(
    name="instant_on_uptime",
    sections=["instant_on_device"],
    service_name="Instant On Uptime",
    discovery_function=discover_uptime,
    check_function=check_uptime,
)


def discover_uplink(section: Section) -> DiscoveryResult:
    if section["uplink"]:
        yield Service()


def check_uplink(section: Section) -> CheckResult:
    _require_online(section)
    yield Result(
        state=State.OK,
        summary=_uplink_text(section) if section["uplink"] else "No uplink reported",
    )


check_plugin_instant_on_uplink = CheckPlugin(
    name="instant_on_uplink",
    sections=["instant_on_device"],
    service_name="Instant On Uplink",
    discovery_function=discover_uplink,
    check_function=check_uplink,
)


def discover_hardware(section: Section) -> DiscoveryResult:
    if section["model"] or section["serial"]:
        yield Service()


def check_hardware(section: Section) -> CheckResult:
    """Also for devices that are offline: the data is needed for a replacement."""
    for label, key in (("Model", "model"), ("Serial number", "serial"), ("IP", "ip")):
        yield Result(state=State.OK, summary=f"{label}: {section[key] or 'not reported'}")
    for label, key in (("MAC", "mac"), ("Site", "site")):
        if section[key]:
            yield Result(state=State.OK, notice=f"{label}: {section[key]}")


check_plugin_instant_on_hardware = CheckPlugin(
    name="instant_on_hardware",
    sections=["instant_on_device"],
    service_name="Instant On Hardware",
    discovery_function=discover_hardware,
    check_function=check_hardware,
)

# ---------------------------------------------------------------------------- firmware


def discover_firmware(section: Section) -> DiscoveryResult:
    if section["firmware"]:
        yield Service()


def _check_firmware(params: Mapping[str, Any], section: Section) -> _Raw:
    if not section["firmware"]:
        return
    yield Result(state=State.OK, summary=f"Version: {section['firmware']}")
    if section["up_to_date"] is False:
        yield from _checked(State(params["outdated"]), "Update available", "firmware")
    elif section["up_to_date"]:
        yield Result(state=State.OK, summary="Up to date")


def check_firmware(params: Mapping[str, Any], section: Section) -> CheckResult:
    yield from _with_guidance(params, _check_firmware(params, section))


check_plugin_instant_on_firmware = CheckPlugin(
    name="instant_on_firmware",
    sections=["instant_on_device"],
    service_name="Instant On Firmware",
    discovery_function=discover_firmware,
    check_function=check_firmware,
    check_ruleset_name="instant_on_firmware",
    check_default_parameters={"outdated": 1},
)

# ------------------------------------------------------------------------------ radios


def _radios(section: Section) -> Mapping[str, Mapping[str, Any]]:
    radios: dict[str, Mapping[str, Any]] = {}
    for radio in section["radios"]:
        band = str(radio["band"] or "unknown").replace("ghz", " GHz")
        item, number = band, 2
        while item in radios:  # e.g. access points with two 5 GHz radios
            item, number = f"{band} {number}", number + 1
        radios[item] = radio
    return radios


def discover_radios(section: Section) -> DiscoveryResult:
    yield from (Service(item=item) for item in _radios(section))


def _check_radio(item: str, params: Mapping[str, Any], section: Section) -> _Raw:
    _require_online(section)
    if (radio := _radios(section).get(item)) is None:
        return
    if all(radio[key] is None for key in ("utilization", "clients", "channel")):
        yield Result(state=State.OK, summary="The portal delivers no data for this radio")
        return
    if radio["utilization"] is not None:
        yield from _levels_with_hint(
            check_levels(
                float(radio["utilization"]),
                metric_name="instant_on_channel_utilization",
                levels_upper=params["utilization"],
                render_func=render.percent,
                label="Channel utilization",
                boundaries=(0.0, 100.0),
            ),
            "utilization",
        )
    if radio["clients"] is not None:
        yield Result(state=State.OK, summary=f"Clients: {radio['clients']}")
        yield Metric("instant_on_clients_wireless", radio["clients"])
    if radio["channel"] is not None:
        width = str(radio["width"] or "").replace("mhz", " MHz")
        yield Result(
            state=State.OK,
            summary=f"Channel: {radio['channel']}" + (f" ({width})" if width else ""),
        )


def check_radio(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    yield from _with_guidance(params, _check_radio(item, params, section))


check_plugin_instant_on_radio = CheckPlugin(
    name="instant_on_radio",
    sections=["instant_on_device"],
    service_name="Instant On Radio %s",
    discovery_function=discover_radios,
    check_function=check_radio,
    check_ruleset_name="instant_on_radio",
    check_default_parameters={"utilization": ("fixed", (80.0, 90.0))},
)

# --------------------------------------------------------------------------------- PoE


def discover_poe(section: Section) -> DiscoveryResult:
    if section["poe_budget"]:
        yield Service()


def _check_poe(params: Mapping[str, Any], section: Section) -> _Raw:
    _require_online(section)
    budget, used = section["poe_budget"], section["poe_used"]
    if not budget:
        return
    if used is None:
        yield Result(state=State.OK, summary=f"Budget: {budget:g} W, usage unknown")
        return
    yield from _levels_with_hint(
        check_levels(
            used / budget * 100.0,
            metric_name="instant_on_poe_usage",
            levels_upper=params["usage"],
            render_func=render.percent,
            label="Budget used",
            boundaries=(0.0, 100.0),
        ),
        "poe",
    )
    yield Result(state=State.OK, summary=f"{used:g} W of {budget:g} W")
    yield Metric("instant_on_poe_power", used, boundaries=(0.0, budget))


def check_poe(params: Mapping[str, Any], section: Section) -> CheckResult:
    yield from _with_guidance(params, _check_poe(params, section))


check_plugin_instant_on_poe = CheckPlugin(
    name="instant_on_poe",
    sections=["instant_on_device"],
    service_name="Instant On PoE",
    discovery_function=discover_poe,
    check_function=check_poe,
    check_ruleset_name="instant_on_poe",
    check_default_parameters={"usage": ("fixed", (80.0, 90.0))},
)

# ------------------------------------------------------------------------------- ports


def _mbps(raw: str | None) -> float | None:
    """Turn 'mbps1000' and 'gbps10' into a number, None for unknown notations."""
    if not (match := re.fullmatch(r"([mg])bps(\d+(?:\.\d+)?)", raw or "")):
        return None
    return float(match[2]) * (1000 if match[1] == "g" else 1)


def _speed(raw: str | None) -> str:
    if (mbps := _mbps(raw)) is None:
        return raw or "unknown"
    return f"{mbps / 1000:g} Gbit/s" if mbps >= 1000 else f"{mbps:g} Mbit/s"


def discover_ports(params: Mapping[str, Any], section: Section) -> DiscoveryResult:
    # The discovery rule for this host takes precedence over the rule with the portal account.
    ports = params["ports"]
    if ports == "account_rule":
        ports = section.get("port_services", "infrastructure")
    for port in section["ports"]:
        if ports == "none" or port["number"] is None:
            continue
        if port["up"] and (port["uplink"] or port["neighbor"]):
            yield Service(item=str(port["number"]), parameters={"discovered_speed": port["speed"]})
        elif ports == "all" or (ports == "all_up" and port["up"]):
            # Computers and phones are switched off and change their speed in standby.
            yield Service(item=str(port["number"]), parameters={"client_port": True})


def _check_port(item: str, params: Mapping[str, Any], section: Section) -> _Raw:
    _require_online(section)
    port = next((p for p in section["ports"] if str(p["number"]) == item), None)
    if port is None:
        return
    if connected := _connected(port):
        yield Result(state=State.OK, summary=f"[{connected}]{_link(port.get('neighbor_url'))}")
    if port["loop"]:
        yield from _checked(State.CRIT, "Loop detected", "loop")
    if port["flapping"]:
        yield from _checked(State.WARN, "Link flapping detected", "flapping")
    if not port["up"]:
        state = params["client_link_down" if params.get("client_port") else "link_down"]
        yield from _checked(State(state), "Link: down", "link_down")
        return
    yield Result(state=State.OK, summary="Link: up")

    expected = params.get("discovered_speed")
    if expected and port["speed"] != expected:
        yield from _checked(
            State(params["speed_changed"]),
            f"Speed: {_speed(port['speed'])} (expected: {_speed(expected)})",
            "speed_changed",
        )
    else:
        yield Result(state=State.OK, summary=f"Speed: {_speed(port['speed'])}")
    mbps = _mbps(port["speed"])
    if (port["neighbor"] or port["uplink"]) and mbps is not None and mbps < 1000:
        yield from _checked(
            State(params["slow_uplink"]), "Uplink slower than 1 Gbit/s", "slow_uplink"
        )
    if port["duplex"]:
        yield Result(state=State.OK, notice=f"Duplex: {port['duplex']}")
    for direction in ("downstream", "upstream"):
        if port[direction] is not None:
            yield from check_levels(
                port[direction],
                metric_name=f"instant_on_{direction}",
                render_func=lambda v: render.networkbandwidth(v / 8),
                label=direction.capitalize(),
            )
    if port["poe_mw"]:
        yield Result(state=State.OK, notice=f"PoE: {port['poe_mw'] / 1000:g} W")


def check_port(item: str, params: Mapping[str, Any], section: Section) -> CheckResult:
    yield from _with_guidance(params, _check_port(item, params, section))


check_plugin_instant_on_port = CheckPlugin(
    name="instant_on_port",
    sections=["instant_on_device"],
    service_name="Port %s",
    discovery_function=discover_ports,
    discovery_ruleset_name="instant_on_port_discovery",
    discovery_default_parameters={"ports": "account_rule"},
    check_function=check_port,
    check_ruleset_name="instant_on_port",
    check_default_parameters={
        "link_down": 2,
        "client_link_down": 0,
        "speed_changed": 1,
        "slow_uplink": 1,
    },
)

# ----------------------------------------------------------------------- port overview


def _connected(port: Mapping[str, Any]) -> str | None:
    if port["neighbor"]:
        return " ".join(filter(None, (port["neighbor"], port.get("neighbor_ip"))))
    if port["uplink"]:
        return "Uplink"
    if names := port.get("client_names"):
        more = f" and {len(names) - 5} more" if len(names) > 5 else ""
        return f"{', '.join(names[:5])}{more}"
    if count := port.get("client_count"):
        return f"{count} client{'s' if count > 1 else ''}"
    return None


def discover_port_overview(section: Section) -> DiscoveryResult:
    if section["type"] == "switch" and section["ports"]:
        yield Service()


def check_port_overview(section: Section) -> CheckResult:
    _require_online(section)
    in_use = [p for p in section["ports"] if p["up"]]
    yield Result(state=State.OK, summary=f"Ports in use: {len(in_use)} of {len(section['ports'])}")
    yield Metric("instant_on_ports_in_use", len(in_use), boundaries=(0, len(section["ports"])))
    for port in in_use:
        parts = [_connected(port) or "unknown device", _speed(port["speed"])]
        if port["poe_mw"]:
            parts.append(f"PoE {port['poe_mw'] / 1000:.1f} W")
        yield Result(
            state=State.OK,
            notice=f"Port {port['number']}: {', '.join(parts)}{_link(port.get('neighbor_url'))}",
        )
    if free := [str(p["number"]) for p in section["ports"] if not p["up"]]:
        yield Result(state=State.OK, notice=f"Ports without link: {', '.join(free)}")


check_plugin_instant_on_port_overview = CheckPlugin(
    name="instant_on_port_overview",
    sections=["instant_on_device"],
    service_name="Port Overview",
    discovery_function=discover_port_overview,
    check_function=check_port_overview,
)

# -------------------------------------------------------------------- HW/SW inventory


def inventorize_device(section: Section) -> InventoryResult:
    yield Attributes(
        path=["hardware", "system"],
        inventory_attributes={
            "manufacturer": "HPE Networking Instant On",
            "model": section["model"],
            "serial": section["serial"],
        },
    )
    if section["firmware"]:
        yield Attributes(
            path=["software", "firmware"], inventory_attributes={"version": section["firmware"]}
        )


inventory_plugin_instant_on_device = InventoryPlugin(
    name="instant_on_device", inventory_function=inventorize_device
)
