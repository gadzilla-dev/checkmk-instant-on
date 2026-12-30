#!/usr/bin/env python3
"""Translate the rule "HPE Networking Instant On" into the special agent command line."""

from collections.abc import Iterator, Sequence
from typing import Literal

from pydantic import BaseModel

from cmk.server_side_calls.v1 import (
    HostConfig,
    Secret,
    SpecialAgentCommand,
    SpecialAgentConfig,
)


class Params(BaseModel):
    username: str
    password: Secret
    sites: Sequence[str] = ()
    host_names: Literal["site_device", "device", "serial"] = "site_device"
    ports: Literal["none", "infrastructure", "all_up", "all"] = "infrastructure"
    clients: bool = True
    client_names: bool = False
    client_ips: bool = False
    network_map: bool = False
    checkmk_url: str | None = None
    timeout: int = 20


def commands(params: Params, host_config: HostConfig) -> Iterator[SpecialAgentCommand]:
    # The secret is passed as a password store reference, never in plain text.
    args: list[str | Secret] = [
        "--username", params.username,
        "--password-id", params.password,
        "--host-names", params.host_names,
        "--ports", params.ports,
        "--timeout", str(params.timeout),
        "--portal-host", host_config.name,
    ]  # fmt: skip
    for site in params.sites:
        args += ["--site", site]
    if not params.clients:
        args.append("--no-clients")
    if params.client_names:
        args.append("--client-names")
    if params.client_ips:
        args.append("--client-ips")
    if params.checkmk_url:
        args += ["--checkmk-url", params.checkmk_url]
    if params.network_map:
        args.append("--network-map")
    yield SpecialAgentCommand(command_arguments=args)


special_agent_instant_on = SpecialAgentConfig(
    name="instant_on",
    parameter_parser=Params.model_validate,
    commands_function=commands,
)
