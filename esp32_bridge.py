"""ESP32 wireless classroom-feedback bridge.

Status: NOT CONNECTED.

The Smart Classroom Feedback system currently runs in **Web Simulation Mode**.
Students press the Green / Yellow / Red buttons inside the Streamlit interface
and the answer is written straight to the SQLite database. No ESP32 board, no
serial port, no Wi-Fi socket and no MQTT broker is read or written by this
project.

This module exists so the rest of the application has one honest place to ask
"is the hardware there?". ``get_esp32_status()`` therefore always reports
``connected: False`` until real hardware support is implemented.
"""

#: Human readable name of the mode the project is running in today.
WEB_SIMULATION_MODE = "Web Simulation Mode"

#: The device the project is designed for, but which is not wired up yet.
PLANNED_DEVICE = "ESP32 DevKit (Wi-Fi, 3 push buttons: GREEN / YELLOW / RED)"


def get_esp32_status():
    """Report the current state of the ESP32 hardware bridge.

    Returns
    -------
    dict
        ``connected``      always ``False`` - no hardware is attached,
        ``simulated``      always ``True`` - feedback comes from the web UI,
        ``mode``           the mode string shown in the interface,
        ``device``         the planned board (``None`` in simulation),
        ``transport``      how data travels today,
        ``message``        a plain-language explanation for the user,
        ``planned_steps``  what still has to be built for real hardware.
    """
    return {
        "connected": False,
        "simulated": True,
        "mode": WEB_SIMULATION_MODE,
        "device": None,
        "planned_device": PLANNED_DEVICE,
        "transport": "Streamlit form -> SQLite (no wireless link)",
        "message": (
            "ESP32 hardware is not connected. Classroom feedback is running in "
            "%s: the three-colour response is entered in the web interface and "
            "saved directly to the SQLite database. No wireless device is being "
            "read or written." % WEB_SIMULATION_MODE
        ),
        "planned_steps": [
            "Flash the ESP32 firmware that reads the three feedback buttons",
            "Publish each press over Wi-Fi (MQTT or HTTP) to the application",
            "Add an ingest endpoint that calls save_class_feedback() with the real reading",
            "Set 'source' to 'esp32' so hardware and web feedback stay distinguishable",
            "Flip 'connected' to True only once a real board is sending data",
        ],
    }
