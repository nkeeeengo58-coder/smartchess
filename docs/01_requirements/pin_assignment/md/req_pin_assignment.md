# Pin Assignment Requirements

## 1. Scope
This document defines the pin assignment requirements for the i-Checker / SmartChecker system.
These requirements are derived from the official software requirements specification and
represent the **single source of truth for WHAT the system shall satisfy** regarding
pin assignment and bus usage.

This document does not define implementation details such as GPIO numbers,
software libraries, or configuration parameters.

---

## 2. References
- Draft_251211_VGI-A25XX-XX_Rev0_i-Checker_Software要求仕様書.pdf
- SmartChecker Constitution (`docs/constitution.md`)
- D2 Connection Diagram (`docs/02_design/architecture/d2_connection_diagram.md`)

---

## 3. Definitions
| Term | Description |
|---|---|
| INV | YASKAWA Inverter |
| HIL | Hardware-In-the-Loop |
| SoT | Single Source of Truth |
| REQ | Requirement identifier |
| FCT | Factory / Final Check Test |

---

## 4. Requirements

### 4.1 Power / Ground

#### REQ-PIN-PWR-001
**Statement**  
The system shall provide the required power rails to all connected boards.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-01

**Rationale**  
To ensure stable operation of all subsystems.

**Verification**  
Verified by system inspection and power measurement during system test.

---

#### REQ-PIN-GND-001
**Statement**  
All subsystems shall share a common ground reference.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-01

**Rationale**  
To prevent communication errors and unstable analog measurements.

**Verification**  
Verified by continuity check and system test.

---

### 4.2 SPI0 (LUNA Analog Output)

#### REQ-PIN-SPI0-001
**Statement**  
SPI0 shall be dedicated exclusively to analog output for the LUNA board.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-01

**Rationale**  
To avoid bus contention and guarantee deterministic timing.

**Verification**  
Verified by system test using oscilloscope measurement.

---

#### REQ-PIN-SPI0-002
**Statement**  
SPI0 shall support deterministic update timing suitable for analog signal generation.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-ELE-01

**Rationale**  
Stable timing is required for accurate analog waveform reproduction.

**Verification**  
Verified by measuring update intervals during system test.

---

---

### 4.3 SPI1 (GAIA MFAI / MFAO)

#### REQ-PIN-SPI1-001
**Statement**  
SPI1 shall be used for GAIA board MFAI and MFAO signals.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-01

**Rationale**  
To separate GAIA analog I/O traffic from other buses.

**Verification**  
Verified by functional system test.

---

#### REQ-PIN-SPI1-002
**Statement**  
SPI1 shall provide independent chip select signals for DAC and ADC devices.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-02

**Rationale**  
Independent chip select signals are required for correct device operation.

**Verification**  
Verified by logic analyzer during system test.

---

---

### 4.4 I2C0 (PWM / Digital Output)

#### REQ-PIN-I2C0-001
**Statement**  
I2C0 shall be used to control PWM and digital output signals via I/O expanders.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-01

**Rationale**  
To consolidate PWM and digital output control on a single bus.

**Verification**  
Verified by functional output test.

---

#### REQ-PIN-I2C0-002
**Statement**  
I2C0-connected I/O expanders shall provide interrupt signaling for output state changes.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-02

**Rationale**  
Interrupt-driven design reduces latency and CPU load.

**Verification**  
Verified by interrupt detection during system test.

---

---

### 4.5 I2C1 (Digital Input)

#### REQ-PIN-I2C1-001
**Statement**  
I2C1 shall be used to acquire digital input signals from connected boards.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-01

**Rationale**  
To isolate digital input traffic from output control.

**Verification**  
Verified by input state change test.

---

#### REQ-PIN-I2C1-002
**Statement**  
I2C1-connected I/O expanders shall provide interrupt signaling for input events.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-02

**Rationale**  
Interrupt-based input handling ensures timely event detection.

**Verification**  
Verified by interrupt-triggered input test.

---

---

### 4.6 UART (RS-485 Communication)

#### REQ-PIN-UART-001
**Statement**  
UART0 shall be used for RS-485 communication with the INV.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-01

**Rationale**  
RS-485 communication is required for MEMOBUS/Modbus interaction.

**Verification**  
Verified by loopback and communication system test.

---

#### REQ-PIN-UART-002
**Statement**  
The system shall support the maximum communication speed defined by the specification.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-ELE-01

**Rationale**  
To ensure compatibility with all supported INV configurations.

**Verification**  
Verified by high-speed communication test.

---

---

### 4.7 Control GPIO

#### REQ-PIN-GPIO-001
**Statement**  
A dedicated control signal shall be provided for system power enable control.

**Derived from**  
- Software要求仕様書 §TODO
- Constitution: C-HW-01

**Rationale**  
Controlled power cycling is required for reliable testing.

**Verification**  
Verified by power on/off system test.

---

## 5. Notes
- This document intentionally avoids defining physical pin numbers.
- All implementation details shall be defined in design documents and HAL specifications.
- Changes to these requirements shall follow the change management rules defined in the Constitution.
