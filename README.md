# Brew Day Assistant

![Brew Day Assistant](custom_components/bryggedagsassistent/brand/icon.png)

[**v2026.12.16.1**](https://github.com/stboee/ha-brewday/releases/tag/v2026.12.16.1) · [Changelog](CHANGELOG.md) · [Verification on GitHub](https://github.com/stboee/ha-brewday/actions/workflows/verify.yml) · [Installation and rollback in Norwegian](docs/D11.md)

Brew Day Assistant brings the [original Norwegian dashboard](https://github.com/stboee/bryggeassistent/tree/6897c11cb46aab1ed59eacf024d7e4b4bf00764e) into Home Assistant. In v2026.12.16.1 its five Lovelace views cover the brew day, phases, individual steps, timers and diagnostics. The integration supplies its own entities, recipe editor, timers, JSON session log and HTML reports. It runs locally without a separate Node-RED installation.

## Template editor on the development branch

The unreleased [dashboard](custom_components/bryggedagsassistent/dashboard.yaml) has three views. **Templateeditor** brings phases, steps and timers together. **Bryggedag** and **Teknisk** keep their layout. Save or discard edits before starting a brew. The browser keeps the draft for the current tab. Save to Home Assistant before closing it.

Active steps set each phase's duration. Review the calculated times and use **Lagre som** to try a copy. The included IPL template changes from 9 h 20 min to 9 h 45 min on first save. Opening an existing file leaves it unchanged. The development build moves the Lovelace directory to `.storage/brewday/lovelace/` between brews. Read the [upgrade and rollback notes](docs/D11.md) before testing.

## Installation and updates for v2026.12.16.1

This regular release is for controlled trials with test data. Keep your existing brewing system available. Between brews, back up your configuration including hidden storage. For Home Assistant Container 2026.12.2, add `https://github.com/stboee/ha-brewday` as a custom integration repository in Marketplace or HACS. Select **2026.12.16.1** and restart Home Assistant. The integration asset is `bryggedagsassistent.zip`.

For a new installation, add **Brew Day Assistant** under Devices & services. If upgrading, keep your existing entry. The domain remains `bryggedagsassistent`. Sign in as an administrator and open **Bryggedag** or **Brew Day** in the sidebar. The dashboard is in Norwegian. Save template changes before starting a brew.

An open P1 brew keeps its original panel until you finish it and reload the integration. New Lovelace sessions use a separate directory under `.storage/bryggedagsassistent/lovelace/`. P1 and Node-RED history stay in their original stores. Users with access to entity states can read comments and time-limited report links. See the [verification record](docs/D13.md) for the tested scenarios and remaining checks.

## Project documentation

**New chat:** Read the [handover and 12-step progress plan](OVERLEVERING.md) first. See the [current design work and remaining decisions](docs/D16.md), [first trial scope and interfaces](docs/D08a.md), [system check catalogue](docs/D17.md) and [field absence rules](docs/D17a.md). [Download the Norwegian HTML review](docs/plan-og-kontroller.html) and open it locally.

Start with the [Norwegian document map](docs/README.md), [product decisions](docs/D01.md) and [findings in the reference implementation](docs/funn.md). The [verification matrix](docs/D10.md) distinguishes evidence from planned product acceptance tests. See [verification record](docs/D13.md) to reproduce the isolated trial and design checks.

## Earlier design proposals

The previous [SQLite and media design](docs/D14.md) and [media workflows](docs/D15.md) are retained for reference. The priority is to reproduce the original dashboard and behavior. See the [current decisions](docs/D01.md).

## License

[MIT](LICENSE)
