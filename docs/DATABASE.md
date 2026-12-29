# StaySmart — Database

SQLAlchemy 2.0 ORM, one `Base` metadata (`app/models/base.py`). Switchable via
`DATABASE_URL`:
- SQLite (offline demo): `sqlite:///./staysmart.db`
- PostgreSQL: `postgresql+psycopg://USER:PASS@HOST:5432/staysmart`

Tables are auto-created and seeded on startup (idempotent).

## Model catalogue

| Module            | Tables                                            |
| ----------------- | ------------------------------------------------- |
| `auth`            | `users`                                           |
| `hotel`           | `hotels`, `departments`, `staff`, `rooms`, `bookings`, `stays` |
| `guest`           | `guest_profiles`, `guest_preferences`, `groups`, `group_members`, `group_votes` |
| `requests`        | `service_requests`, `request_status_history`      |
| `travel`          | `poi_categories`, `pois`, `itineraries`, `itinerary_days`, `itinerary_stops`, `recommendations`, `weather_events`, `disruption_events` |
| `chat`            | `chat_sessions`, `chat_messages`                  |
| `payments`        | `notifications`, `payments`, `feedback`           |

### Key relationships

The main tables:

```mermaid
erDiagram
  users ||--o| guest_profiles : "is a guest"
  users ||--o| staff : "is staff"
  hotels ||--o{ rooms : has
  hotels ||--o{ departments : has
  hotels ||--o{ inventory_items : stocks
  departments ||--o{ staff : employs
  guest_profiles ||--o| guest_preferences : sets
  guest_profiles ||--o{ bookings : makes
  bookings ||--o{ stays : becomes
  rooms ||--o{ stays : hosts
  stays ||--o{ service_requests : raises
  departments ||--o{ service_requests : handles
  staff ||--o{ service_requests : "is assigned"
  service_requests ||--|{ request_status_history : records
  service_requests ||--o{ feedback : "is rated by"
  guest_profiles ||--o{ guest_memories : "is remembered by"
  guest_memories ||--o{ memory_applications : "was used in"
  guest_profiles ||--o{ itineraries : plans
  itineraries ||--|{ itinerary_days : has
  itinerary_days ||--o{ itinerary_stops : has
  pois ||--o{ itinerary_stops : "is visited in"

  service_requests {
    string code UK "SR-yymmdd-id"
    string status "PENDING to COMPLETED"
    string priority
    int sla_minutes
    int assigned_staff_id FK
  }
  guest_memories {
    int guest_id "unique with hotel_id and key"
    string key "such as amenity.pillows"
    string kind "STATED, OBSERVED, INFERRED"
    float confidence
    int observations
  }
```

Times are stored in UTC. "Night" and "today" follow `HOTEL_TIMEZONE` (default `Asia/Kolkata`).

Room `status` values: `CLEAN`, `OCCUPIED`, `DEPARTED`, `DIRTY`, `MAINTENANCE`.
`rooms`: 40 seeded (floors 1–4, 10 rooms each; Deluxe / Family / Suite).
`stays`: 4 active (demo guest Priya Sharma in 302), 2 departed.
`service_requests`: 7 seeded across statuses (PENDING/ASSIGNED/IN_PROGRESS/COMPLETED).
`pois`: 57 curated Jaipur entries (heritage, museum, nature, food, shopping,
religious, adventure, entertainment, wellness, culture) from `data/pois/jaipur.json`
with hours, coords, `visit_minutes`, `weather_sensitivity`, popularity, discovery.

## Enums

- `UserRole`: GUEST, STAFF, MANAGER, ADMIN
- `RequestStatus`: PENDING, ASSIGNED, IN_PROGRESS, COMPLETED, CANCELLED, REJECTED
- `RequestPriority`: LOW, MEDIUM, HIGH
- `ItineraryStop.status`: PLANNED, LOCKED, COMPLETED, REMOVED, REPLACED

## Seeding

`app/seed/seed.py` — `seed_database(db)`, idempotent by table emptiness checks.
Demo identities and credentials are read from settings; see `docs/DEMO.md`.
`SEED_DATA_FILE` overrides the POI catalogue path (required in containers).