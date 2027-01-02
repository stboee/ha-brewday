# Brew Day Assistant

[**v2027.01.02**](https://github.com/stboee/ha-brewday/releases/tag/v2027.01.02) · [Release notes](CHANGELOG.md) · [Verification](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml) · [Installasjon og retur på norsk](docs/D11.md)

Plan a brew, follow each step and keep a record in Home Assistant. Brew Day Assistant runs locally with a Norwegian Lovelace dashboard, template editor, timers and HTML reports. It works without Node-RED.

**Upgrading from edition 1.** Edition 2 uses a separate file archive. It leaves the old data untouched and cannot open edition 1 sessions. If you need access to that history, keep version 2026.12.29 and its data together. [Upgrade and rollback guide](docs/D11.md)

![Edition 2 during mash-in, with the next step and timing controls](docs/screenshots/utgave-2.png)

*Bryggedag in Chromium with synthetic data. At mash-in, the next step is to fill the mash tun with water. The timeline shows when each phase is expected to start and finish.*

**Templateeditor** opens the library without selecting a template. Use **Lagre** to update it or **Lagre som** to create a separate copy. **Versjonsarkiv** keeps previous revisions in `template-versions/`. Export a complete ZIP for an independent backup. Previous `template-backups/` folders are left untouched. See [file recovery and version history](docs/D18.md).

## Install or update with HACS / Marketplace

**Update between brews.** Finish the previous session and choose **Klargjør ny bryggedag**. Save drafts and export complete templates as ZIP files when available. If an export fails, preserve the entire template folder. From edition 1, export individual JSON files. Back up the complete Home Assistant configuration including hidden `.storage` and keep the previous integration version.

1. For a first install, add `https://github.com/stboee/ha-brewday` as a custom **Integration** repository. For an update, keep your existing entry.
2. Download **Brew Day Assistant 2027.01.02** and restart Home Assistant. Reload the browser tab. The integration asset is `bryggedagsassistent.zip`.
3. On a new installation, add **Brew Day Assistant** in **Settings → Devices & services**. As an administrator, open **Bryggedag** or **Brew Day** in the sidebar.

The minimum Home Assistant version is **2026.12.2**. The integration domain remains `bryggedagsassistent` so existing entity IDs and automations can keep working. Access to entity states may expose comments and time-limited report links.

## Try a brew with the included IPL template

1. In **Templateeditor → Templatebibliotek**, open the sample and select **Lagre som** to save a copy. Edit the fields under a phase or step and add instructions, images, PDFs or videos. Check the total duration on the timeline before saving.
2. In **Bryggedag**, select that saved copy. Start the brew, move to **Innmesk** and record a test measurement. Open a procedure and upload a photo to that session. During a brew you can browse and export templates, while editing stays locked. Use **Teknisk** to inspect warnings and system checks.
3. Generate a report and finish the brew. Prepare a new brew day before editing again.

![The bittering hops timer counts down from the start of the brew to a step scheduled 60 minutes before the end of the boil.](docs/screenshots/timer.png)

*Timere in Templateeditor. Choose a brew, phase or step as each endpoint. The preview shows when the timer runs and what a pause does.*

### What changed for existing templates

- **Templateeditor** replaces the separate phase, step and timer views. Save or discard changes before starting. Drafts belong to the current browser tab. Save before closing it.
- Each active phase lasts long enough to accommodate its enabled steps. Steps at +45 and +60 minutes give a 60-minute phase. To extend it to 75 minutes, add a step at +75. A phase without enabled steps lasts zero minutes.
- Opening the original IPL file leaves it unchanged. Saving it recalculates four phases, including mash-in from 15 to 20 minutes. Total planned time changes from **9 h 20 min to 9 h 45 min**. Active and archived sessions keep their original timings.
- Import older JSON 1.0 templates individually. The editor saves JSON 2.0 with 15 phase slots, 15 steps per phase and 15 timers. Use ZIP for a complete copy with attachments. The library exports complete ZIP files only. Excel import and export are deferred.

### Data location and rollback

New data lives under `.storage/brewday/`. The `state/current_state.json` pointer selects the current session. Each folder under `sessions/` contains a frozen template copy, a JSONL journal, uploads and reports. Changes to a template in `templates/` only affect future brews. The earlier `lovelace/` directory remains separate.

Use **Versjonsarkiv** to inspect previous versions and restore a separate copy. Keep an independent backup of the full configuration. To roll back, preserve new data separately and restore the previous code and matching configuration backup together with Home Assistant stopped. See [installation and rollback](docs/D11.md).

## Development

Start with the [operator requirements and acceptance examples](docs/D02.md). See the [test matrix](docs/provematrise.md) and [archived requirements](docs/kilder/README.md). See the [new archive layout](docs/D18.md) and [test limitations](docs/D13.md).

- [Original dashboard](https://github.com/stboee/bryggeassistent/tree/6897c11cb46aab1ed59eacf024d7e4b4bf00764e) · [Current decisions and priorities](docs/D01.md) · [Verification record](docs/D13.md)
- [Norwegian documentation](docs/README.md) · [Handover](OVERLEVERING.md) · [Design review](docs/plan-og-kontroller.html)

## License and source

Copyright © 2026 ST. From v2026.12.29 the project uses the [GNU Affero General Public License, version 3 only](LICENSE) (`AGPL-3.0-only`). Earlier MIT releases retain their original terms. See [NOTICE](NOTICE) for credits and separate license notices.

[Source for v2027.01.02](https://github.com/stboee/ha-brewday/tree/v2027.01.02) · [Source, tests, documentation and build scripts](https://github.com/stboee/ha-brewday/releases/download/v2027.01.02/ha-brewday-2027.01.02-project.zip)
