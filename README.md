# Home Assistant Custom Integration: Monoprice 6-Zone Amplifier
[![hacs_badge](https://img.shields.io/badge/HACS-Custom-41BDF5.svg?style=for-the-badge)](https://github.com/hacs/integration)


 An Integration for the Monoprice 6-Zone Amplifier, with added sound mode, balance, treble & bass
 This is a modification of the <a href="https://www.home-assistant.io/integrations/monoprice/">existing Monoprice integration</a>.
 
 <b>Note:</b> if you your zones are slow to respond, make sure all entities in the zones you are not using are disabled in Home Assistant.

 ![alt text](https://github.com/thebradleysanders/Monoprice-6-Zone-Home-Controller/blob/main/Screenshots/control-ui.png?raw=true)

## How To:
### Marketplace (Home Assistant 2026.12 or newer)
* Open the Marketplace and add this custom repository as an Integration: https://github.com/ericthered926/Monoprice-6-Zone-Audio-Controller
* If release 1.2.4 of thebradleysanders/Monoprice-6-Zone-Audio-Controller is installed, uninstall it in the Marketplace first. Do not delete a `monoprice_custom` integration that is configured under Settings, it holds the existing entities and devices.
* Download Monoprice 6-Zone Home Audio Controller
* Restart Home Assistant
* Go to Settings->Integrations->Add->Monoprice 6-Zone Amplifier Custom
* Configure using your serial port & source names

### Manual
* Add the monoprice_custom folder to your /config/custom_components folder
* Restart Home Assistant
* Go to Settings->Integrations->Add->Monoprice 6-Zone Amplifier Custom
* Configure using your serial port & source names

<b>Note:</b> If the core integration is already configured, disable it before adding this custom one.


## Additional Features
These are features not included in the original Monoprice Integration.

 #### Zones
 * 10 - Used to control all zones on the master controller <b>- Entity Disabled, there are known issues, alpha feature.</b>
 * 20 - Used to control all zones on the slave 1 controller <b>- Entity Disabled, there are known issues, alpha feature.</b>
 * 30 - Used to control all zones on the slave 2 controller <b>- Entity Disabled, there are known issues, alpha feature.</b>

 #### Services
 * <i>monoprice_custom.snapshot</i> 
 * <i>monoprice_custom.restore</i>
 * monoprice_custom.set_balance
 * monoprice_custom.set_bass
 * monoprice_custom.set_treble

 #### Sound Modes
 The sound modes can be controlled via a select dropdown on the media_player card.
 The sound modes are:
 * Normal
 * High Bass
 * Medium Bass
 * Low Bass

  #### Sensors
  * Keypad (Connected/Disconnected)
  * Do Not Disturb (On/Off)
  * Public Anouncement (On/Off)
  
  #### Switches
  * Do Not Disturb

  #### Sliders (Numbers)
  * Balance
  * Bass
  * Treble

## Serial Port
To change the port without losing entities, use Settings->Integrations->Monoprice->3 Dots->Reconfigure. A path starting with `/dev/serial/by-id/` stays the same when USB devices are plugged in again.

## Development
The tests run the integration in Home Assistant with an emulated amplifier:
```
uv venv --python 3.14
uv pip install "homeassistant>=2026.12.0"
uv pip install -r tests/requirements.txt -c .venv/lib/python3.14/site-packages/homeassistant/package_constraints.txt
uv run --no-project pytest -n auto
```
`tools/probe.py` lists the status codes an amplifier answers. It only sends queries. Disable the integration while it runs.
