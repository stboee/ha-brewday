# HA Brewday · Bryggedagsassistent

HA Brewday is a planned Home Assistant integration for planning, running and documenting a brew day. The goal is to follow the brew from mash-in to the final report without a separate Node-RED runtime or a custom installer.

**Status: requirements and design review.** No integration or HACS release is available yet. The [existing Node-RED project](https://github.com/stboee/bryggeassistent) remains separate.

**New chat:** Read the [handover and 12-step progress plan](OVERLEVERING.md) first. See the [current design work and remaining decisions](docs/D16.md), [first trial scope and interfaces](docs/D08a.md), [system check catalogue](docs/D17.md) and [field absence rules](docs/D17a.md). [Download the Norwegian HTML review](docs/plan-og-kontroller.html) and open it locally.

Start with the [Norwegian document map](docs/README.md), [product decisions](docs/D01.md) and [findings in the reference implementation](docs/funn.md). The [verification matrix](docs/D10.md) describes planned tests, not passing product tests. See [verification record](docs/D13.md) for reproducible design checks.

## Planned workflow

- **Prepare a recipe.** Create or edit a brew-day template in Excel or in a large-screen editor. Import existing schema 1.0 JSON templates. Keep phase and step identifiers separate from their execution order.
- **Run a brew day.** Follow phases, timed steps and timers on a phone, tablet or desktop. Confirm manual steps and record notes as you go.
- **Open a procedure.** View a versioned photo, PDF, video or external link for a recipe, phase or step. Keep photos taken during brewing with the actual session note. See the [media design](docs/D15.md).
- **Resume after a restart.** Recover the active session and its history. Elapsed time continues during downtime unless the session was paused. A restart must never count as a manual confirmation.
- **Review the brew.** Generate a report from the session history, independently of later changes to the template.

## Storage and maintenance design

A single private SQLite database holds immutable template revisions, session events, original media and downloadable HTML reports. Backups and full restores require verified inactivity. The [maintenance and recovery design](docs/D14.md) links to the [relational model](docs/D14b.md), [transaction rules](docs/D14d.md) and [field inventory](docs/D14e.md). The SQL file is for isolated design checks only.

## Design goals

The integration and its user interface will be distributed together through HACS. The planned stack is Python for the brewing engine and JavaScript or TypeScript for the interface. The initial interface and project documentation will be in Norwegian, with the interface prepared for translation.

Module contracts have a single machine-readable source for the code, tests and human-readable reference tables. The tables explain field meanings, units, allowed values and which modules produce and consume them.

## License

[MIT](LICENSE)
