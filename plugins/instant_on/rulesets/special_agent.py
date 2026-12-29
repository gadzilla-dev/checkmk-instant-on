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
        title=Title("HPE Networking Instant On (Cloud-Portal)"),
        help_text=Help(
            "Einzutragen sind nur E-Mail-Adresse und Passwort des Portal-Kontos. Alle anderen "
            "Felder sind sinnvoll vorbelegt. Unten bei den Bedingungen unter 'Explicit hosts' "
            "den Portal-Host des Kunden auswählen. Das Konto braucht im Portal die Rolle "
            "'Zuschauer' für jeden Standort und darf keine Zwei-Faktor-Anmeldung haben. "
            "Das Plugin nutzt die inoffizielle Schnittstelle des Portals, HPE kann sie "
            "jederzeit ändern."
        ),
        migrate=migrate,
        elements={
            "username": DictElement(
                required=True,
                parameter_form=String(
                    title=Title("E-Mail-Adresse des Portal-Kontos"), custom_validate=not_empty
                ),
            ),
            "password": DictElement(
                required=True,
                parameter_form=Password(
                    title=Title("Passwort"), custom_validate=not_empty, migrate=migrate_to_password
                ),
            ),
            "host_names": DictElement(
                required=True,
                parameter_form=SingleChoice(
                    title=Title("Hostnamen der Geräte"),
                    help_text=Help(
                        "Bestimmt, wie Access Points und Switches in Checkmk heißen. "
                        "'Gerätename' nur wählen, wenn die Namen über alle Kunden hinweg "
                        "eindeutig sind, sonst landen Daten beim falschen Host. "
                        "Sonderzeichen werden durch einen Unterstrich ersetzt."
                    ),
                    elements=[
                        SingleChoiceElement("site_device", Title("Standort_Gerätename")),
                        SingleChoiceElement("device", Title("Gerätename")),
                        SingleChoiceElement("serial", Title("Seriennummer")),
                    ],
                    prefill=DefaultValue(DEFAULT_HOST_NAMES),
                ),
            ),
            "ports": DictElement(
                required=True,
                parameter_form=SingleChoice(
                    title=Title("Switchports einzeln überwachen"),
                    help_text=Help(
                        "Legt fest, welche Ports einen eigenen Service bekommen. Was an den Ports "
                        "hängt, zeigt der Service 'Port Overview' in jedem Fall. Ein Switch mit "
                        "48 Ports erzeugt bei 'Alle Ports' über 50 Services, das kann bei den "
                        "kommerziellen Editionen die Lizenz belasten. Nach einer Änderung die "
                        "Service-Erkennung der Switches ausführen. Ausnahmen für einzelne "
                        "Switches: Regel 'Instant On port discovery'."
                    ),
                    elements=[
                        SingleChoiceElement("none", Title("Aus, nur die Übersicht pro Switch")),
                        SingleChoiceElement(
                            "infrastructure",
                            Title("Nur Uplinks, Switches und Access Points (empfohlen)"),
                        ),
                        SingleChoiceElement("all_up", Title("Alle belegten Ports")),
                        SingleChoiceElement("all", Title("Alle Ports, auch freie")),
                    ],
                    prefill=DefaultValue(DEFAULT_PORTS),
                ),
            ),
            "checkmk_url": DictElement(
                required=detected_url is not None,
                parameter_form=String(
                    title=Title("Checkmk-Adresse für Links zwischen Geräten"),
                    help_text=Help(
                        "Adresse dieser Checkmk-Instanz im Browser. Wird automatisch erkannt. "
                        "Eine komplett kopierte Seitenadresse wird von selbst gekürzt. "
                        "Nur ändern, wenn die Kollegen Checkmk unter einer anderen Adresse öffnen."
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
                    title=Title("Nur diese Standorte (optional)"),
                    help_text=Help(
                        "Namen wie im Portal. Ohne Angabe werden alle Standorte überwacht, "
                        "die das Konto sieht."
                    ),
                    element_template=String(custom_validate=not_empty),
                ),
            ),
            "client_names": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Namen der Geräte an den Switchports anzeigen (optional)"),
                    help_text=Help(
                        "Die Namen können Personennamen enthalten. Vorher mit dem Kunden klären. "
                        "Ohne diese Option wird nur die Anzahl angezeigt."
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "client_ips": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("IP-Adressen der Geräte an den Switchports anzeigen (optional)"),
                    help_text=Help(
                        "Das Portal kennt die Adresse nicht von jedem kabelgebundenen Gerät. "
                        "Fehlen Name und Adresse, erscheint die MAC-Adresse. Auch IP- und "
                        "MAC-Adressen können personenbezogen sein, vorher mit dem Kunden klären."
                    ),
                    prefill=DefaultValue(True),
                ),
            ),
            "clients": DictElement(
                parameter_form=BooleanChoice(
                    title=Title("Verbundene Clients zählen (optional, Vorgabe: ja)"),
                    help_text=Help("Kostet eine zusätzliche Abfrage pro Standort."),
                    prefill=DefaultValue(True),
                ),
            ),
            "timeout": DictElement(
                parameter_form=Integer(
                    title=Title("Zeitlimit pro Abfrage (optional, Vorgabe: 20 s)"),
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
