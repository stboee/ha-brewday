# HA Brewday · Bryggedagsassistent

HA Brewday is a planned Home Assistant integration for planning, running and documenting a brew day. The goal is to follow the brew from mash-in to the final report without a separate Node-RED runtime or a custom installer.

**Status: project setup.** There is no installable integration or HACS release yet. For the existing Node-RED solution, see [stboee/bryggeassistent](https://github.com/stboee/bryggeassistent). That project remains separate.

## Planned workflow

- **Prepare a recipe.** Create or edit a brew-day template in Excel or in a large-screen editor. Import existing schema 1.0 JSON templates. Keep phase and step identifiers separate from their execution order.
- **Run a brew day.** Follow phases, timed steps and timers on a phone, tablet or desktop. Confirm manual steps and record notes as you go.
- **Resume after a restart.** Recover the active session and its history. Elapsed time continues during downtime unless the session was paused. A restart must never count as a manual confirmation.
- **Review the brew.** Generate a report from the session history, independently of later changes to the template.

## Design goals

The integration and its user interface will be distributed together through HACS. The planned stack is Python for the brewing engine and JavaScript or TypeScript for the interface. The initial interface and project documentation will be in Norwegian, with the interface prepared for translation.

Module contracts will have a single machine-readable source for the code, tests and human-readable reference tables. The tables will explain field meanings, units, allowed values and which modules produce and consume them.

## License

[MIT](LICENSE)
