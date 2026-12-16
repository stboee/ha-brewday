# HA Brewday · Bryggedagsassistent

**Development branch, 16 December 2026.** The owner has set the [original dashboard](custom_components/bryggedagsassistent/dashboard.yaml) and its behavior as the acceptance target. Native Lovelace now loads all five views. Development builds keep JSON templates, sessions and reports under a separate HA configuration directory. The [test record](docs/D13.md) distinguishes local checks from actual HA trials. The regular P1 release below predates this work.

## Published P1 prototype

HA Brewday is a prototype Home Assistant integration for planning, running and documenting a brew day. The goal is to follow the brew from mash-in to the final report without a separate Node-RED runtime or a custom installer.

**P1 · [v2026.12.16](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.16) · First release for controlled testing** [Source](custom_components/bryggedagsassistent/service.py) · [Verification on GitHub](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml) · [Changelog](CHANGELOG.md) · [Installation and rollback plan (Norwegian)](docs/D11.md).

The [isolated HA Container check](https://github.com/stboee/ha-brewday/actions/runs/49756981925) passed on [fdd629b](https://github.com/stboee/ha-brewday/commit/fdd629b469e718e083dc1d60cc7dbc3b6bbb4c4b), including import, access checks and recovery after reloading the integration. The [verification record](docs/D13.md) explains the remaining checks. The owner reported installing P1. A measured full Home Assistant restart is still pending.

For Home Assistant Container 2026.12.2, add `https://github.com/stboee/ha-brewday` as a custom integration repository in Marketplace. Select the regular release `v2026.12.16`. Only `bryggedagsassistent.zip` is the installable integration. Leave pre-releases disabled. Do not install from main. CI uses temporary test data only. CI does not access the owner’s system. P1 supports the IPL test flow and session recovery, not a full template editor, media, backup UI, Excel or finished HTML reports. The [existing Node-RED project](https://github.com/stboee/bryggeassistent) remains separate.

**New chat:** Read the [handover and 12-step progress plan](OVERLEVERING.md) first. See the [current design work and remaining decisions](docs/D16.md), [first trial scope and interfaces](docs/D08a.md), [system check catalogue](docs/D17.md) and [field absence rules](docs/D17a.md). [Download the Norwegian HTML review](docs/plan-og-kontroller.html) and open it locally.

Start with the [Norwegian document map](docs/README.md), [product decisions](docs/D01.md) and [findings in the reference implementation](docs/funn.md). The [verification matrix](docs/D10.md) distinguishes evidence from planned product acceptance tests. See [verification record](docs/D13.md) to reproduce the isolated trial and design checks.

## Planned workflow

- **Prepare a recipe.** Create or edit a brew-day template in Excel or in a large-screen editor. Import existing schema 1.0 JSON templates. Keep phase and step identifiers separate from their execution order.
- **Run a brew day.** Follow phases, timed steps and timers on a phone, tablet or desktop. Confirm manual steps and record notes as you go.
- **Open a procedure.** View a versioned photo, PDF, video or external link for a recipe, phase or step. Keep photos taken during brewing with the actual session note. See the [media design](docs/D15.md).
- **Resume after a restart.** Recover the active session and its history. Elapsed time continues during downtime unless the session was paused. A restart must never count as a manual confirmation.
- **Review the brew.** Generate a report from the session history, independently of later changes to the template.

## Storage and maintenance design

A single private SQLite database holds immutable template revisions, session events, original media and downloadable HTML reports. Backups and full restores require verified inactivity. The [maintenance and recovery design](docs/D14.md) links to the [relational model](docs/D14b.md), [transaction rules](docs/D14d.md) and [field inventory](docs/D14e.md). The SQL file is used by the isolated prototype and its tests, never as a manual installation or repair script.

## Design goals

The integration and its user interface will be distributed together through Home Assistant Marketplace. The prototype uses Python for the brewing engine and JavaScript for the interface. The initial interface and project documentation will be in Norwegian, with the interface prepared for translation.

Module contracts have a single machine-readable source for the code, tests and human-readable reference tables. The tables explain field meanings, units, allowed values and which modules produce and consume them.

## License

[MIT](LICENSE)
