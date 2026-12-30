#!/usr/bin/env python3
"""Setup rule for the special agent.

Only the credentials have to be entered. Everything else is filled in with values that fit
a normal customer.
"""

from collections.abc import Mapping
from urllib.parse import urlsplit

from cmk.rulesets.v1 import Help, Title
from cmk.rulesets.v1.form_specs import (
    BooleanChoice,
    DefaultValue,
    DictElement,
    Dictionary,
    InputHint,
    Integer,
    List,
    migrate_to_password,
    Password,
    SingleChoice,
    SingleChoiceElement,
    String,
    validators,
)
from cmk.rulesets.v1.rule_specs import SpecialAgent, Topic

DEFAULT_HOST_NAMES = "site_device"
DEFAULT_PORTS = "infrastructure"


def _detect_checkmk_url() -> str | None:
    """The address of this site as the user has it open in the browser right now.

    There is no plug-in API for this. Checkmk 2.4 and newer build the form while they handle
    the request of the browser, so the address is known then. In every other situation
    (Checkmk 2.3, background jobs, future changes) this returns None and the user enters it.
    """
    try:
        from cmk.gui.http import request

        prefix, separator, _page = request.path.partition("/check_mk/")
        if not separator or not request.host:
            return None
        scheme = request.scheme
        # Behind a proxy that terminates TLS, only the referrer shows the real scheme.
        referrer = urlsplit(request.referrer or "")
        if referrer.netloc == request.host and referrer.scheme in ("http", "https"):
            scheme = referrer.scheme
        return f"{scheme}://{request.host}{prefix}"
    except Exception:
        return None


def _site_url(value: str) -> str:
    """Reduce the address of any Checkmk page, as copied from the browser, to that of the site."""
    try:
        parts = urlsplit(value.strip())
    except ValueError:
        return value
    if parts.scheme not in ("http", "https") or not parts.netloc:
        return value
    path = f"{parts.path.rstrip('/')}/"
    if "/check_mk/" in path:
        path = path.rpartition("/check_mk/")[0]
    return f"{parts.scheme}://{parts.netloc}{path.rstrip('/')}"


def _form() -> Dictionary:
    not_empty = (validators.LengthInRange(min_value=1),)
    detected_url = _detect_checkmk_url()

    def migrate(value: object) -> dict[str, object]:
        """Rules from versions before 0.2.0 may lack the fields that are always shown now."""
        if not isinstance(value, Mapping):
            raise TypeError(value)
        presets: dict[str, object] = {"host_names": DEFAULT_HOST_NAMES, "ports": DEFAULT_PORTS}
        if detected_url:
            presets["checkmk_url"] = detected_url
        migrated = {**presets, **{str(k): v for k, v in value.items()}}
        if isinstance(url := migrated.get("checkmk_url"), str):
            migrated["checkmk_url"] = _site_url(url)
        return migrated

    return Dictionary(
        title=Title("HPE Networking Instant On (cloud portal)"),
        help_text=Help(
            "Only the email address and password of the portal account have to be entered. All "
            "other fields are prefilled with sensible values. In the conditions at the bottom, "
            "select the customer's portal host under 'Explicit hosts'. In the portal, the "
            "account needs the view-only role for every site and must not use two-factor "
            "authentication. The plugin uses the unofficial API of the portal, which HPE can "
            "change at any time."
        ),
        migrate=migrate,
        elements={
            "username": DictElement(
                required=True,
                parameter_form=String(
                    title=Title("Email address of the portal account"), custom_validate=not_empty
                ),
            ),
            "password": DictElement(
                required=True,
                parameter_form=Password(
                    title=Title("Password"), custom_validate=not_empty, migrate=migrate_to_password
                ),
            ),
            "host_names": DictElement(
                required=True,
                parameter_form=SingleChoice(
                    title=Title("Host names of the devices"),
                    help_text=Help(
                        "Determines the names of access points and switches in Checkmk. "
                        "Choose 'Device name' only if the names are unique across all "
                        "customers, otherwise data ends up on the wrong host. "
                        "Special characters are replaced by an underscore."
                    ),
                    elements=[
                        SingleChoiceElement("site_device", Title("Site_Device name")),
                        SingleChoiceElement("device", Title("Device name")),
                        SingleChoiceElement("serial", Title("Serial number")),
                    ],
                    prefill=DefaultValue(DEFAULT_HOST_NAMES),
                ),
            ),
            "ports": DictElement(
                required=True,
                parameter_form=SingleChoice(
                    title=Title("Monitor switch ports individually"),
                    help_text=Help(
                        "Determines which ports get a service of their own. What is connected to "
                        "the ports is always shown by the service 'Port Overview'. With 'All "
                        "ports', a 48-port switch creates more than 50 services, which can count "
                        "towards the license in the commercial editions. After a change, run the "
                        "service discovery on the switches. For exceptions on individual "
                        "switches, use the rule 'Instant On port discovery'."
                    ),
                    elements=[
                        SingleChoiceElement("none", Title("Off, only the overview per switch")),
                        SingleChoiceElement(
                            "infrastructure",
                            Title("Only uplinks, switches and access points (recommended)"),
                        ),
                        SingleChoiceElement("all_up", Title("All ports in use")),
                        SingleChoiceElement("all", Title("All ports, including unused ones")),
                    ],
                    prefill=DefaultValue(DEFAULT_PORTS),
                ),
            ),
            "checkmk_url": DictElement(
                required=detected_url is not None,
                parameter_form=String(
                    title=Title("Checkmk address for links between devices"),
                    help_text=Help(
                        "Address of this Checkmk site in the browser. Detected automatically from "
                        "Checkmk 2.4. "
                        "If you paste the full address of a page, it is shortened for you. "
                        "Only change it if your colleagues open Checkmk at a different address."
                    ),
                    prefill=(
                        DefaultValue(detected_url)
                        if detected_url
                        else InputHint("https://monitoring.example.com/mysite")
                    ),
                    custom_validate=(
                        validators.Url([validators.UrlProtocol.HTTP, validators.UrlProtocol.HTTPS]),
                    ),
                ),
            ),
            "sites": DictElement(
                parameter_form=List(
                    title=Title("Only these sites (optional)"),
                    help_text=Help(
                        "Names as in the portal. If left empty, all sites that the account can "
                        "see are monitored."
                    ),
                    element_template=String(custom_validate=not_empty),
                ),
            ),
            "network_map": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Show the devices as a network map (optional)"),
                    help_text=Help(
                        "Provides the cabling for the page 'Network topology' in Checkmk. The "
                        "service 'Instant On Site' then has a link to the map. In distributed "
                        "monitoring, the map is only available on the Checkmk site that queries "
                        "the portal. There, the command 'instant_on_parents' is the alternative."
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "client_names": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Show the names of devices on the switch ports (optional)"),
                    help_text=Help(
                        "The names can contain names of people. Check with the customer first. "
                        "Without this option, only the number is shown."
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "client_ips": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Show the IP addresses of devices on the switch ports (optional)"),
                    help_text=Help(
                        "The portal does not know the address of every wired device. "
                        "If name and address are missing, the MAC address appears. IP and MAC "
                        "addresses can be personal data as well, check with the customer first."
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "clients": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Count connected clients (optional, default: yes)"),
                    help_text=Help("Requires one additional request per site."),
                    prefill=DefaultValue(True),
                ),
            ),
            "timeout": DictElement(
                parameter_form=Integer(
                    title=Title("Timeout per request (optional, default: 20 s)"),
                    unit_symbol="s",
                    prefill=DefaultValue(20),
                    custom_validate=(validators.NumberInRange(min_value=1, max_value=120),),
                ),
            ),
        },
    )


rule_spec_special_agent_instant_on = SpecialAgent(
    name="instant_on",
    title=Title("HPE Networking Instant On"),
    topic=Topic.CLOUD,
    parameter_form=_form,
)
