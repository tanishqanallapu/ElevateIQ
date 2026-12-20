
# ElevateIQ
**Intelligent Elevator Scheduling & Optimization**

## 1. Project Overview

ElevateIQ is an intelligent elevator scheduling system designed for a G+5 building with a single elevator. It handles multiple passenger requests arriving at the same or different times.

The main objective is to reduce passenger waiting time and unnecessary elevator movement while maintaining fairness. The system combines rule-based scheduling, Beam Search optimization, a weighted cost function and conditional AI assistance.

### Live Demo

https://elevateiq-cqrm.onrender.com/

The application is deployed on Render and can be accessed directly through the above link.

Note: The application is deployed on Render and may take a little longer to load initially due to server inactivity.

The live demo uses a shared elevator simulation with real-time synchronization across connected devices. For independent testing, the application can be run locally.

## 2. Project Structure

- `backend/` – Scheduling algorithms, route optimization, simulation, AI workflow, APIs and tests.
- `frontend/` – Elevator visualization, passenger requests, scheduling settings, performance metrics, mode comparison and Quick Guide.
- `README.md` – Project information and execution instructions.

## 3. Technology Stack

- **React.js and Vite:** Frontend development and visualization.
- **Python:** Scheduling, optimization and simulation.
- **FastAPI:** Backend API development.
- **WebSocket:** Real-time simulation updates.
- **OpenAI API:** AI-assisted scheduling decisions.
- **LangGraph:** AI workflow and conditional AI calls.
- **Pydantic:** Data validation.
- **Pandas:** Performance analysis and comparison.
- **Pytest:** Automated testing.
- **Hypothesis:** Property-based testing using automatically generated test cases.

## 4. Setup and Execution

### Prerequisites

- Python 3.13
- Node.js and npm
- OpenAI API key (optional)

### Windows

Open a terminal in the project root to start the backend:

```powershell
cd backend
python -m venv venv
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m uvicorn server:app --port 8000
```

If PowerShell blocks virtual environment activation, run the following commands instead after creating the virtual environment:

```powershell
.\venv\Scripts\python.exe -m pip install -r requirements.txt
.\venv\Scripts\python.exe -m uvicorn server:app --port 8000
```

### Linux/macOS

Open a terminal in the project root to start the backend:

```bash
cd backend
python3.13 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
python -m uvicorn server:app --port 8000
```

### Start the Frontend (All Platforms)

Open another terminal in the project root:

```bash
cd frontend
npm install
npm run dev
```

### Access the Application

- Frontend: http://localhost:5173
- Backend: http://localhost:8000
- API Documentation: http://localhost:8000/docs

Keep both terminals running while using the application.

## 5. Scheduling Modes

| Mode | Description |
|---|---|
| Fixed LOOK | Traditional LOOK algorithm used as a baseline for comparison. |
| Adaptive Scheduling | Uses Beam Search with default optimization weights. |
| Rule-Based Scheduling | Selects scheduling priorities based on traffic and waiting conditions and uses Beam Search for route selection. |
| AI-Assisted Scheduling | Uses LangGraph and OpenAI to select suitable scheduling priorities when required. Beam Search selects the route, while rule-based logic provides a fallback if AI is unavailable. |

## 6. Main Features

- Real-time elevator visualization.
- Simultaneous and delayed passenger requests.
- Automatic and manual destination selection.
- Initial floor, direction and simulation speed selection.
- Manual elevator calls from individual floors.
- Four scheduling modes.
- Multi-objective route optimization using Beam Search and a weighted cost function.
- Route evaluation based on waiting time, travel distance, direction changes and fairness.
- Dynamic replanning when new requests arrive.
- Planned and travelled route visualization.
- Scheduling decision explanations.
- Conditional AI assistance with rule-based fallback.
- - 11 selectable scenarios on the dashboard and 12 backend benchmark scenarios.
- Passenger journeys and activity log.
- Performance metrics and mode comparison.
- Integrated Quick Guide with illustrated instructions.

## 7. How to Use

1. Select the scheduling mode and initial elevator settings.
2. Add passengers and enter their starting floors, destinations and arrival delays.
3. Click **Send All Now** or **Send with Delays**.
4. Observe elevator movement, passenger journeys and performance metrics.
5. Use **Choose Scenario** to test predefined situations.
6. Click **Compare Modes** to compare scheduling methods.

For detailed instructions and highlighted screenshots, click the **Quick Guide** button available on the dashboard.

### Sample Case Study

Two passengers request the elevator at the same time:

- Passenger 1: Floor 5 to Ground Floor.
- Passenger 2: Floor 3 to Ground Floor.

These requests are provided by default on the dashboard. Click **Send All Now** to observe how the system handles both requests.

## 8. API Endpoints

| Endpoint | Description |
|---|---|
| `GET /api/health` | System configuration and status. |
| `GET /api/state` | Current elevator state. |
| `GET /api/scenarios` | Available benchmark scenarios. |
| `POST /api/compare` | Compare all four scheduling modes. |
| `WS /ws` | Real-time communication between the frontend and backend. |

## 9. System Configuration

The system configuration is available in `backend/config.py`. It contains floor limits, travel time, door time, waiting time threshold, Beam Search parameters and scheduling weights.

### AI Configuration

To enable AI assistance, create a `.env` file inside the `backend` folder and add:

```env
OPENAI_API_KEY=your_api_key_here
```

The API key is optional for running the application.

The system uses LangGraph to determine when AI assistance is required. The LLM helps select suitable scheduling priorities, while Beam Search evaluates and selects the actual route using the weighted cost function.

The LLM does not directly control elevator movements.

If the API key expires, is unavailable, reaches its usage limit or the API fails, the system automatically uses rule-based scheduling with Beam Search optimization as a fallback.

All core elevator scheduling and simulation functionalities remain operational without an active API key. A new key can be configured in the `.env` file whenever required.

Restart the backend after updating the API configuration.

Do not commit or publicly share the actual API key.

## 10. Testing

The backend includes 12 benchmark scenarios covering simultaneous requests, mixed directions, dynamic arrivals, heavy traffic, long waiting times and other edge cases.

The system was evaluated using 12 benchmark scenarios across all four scheduling modes, completing 48 benchmark runs successfully.

Automated testing was performed using Pytest and Hypothesis, with all 14 tests passing. Bulk performance testing was also conducted using 4,500 simulations across the three non-AI scheduling modes.
Detailed benchmark results and comparison graphs are provided separately.

To run the server tests, activate the backend virtual environment and execute the following command from the `backend` folder:

```bash
python -m pytest tests/test_server.py -v
```

To run all available automated tests:

```bash
python -m pytest -v
```

## 11. Performance Metrics

- Average Waiting Time
- Maximum Waiting Time
- Average Ride Time
- Average Journey Time
- Floors Travelled
- Direction Changes
- Passenger Completion Rate
- Waiting Time Threshold Violations
- AI Calls

These metrics are used to evaluate and compare the four scheduling modes.

## 12. Note

ElevateIQ is developed as a simulation to demonstrate intelligent elevator scheduling and optimization. It is not intended to directly control a physical elevator.

The API key provided for demonstration purposes may expire after six days. If the key expires or the API becomes unavailable, the system automatically falls back to rule-based optimization to ensure continued functionality.

A new API key can be configured in the backend `.env` file for local execution or through the environment variables of the hosted application.