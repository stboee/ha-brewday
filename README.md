# Brew Day Assistant

[**v2026.12.29**](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.29) · [Release notes](CHANGELOG.md) · [Verification](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml) · [Installasjon og retur på norsk](docs/D11.md)

**Development branch · 2026.12.31a1** — This build starts a separate file archive. It leaves earlier data untouched and cannot open previous sessions. Keep version 2026.12.29 and its backup together if you need access to that history. See the [upgrade notes](docs/D11.md).

The new dashboard shows the timeline across the top. Timing controls occupy the left third, with step details and comments on the right. Edit instructions and attachments under a phase or step. Export a ZIP to include files. Each brew keeps its own copy, observations, journal and reports.

![Edition 2 during mash-in, with the next step and timing controls](docs/screenshots/utgave-2.png)

*Development build with synthetic data in Chromium. The dashboard uses the same card and file operations as the integration, with a local test connection.*

## Published edition · 2026.12.29

Plan a brew, follow each step and keep a record in Home Assistant. Brew Day Assistant runs locally and includes a Norwegian Lovelace dashboard, a template editor, timers, a JSON session log and HTML reports. It works without Node-RED.

![Active IPL brew at mash-in. The phase timeline, upcoming steps, timers and report controls appear side by side.](docs/screenshots/brew-day.png)

*Bryggedag during mash-in. The next step is to fill the mash tun with water. Both screenshots use test data from Home Assistant Container 2026.12.2.*

## Install or update the published edition with HACS / Marketplace

This release is for controlled trials. Keep your existing brewing workflow available. **Update between brews.** Back up the full Home Assistant configuration including hidden `.storage` and keep the previous integration version before updating.

1. For a first install, add `https://github.com/stboee/ha-brewday` as a custom **Integration** repository. For an update, keep your existing entry.
2. Download **Brew Day Assistant 2026.12.29** and restart Home Assistant. Reload the browser tab. The integration asset is `bryggedagsassistent.zip`.
3. On a new installation, add **Brew Day Assistant** in **Settings → Devices & services**. As an administrator, open **Bryggedag** or **Brew Day** in the sidebar.

The minimum Home Assistant version is **2026.12.2**. The integration domain remains `bryggedagsassistent` so existing entity IDs and automations can keep working. Access to entity states may expose comments and time-limited report links.

## Try a brew with the included IPL template

1. In **Templateeditor**, open the sample and select **Lagre som** to save a copy. Use the phase list to edit steps and the timeline to check the total duration.
2. In **Bryggedag**, select that saved copy. Start the brew, move to **Innmesk** and record a test measurement. The editor locks during a brew. Use **Teknisk** to inspect warnings and system checks.
3. Generate a report and finish the brew. Prepare a new brew day before editing again.

![The bittering hops timer counts down from the start of the brew to a step scheduled 60 minutes before the end of the boil.](docs/screenshots/timer.png)

*Timere in Templateeditor. Choose a brew, phase or step as each endpoint. The preview shows when the timer runs and what a pause does.*

### What changed for existing templates

- **Templateeditor** replaces the separate phase, step and timer views. Save or discard changes before starting. Drafts belong to the current browser tab. Save before closing it.
- Each active phase lasts long enough to accommodate its enabled steps. Steps at +45 and +60 minutes give a 60-minute phase. To extend it to 75 minutes, add a step at +75. A phase without enabled steps lasts zero minutes.
- Opening the original IPL file leaves it unchanged. Saving it recalculates four phases, including mash-in from 15 to 20 minutes. Total planned time changes from **9 h 20 min to 9 h 45 min**. Active and archived sessions keep their original timings.
- The published version imports and exports JSON 1.0. This format supports 15 phases, 15 steps per phase and 15 timers. Excel import and export are deferred.

### Data location and rollback

Version 2026.12.29 moves the Lovelace directory from `.storage/bryggedagsassistent/lovelace/` to `.storage/brewday/lovelace/` between brews. An existing `current.json` defers the move until you prepare a new brew day and reload the integration. If both directories exist, setup stops to protect both copies. Earlier P1 and Node-RED data stay in their original stores.

Backups of replaced or deleted templates are stored in `template-backups/`. To roll back, preserve new data separately and restore the previous code and matching configuration backup together with Home Assistant stopped. See [installation and rollback](docs/D11.md).

## Development

Start with the [operator requirements and acceptance examples](docs/D02.md). See the [test matrix](docs/provematrise.md) and [archived requirements](docs/kilder/README.md). The development build uses only the file-based Lovelace workflow. Finish a brew in its original version before upgrading. See the [new archive layout](docs/D18.md) and [test limitations](docs/D13.md).

- [Original dashboard](https://github.com/stboee/bryggeassistent/tree/6897c11cb46aab1ed59eacf024d7e4b4bf00764e) · [Current decisions and priorities](docs/D01.md) · [Verification record](docs/D13.md)
- [Norwegian documentation](docs/README.md) · [Handover](OVERLEVERING.md) · [Design review](docs/plan-og-kontroller.html)

The next priority is to show procedures, illustrations, PDFs and videos at the relevant phase or step while brewing. These features are planned for a later release.

## License and source

Copyright © 2026 ST. From v2026.12.29 the project uses the [GNU Affero General Public License, version 3 only](LICENSE) (`AGPL-3.0-only`). Earlier MIT releases retain their original terms. See [NOTICE](NOTICE) for credits and separate license notices.

[Source for v2026.12.29](https://github.com/stboee/ha-brewday/tree/v2026.12.29) · [Source, tests, documentation and build scripts](https://github.com/stboee/ha-brewday/releases/download/v2026.12.29/ha-brewday-2026.12.29-project.zip)
