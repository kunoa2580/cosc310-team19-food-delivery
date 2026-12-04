# Milestone 3 Docker release

## Run the submitted images

Use Docker with Linux containers and Docker Compose. The exported images
were built for Linux amd64. Put `docker-compose.yml`,
`frontend-m3.tar`, and `backend-m3.tar` in the same directory. Run these commands
from that directory.

```sh
docker load -i backend-m3.tar
docker load -i frontend-m3.tar
docker compose up -d --no-build --pull never --wait
```

- [Food delivery app](http://127.0.0.1:8080/)
- [Backend Swagger](http://127.0.0.1:8000/docs) and [OpenAPI schema](http://127.0.0.1:8000/openapi.json)

To stop the app, run `docker compose down`. A named volume keeps JSON data across
restarts. A new Compose project starts with fresh demo data. For example, stop
the current project and use `docker compose -p m3-fresh up -d --no-build --pull never --wait`.

## Demo accounts

Use the demo buttons on the sign-in page or use the credentials below.

| Role | Email | Password |
| --- | --- | --- |
| Customer | customer@demo.com | demo-customer-123 |
| Restaurant owner | owner@demo.com | demo-owner-123 |
| Administrator | admin@demo.com | demo-admin-123 |

The demo owner manages restaurant #1. It appears under Green Bowl in the search.
The demo customer has a sample delivery address. Orders and the cart start empty.

## Demo scenarios

1. **Fulfillment and reporting.** Sign in as the customer, add an available item
   from Green Bowl, and check out. Note the order number. Sign in as the owner,
   find the order under **Manage deliveries**, and advance it to ready. Create
   the delivery, assign a driver, dispatch it, and complete it. Sign in as the
   customer to track it, then as the admin to see the delivered order in
   **Reports**.
2. **Unavailable item.** Add an item to the cart. As the owner, open its menu and
   mark the item unavailable. As the customer, attempt checkout. Checkout should
   reject the cart and preserve its items. Restore availability before continuing.
3. **Price change.** With an item in the cart, change its price as the owner.
   Refresh the cart as the customer and check out. The new total should use the
   current price, and previous orders should keep their saved prices.
4. **Address change.** Update the customer address under **Account**, then place
   another order. Order history should show the new address on the new order
   and the original address on the earlier order.
5. **Cancellation.** Place an order and cancel it from **Order history** before
   preparation. Its history and delivery lookup should show **Cancelled**.
   Trying to progress a cancelled order through the API should return HTTP 409.

## Build from the repository

From the repository root, run this command.

```sh
docker compose -f docs/milestone3/docker-compose.yml up -d --build --wait
```

The backend image includes the seed JSON files. The frontend image serves
`/ui/` and forwards API requests to the backend. The default ports are `8080`
and `8000`. Set `FRONTEND_PORT` or `BACKEND_PORT` if either port is in use.

To export the images after rebuilding and verifying them, run these commands.

```sh
docker save -o backend-m3.tar cosc310-team19-backend:m3
docker save -o frontend-m3.tar cosc310-team19-frontend:m3
```
