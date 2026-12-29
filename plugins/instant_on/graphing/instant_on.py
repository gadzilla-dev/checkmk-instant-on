#!/usr/bin/env python3
"""Metrics, graphs and perf-o-meters of the Instant On checks."""

from cmk.graphing.v1 import graphs, metrics, perfometers, Title

_COUNT = metrics.Unit(metrics.DecimalNotation(""), metrics.StrictPrecision(0))
_PERCENT = metrics.Unit(metrics.DecimalNotation("%"))
_WATT = metrics.Unit(metrics.DecimalNotation("W"))
_BITS = metrics.Unit(metrics.SINotation("bit/s"))


def _metric(name: str, title: Title, unit: metrics.Unit, color: metrics.Color) -> metrics.Metric:
    return metrics.Metric(name=f"instant_on_{name}", title=title, unit=unit, color=color)


metric_instant_on_health_score = _metric(
    "health_score", Title("Health score"), _COUNT, metrics.Color.GREEN
)
metric_instant_on_alerts_major = _metric(
    "alerts_major", Title("Active major alerts"), _COUNT, metrics.Color.RED
)
metric_instant_on_alerts_minor = _metric(
    "alerts_minor", Title("Active minor alerts"), _COUNT, metrics.Color.ORANGE
)
metric_instant_on_alerts_info = _metric(
    "alerts_info", Title("Active info alerts"), _COUNT, metrics.Color.LIGHT_BLUE
)
metric_instant_on_devices_online = _metric(
    "devices_online", Title("Devices online"), _COUNT, metrics.Color.CYAN
)
metric_instant_on_clients_wireless = _metric(
    "clients_wireless", Title("Wireless clients"), _COUNT, metrics.Color.BLUE
)
metric_instant_on_clients_wired = _metric(
    "clients_wired", Title("Wired clients"), _COUNT, metrics.Color.PURPLE
)
metric_instant_on_channel_utilization = _metric(
    "channel_utilization", Title("Channel utilization"), _PERCENT, metrics.Color.ORANGE
)
metric_instant_on_poe_usage = _metric(
    "poe_usage", Title("PoE budget used"), _PERCENT, metrics.Color.YELLOW
)
metric_instant_on_poe_power = _metric("poe_power", Title("PoE power"), _WATT, metrics.Color.YELLOW)
metric_instant_on_ports_in_use = _metric(
    "ports_in_use", Title("Ports in use"), _COUNT, metrics.Color.CYAN
)
metric_instant_on_downstream = _metric(
    "downstream", Title("Downstream"), _BITS, metrics.Color.GREEN
)
metric_instant_on_upstream = _metric("upstream", Title("Upstream"), _BITS, metrics.Color.BLUE)

graph_instant_on_clients = graphs.Graph(
    name="instant_on_clients",
    title=Title("Connected clients"),
    compound_lines=["instant_on_clients_wireless", "instant_on_clients_wired"],
)
graph_instant_on_alerts = graphs.Graph(
    name="instant_on_alerts",
    title=Title("Active alerts"),
    compound_lines=["instant_on_alerts_major", "instant_on_alerts_minor", "instant_on_alerts_info"],
)
graph_instant_on_throughput = graphs.Bidirectional(
    name="instant_on_throughput",
    title=Title("Throughput"),
    upper=graphs.Graph(
        name="instant_on_throughput_down",
        title=Title("Downstream"),
        compound_lines=["instant_on_downstream"],
    ),
    lower=graphs.Graph(
        name="instant_on_throughput_up",
        title=Title("Upstream"),
        compound_lines=["instant_on_upstream"],
    ),
)

perfometer_instant_on_channel_utilization = perfometers.Perfometer(
    name="instant_on_channel_utilization",
    focus_range=perfometers.FocusRange(perfometers.Closed(0), perfometers.Closed(100)),
    segments=["instant_on_channel_utilization"],
)
perfometer_instant_on_poe_usage = perfometers.Perfometer(
    name="instant_on_poe_usage",
    focus_range=perfometers.FocusRange(perfometers.Closed(0), perfometers.Closed(100)),
    segments=["instant_on_poe_usage"],
)
