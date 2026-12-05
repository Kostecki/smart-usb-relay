# Smart USB Relay

An inline USB-C box that switches and meters 5 V power to a USB gadget (lamp, fan, sensor) from Home Assistant. Charger → box → device.

- ESP32-H2 SuperMini running ESPHome over Thread, with updates over the air
- TPS2557 current-limited switch (3 A), INA226 voltage/current/power metering → kWh in the Energy dashboard
- USB-C in and out: fixed 5 V sink towards the charger, 1.5 A / 3 A source towards the device (follows what the charger offers)
- 60 × 30 mm, 2 layers, assembled by JLCPCB (except the SuperMini, which sits on headers)

The full design and the reasons behind it are in [SPEC.md](SPEC.md).

## Layout

| Path | What |
|---|---|
| `hardware/` | KiCad 10 project, project symbol/footprint libraries, footprints converted from LCSC (`lcsc/`) |
| `firmware/` | ESPHome configuration |
| `case/` | 3D-printed case: Fusion script (`build_case.py`) and the base and lid STLs |
| `scripts/fab.sh` | ERC + DRC (with schematic parity), then Gerbers, drill, BOM and CPL for JLCPCB into `fab/` |

## Firmware

`firmware/smart-usb-relay.yaml` is an ESPHome package (ESPHome 2026.10.0 or newer). Each box gets a small device file in the ESPHome dashboard that pulls it from GitHub, so changes pushed to `main` reach a box the next time you press **Install** there.

1. In the dashboard's **Secrets**, add `thread_tlv` and an API key for the box, e.g. `juletrae_api_key` (`openssl rand -base64 32`; it also encrypts OTA). `firmware/secrets.example.yaml` explains how to get the Thread TLV with an Apple border router: send the credentials from the iPhone companion app, then read them with `thread/get_dataset_tlv` in the browser console.
2. Create a new device, skip the Wi-Fi questions, and replace its YAML with:

   ```yaml
   substitutions:
     name: juletrae # unique per box
     friendly_name: Juletræ
     api_key: !secret juletrae_api_key
     thread_tlv: !secret thread_tlv

   packages:
     smart_usb_relay:
       url: https://github.com/Kostecki/smart-usb-relay
       files: [firmware/smart-usb-relay.yaml]
       ref: main
       refresh: 0s # fetch the latest main on every build
   ```

   Anything specific to one box (another default, an extra automation) goes in this file too.
3. Flash the SuperMini over its own USB-C **before** fitting it to the board: **Install → Plug into this computer** (Chrome or Edge). If the port doesn't show up, hold BOOT while plugging it in.
4. It joins your Thread network as a router and Home Assistant discovers it. Later updates: **Install → Wirelessly**.

Before it's on the board, the ADC pins float, so "Device attached" and the charger readings are meaningless.

Entities: Output, Device attached, Output powered, Overcurrent tripped, Voltage, Current, Power, Energy, Charger advertised current, Advertised to device; config: Power-on behavior, Force output, Current limit.

## Order files

CI runs `scripts/fab.sh` on every change to the hardware and uploads `fab/` as a build artifact. Locally:

```sh
KICAD_CLI=/Applications/KiCad/KiCad.app/Contents/MacOS/kicad-cli scripts/fab.sh
```

Upload `fab/smart-usb-relay-gerbers.zip`, then the BOM and CPL for assembly. Leave U1 (SuperMini), the test pads and the mounting holes out of assembly (they're already excluded from the BOM and CPL), and choose "Remove Order Number".
