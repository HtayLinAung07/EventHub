# EventHub

Midterm practical: Django REST Framework backend for the EventHub conference platform.

A Django REST Framework backend for a conference and event platform. It uses email-based accounts, token authentication, relational event data, filtered event queries, and optimized related-object loading.

## Requirements

- Python 3.10+
- Django 5.2
- Django REST Framework 3.16

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
python manage.py migrate
python manage.py seed_demo
python manage.py runserver
```

The API is served at `http://127.0.0.1:8000/api/`. The demo seed creates `python` and `web-dev` categories plus one low-price event and one higher-price `web-dev` event to demonstrate the OR query. Create a token with `POST /api/auth/register/` or `POST /api/auth/token/`; send it as `Authorization: Token <key>` for write endpoints.

## Endpoints

| Method | Endpoint | Purpose |
| --- | --- | --- |
| POST | `/api/auth/register/` | Create an email-based account and return a token |
| POST | `/api/auth/token/` | Obtain a token with email and password |
| GET | `/api/categories/` | Browse event categories |
| GET, POST | `/api/events/` | List or create events |
| GET, PUT, PATCH, DELETE | `/api/events/{id}/` | Read or manage an event (organizer for writes) |
| GET | `/api/events/low-cost-or-web-dev/` | Events under $50 or in `web-dev` |
| GET | `/api/events/over-capacity/` | Events with more confirmed registrations than capacity |
| GET, POST | `/api/registrations/` | List own registrations or register for an event |
| GET, DELETE | `/api/registrations/{id}/` | Read or cancel a registration |

Event lists accept `category`, `category__slug`, `organizer`, `price_min`, and `price_max`. Responses include category, organizer, attendee details, and a registration count. The event queryset uses `select_related`, `prefetch_related`, and a filtered `Count` annotation to avoid N+1 queries.

## Useful commands

```powershell
python manage.py createsuperuser
python manage.py check
```

## Run in VS Code

Open this project folder in VS Code and run **Terminal → Run Task → Run EventHub**. The task uses `.venv/Scripts/python.exe` directly, applies migrations, seeds sample data, and starts the API at `http://127.0.0.1:8000/`. The Python and Python Debugger extensions are recommended for interpreter selection and debugging.

The Postman collection is at `EventHub_API_Tests.postman_collection.json`.
