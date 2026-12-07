# SYNERA – AI-Powered Human Digital Twin

**Understand your body. Track your wellness. Make informed decisions.**

SYNERA is an AI-powered health monitoring and wellness platform designed to provide users with insights into their body's systems through lifestyle inputs, simulated health vitals, and AI-assisted explanations.

The platform uses a 3D human body visualization to help users explore different body systems and understand how daily habits may influence overall wellness.

## Key Features

- **3D Human Body Visualization:** Interactive 3D human model with selectable body systems.
- **Body System Insights:** Explore the heart, lungs, brain, spine, muscles, and digestive system.
- **Health Score Analysis:** Lifestyle-based scores and explanations for different body systems.
- **Daily Lifestyle Tracking:** Record sleep, water intake, sitting hours, stress, workout activity, and protein intake.
- **Live Vitals Dashboard:** Displays heart rate, SpO₂, and step count from the backend.
- **AI Health Assistant:** Ask questions and receive AI-generated wellness explanations based on the available data.
- **Nearby Doctor Finder:** Find nearby healthcare providers using location services and OpenStreetMap data.
- **Simulated Smartwatch Integration:** Generates sample health readings for demonstration.

## Technology Stack

| Component | Technologies |
|---|---|
| Frontend | HTML5, CSS3, JavaScript |
| 3D Visualization | Three.js |
| Backend | Python, FastAPI |
| AI Integration | Google Gemini API |
| API Communication | REST API |
| Doctor Discovery | OpenStreetMap Overpass API |
| Vitals Simulation | Python |

## Project Structure

```text
SYNERA/
│
├── backend/
│   ├── main.py
│   ├── engine.py
│   └── fake_watch.py
│
├── web/
│   ├── index.html
│   ├── app.js
│   ├── style.css
│   └── reference-theme.css
│
├── .env                 # Local environment variables (not uploaded)
├── .gitignore
└── README.md
```

## Getting Started

### 1. Clone the repository

```bash
git clone https://github.com/Dishaisanil/SYNERA.git
cd SYNERA
```

### 2. Install Python dependencies

```bash
pip install fastapi uvicorn requests python-dotenv google-genai
```

### 3. Configure environment variables

Create a `.env` file in the project root:

```env
GEMINI_KEY=your_google_gemini_api_key
GEMINI_MODEL=gemini-2.5-flash
```

Never upload your actual API key or `.env` file to GitHub.

### 4. Start the backend

From the project root, run:

```bash
uvicorn backend.main:app --reload
```

Backend address:

`http://localhost:8000`

API documentation:

`http://localhost:8000/docs`

### 5. Start the frontend

Open another terminal and run:

```bash
python -m http.server 5500 --directory web
```

Open your browser:

`http://localhost:5500`

### 6. Run the simulated smartwatch (optional)

Open another terminal:

```bash
python backend/fake_watch.py
```

This generates simulated heart rate, SpO₂, and step-count readings and sends them to the backend.

## How It Works

1. Users enter daily lifestyle information through the dashboard.
2. The backend processes lifestyle inputs and available sensor readings.
3. A
