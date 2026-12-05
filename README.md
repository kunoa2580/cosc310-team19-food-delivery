# COSC 310 Team 19 Food Delivery

The Milestone 3 app covers restaurant discovery, customer accounts, carts and
checkout, order management, delivery tracking, and reports. Docker serves the
frontend through Nginx and the backend through FastAPI. The backend stores
data in JSON files.

## Docker from source

Start Docker Desktop with Linux containers. From the repository root, run:

```sh
docker compose up --build
```

Open [the frontend](http://127.0.0.1:8080/) or [Swagger](http://127.0.0.1:8000/docs).
The backend saves changes in the root `data/` folder.
The [M3 Docker guide](docs/milestone3/README.md) explains how to load the
submitted images and run the five demo scenarios with preconfigured accounts.

## Local setup

Use Git and Python 3.12. Run the setup from the repository root. For a fresh
checkout, use the M3 development branch.

```bash
git clone --branch M3-Dev https://github.com/kunoa2580/cosc310-team19-food-delivery.git
cd cosc310-team19-food-delivery
python -m venv .venv
```

Activate the virtual environment.

| Shell | Command |
| --- | --- |
| Windows PowerShell | `.\.venv\Scripts\Activate.ps1` |
| macOS or Linux | `source .venv/bin/activate` |

Install the dependencies and start the app.

```bash
python -m pip install -r backend/requirements.txt
python -m uvicorn app.main:app --app-dir backend --host 127.0.0.1 --port 8000
```

- [Frontend](http://127.0.0.1:8000/ui/)
- [OpenAPI and Swagger UI](http://127.0.0.1:8000/docs)
- [Health check](http://127.0.0.1:8000/health)

On a fresh source run, the demo buttons can create their accounts on first use.
Save the demo customer's delivery address under **Account** before checkout.
For fulfillment, use the account that owns restaurant #1.

## Roles and API

| Role | Access |
| --- | --- |
| Customer | Own profile, cart, checkout, order history, eligible cancellation, and delivery tracking |
| Restaurant owner | Create an owned restaurant, edit assigned restaurants and menus, progress orders and manage deliveries for those restaurants, and view scoped reports |
| Administrator | Create and delete restaurants, manage orders and deliveries across restaurants, and view all reports |

Swagger lists the endpoint paths, request bodies, response codes, and bearer
authentication requirements. Anyone can select Customer, Restaurant owner, or
Administrator during public signup through `POST /auth/register`. Selecting
Administrator creates an account with administrator permissions.
To try an authenticated request, sign in through `POST /auth/login` and paste
the returned token into **Authorize**.

Restaurant owners can select an unassigned restaurant at signup or create one
after signing in. A newly created restaurant is assigned to its creator.
Restaurant owners and administrators assign a driver by name when managing a
delivery. The system has no separate driver login.

Checkout recalculates prices and saves an order snapshot before clearing the
cart for reuse. Unavailable restaurants and menu items are rejected. Order and
delivery status changes are saved together during dispatch and completion.
Checkout uses separate order and cart files, so a cart-clear failure triggers
an attempt to roll back the order. If the API reports an uncertain outcome,
check order history before retrying.

## Tests

Run the full suite from the repository root with the virtual environment active.

```bash
python -m pytest -q test/
```

The tests use temporary JSON files and cover checkout, historical order data,
order transitions, delivery, persistence failures, and report calculations.
GitHub Actions runs the same suite on Python 3.12.

## Project folders

```text
cosc310-team19-food-delivery/
├── docker-compose.yml
├── backend/
│   ├── Dockerfile
│   ├── requirements.txt
│   └── app/
│       ├── main.py
│       ├── api/
│       ├── repositories/
│       ├── schemas/
│       └── services/
├── frontend/
│   ├── Dockerfile
│   ├── nginx.conf
│   └── public/
├── data/
├── docs/
│   └── milestone3/
├── scrum/
└── test/
```

## Development

Use one backend worker for the JSON demo data. An in-process lock keeps each
workflow's validation and writes together. JSON updates replace the previous
file after the new data is written. If the process stops between the order
save and cart clear, check the order history before retrying. Sessions are
kept in memory, so sign in again after restarting the server.

Track changes in GitHub Issues and the Project Board. Use feature branches,
include test evidence in pull requests, and request a teammate review before
merging. See [the provenance record](docs/PROVENANCE.md) for externally assisted work.
