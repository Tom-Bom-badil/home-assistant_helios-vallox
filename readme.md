# Helios Pro / Vallox Digit + SE ventilation control<br/><sup><sub>(for models with  built-in RS485 and Modbus-like Protocol)</sub></sup>


[![Home Assistant](https://img.shields.io/badge/Home%20Assistant-%2341BDF5.svg)](https://www.home-assistant.io)
[![Custom integration](https://img.shields.io/badge/Custom%20Integration-%2341BDF5.svg)](https://www.home-assistant.io/getting-started/concepts-terminology)
[![HACS Listing](https://img.shields.io/badge/HACS%20Listing-default-green.svg)](https://github.com/hacs)
[![Maintenance](https://img.shields.io/badge/Maintained%3F-yes-green.svg)](https://GitHub.com/Tom-Bom-badil/home-assistant_helios-vallox/graphs/commit-activity)
[![HA Analytics](https://img.shields.io/badge/dynamic/json?url=https://analytics.home-assistant.io/custom_integrations.json&query=$.helios_vallox_ventilation.total&label=HA%20Analytics&suffix=%20active%20installations%20%2A&color=green)](https://analytics.home-assistant.io/)

<sup><sub>* It is estimated that less than ¼ of all HA users have opted in to HA Analytics to share their usage data, so the actual number of installations is likely way higher.</sub></sup>

---

## Overview

👉 This is the Home-Assistant adaptation of my _SmartHomeNG Helios Plugin_,
which has been running since 2014 on my previous home automation system. That
plugin used to be the first community-made software for these ventilation models.
Over the years, it became the basis for many other system adaptations. As I
migrated to HA, I reworked the plugin to be a HA custom integration:

<a href="https://raw.githubusercontent.com/wiki/Tom-Bom-badil/home-assistant_helios-vallox/images/dashboard.png">
  <img width=70% alt="img1" src="https://raw.githubusercontent.com/wiki/Tom-Bom-badil/home-assistant_helios-vallox/images/dashboard.png" />
</a>

👉 **Main features of the integration are:**

- 🔥 _New_ 🔥 Support for ventilation units with AC motors.
- 🔥 _New_ 🔥 Support for ventilation units with alternative register sets.

- ~70 pre-defined entities for common ventilation registers and derived values.
- Auto-detection of rH and CO2 sensors.
- Support of multiple ventilation units in the same setup.
- Full `serialx` local and remote serial support (e.g. for ESPHome).
- Write access to any writable register with plausibility and validity checks.
- A callable register write service for your automations and helpers.
- Derived calculations from raw values (airflow, efficiency, temperature balance,
  electrical power consumption).
- DIN-based calculation of the required 'design' airflow (individually to your house).
- Extra fan entity for integration in Apple Home, Google Home, Alexa, HA Assist etc.
- Ready-to-use, multi-language example dashboard, available for copy/paste in the Wiki.
- Mobile-friendly software remote control, replacing your hardware remote.
- Looking for an easy ESP-based plug&play solution without soldering?
  Check [this guide](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/esp-plug-and-play-solution)!

The software-based remote control is especially useful when your wall-mounted 
device became unreadable, e.g. due to a display or the remote itself is broken
or no longer available.<br/>You can now simply use your Smartphone to control
the ventilation - including a new, much simplified 'software boost mode':

<a href="https://raw.githubusercontent.com/wiki/Tom-Bom-badil/home-assistant_helios-vallox/images/mobile-dashboard.png">
  <img width=70% alt="img1" src="https://raw.githubusercontent.com/wiki/Tom-Bom-badil/home-assistant_helios-vallox/images/mobile-dashboard.png" />
</a>

The integration has been tested with various RS485 LAN/Wi-Fi adapters. For most
of them, no soldering, no additional voltage nor step-down boards are required.
Simply use the screw / plug-in terminals of the tested adapters (see 
[here](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/Appendix-1-%E2%80%90-Tested-adaptors)).
Some adapters do not even require external power, they are just running on bus power.

## 📝 Compatible ventilation devices

If your ventilation system has this remote control, it is almost certainly compatible:<br/>

![image](https://github.com/user-attachments/assets/9e7d9699-751b-4856-8c68-797182ef8303)

👉 Over the years, users have reported the successful installation for:<br/>
_`Helios EC/ET 200/300/500 Pro`, `Vallox Digit SE`, `Vallox 130 D`,<br/>
`Vallox 080/090/096/110/121/145/150 SE`, `ValloPlus 350/500/510/910 SE`._<br/>
_(the 130D requires changing a few register numbers due to different addresses;
see [old wiki](https://github.com/Tom-Bom-badil/SmartHomeNG-Helios/wiki))._

👉 According to docs I came across, the following models should also work:<br/>
_`Vallox 150/270 SE`, `Vallox Digit SE2` (likely there are other models, too)<br/>
(Please report back if you got it working on a non-listed model, thanks in advance!)_

## ⚙️ Compatible / tested ser2net adapters

A list of tested RS485-to-LAN/WiFi adapters can be found
[here](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/Appendix-1-%E2%80%90-Tested-adaptors)
on the Wiki.

ESP users can check out
[this Wiki page](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/esp-plug-and-play-solution)
that contains a detailed step-by-step guide on how to plug&play a ser2WiFi ESP
(the page also contains an extended ESPHome YAML configuration for advanced users).

## ⚙️ Installation

Installation can be done either through HACS (recommended) or manually.<br/>
Please check [this Wiki page](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki/Installation-and-setup)
for installation and configuration.

## 📝 Notes and feedback

👉 Lots of in-depth insights into how everything works, including descriptions
of RS485 fundamentals and the protocol in use, installation instructions, RS485
adapter configuration and tests, and a brief project history are available
[on the Wiki](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/wiki).
<br/><br/>
The Wiki also contains a 'Tinkerers corner' section with useful hardware and repair information.

**Contributions welcome!**

💬 Start a [discussion](https://github.com/Tom-Bom-badil/home-assistant_helios-vallox/discussions)
if you run into issues.<br/>
✅ If it works for you, please let us know - it's great to hear success stories.<br/>
📬 Pull requests, improvements and general feedback are always appreciated!

<br/><br/>

<p align="center">
  <strong>
    <b>♥️ Thank you for using this integration, and for your feedback! ♥️</b><br/>
  </strong>
  <sub>(If you like the integration, make sure to leave a ⭐, so others know it's useful.)</sub>
</p>
