#  Multi-Agent Smart Parking in Urban Congestion

**OpenEnv Hackathon - Round 1 Submission**  
*A Stochastic MDP Environment for Intelligent Parking Navigation in High-Density Urban Scenarios*


##  Project Structure

```
MULTI-AGENT-SMART-PARKING/
|---server/
|---|--- __pycache__/
|---|--- __init__.py
|---|--- app.py                     # FastAPI server entrypoint (REST API wrapper)
|---|--- parking_environment.py     # Core MDP environment with stochastic dynamics
|--- __init__.py
|--- .env
|--- client.py                      # Client for interacting with the API
|--- Dockerfile                     # Docker container for hosted deployment
|--- inference.py                   # Agent inference and evaluation script
|--- models.py                      # Pydantic schemas for actions, observations, rewards
|--- openenv.yaml                   # OpenEnv framework configuration
|--- pyproject.toml                 # Build and packaging config
|--- requirements.txt               # Python package requirements
|--- README.md                      # This documentation
|--- uv.lock                        # Locked dependency versions
```

##  Problem & Motivation

Urban parking is a multi-agent optimization problem with stochastic, competitive dynamics. Inspired by the notoriously high-congestion market areas of Pune - such as **Tulshibaug** and **Pimpri Market** - this environment simulates realistic urban pressures applicable to any dense city.

Drivers must navigate unpredictable road conditions, dynamic slot availability, varying price points, and fuel constraints - all while competing against other agents for a dwindling supply of spots. This is the **parking paradox**: a slot exists somewhere, but finding it before competitors do, and before resources run out, is the core challenge.

---

##  Environment Scope

The simulation models three distinct urban zone types, each with carefully calibrated stochastic parameters:

| Zone | Difficulty | Description |
|------|------------|-------------|
| Residential |  Easy | Low competition, ample availability - a calm neighborhood setting |
| Shopping |  Medium | Moderate traffic, limited slots - a busy weekend retail district |
| Market |  Hard | Extreme congestion, festival surges, scarce parking - e.g., Tulshibaug/Dagdusheth |

---

##  Technical Architecture

The system uses a modular Python architecture centered on high-fidelity stochastic decision-making:

- **Stochastic MDP Core** (`parking_environment.py`): Manages resets, steps, and terminal conditions. Transition dynamics are probabilistic - slot counts fluctuate by +/-1-2 per step, success probability is derived from competition level and crowd spikes, and road blockages stochastically disable actions.
- **Data Validation Layer** (`models.py`): Pydantic models enforce strict type safety across the full ~23-field observation space, 5-action action space, and granular reward breakdown.
- **API Server** (`server/app.py`): FastAPI exposes `/reset` and `/step` endpoints for LLM and remote agent integration. Docker-ready for cloud hosting.
- **OpenEnv Integration** (`openenv.yaml`): Fully compatible with the OpenEnv framework specification.

---

##  Observation Space

Each step returns a `ParkingObservation` with 23 structured fields:

**Context**
- `zone_type`: `residential` | `shopping` | `market`
- `time_of_day`: `morning` | `afternoon` | `evening` | `night`
- `day_type`: `weekday` | `weekend`
- `is_festival`: `bool` - active festival flag (increases congestion)

**Parking Options**
- Nearby: `nearby_slots`, `nearby_distance` (km), `nearby_price` (INR/hr), `nearby_type`, `nearby_facilities`
- Far: `far_slots`, `far_distance` (km), `far_price` (INR/hr), `far_type`, `far_facilities`

**Dynamic Events**
- `traffic_level`: `low` | `medium` | `high` | `very_high`
- `competition_level`: `low` | `medium` | `high`
- `crowd_spike`: `bool` - sudden surge, increases competition pressure
- `road_blocked`: `bool` - blocks certain movement actions

**Agent Status**
- `fuel_level`: `0.0` (empty) -> `1.0` (full)
- `time_elapsed`: Steps consumed this episode
- `price_paid`: Cumulative INR paid if parked
- `parked`: `bool` - terminal success indicator
- `last_action_result`: Human-readable outcome of the previous action

---

##  Action Space

5 discrete strategies defined in `ParkingAction`:

| Action | Description | Notes |
|--------|-------------|-------|
| `move_to_nearby` | Target local, closer slots | Higher competition risk; blocked roads may cause failure |
| `move_to_far` | Seek distant, cheaper/emptier options | Lower competition; higher fuel cost |
| `explore_random` | Scout surrounding streets | 25% chance of finding a new slot; road blocks raise failure chance |
| `wait` | Hold position for a slot to open | -0.05 penalty; 30% chance nearby slot refreshes |
| `leave_area` | Abort search and exit | Ends episode immediately; avoids further resource drain |

---

##  Reward Function

The continuous reward signal is decomposed into a `ParkingReward` object with per-component breakdowns:

| Component | Value | Trigger |
|-----------|-------|---------|
| Success Bonus | `+1.0` | Agent successfully parks |
| Movement Reward | `+0.1` / `+0.05` / `-0.1` | Good move / partial move / no slots available |
| Wait Penalty | `-0.05` | `wait` action taken |
| Traffic Penalty | `-0.1` | High or very-high traffic level |
| Crowd Spike Penalty | `-0.1` | Active `crowd_spike` event |
| Blockage Penalty | `-0.2` | Action blocked by `road_blocked` |
| Fuel Penalty | `-(fuel_cost * 0.5)` | Per-step fuel consumption |
| Time Penalty | `-0.01` | Per-step time cost |
| Cost Penalty | `-(price_paid * 0.01)` | Proportional to parking price if parked |

---

##  Grading & Performance

Final episode performance is evaluated using a normalized multi-objective score:

score = 0.4 * success + 0.2 * time_efficiency + 0.2 * fuel_efficiency + 0.2 * cost_efficiency

Where each component is normalized to `[0.0, 1.0]` against the task's configured maximums (`max_time`, `max_fuel`, `max_price`).

### Task Configurations

| Task | Zone | Max Steps | Nearby Slots | Crowd Spike Prob | Road Block Prob | Festival |
|------|------|-----------|--------------|-----------------|-----------------|---------|
|  Easy | Residential | 20 | 5-10 | 5% | 3% | No |
|  Medium | Shopping | 30 | 2-6 | 15% | 10% | No |
|  Hard | Market | 40 | 0-2 | 40% | 25% | Yes |

---

##  Quickstart

### 1. Install Dependencies

```bash
# Using pip
pip install -r requirements.txt

# Or using uv
uv sync
```

### 2. Start the Server

```bash
uvicorn server.app:app --reload
```

### 3. Interact via REST API

```bash
# Start a new hard episode
curl -X POST http://localhost:8000/reset \
  -H "Content-Type: application/json" \
  -d '{"task": "hard"}'

# Take a step
curl -X POST http://localhost:8000/step \
  -H "Content-Type: application/json" \
  -d '{"action": "move_to_nearby"}'
```

### 4. Run Baseline Agent

```bash
python inference.py
```

### 5. Docker Deployment

```bash
docker build -t smart-parking .
docker run -p 8000:8000 smart-parking
```

---

##  Environment Dynamics - Under the Hood

At each `step()` call, the environment:

1. **Re-samples stochastic context** - traffic level and competition level are re-drawn from task-configured weighted distributions. Crowd spike and road block are sampled from per-task probabilities.
2. **Decays slot counts** - nearby and far slots fluctuate by a random delta (-2 to +1 nearby, -1 to +1 far), simulating real-time competition.
3. **Applies action logic** - success probability for `move_to_nearby`/`move_to_far` is computed as:
   - `base = min(1.0, slots / 3.0)`
   - `competition_penalty = {low: 0.0, medium: 0.2, high: 0.4}`
   - `spike_penalty = 0.2 if crowd_spike else 0.0`
   - `prob = max(0.05, base - competition_penalty - spike_penalty)`
4. **Consumes fuel** - movement actions cost `0.04` fuel; wait/leave cost `0.01`.
5. **Checks terminal conditions** - episode ends on: success, fuel depletion, time limit, or `leave_area`.

---

##  Team

**Kartik Kishor Bodke** . **Atharv Rajaram Kirulkar**

*Team: PVG | Scaler OpenEnv Hackathon - Round 1 | Pune, India*