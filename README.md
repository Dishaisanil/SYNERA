# SYNERA | AI-Powered Human Digital Twin

### Understand Your Body. Monitor Your Health. Take Control.

SYNERA is an AI-powered health monitoring and wellness platform that combines human digital twin visualization, intelligent health insights, lifestyle tracking, and IoT-based sensor monitoring into a unified system.

The platform aims to make health information more understandable and accessible by connecting physical health measurements with interactive digital visualization and AI-assisted wellness guidance.

---

## Overview

SYNERA brings together software intelligence and hardware-based health monitoring to create an interactive health ecosystem.

Through a 3D human body model, users can explore different body systems, understand health-related insights, monitor vital parameters, and track lifestyle activities.

The project also integrates an ESP32-based monitoring system to collect sensor readings and display health parameters through an OLED display and browser dashboard.

## Key Features

### 1. Interactive 3D Human Body
- Interactive 3D human body visualization.
- Explore different body systems.
- View health-related information through the digital body interface.

### 2. AI-Powered Health Assistant
- AI-assisted health-related explanations.
- Personalized wellness insights based on available user information.
- Conversational interaction through voice recognition.

### 3. Health Monitoring Dashboard
- Heart rate monitoring.
- Blood oxygen saturation (SpO₂) monitoring.
- Movement and activity measurements.
- Visual representation of available health readings.

### 4. Lifestyle Tracking
- Sleep tracking.
- Water intake tracking.
- Physical activity and workout information.
- Stress and lifestyle inputs.

### 5. Menstrual Cycle Tracker
- Period cycle tracking.
- Menstrual health information.
- Cycle-related wellness insights.

### 6. IoT-Based Hardware Monitoring
- ESP32 microcontroller integration.
- MAX30100 pulse oximeter sensor for heart rate and SpO₂ readings.
- ADXL345 accelerometer for movement measurements.
- OLED display for local monitoring.
- Browser-based dashboard for viewing sensor readings.

### 7. Health Alerts and Recommendations
- Identify unusual readings based on configured thresholds.
- Display health monitoring status.
- Provide general wellness guidance.

---

## Technology Stack

| Layer | Technologies |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| 3D Visualization | Three.js |
| Backend | Python, FastAPI |
| AI Integration | Google Gemini API |
| Voice Recognition | Speech Recognition |
| Database / Storage | Project-specific local storage |
| Hardware | ESP32 |
| Heart Rate & SpO₂ | MAX30100 |
| Movement Detection | ADXL345 |
| Display | SH1106 OLED |
| Communication | I2C, Wi-Fi, HTTP |
| Development Tools | VS Code, Arduino IDE |

---

## System Architecture

SYNERA consists of three major components:

**1. Frontend Layer**
- Interactive user interface.
- 3D human body visualization.
- Health monitoring dashboard.
- Lifestyle and period tracking.
- AI assistant interface.

**2. Backend Layer**
- Python-based application logic.
- Health data processing.
- AI integration.
- Communication between frontend and backend.

**3. Hardware Layer**
- ESP32 as the main microcontroller.
- MAX30100 for pulse and oxygen saturation measurements.
- ADXL345 for movement and acceleration measurements.
- OLED for displaying sensor information.
- Wi-Fi-based browser dashboard.

---

## Hardware Components

| Component | Purpose |
|---|---|
| ESP32 | Main microcontroller |
| MAX30100 | Heart rate and SpO₂ monitoring |
| ADXL345 | Motion and acceleration detection |
| SH1106 OLED | Display sensor readings |
| Connecting wires | Hardware connections |
| Power supply | Powering the monitoring circuit |

---

## Project Structure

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
├── data/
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

Install Python dependencies required by the backend.

```bash
pip install fastapi uvicorn
```

Install any additional dependencies imported by the backend source files.

Start the backend using:

```bash
uvicorn backend.main:app --reload
```

### 3. Frontend Setup

Open the project in VS Code.

Start a local development server:

```bash
python -m http.server 5500 --directory web
```

Open:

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
10. Open the displayed IP address in a browser connected to the same Wi-Fi network.

---

## Future Enhancements

- Advanced real-time health monitoring.
- Improved AI-driven health recommendations.
- Integration with additional wearable devices.
- Enhanced human digital twin visualization.
- Improved health alert mechanisms.
- Secure cloud-based health data management.

---

## Security and Privacy

- API credentials and Wi-Fi passwords must be stored locally.
- Sensitive configuration files must not be committed to GitHub.
- Personal health information should be handled securely.

---

## Important Disclaimer

SYNERA is an educational and technology demonstration project. Sensor readings, simulated measurements, AI-generated explanations, and wellness scores are not a substitute for professional medical advice, diagnosis, or treatment.

The platform is not intended for emergency medical use.

---

## Project Information

**Project Name:** SYNERA  
**Category:** Artificial Intelligence | Healthcare Technology | Internet of Things  
**Hardware Platform:** ESP32  
**Repository:** https://github.com/Dishaisanil/SYNERA

**Built with the vision of bringing AI, IoT, and human digital twin technology together for smarter health monitoring.**