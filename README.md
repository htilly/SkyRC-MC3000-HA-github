# SkyRC MC3000 × Home Assistant

Run the **SkyRC MC3000** battery charger/analyser from Home Assistant instead of the phone app: an ESP32-C6 talks
Bluetooth LE to the charger, ESPHome exposes every channel to HA, and a custom dashboard card turns it into a
battery lab: a cell database, a one-tap **quality test** that measures everything and leaves the cell at storage
voltage, live charts and a report with a verdict for every test.

![Dashboard on a phone: overview, live chart, report, cell database](docs/screenshots/hero.png)

> The page is in English, Swedish or Dutch and follows your Home Assistant language. So do new reports;
> after a change of language, the action `mc3000.rebuild_reports` redoes the existing ones, as long as the recorder still
> has their measurements. The screenshots are in Dutch.

## What you get

- **Four slots, one screen.** The charger's front panel at phone width: cell colour, charge level, voltage, current,
  temperature and the status LED per channel. Below each slot the program button and the last finished result
  (capacity, internal resistance, state of health, verdict).
- **Cell database.** Cell *types* with their datasheet defaults (chemistry, capacity, standard charge current, max
  discharge, charge / cut-off / storage voltage, IR) and the physical *cells*: type + the exact print on the wrap +
  a note on where they came from + a colour + a favourite star. Cells from different sources stay apart even when
  they are the same type.
- **Programs that know the cell.** Pick a cell, pick a program, start. Currents, voltages, end current, capacity
  and time limits follow from the cell type (charge = min(standard, 0.5C, 2 A), discharge 0.2C, end current C/20).
- **Quality test**, fully automatic: charge → 30 min rest → capacity at 0.2C (IEC 61960 style) → 30 min rest →
  recharge → 30 min rest → IR test at full charge → storage voltage (not for NiMH, NiCd, Eneloop) → self-discharge over 24 h → one report.
  Faults are handled instead of just stopping: cool down and resume with less current after a temperature fault,
  pause and resume after a time limit, no more charging after *capacity protection* (suspect cell) but still the
  self-discharge test, abort with an explanation on a short or a removed cell.
- **Live chart** of voltage, current and capacity since the start of the running program.
- **Reports** for every finished test (chart, measured and set values, verdict and an explanation of *why* a test
  ended, e.g. which condition triggered a *time protection* fault), stored in Home Assistant itself or as GitHub
  releases - your choice - plus an overview table in HA.

| | | |
|---|---|---|
| ![Overview](docs/screenshots/1-overzicht.png) | ![Pick a cell](docs/screenshots/2-cel-kiezen.png) | ![Start a program](docs/screenshots/3-programma-starten.png) |
| Overview | Pick a favourite cell | Start a program |
| ![Live chart](docs/screenshots/4-live-grafiek.png) | ![Report](docs/screenshots/5-rapport.png) | ![Cell database](docs/screenshots/6-cellen.png) |
| Running program, live chart | Report pop-up | Cell database |
| ![Edit a cell](docs/screenshots/7-cel-bewerken.png) | ![Programs](docs/screenshots/8-programmas.png) | |
| Edit a cell | All programs and their settings | |

## How it fits together

```
 SkyRC MC3000  ──BLE──  ESP32-C6 (ESPHome, esphome/)  ──API──  Home Assistant
                                                                 └─ custom_components/mc3000  integration: page in the sidebar,
                                                                    cells, test programs, reports, notifications
```

- `firmware/` – standalone PlatformIO firmware used to reverse-engineer and verify the BLE protocol (serial console).
- `esphome/` – the ESPHome external component (`components/mc3000`) and device configs, one of them with a camera.
- `custom_components/mc3000/` – the Home Assistant integration: page and card, cell database, test programs, reports.
- `ha/` – optional: example dashboard and GitHub report settings, see [ha/README.md](ha/README.md).
- `tools/` – stand-alone helpers from before the integration.
- `docs/PROTOCOL.md` – the MC3000 BLE protocol as used here.

## Installation

### 1. ESP32 with ESPHome

You need an ESP32 with Bluetooth LE (developed on an ESP32-C6 DevKitC-1) within BLE range of the charger.

1. Copy `esphome/SkyRC-MC3000.yaml` to your ESPHome config and `esphome/secrets.yaml.example` to `secrets.yaml`;
   fill in Wi-Fi, an API key and the BLE MAC address of your MC3000.
2. The config pulls the component straight from this repository (`external_components`). Compile and flash.
3. Add the device in HA (Settings → Devices & services → ESPHome). Entities appear as
   `sensor.skyrc_mc3000_ch1_voltage`, `select.skyrc_mc3000_program_mode`, …

The ESP keeps a temperature emergency stop (default 47 °C) independent of HA.

**With a camera (optional, experimental).** `esphome/SkyRC-MC3000-camera.yaml` runs the charger control and an OV7670
camera on one ESP32-S3-N16R8. Copy it next to `SkyRC-MC3000.yaml`, wire the camera as described in the file and flash
this config instead. It adds a camera entity to the device. So far it only shows a picture: nothing recognises the
cells yet, and it has not been tested while charging. Pictures are only taken when something asks for one, so do not
leave the live view open during a charge.

### 2. Home Assistant integration

Needs Home Assistant 2026.11 or later, where the Marketplace (the successor of HACS) is built in.

[![Open this repository in the Marketplace.](https://my.home-assistant.io/badges/marketplace_repository.svg)](https://my.home-assistant.io/redirect/marketplace_repository/?owner=htilly&repository=SkyRC-MC3000-HA-github&category=integration)
[![Add the integration.](https://my.home-assistant.io/badges/config_flow_start.svg)](https://my.home-assistant.io/redirect/config_flow_start/?domain=mc3000)

1. Open the repository in the Marketplace with the first button and select **Install**. It is not in the catalog, so
   the Marketplace asks you to connect GitHub first.
2. Add the integration with the second button and choose the phones to notify when a program is finished. You can change
   them later under Settings → Devices & services → SkyRC MC3000 → Configure. Without a phone, messages appear in
   Home Assistant.

3. Open **MC3000** in the sidebar, add your cell types and cells on the **Cells** tab, and start a program from
   **Overview**.

The first installation needs no restart, an update does. There are no files to copy and no access token to create.
To show the card in a dashboard of your own as well, see [ha/README.md](ha/README.md).

### 3. Where reports are stored (optional)

Every program started from Home Assistant produces a report, except the IR test and a program you stop yourself: chart, measured and set values, verdict and explanation.
They are stored in Home Assistant unless you choose GitHub in `/config/mc3000_settings.yaml` (copy
[ha/mc3000_settings.yaml.example](ha/mc3000_settings.yaml.example)):

| `report_storage` | Where | Needs |
|---|---|---|
| `local` (default) | `/config/www/mc3000/reports/` (`.json`, `.svg`, `.csv`, `.md` per test) | nothing extra |
| `github` | one GitHub release per test in `github_repo` (public or private), plus an overview page built by a workflow | `mc3000_github_token` in `/config/secrets.yaml`, and in that repository `.github/workflows/reports-page.yml` and `custom_components/mc3000/build_reports_page.py` (copied to `tools/`) |

Files under `/config/www` are served at `/local/…` without login. Fine for battery measurements, but keep it in mind.

### Upgrading from the manual installation

The integration now runs the test programs itself. Together with the old package, two programs would control the
charger, so nothing can be started until the package is gone. Wait until running tests are finished, then:

1. Delete `/config/packages/mc3000.yaml` and `/config/custom_templates/mc3000.jinja`, and remove the dashboard resource
   `/local/mc3000/mc3000-card.js`.
2. Install the integration, restart Home Assistant and add the integration. Your cells are imported from
   `/config/mc3000_cellen.json`; reports are kept. Choose again which cell is in which slot.

You can also delete `mc3000-card.js` and `mc3000-i18n.js` from `/config/www/mc3000/`, the two scripts in
`/config/py_scripts/` and `mc3000_ha_token`. Automations of your own that used the old scripts, helpers or
`shell_command.mc3000_*` must use the actions and entities in [ha/README.md](ha/README.md).

### Tests

```bash
pip install -r tests/requirements.txt && pytest -n 8
```

`tests/test_same_as_package.py` runs every step and fault on a simulated charger, both with the former YAML package
(`tests/legacy`) and with the integration, and compares everything that is sent to the charger.

## Safety

Lithium cells store a lot of energy. This project drives a real charger: test it with cells you can afford to
lose, never leave a charging cell unattended in a place where a fire can spread, and keep the charger's own and
the ESP's temperature limits in place. Watch the first test after an installation or update. The software comes without any warranty (see [LICENSE](LICENSE)).

## Credits

The BLE protocol builds on earlier community reverse-engineering of the MC3000, see
[docs/PROTOCOL.md](docs/PROTOCOL.md). SkyRC and MC3000 are trademarks of SkyRC Technology; this project is not
affiliated with SkyRC.
