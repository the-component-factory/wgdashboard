# WGDashboard for Home Assistant

A Home Assistant custom integration for [WGDashboard](https://github.com/WGDashboard/WGDashboard), the web dashboard for WireGuard and AmneziaWG.

## Features

Home Assistant adds a device for WGDashboard, a device for each configuration, and a device for each peer.

Each configuration (one WireGuard or AmneziaWG interface) has these entities:

- **Configuration** switch, with the name of the configuration: on while the interface is up. Turn it off to bring the interface down. See [Limitations](#limitations).
- **Connected peers** sensor: the number of peers with a handshake in the last 3 minutes.
- **Total peers** sensor: the number of peers that are not restricted.
- **Data sent** and **Data received** sensors: the data that the server sent to and received from all peers, in GiB.

Each peer has these entities:

- **Connected** binary sensor: on while the latest handshake of the peer is less than 3 minutes old. WireGuard has no connections. A peer that is idle makes no handshake, so this sensor can be off while the tunnel still works.
- **Access** switch: turn it off to restrict the peer. WGDashboard then removes the peer from the interface, and the peer cannot connect. Turn it on to allow the peer again.
- **Data sent** and **Data received** sensors: the data that the server sent to and received from the peer, in GiB. WGDashboard keeps counting after the interface restarts.

A peer without a name gets its allowed IP address as its device name.

The integration polls WGDashboard every 30 seconds. WGDashboard reads the state of the peers from WireGuard every 10 seconds. Home Assistant adds devices for new configurations and peers, and removes the devices of configurations and peers that you delete in WGDashboard.

## Installation

### Marketplace

1. In Home Assistant, go to **Settings** > **Marketplace**.
2. Add `https://github.com/the-component-factory/wgdashboard` as a custom repository with the type **Integration**.
3. Install **WGDashboard**.

### Manual

Copy `custom_components/wgdashboard` into the `custom_components` folder of your Home Assistant configuration. Then restart Home Assistant.

## Configuration

The integration uses an API key of WGDashboard. To create one:

1. Open WGDashboard and go to **Settings**.
2. Turn on **API Keys**.
3. Create a key. You can set an expiry date. Home Assistant asks for a new key when the key expires.

Then go to **Settings** > **Devices & services** > **Add integration** and select **WGDashboard**. Enter:

- **URL**: the address that you use to open WGDashboard, for example `http://192.168.1.2:10086`. If you set an app prefix in WGDashboard, add it to the URL, for example `http://192.168.1.2:10086/wgd`.
- **API key**: the key that you created.
- **Advanced settings** > **Verify SSL certificate**: turn this off if WGDashboard uses HTTPS with a self-signed certificate.

To change the URL later, go to **Settings** > **Devices & services**, select **WGDashboard**, select the three dots next to the entry, and then select **Reconfigure**.

## Supported versions

The integration is built for WGDashboard v4.3. It supports WireGuard and AmneziaWG configurations.

## Use cases

- Know when a family member is home. A phone that connects to the home VPN from outside makes regular handshakes while it is in use.
- Block a device at night. Turn off the **Access** switch of the peer at bedtime, and turn it on again in the morning.
- Bring a VPN interface up only when you need it, for example while you are on holiday.
- Track the data usage of each peer on a dashboard.

## Examples

The entity IDs below are for a configuration named `wg0` and a peer named "Laptop". Your entity IDs use the names of your configurations and peers.

### Block a peer at night

```yaml
automation:
  - alias: "Block the laptop at night"
    triggers:
      - trigger: time
        at: "23:00:00"
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.laptop_access
  - alias: "Allow the laptop in the morning"
    triggers:
      - trigger: time
        at: "07:00:00"
    actions:
      - action: switch.turn_on
        target:
          entity_id: switch.laptop_access
```

### Send a notification when a peer connects

```yaml
automation:
  - alias: "Notify when the laptop connects to the VPN"
    triggers:
      - trigger: state
        entity_id: binary_sensor.laptop_connected
        from: "off"
        to: "on"
    actions:
      - action: notify.notify
        data:
          message: "The laptop connected to the VPN."
```

### Bring the interface down when nobody uses it

```yaml
automation:
  - alias: "Bring wg0 down when no peer is connected"
    triggers:
      - trigger: numeric_state
        entity_id: sensor.wg0_connected_peers
        below: 1
        for:
          hours: 2
    actions:
      - action: switch.turn_off
        target:
          entity_id: switch.wg0
```

## Limitations

- WGDashboard has no unique ID. The integration identifies WGDashboard by its URL. If you add the same WGDashboard with two different URLs, Home Assistant adds it twice.
- WGDashboard can only toggle an interface. The integration checks the state first, but if the state changes in WGDashboard between two polls, the switch can bring the interface to the wrong state. Check the state after the next poll.
- When you bring an interface down, WGDashboard removes it from its autostart list. WGDashboard then does not bring it up when it starts. When you bring it up again, WGDashboard adds it to the list again.
- **Connected** means that the latest handshake is less than 3 minutes old. WGDashboard sets this. A peer that sends no traffic makes no handshake.
- The data sensors count the data from the view of the server. **Data sent** is the data that the peer downloaded.
- When you delete a peer and add it again, its device and its statistics start again.

## Troubleshooting

### Failed to connect

Home Assistant cannot reach WGDashboard. Do these checks:

1. Make sure that WGDashboard runs. Open the URL in a browser.
2. Make sure that the URL includes the port (default 10086) and the app prefix, if you set one.
3. If WGDashboard uses HTTPS with a self-signed certificate, turn off **Verify SSL certificate** in the advanced settings.

### Invalid authentication

WGDashboard rejected the API key. Do these checks:

1. Make sure that **API Keys** is turned on in the settings of WGDashboard. When it is off, WGDashboard rejects all API keys.
2. Make sure that the key still exists and did not expire.

If the key stops working after setup, Home Assistant asks you for a new key. Go to **Settings** > **Devices & services** and follow the prompt on the WGDashboard card.

### A peer stays disconnected

The **Connected** binary sensor uses the latest handshake. WireGuard makes a handshake only when it sends data. Set **Persistent Keepalive** on the peer in WGDashboard, for example to 25 seconds, so the peer makes regular handshakes.

## Removal

1. Go to **Settings** > **Devices & services** and select **WGDashboard**.
2. Select the three dots next to the entry, and then select **Delete**.
3. Optional: to remove the integration files, go to **Settings** > **Marketplace**, open **WGDashboard**, and select **Remove**. Then restart Home Assistant.
4. Optional: delete the API key in the settings of WGDashboard.

Peers that you restricted stay restricted. To allow them again, use WGDashboard.
