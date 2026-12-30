# Monitor HPE Instant On with Checkmk

[![Version](https://img.shields.io/github/v/release/gadzilla-dev/checkmk-instant-on?label=version&color=informational)](https://github.com/gadzilla-dev/checkmk-instant-on/releases)
[![Downloads](https://img.shields.io/github/downloads/gadzilla-dev/checkmk-instant-on/total?label=downloads&color=success)](https://github.com/gadzilla-dev/checkmk-instant-on/releases)
[![Checkmk 2.3 | 2.4 | 2.5](https://img.shields.io/badge/Checkmk-2.3%20%7C%202.4%20%7C%202.5-15D1A0)](https://checkmk.com)
[![Checkmk Exchange](https://img.shields.io/badge/Checkmk-Exchange-15D1A0)](https://exchange.checkmk.com/p/instant-on)
[![License: GPLv2](https://img.shields.io/badge/license-GPLv2-orange)](LICENSE)
[![Released](https://img.shields.io/github/release-date/gadzilla-dev/checkmk-instant-on?label=released)](https://github.com/gadzilla-dev/checkmk-instant-on/releases)
[![Issues](https://img.shields.io/github/issues/gadzilla-dev/checkmk-instant-on)](https://github.com/gadzilla-dev/checkmk-instant-on/issues)
![Access: read-only](https://img.shields.io/badge/access-read--only-brightgreen)

Unofficial, read-only Checkmk plugin for sites, access points and switches in the HPE Networking Instant On cloud portal.

Version 0.11.0, for Checkmk 2.3 or newer. Each customer takes four steps.

## Download

**[⬇ Download instant_on-0.11.0.mkp](https://github.com/gadzilla-dev/checkmk-instant-on/releases/download/v0.11.0/instant_on-0.11.0.mkp)**

All versions are on the [releases page](https://github.com/gadzilla-dev/checkmk-instant-on/releases). To install the package, see [For administrators](#for-administrators).

![Services of a switch in Checkmk](docs/services.png)

*Names, serial numbers and addresses in the screenshots are examples.*

## Set up a new customer

**1. Create a portal account.** Register a separate account for Checkmk at `portal.instant-on.hpe.com`, without two-factor authentication. Then add it to each of the customer's sites in the site's account management with the view-only role.

**2. Create the portal host.** Create a host in the customer's folder, for example `customer-instant-on-portal`:

- **IP address family:** No IP
- **Checkmk agent / API integrations:** Configured API integrations, no Checkmk agent

**3. Create the rule.** Open **Setup > Agents > VM, cloud, container > HPE Networking Instant On** and click **Add rule**. Enter the email address and password, then select the portal host under **Explicit hosts** at the bottom. Everything else is prefilled.

![The rule HPE Networking Instant On](docs/rule.png)

**4. Add the devices.** Run the service discovery on the portal host and activate the changes. The access points and switches are then added like this:

- **Commercial editions:** Create a connection for piggyback data under **Setup > Hosts > Dynamic host management**. Restrict it to the portal host, choose the customer's folder and set **No IP** and **No API integrations, no Checkmk agent** for new hosts. New devices then appear on their own. Set the period for automatic deletion to several days.
- **Community:** Create a folder with the same two settings and import the device names there via **Hosts > Import hosts via CSV file**.

## Sites in separate folders

If a customer's sites have their own folders in Checkmk, each site gets its own portal host and its own rule. The portal account stays the same.

| Folder | Portal host | Rule: **Only these sites** |
|---|---|---|
| Customer Berlin | `customer-berlin-instant-on-portal` | Berlin |
| Customer Hamburg | `customer-hamburg-instant-on-portal` | Hamburg |

Write the site name exactly as in the portal, and select only the matching portal host under **Explicit hosts** in each rule. In the commercial editions, also create a separate connection per portal host in **Dynamic host management** that points to the site's folder.

## What is monitored

| Service | Host | Default behavior |
|---|---|---|
| Instant On Site … | Portal | CRIT on major alerts. WARN on minor alerts, if devices are offline or if the health is not "good". The details list the portal's open alerts, those resolved in the last 24 hours and all devices |
| Instant On Status | Device | CRIT if the device is not online, but only WARN if a switch above it is the cause. Also WARN if the health is not "good" |
| Instant On Uptime | Device | Always OK, shows the uptime |
| Instant On Uplink | Device | Always OK, shows the parent device with port and speed |
| Instant On Hardware | Device | Always OK, shows model, serial number and IP address, with the MAC address in the details |
| Instant On Firmware | Device | WARN if an update is available |
| Instant On Radio … | Access point | WARN/CRIT at 80/90 % channel utilization |
| Instant On PoE | Switch | WARN/CRIT at 80/90 % of the budget |
| Port Overview | Switch | Always OK. The details show what is connected to the ports in use and list the free ones |
| Port … | Switch | CRIT on a loop or if the link to an uplink or Instant On device goes down. WARN on a changed speed, flapping or an uplink below 1 Gbit/s |

By default, uplinks and ports to other Instant On devices are monitored individually. In the rule with the portal account, the option **Monitor switch ports individually** lets you turn this off or extend it to all ports in use or to every port. The overview per switch remains in any case.

After a change, run the service discovery on the switches. When turning it off, use **Remove vanished services**. To make an exception for individual switches, use the rule **Instant On port discovery**.

On ports with computers, phones and the like, a link that is down stays OK, because these devices are switched off regularly. Keep in mind that a 48-port switch can create more than 50 services this way and that commercial licenses count services. All states and thresholds can be configured by rule.

## Network map

Tick **Show the devices as a network map** in the rule with the portal account. The service **Instant On Site …** then has a link to a map of the devices and their cabling. Links below 1 Gbit/s are highlighted. Hover over a device or a line for details.

![Network map with switches and access points](docs/map.png)

**As a dashboard:** Add an element **Custom URL** with this address, adapted to your portal host:

```
network_topology.py?host_regex=customer-instant-on-portal$&topology_mesh_depth=20
```

In distributed monitoring, the map is only available on the Checkmk site that queries the portal. The alternative there is the command `instant_on_parents`, which the package installs for the site user. It sets the **Parents** of the hosts from the cabling, so that they appear under **Monitor > Overview > Parent / Child topology**. This also affects notifications: devices behind a host that is DOWN count as unreachable. Without `--apply`, it only shows what it would change. Parents that were set by hand are kept.

## If there is a problem

The service details explain the **Meaning**, the **Impact** and the next steps under **What to do**. If the portal cannot be queried at all, the explanation is in the **Check_MK** service of the portal host. You can add your own notes, such as a contact or the location in the building, in the **Instant On …** rules under **Note for the operator**.

If a switch fails, the devices behind it only go to WARN and name it as the cause. The switch itself is CRIT and lists what is offline along with it. So always start with the CRIT.

![Example of an outage: the switch is CRIT, the access point behind it only WARN](docs/outage.png)

The link icon after a device name opens the host of that device.

## For administrators

**Installation:** Download the [MKP package](https://github.com/gadzilla-dev/checkmk-instant-on/releases/download/v0.11.0/instant_on-0.11.0.mkp). In the commercial editions, upload it under **Setup > Maintenance > Extension packages**. Otherwise, run this as the site user:

```bash
mkp add instant_on-0.11.0.mkp
mkp enable instant_on 0.11.0
```

**Network:** The site that monitors the portal host needs HTTPS access to `portal.instant-on.hpe.com` and `sso.arubainstanton.com`. A proxy is used if `https_proxy` is set in the site's environment.

**Checkmk address for links between devices**: From Checkmk 2.4, this field fills itself in when you create the rule, using the address at which you have Checkmk open. In 2.3, you enter it by hand. Existing rules pick up the address once you open and save them. If you paste the address of a whole Checkmk page by mistake, the plugin shortens it for you.

**Good to know:**

- The plugin uses the portal's unofficial API and only reads data. HPE can change or block it at any time, and using it may violate the terms of use.
- **Host names:** The default **Site_Device name** only protects you as long as site names are unique across all customers. If two devices have the same name, their data ends up on the same host.
- The sign-in token is stored for about 30 minutes under `~/tmp/check_mk/instant_on/`, readable only by the site user. If the credentials are rejected, the plugin waits 15 minutes so that the account is not locked. Changing the password lifts this immediately.
- The plugin remembers the cabling in the same place, so that it still knows which device is behind which one during an outage.
- By default, only the number of clients is transferred. Optionally, the switch ports also show the names and IP addresses of wired clients. If both are missing, the MAC address appears. The portal does not know the IP address of every device.
- The portal provides only basic data for some devices. These only get **Instant On Status**, **Instant On Hardware** and, if known, **Instant On Uplink**.
- If a device is offline, the service **Instant On Status** shows it. The host has no IP and stays UP. With the rule **Host check command** and **Use the status of the service...**, it takes on the state of the service.

This plugin is not affiliated with HPE.

## License

GNU General Public License v2.0, see [LICENSE](LICENSE). Some parts are covered by the [MIT License](plugins/instant_on/LICENSE-ha-instant-on.txt).
