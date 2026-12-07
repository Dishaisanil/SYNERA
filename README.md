# SYNERA – AI-Powered Human Digital Twin

### Understand Your Body. Monitor Your Health. Take Control.

SYNERA is an AI-powered health monitoring and wellness platform that combines Artificial Intelligence, Internet of Things (IoT), interactive 3D visualization, and personalized wellness tracking.

The platform aims to make health information more accessible through an interactive digital representation of the human body, sensor-based health monitoring, and AI-assisted wellness insights.

---

## Project Overview

SYNERA integrates software and hardware components into a unified health monitoring ecosystem.

Users can explore a 3D human body model, monitor available health parameters, track lifestyle activities, interact with an AI-powered assistant, and access menstrual cycle tracking.

The hardware component uses an ESP32 microcontroller connected to health-monitoring sensors to collect readings and display them through an OLED display and browser-based dashboard.

## Key Features

### 1. Interactive 3D Human Body
- Interactive 3D human body visualization.
- Explore different body systems.
- Understand health-related information through a digital representation of the body.

### 2. AI-Powered Health Assistant
- AI-assisted health explanations.
- Wellness recommendations based on available information.
- Voice-based interaction.
- Conversational health assistance.

### 3. Health Monitoring Dashboard
- Heart rate monitoring.
- Blood oxygen saturation (SpO₂) monitoring.
- Movement and acceleration measurements.
- Visual presentation of available health readings.

### 4. Lifestyle Tracking
- Sleep tracking.
- Water intake monitoring.
- Workout and physical activity tracking.
- Stress and lifestyle information.

### 5. Menstrual Cycle Tracker
- Period cycle tracking.
- Menstrual health information.
- Cycle-related wellness insights.

### 6. IoT-Based Hardware Monitoring
- ESP32-based monitoring system.
- MAX30100 pulse oximeter for heart rate and SpO₂ measurements.
- ADXL345 accelerometer for movement detection.
- SH1106 OLED display for sensor readings.
- Wi-Fi-based browser dashboard.

### 7. Health Alerts and Recommendations
- Identification of unusual readings using configured thresholds.
- Health monitoring status display.
- General wellness recommendations.

---

## System Architecture

SYNERA consists of three major layers.

**Frontend Layer**
- HTML5
- CSS3
- JavaScript
- Three.js for 3D visualization
- Interactive health dashboard

**Backend Layer**
- Python
- FastAPI
- AI integration
- Health data processing

**Hardware Layer**
- ESP32 microcontroller
- MAX30100 sensor
- ADXL345 accelerometer
- SH1106 OLED display
- Wi-Fi communication

---

## Technology Stack

| Component | Technology |
|---|---|
| Frontend | HTML, CSS, JavaScript |
| 3D Visualization | Three.js |
| Backend | Python, FastAPI |
| AI Integration | Google Gemini API |
| Voice Recognition | Speech Recognition |
| Microcontroller | ESP32 |
| Heart Rate & SpO₂ | MAX30100 |
| Accelerometer | ADXL345 |
| OLED Display | SH1106 |
| Communication | I2C, Wi-Fi, HTTP |
| Hardware Development | Arduino IDE |
| Code Editor | Visual Studio Code |
| Circuit Simulation | Velxio |

---

## Hardware Components

| Component | Purpose |
|---|---|
| ESP32 | Main microcontroller |
| MAX30100 | Heart rate and SpO₂ monitoring |
| ADXL345 | Movement and acceleration detection |
| SH1106 OLED | Display sensor readings |
| Connecting wires | Hardware connections |
| Power supply | Powering the circuit |

---

## Repository Structure

```text
SYNERA/
│
├── backend/
│   ├── main.py
│   ├── engine.py
│   ├── fake_watch.py
│   └── health_profile.py
│
├── web/
│   ├── index.html
│   ├── app.js
│   ├── humanModel.js
│   ├── personalDashboard.js
│   ├── style.css
│   └── reference-theme.css
│
├── hardware/
│   ├── Synera.ino
│   └── libraries.txt
│
├── simulater/
│   └── Velxio simulator resources
│
├── .gitignore
└── README.md
```

---

## Getting Started

### 1. Clone the Repository

```bash
git clone https://github.com/Dishaisanil/SYNERA.git
cd SYNERA
```

### 2. Backend Setup

Install the required Python dependencies according to the backend imports.

```bash
pip install fastapi uvicorn
```

Start the backend:

```bash
uvicorn backend.main:app --reload
```

### 3. Frontend Setup

Run a local development server:

```bash
python -m http.server 5500 --directory web
```

Open the application:

```text
http://localhost:5500
```

### 4. Hardware Setup

1. Install Arduino IDE.
2. Install the ESP32 board package.
3. Install the libraries listed in `hardware/libraries.txt`.
4. Connect the MAX30100, ADXL345, and SH1106 OLED to the ESP32 using the appropriate I2C connections.
5. Open `hardware/Synera.ino`.
6. Configure your local Wi-Fi credentials.
7. Select the appropriate ESP32 board and COM port.
8. Upload the code to the ESP32.
9. Open the Serial Monitor to obtain the ESP32 IP address.
10. Access the browser dashboard using that IP address on the same Wi-Fi network.

---

## Future Enhancements

- Advanced real-time health monitoring.
- Improved AI-driven wellness recommendations.
- Integration with additional wearable devices.
- Enhanced 3D human body visualization.
- More advanced health alerts.
- Secure cloud-based health data management.

---

## Security and Privacy

- API keys must be stored in local environment files.
- Wi-Fi credentials must not be published.
- Sensitive encryption keys and personal health data must remain private.
- Never commit `.env` or other confidential configuration files to GitHub.

---

## Important Disclaimer

SYNERA is an educational and technology demonstration project. Sensor readings, simulated measurements, AI-generated explanations, and wellness scores are not clinically validated and must not be used as a substitute for professional medical advice, diagnosis, or treatment.

The platform is not intended for emergency medical use.

---

## Project Information

**Project Name:** SYNERA

**Category:** Artificial Intelligence | Healthcare Technology | Internet of Things

**Hardware Platform:** ESP32

**Repository:** https://github.com/Dishaisanil/SYNERA

**Vision:** Bringing Artificial Intelligence, IoT, and Human Digital Twin technology together to create a smarter and more accessible health monitoring experience.

---

*Built with innovation, technology, and a vision for smarter healthcare.*