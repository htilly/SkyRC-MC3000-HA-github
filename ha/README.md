# Integration reference

Install the integration as described in the [main README](../README.md). Nothing in this folder is required:

| File | Goes to | What |
|---|---|---|
| `dashboard.yaml` | raw configuration of a dashboard | the card in a dashboard of your own |
| `mc3000_settings.yaml.example` | `/config/mc3000_settings.yaml` | store reports on GitHub |

## Actions

| Action | What |
|---|---|
| `mc3000.start_program` / `mc3000.stop_program` | start or stop a program on a channel |
| `mc3000.choose_cell` | which cell is in a slot |
| `mc3000.save_cells` | replace the cell database (used by the card) |
| `mc3000.backup_cells` / `mc3000.restore_cells` | cell database to / from `/config/mc3000_cellen.json` |
| `mc3000.create_report` | report from the recorded history |
| `mc3000.delete_report` | delete one report |
| `mc3000.sync_reports` | rebuild the report list (in GitHub mode: fetch it) |
| `mc3000.rebuild_reports` | redo analysis and chart of existing reports, in the current language |

## Entities

| Entity | What |
|---|---|
| `sensor.mc3000_chN_test` | stage of the program; attributes: cell, program, measurements, log, time of the next step |
| `sensor.mc3000_cells` | number of cells; the database is in `types` and `cells`, backed up on every change |
| `switch.mc3000_self_discharge` | include the 24 h self-discharge test in the quality test |

The card and the programs look up the ESPHome entities by ID. Keep the device name `skyrc-mc3000` and the entity IDs.

## Card

`type: custom:mc3000-card` with `view: overzicht` (slots, programs, last results), `cellen` (cell database) or
`programmas` (the values every program uses). Options: `reports_path` (path of the reports tab, default `rapporten`),
`reports_url` (link to your releases) and `language`.

## Programs

The program names in actions are `kwaliteit` (quality), `capaciteit` (capacity), `laden` (charge), `ontladen`
(discharge), `opslag` (storage), `cyclus` (cycle), `refresh` and `ir`.

- **Quality test**: charge, 30 min rest, discharge 0.2C (capacity), 30 min rest, charge, 30 min rest, IR test at full
  charge, storage voltage, optionally 1 h rest + 24 h self-discharge, report.
- **Capacity test**: charge and discharge, storage voltage, report.
- The others are one run of the charger.

NiMH, NiCd and Eneloop cells have no storage voltage: the charger would run a break-in instead. Their tests leave that
step out, so the quality test ends with a charged cell and the capacity test with a discharged one.

The ESP has one shared set of program settings, so channels are started one at a time. A start is only sent when the ESP
reports back all values of the cell.

On a fault during a test:

| Fault | What happens |
|---|---|
| temperature | cool down to 32 °C, resume with 25 % less current (2x) |
| time protection | 15 min pause and resume once, then carry on |
| capacity protection | no more charging: self-discharge test, storage voltage |
| supply | 15 min pause and resume (2x) |
| short, reverse polarity, cell removed | abort with a report |

A test continues after a restart of Home Assistant. If the connection to the charger is lost, the integration waits and
then handles what happened meanwhile. The temperature stop of the ESP works without Home Assistant.
