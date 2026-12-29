# HPE Instant On in Checkmk überwachen

> **English summary:** Unofficial, read-only Checkmk plugin (2.3 or newer) for HPE Networking Instant On. It monitors sites, access points and switches through the cloud portal. The setup rule and this guide are currently in German. Not affiliated with HPE.

Version 0.9.1, für Checkmk ab 2.3. Pro Kunde sind vier Schritte nötig.

## Neuen Kunden einrichten

**1. Portal-Konto anlegen.** Registriere auf `portal.instant-on.hpe.com` ein eigenes Konto für Checkmk, ohne Zwei-Faktor-Anmeldung. Füge es dann bei jedem Standort des Kunden unter **Standort > Verwaltungskonten** mit der Rolle **Zuschauer** hinzu.

**2. Portal-Host anlegen.** Lege im Ordner des Kunden einen Host an, zum Beispiel `kunde-instant-on-portal`:

- **IP address family:** No IP
- **Checkmk agent / API integrations:** Configured API integrations, no Checkmk agent

**3. Regel anlegen.** Öffne **Setup > Agents > VM, cloud, container > HPE Networking Instant On** und klicke auf **Add rule**. Trage E-Mail-Adresse und Passwort ein und wähle unten bei **Explicit hosts** den Portal-Host. Der Rest ist vorausgefüllt.

**4. Geräte übernehmen.** Starte beim Portal-Host die Service-Erkennung und aktiviere die Änderungen. Die Access Points und Switches kommen so dazu:

- **Kommerzielle Editionen:** Lege unter **Setup > Hosts > Dynamic host management** eine Verbindung für Piggyback-Daten an. Beschränke sie auf den Portal-Host, wähle den Ordner des Kunden und setze für neue Hosts **No IP** und **No API integrations, no Checkmk agent**. Neue Geräte erscheinen danach von selbst. Stelle die Frist für das automatische Löschen auf mehrere Tage.
- **Community:** Lege einen Ordner mit denselben beiden Einstellungen an und importiere die Gerätenamen dort über **Hosts > Import hosts via CSV file**.

## Standorte in getrennten Ordnern

Liegen die Standorte eines Kunden in Checkmk in eigenen Ordnern, bekommt jeder Standort seinen eigenen Portal-Host und seine eigene Regel. Das Portal-Konto bleibt dasselbe.

| Ordner | Portal-Host | Regel: Nur diese Standorte |
|---|---|---|
| Kunde Berlin | `kunde-berlin-instant-on-portal` | Berlin |
| Kunde Hamburg | `kunde-hamburg-instant-on-portal` | Hamburg |

Schreibe den Standort genau so wie im Portal und wähle in jeder Regel unter **Explicit hosts** nur den passenden Portal-Host. In den kommerziellen Editionen legst du außerdem pro Portal-Host eine eigene Verbindung im **Dynamic host management** an, die auf den Ordner des Standorts zeigt.

## Was überwacht wird

| Service | Host | Standardverhalten |
|---|---|---|
| Instant On Site … | Portal | CRIT bei Major-Alarmen, WARN bei Minor-Alarmen, bei Geräten, die offline sind, oder wenn die Health nicht „good“ ist. Die Details listen die offenen Meldungen des Portals, die erledigten der letzten 24 Stunden und alle Geräte auf |
| Instant On Status | Gerät | CRIT, wenn das Gerät nicht online ist, aber nur WARN, wenn ein übergeordneter Switch die Ursache ist. WARN auch, wenn die Health nicht „good“ ist |
| Instant On Uptime | Gerät | Immer OK, zeigt die Laufzeit |
| Instant On Uplink | Gerät | Immer OK, zeigt das übergeordnete Gerät mit Port und Geschwindigkeit |
| Instant On Hardware | Gerät | Immer OK, zeigt Modell, Seriennummer und IP-Adresse, in den Details die MAC-Adresse |
| Instant On Firmware | Gerät | WARN, wenn ein Update bereitsteht |
| Instant On Radio … | Access Point | WARN/CRIT ab 80/90 % Kanalauslastung |
| Instant On PoE | Switch | WARN/CRIT ab 80/90 % des Budgets |
| Port Overview | Switch | Immer OK. Die Details zeigen, was an den belegten Ports hängt, und nennen die freien |
| Port … | Switch | CRIT bei Loop oder wenn die Verbindung zu einem Uplink oder Instant-On-Gerät abbricht, WARN bei geänderter Geschwindigkeit, Flapping oder einem Uplink unter 1 Gbit/s |

Einzeln überwacht werden Uplinks und Ports zu anderen Instant-On-Geräten. In der Regel mit dem Portal-Konto wählst du unter **Switchports einzeln überwachen**, ob das ganz aus ist, alle belegten oder sämtliche Ports umfasst. Die Übersicht pro Switch bleibt in jedem Fall. Führe nach einer Änderung die Service-Erkennung der Switches aus, beim Abschalten mit **Remove vanished services**. Für einzelne Switches legst du mit der Regel **Instant On port discovery** eine Ausnahme fest. An Ports mit PCs, Telefonen und Ähnlichem bleibt ein Link down auf OK, weil diese Geräte regelmäßig ausgeschaltet werden. Bedenke, dass ein 48-Port-Switch so über 50 Services erzeugt und kommerzielle Lizenzen nach Services zählen. Alle Zustände und Schwellwerte sind per Regel einstellbar.

## Bei einer Störung

In den Details des Service stehen **Bedeutung**, **Auswirkung** und die nächsten Schritte unter **Was tun**. Scheitert schon der Abruf des Portals, steht die Erklärung im Service **Check_MK** des Portal-Hosts. Eigene Hinweise, etwa Ansprechpartner oder Standort im Gebäude, ergänzt du in den Regeln **Instant On …** unter **Note for the operator**.

Fällt ein Switch aus, stehen die Geräte dahinter nur auf WARN und nennen ihn als Ursache. Der Switch selbst ist CRIT und zählt auf, was mit ihm offline ist. Beginne also immer beim CRIT.

Das Link-Symbol hinter einem Gerätenamen öffnet den Host dieses Geräts.

## Für Administratoren

**Installation** in den kommerziellen Editionen über **Setup > Maintenance > Extension packages**, sonst als Site-User:

```bash
mkp add instant_on-0.9.1.mkp
mkp enable instant_on 0.9.1
```

**Netzwerk:** Die Site, die den Portal-Host überwacht, braucht HTTPS-Zugriff auf `portal.instant-on.hpe.com` und `sso.arubainstanton.com`. Ein Proxy wird über `https_proxy` in der Umgebung der Site berücksichtigt.

**Checkmk-Adresse für Links:** Ab Checkmk 2.4 füllt sich das Feld beim Anlegen der Regel selbst aus, mit der Adresse, unter der du Checkmk gerade geöffnet hast. Unter 2.3 trägst du sie von Hand ein. Bestehende Regeln übernehmen die Adresse, sobald du sie einmal öffnest und speicherst. Kopierst du versehentlich die Adresse einer ganzen Checkmk-Seite hinein, kürzt das Plugin sie selbst.

**Wichtig zu wissen:**

- Das Plugin nutzt die inoffizielle Schnittstelle des Portals und liest nur. HPE kann sie jederzeit ändern oder sperren, und die Nutzung verstößt möglicherweise gegen die Nutzungsbedingungen.
- **Hostnamen:** Die Vorgabe `Standort_Gerätename` schützt nur, solange die Standortnamen über alle Kunden hinweg verschieden sind. Heißen zwei Geräte gleich, landen ihre Daten beim selben Host.
- Das Anmelde-Token liegt rund 30 Minuten nur für den Site-User lesbar unter `~/tmp/check_mk/instant_on/`. Nach abgelehnten Zugangsdaten wartet das Plugin 15 Minuten, damit das Konto nicht gesperrt wird. Ein geändertes Passwort hebt das sofort auf.
- In derselben Ablage merkt sich das Plugin die Verkabelung, damit es auch bei einem Ausfall weiß, welches Gerät hinter welchem hängt.
- Von Clients wird standardmäßig nur die Anzahl übertragen. Per Option kommen an den Switchports Namen und IP-Adressen kabelgebundener Clients hinzu. Fehlt beides, erscheint die MAC-Adresse. Die IP-Adresse kennt das Portal nicht von jedem Gerät.
- Manche Geräte liefert das Portal nur mit Basisdaten. Für sie gibt es nur **Instant On Status**, **Instant On Hardware** und, soweit bekannt, **Instant On Uplink**.
- Ist ein Gerät offline, zeigt das der Service **Instant On Status**. Der Host bleibt ohne IP auf UP. Mit der Regel **Host check command** und **Use the status of the service...** übernimmt er den Zustand des Service.

Anmeldeablauf und Endpunkte stammen aus [ha-instant-on](https://github.com/grahamfairbank/ha-instant-on) von Graham Fairbank (MIT-Lizenz, liegt dem Paket bei). Das Plugin steht in keiner Verbindung zu HPE.

## Lizenz

GNU General Public License v2.0, siehe [LICENSE](LICENSE). Die aus ha-instant-on abgeleiteten Teile stehen unter der [MIT-Lizenz](plugins/instant_on/LICENSE-ha-instant-on.txt).
