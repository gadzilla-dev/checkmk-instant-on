#!/usr/bin/env python3
"""Setup rules for the Instant On check and discovery parameters."""

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    DefaultValue,
    DictElement,
    Dictionary,
    LevelDirection,
    MultilineText,
    Percentage,
    ServiceState,
    SimpleLevels,
    SingleChoice,
    SingleChoiceElement,
)
from cmk.rulesets.v1.rule_specs import (
    CheckParameters,
    DiscoveryParameters,
    HostAndItemCondition,
    HostCondition,
    Topic,
)


def _state(title: Title, default: int) -> DictElement:
    return DictElement(parameter_form=ServiceState(title=title, prefill=DefaultValue(default)))


def _percent(title: Title, warn: float, crit: float) -> DictElement:
    return DictElement(
        parameter_form=SimpleLevels(
            title=title,
            level_direction=LevelDirection.UPPER,
            form_spec_template=Percentage(),
            prefill_fixed_levels=DefaultValue((warn, crit)),
        )
    )


def _note() -> DictElement:
    return DictElement(
        parameter_form=MultilineText(
            title=Title("Note for the operator"),
            help_text=Help(
                "Shown in the details of the service if there is a problem, for example the "
                "contact on site, the location of the device or a link to the documentation."
            ),
        )
    )


rule_spec_instant_on_site = CheckParameters(
    name="instant_on_site",
    title=Title("Instant On site"),
    topic=Topic.NETWORKING,
    condition=HostAndItemCondition(item_title=Title("Site name")),
    parameter_form=lambda: Dictionary(
        elements={
            "alerts_major": _state(Title("State if there are active major alerts"), 2),
            "alerts_minor": _state(Title("State if there are active minor alerts"), 1),
            "devices_offline": _state(Title("State if devices are offline"), 1),
            "health": _state(Title("State if the health is not 'good'"), 1),
            "operator_note": _note(),
        }
    ),
)

rule_spec_instant_on_device = CheckParameters(
    name="instant_on_device",
    title=Title("Instant On device status"),
    topic=Topic.NETWORKING,
    condition=HostCondition(),
    parameter_form=lambda: Dictionary(
        elements={
            "offline": _state(Title("State if the device is not online"), 2),
            "offline_dependent": _state(
                Title("State if the device is only offline because a device above it is"), 1
            ),
            "health": _state(Title("State if the health is not 'good'"), 1),
            "operator_note": _note(),
        }
    ),
)

rule_spec_instant_on_firmware = CheckParameters(
    name="instant_on_firmware",
    title=Title("Instant On firmware"),
    topic=Topic.NETWORKING,
    condition=HostCondition(),
    parameter_form=lambda: Dictionary(
        elements={
            "outdated": _state(Title("State if an update is available"), 1),
            "operator_note": _note(),
        }
    ),
)

rule_spec_instant_on_radio = CheckParameters(
    name="instant_on_radio",
    title=Title("Instant On radio"),
    topic=Topic.NETWORKING,
    condition=HostAndItemCondition(item_title=Title("Radio band")),
    parameter_form=lambda: Dictionary(
        elements={
            "utilization": _percent(Title("Levels on channel utilization"), 80.0, 90.0),
            "operator_note": _note(),
        }
    ),
)

rule_spec_instant_on_poe = CheckParameters(
    name="instant_on_poe",
    title=Title("Instant On PoE budget"),
    topic=Topic.POWER,
    condition=HostCondition(),
    parameter_form=lambda: Dictionary(
        elements={
            "usage": _percent(Title("Levels on PoE budget usage"), 80.0, 90.0),
            "operator_note": _note(),
        }
    ),
)

rule_spec_instant_on_port = CheckParameters(
    name="instant_on_port",
    title=Title("Instant On port"),
    topic=Topic.NETWORKING,
    condition=HostAndItemCondition(item_title=Title("Port number")),
    parameter_form=lambda: Dictionary(
        elements={
            "link_down": _state(
                Title("State if the link to an uplink or Instant On device is down"), 2
            ),
            "client_link_down": _state(Title("State if the link is down on any other port"), 0),
            "speed_changed": _state(Title("State if the speed differs from the discovery"), 1),
            "slow_uplink": _state(
                Title("State if an uplink or Instant On device runs below 1 Gbit/s"), 1
            ),
            "operator_note": _note(),
        }
    ),
)

rule_spec_instant_on_port_discovery = DiscoveryParameters(
    name="instant_on_port_discovery",
    title=Title("Instant On port discovery"),
    topic=Topic.NETWORKING,
    parameter_form=lambda: Dictionary(
        elements={
            "ports": DictElement(
                required=True,
                parameter_form=SingleChoice(
                    title=Title("Ports to monitor"),
                    help_text=Help(
                        "Overrides the choice in the rule 'HPE Networking Instant On' for the "
                        "selected hosts. Creates one service per port. Ports with computers, phones and the like "
                        "stay OK if their link goes down, because these devices are switched off "
                        "regularly. The rule 'Instant On port' changes that."
                    ),
                    elements=[
                        SingleChoiceElement(
                            "account_rule", Title("As set in 'HPE Networking Instant On'")
                        ),
                        SingleChoiceElement(
                            "infrastructure", Title("Uplinks and ports to other Instant On devices")
                        ),
                        SingleChoiceElement("all_up", Title("All ports with an active link")),
                        SingleChoiceElement("all", Title("All ports, including unused ones")),
                        SingleChoiceElement("none", Title("No ports")),
                    ],
                    prefill=DefaultValue("account_rule"),
                ),
            )
        }
    ),
)
