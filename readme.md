# Helios Pro / Vallox Digit + SE ventilation control<br/><sup><sub>(for models with  built-in RS485 and Modbus-like Protocol)</sub></sup>


[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-%2341BDF5.svg)](https://www.home-assistant.io)
[![Custom integration](https://img.shields.io/badge/Custom%20Integration-%2341BDF5.svg)](https://www.home-assistant.io/getting-started/concepts-terminology)
[![HACS Listing](https://img.shields.io/badge/HACS%20Listing-default-green.svg)](https://github.com/hacs)
[![Maintenance](https://img.shields.io/badge/Maintained%3F-yes-green.svg)](https://GitHub.com/Tom-Bom-badil/home-assistant_helios-vallox/graphs/commit-activity)
[![HA Analytics](https://img.shields.io/badge/dynamic/json?url=https://analytics.home-assistant.io/custom_integrations.json&query=$.helios_vallox_ventilation.total&label=HA%20Analytics&suffix=%20installations%20%2A&color=green)](https://analytics.home-assistant.io/)

<sup><sub>* It is estimated that less than ¼ of all HA users have opted in to HA Analytics to share their usage data, so the actual number of installations is likely way higher.</sub></sup>

---

## Overview

👉 This is the Home-Assistant adaptation of my _SmartHomeNG Helios Plugin_, which<br/>
has been running 24/7 since 2014 on my previous home automation system. That plugin<br/>
used to be the first community-made software for these ventilation models. Over the<br/>
years, it became the basis for many other system adaptations.<br/>
<br/>
As I migrated to HA a while ago, I reworked the plugin to be a HA custom integration:

<a href="https://raw.githubusercontent.com/wiki/Tom-Bom-badil/home-assistant_helios-vallox/images/dashboard.png">
  <img width=70% alt="img1" src="https://raw.githubusercontent.com/wiki/Tom-Bom-badil/home-assistant_helios-vallox/images/dashboard.png" />
</a>

👉 Main features of the integration are:

- 🔥 New 🔥 Full `serialx` local and remote serial interface support
- 🔥 New 🔥 Looking for an ESP-based plug&play solution? Check [this guide](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/esp-plug-and-play-solution)!
- ~70 predefined entities for common ventilation registers and derived values
- auto-detection of rH and CO2 sensors (if installed)
- support of multiple ventilation units
- write access to any writable register with plausibility and validity checks
- a callable register write service for your automations and helpers
- extensive derived calculations (airflow, power, efficiency, temperature balance)
- DIN-based calculation of the required 'design' airflow (individual to your house)
- extra fan entity for integration in Apple Home, Google Home, Alexa, HA Assist etc
- ready-to-use example dashboard, available for copy/paste in the Wiki
- mobile-friendly, multi-language software remote replacing your hardware remote

The software-based remote control is especially useful when your wall-mounted device<br/>became unreadable, or the remote itself is broken or no longer available.<br/>You can simply use your Smartphone to control the ventilation - including a new, much<br/>simplified 'software boost mode':

<a href="https://raw.githubusercontent.com/wiki/Tom-Bom-badil/home-assistant_helios-vallox/images/mobile-dashboard.png">
  <img width=70% alt="img1" src="https://raw.githubusercontent.com/wiki/Tom-Bom-badil/home-assistant_helios-vallox/images/mobile-dashboard.png" />
</a>

The integration has been tested with various RS485 LAN/Wi-Fi adapters.<br/>
For most of them, no soldering, no additional voltage or step-down boards are required.<br/>
Simply use the screw / plug-in terminals of the tested adapters (see [here](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/Appendix-1-%E2%80%90-Tested-adaptors)).<br/>
Some adapters do not even require external power, they are just running on bus power.

## 📝 Compatible ventilation devices

If your ventilation system has this remote control, it is almost certainly compatible:<br/>

![image](https://github.com/user-attachments/assets/9e7d9699-751b-4856-8c68-797182ef8303)

👉 Over the years, users have reported the successful installation for:<br/>
_`Helios EC 200/300/500 Pro`, `Vallox Digit SE`, `Vallox 130 D`,<br/>
`Vallox 080/090/096/110/121/145/150 SE`, `ValloPlus 350/500/510/910 SE`._<br/>
_(the 130D requires changing a few register numbers due to different addresses; see [old wiki](https://github.com/Tom-Bom-badil/SmartHomeNG-Helios/wiki))._

👉 According to docs I came across, the following models should also work:<br/>
_`Vallox 150/270 SE`, `Vallox Digit SE2` (likely there are more models)<br/>
(Please report back if you got it working on one of these models, thanks in advance!)_

👉 Airflow and electrical power are **estimates** from the per-speed tables entered in<br/>
the device parameters, not measurements (real airflow depends on duct pressure).<br/>
Select the **fan motor type** there: for **DC** fans the estimates are scaled by the<br/>
input/output fan voltage settings, for **AC** fans (e.g. `Vallox Digit SE`) these<br/>
settings have no effect, so they are ignored and their entities are hidden.<br/>
Existing installations keep the DC calculation until AC is selected in the options.

👉 The `Vallox Digit SE` preset uses the power per speed from the Vallox operating and<br/>
maintenance manual (14.8.2008, p. 4: 40/60/90/125/160/200/235/305 W). The technical<br/>
manual (11.4.2008, p. 3) lists a different series (35/55/80/110/145/180/210/310 W).<br/>
The preset airflow is read from the technical manual's fan curves and depends on duct<br/>
pressure. Adjust both tables to your installation if you have better reference values.

## ⚙️ Compatible / tested ser2net adapters

A list of tested RS485-to-LAN/WiFi adapters can be found [here](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/Appendix-1-%E2%80%90-Tested-adaptors) on the Wiki.

In addition, [this Wiki page](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/esp-plug-and-play-solution) contains a detailed step-by-step guide on how to utilize an ESP as ser2WiFi adapter, including a ready-made ESPHome YAML configuration.

## ⚙️ Installation

Installation can be done either through HACS (recommended) or manually.<br/>
Please check [this Wiki page](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/Installation-and-setup) for installation and configuration.

## 📝 Notes and feedback

👉 Lots of in-depth insights into how everything works, including descriptions of RS485<br/>
fundamentals and the protocol in use, installation instructions, RS485 adapter configuration<br/>
and tests, and a brief project history are available [on the Wiki](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki).<br/>
<br/>
The Wiki also contains a 'Tinkerers corner' section with useful hardware and repair information.

**Contributions welcome!**

💬 Start a [discussion](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/discussions) if you run into issues.<br/>
✅ If it works for you, please let us know - it's great to hear success stories.<br/>
📬 Pull requests, improvements and feedback in general are always appreciated!

_Thank you for using this integration, and for your feedback! 😊_

---

<sub>* Active installations: Analytics numbers are based on HA Analytics opt-in users,<br/>
estimated to represent less than ¼ of all active HA installations. Click the badge for more info.</sub>
