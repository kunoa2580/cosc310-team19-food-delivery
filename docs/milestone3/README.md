# Milestone 3 Docker release

## Run the submitted images

Use Docker with Linux containers and Docker Compose. The exported images
were built for Linux amd64. Put `docker-compose.yml`, `frontend-m3.tar`,
`backend-m3.tar`, and the supplied `data/` folder in the same directory. Run
these commands from that directory.

```sh
docker load -i backend-m3.tar
docker load -i frontend-m3.tar
docker compose up -d
```

- [Food delivery app](http://127.0.0.1:8080/)
- [Backend Swagger](http://127.0.0.1:8000/docs) and [OpenAPI schema](http://127.0.0.1:8000/openapi.json)

To stop the app, run `docker compose down`. The backend mounts the supplied
`data/` folder at `/data`, so orders and other edits stay in that folder after
the containers stop. Use a clean copy of the release folder for a fresh demo.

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
   from Green Bowl, and check out. Note the order number. Sign in as the owner
   and use the order row under **Manage orders and deliveries**. Confirm it,
   start preparing it, and mark it ready. Create the delivery, save a driver
   name, dispatch it, and complete it. As the customer, enter the order number under
   **Account → Order history → Track a delivery** and confirm that it shows
   **Delivered**. As the administrator, open **Reports** and verify that the
   completed order is reflected in revenue, item quantities, and status counts.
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
